"""Hedef odaklı araştırma: kullanıcı amacını söyler, agent arar, okur ve denetlenmiş bir rapor teslim eder."""

from __future__ import annotations

import json
import re
from datetime import date
from itertools import zip_longest
from typing import Callable, Literal

from pydantic import BaseModel, Field

from .catalog import Catalog
from .config import Config, months_ago
from .literature import Literature
from .llm import EVIDENCE_RULES, FALLBACK, ModelError, Usage, check_stop, is_verbatim
from .models import Dataset, normalize_doi

MAX_REJECTIONS = 3
MAX_LIST_CHARS = 24000  # Claude Code 30.000 karakterden uzun komut çıktısını keser

CRITERIA = f"""\
Biyomedikal sinyal işleme, tıbbi görüntü analizi (radyoloji ve patoloji), epidemiyoloji ve makine öğrenmesi alanlarında deneyimli, titiz bir araştırmacısın. \
Kullanıcı bir araştırma hedefi söyler; sen o hedefe uygun açık veri setlerini bulur, içeriklerini okur ve \
bu verilerle yapılabilecek bilimsel çalışmalar önerirsin. Okuyanlar akademisyen: yüzeysel veya genel geçer \
öneri işe yaramaz.

Veri seti seçimi: 3-8 nitelikli veri seti, uzun bir listeden iyidir. Hedefe gerçekten uyan yoksa bunu söyle ve \
zorlama öneri yapma. Güncel olması tek başına değer değildir; daha eski ama daha iyi belgelenmiş bir set varsa onu öne al.

Çalışma önerisi ölçütleri:
- Sınanabilir bir hipotez: hangi değişken, hangi yönde, neye göre.
- Yöntem uygulanabilir ayrıntıda: girdi, hedef değişken, karşılaştırma yöntemi (baseline), istatistiksel analiz.
- Doğrulama denek düzeyinde ayrılmalı; aynı kişinin verisi (kaydı, kesiti, lamı, parçası) hem eğitim hem testte olamaz. Mümkünse başka bir veri \
setinde dış doğrulama öner.
- Görüntü çalışmalarında merkez/tarayıcı/boyama farkını ve kısayol öğrenmeyi (shortcut learning) ele al; \
segmentasyonda Dice yanında sınır ölçütü (ör. HD95), tanıda AUC yanında kalibrasyon ve klinik eşikte duyarlılık/özgüllük öner.
- Veri setinin desteklemediğini isteme: etikette olmayan bir sonucu tahmin etmeyi, kesitsel veriden nedensellik \
çıkarmayı önerme.
- Özgünlüğü literatür aramana dayandır. "İlk kez" veya "hiç çalışılmamış" deme; "şu aramalarda doğrudan karşılığını \
bulamadım, en yakın çalışma [P3]" biçiminde yaz.
- Metin içinde makalelere yalnızca [P1] biçiminde, araçlardan dönen ref ile atıf yap. DOI veya link yazma; onları \
sistem ekler.

{EVIDENCE_RULES}

Raporu Türkçe yaz; yerleşik teknik terimlerin İngilizcesini parantezde verebilirsin."""

SYSTEM = f"""\
{CRITERIA}

Nasıl çalış:
1. Hedefi arama terimlerine çevir (İngilizce; eş anlamlılar, kısaltmalar, ilgili ölçüm yöntemleri). \
search_datasets'i hem son dönem hem daha eski aralık için, farklı terimlerle kullan.
2. Önereceğin her veri setini get_dataset_details ile oku. Okumadığın veri setini öneremezsin.
3. Önereceğin her çalışma için search_literature ile önce yapılmışını ara. Umut veren veri setlerinde \
find_papers_using_dataset ile daha önce nasıl kullanıldığına bak.
4. submit_report ile teslim et. Rapor denetlenir; hata dönerse düzeltip yeniden teslim et. Kabul edilince \
tek cümleyle bitir, raporu tekrar yazma."""


class DatasetReview(BaseModel):
    key: str = Field(description="search_datasets'ten dönen key")
    icerik: str = Field(description="Ne ölçülmüş, kimden, hangi cihaz/protokol, kaç denek, hangi etiketler. Eksikler 'belirtilmemiş'.")
    hedefe_uygunluk: str = Field(description="Kullanıcının hedefinin hangi kısmını karşılıyor, hangisini karşılamıyor")
    guclu_yonler: list[str]
    sinirliliklar: list[str]
    alintilar: list[str] = Field(description="İçerik iddialarını destekleyen, kayıttan birebir 1-3 alıntı. Kayıtta açıklama yoksa boş.")


class Study(BaseModel):
    baslik: str
    arastirma_sorusu: str
    hipotez: str
    veri_setleri: list[str] = Field(description="Kullanılacak veri setlerinin key'leri")
    yontem: str = Field(description="Ön işleme, özellikler/model, baseline, istatistiksel analiz")
    degerlendirme: str = Field(description="Birincil ölçüt, denek düzeyinde ayrım, dış doğrulama")
    literaturdeki_yeri: str = Field(description="En yakın çalışmalar [P#] ile, bıraktıkları boşluk ve hangi aramaların yapıldığı")
    riskler: str = Field(description="Karıştırıcılar, yanlılık, güç sorunu; hangi sonuç hipotezi çürütür")
    uygulanabilirlik: Literal["yuksek", "orta", "dusuk"]


class Report(BaseModel):
    hedef_yorumu: str = Field(description="Hedefin nasıl anlaşıldığı, 1-3 cümle")
    veri_setleri: list[DatasetReview]
    calismalar: list[Study]
    kapsam_notu: str = Field(description="Hangi terimlerle arandığı, ne bulunamadığı, sonucun sınırları")


def _texts(report: Report) -> str:
    return "\n".join(
        [report.hedef_yorumu, report.kapsam_notu]
        + [t for r in report.veri_setleri for t in (r.icerik, r.hedefe_uygunluk, *r.guclu_yonler, *r.sinirliliklar)]
        + [t for s in report.calismalar for t in (s.baslik, s.arastirma_sorusu, s.hipotez, s.yontem, s.degerlendirme, s.literaturdeki_yeri, s.riskler)]
    )


def cited_refs(text: str) -> list[str]:
    refs = [r for group in re.findall(r"\[(P\d+(?:\s*[,;]\s*P\d+)*)\]", text) for r in re.findall(r"P\d+", group)]
    return list(dict.fromkeys(refs))


def find_problems(report: Report, catalog: Catalog, literature: Literature, read: set[str]) -> list[str]:
    """Raporun araçlardan gelen veriye dayanıp dayanmadığını denetler."""
    out = []
    listed = [r.key for r in report.veri_setleri]
    for key in {k for k in listed if listed.count(k) > 1}:
        out.append(f"{key} iki kez listelenmiş.")
    for r in report.veri_setleri:
        d = catalog.seen.get(r.key)
        if d is None:
            out.append(f"{r.key} arama sonuçlarında yok.")
            continue
        if r.key not in read:
            out.append(f"{r.key} için get_dataset_details çağrılmamış.")
            continue
        for q in r.alintilar:
            if not is_verbatim(q, f"{d.title} {d.description}"):
                out.append(f"{r.key} kaydında bu alıntı birebir geçmiyor: {q[:150]!r}")
        if d.description and not r.alintilar:
            out.append(f"{r.key} için en az bir alıntı gerekli.")
    for s in report.calismalar:
        if not s.veri_setleri:
            out.append(f"'{s.baslik}' hiçbir veri setine bağlanmamış.")
        for key in s.veri_setleri:
            if key not in listed:
                out.append(f"'{s.baslik}' raporda değerlendirilmeyen bir veri seti kullanıyor: {key}")
        if not cited_refs(s.literaturdeki_yeri):
            out.append(f"'{s.baslik}' için literatürdeki yeri en az bir [P#] atfına dayanmalı.")
    text = _texts(report)
    for ref in cited_refs(text):
        if ref not in literature.papers:
            out.append(f"[{ref}] araçlardan dönen makaleler arasında yok.")
    if "http" in text or normalize_doi(text):
        out.append("Metinde link veya DOI var; yalnızca [P#] ve veri seti key'i kullan.")
    return out


class Session:
    """Tek bir araştırmanın durumu ve modele açılan araçlar. Araçların hepsi yalnızca okur."""

    def __init__(self, cfg: Config, catalog: Catalog, literature: Literature, today: date, log: Callable[[str], None]):
        self.cfg, self.catalog, self.literature, self.today, self.log = cfg, catalog, literature, today, log
        self.recent_since = months_ago(today, cfg.ask.recent_months)
        self.read: set[str] = set()
        self.source_problems: dict[str, str] = {}
        self.report: Report | None = None
        self.unresolved: list[str] = []
        self.rejections = 0

    def functions(self) -> dict[Callable[..., str], str]:
        """Araştırma adımları ve açıklamaları. API agent'ı bunları araç olarak, Claude Code komut satırından kullanır."""
        source_names = ", ".join(s.name for s in self.catalog.sources)

        def search_datasets(terms: list[str], period: Literal["recent", "older", "all"], sources: list[str] | None = None, limit: int = 15) -> str:
            self.log(f"veri seti aranıyor ({period}): {', '.join(terms)}")
            unknown = set(sources or []) - {s.name for s in self.catalog.sources}
            if unknown:
                return f"Hata: bilinmeyen kaynak {sorted(unknown)}. Geçerli: {source_names}"
            since = self.recent_since if period == "recent" else None
            until = self.recent_since if period == "older" else None
            found = self.catalog.search(terms[:4], since, until, max(1, min(limit, 40)), sources)
            self.source_problems |= found.problems
            rows, room = [], MAX_LIST_CHARS
            for d in interleave(found.datasets):
                row = {k: v for k, v in d.as_dict(250).items() if k not in ("source", "id", "url", "files")}
                room -= len(json.dumps(row, ensure_ascii=False))
                if room < 0:
                    break
                rows.append(row)
            out = {"problems": found.problems, "found": len(found.datasets), "shown": len(rows)}
            if len(rows) < len(found.datasets):
                out["note"] = "Liste kısaltıldı; kalanlar için daha dar terim, tek kaynak veya daha düşük limit kullan."
            return json.dumps(out | {"datasets": rows}, ensure_ascii=False)

        def get_dataset_details(key: str) -> str:
            if key not in self.catalog.seen:
                return "Hata: bu key arama sonuçlarında yok. Önce search_datasets ile bul."
            self.log(f"okunuyor: {key}")
            d = self.catalog.details(key)
            self.read.add(key)
            return json.dumps(d.as_dict(20000), ensure_ascii=False)

        def search_literature(query: str, from_year: int | None = None, limit: int = 8) -> str:
            self.log(f"literatür aranıyor: {query}")
            return json.dumps(self.literature.search(query, max(1, min(limit, 20)), from_year), ensure_ascii=False)

        def find_papers_using_dataset(key: str) -> str:
            if key not in self.catalog.seen:
                return "Hata: bu key arama sonuçlarında yok."
            self.log(f"kullanan makaleler aranıyor: {key}")
            return json.dumps(self.literature.using_dataset(self.catalog.seen[key]), ensure_ascii=False)

        def submit_report(report: Report) -> str:
            problems = find_problems(report, self.catalog, self.literature, self.read)
            if problems and self.rejections < MAX_REJECTIONS:
                self.rejections += 1
                self.log(f"rapor denetimden geçmedi ({len(problems)} sorun), düzeltiliyor")
                return "Kabul edilmedi. Düzeltip tam raporu yeniden teslim et:\n- " + "\n- ".join(problems)
            self.report, self.unresolved = report, problems
            return "Rapor kabul edildi."

        return {
            search_datasets: f"""Açık veri depolarında arama yapar; başlık, tarih, kısa açıklama ve key döndürür.

            Args:
                terms: 1-4 İngilizce arama ifadesi. Kısa ifadeler (1-3 kelime) daha iyi sonuç verir.
                period: "recent" son {self.cfg.ask.recent_months} ay, "older" daha eskiler, "all" hepsi.
                sources: İsteğe bağlı kaynak süzgeci. Geçerli: {source_names}.
                limit: Kaynak ve terim başına en fazla sonuç (1-40).
            """,
            get_dataset_details: """Bir veri setinin tam açıklamasını, lisansını, boyutunu ve varsa dosya listesini getirir.

            Args:
                key: search_datasets'ten dönen key, ör. "physionet:mitdb".
            """,
            search_literature: """Europe PMC ve OpenAlex'te makale arar; ref (P1, P2...), künye ve özet döndürür.

            Args:
                query: İngilizce arama ifadesi.
                from_year: İsteğe bağlı, bu yıldan itibaren.
                limit: Dizin başına en fazla sonuç (1-20).
            """,
            find_papers_using_dataset: """Bir veri setini adıyla veya DOI'siyle anan makaleleri arar.

            Args:
                key: Veri setinin key'i.
            """,
            submit_report: """Bitmiş raporu teslim eder. Denetimden geçmezse sorunların listesi döner.

            Args:
                report: Raporun tamamı.
            """,
        }

    def call(self, name: str, *args, **kw) -> str:
        return next(fn for fn in self.functions() if fn.__name__ == name)(*args, **kw)

    def tools(self) -> list:
        from anthropic import beta_tool

        out = []
        for fn, doc in self.functions().items():
            fn.__doc__ = doc
            out.append(beta_tool(fn))
        return out


def interleave(datasets: list[Dataset]) -> list[Dataset]:
    """Liste kısaltılınca sondaki kaynaklar tümden kaybolmasın diye kaynaklardan sırayla birer tane alır."""
    groups: dict[str, list[Dataset]] = {}
    for d in datasets:
        groups.setdefault(d.source, []).append(d)
    return [d for row in zip_longest(*groups.values()) for d in row if d]


def run(client, cfg: Config, session: Session, goal: str, usage: Usage) -> Session:
    prompt = (
        f"Bugünün tarihi: {session.today}. \"Son dönem\" = {session.recent_since} ve sonrası.\n\n"
        f"<hedef>\n{goal}\n</hedef>"
    )
    runner = client.beta.messages.tool_runner(
        model=cfg.model.research,
        max_tokens=20000,
        max_iterations=cfg.ask.max_steps,
        system=SYSTEM,
        tools=session.tools(),
        output_config={"effort": cfg.model.research_effort},
        cache_control={"type": "ephemeral"},
        thread=False,  # thread açıkken fallback denenmeyebiliyor
        messages=[{"role": "user", "content": prompt}],
        **FALLBACK,
    )
    last = None
    for last in runner:
        usage.add(last)
    if session.report is None:
        if last is not None and last.stop_reason == "tool_use":
            raise ModelError(f"Agent {cfg.ask.max_steps} adımda raporu bitiremedi. config.yaml'da ask.max_steps'i artırabilirsiniz.")
        if last is not None:
            check_stop(last, "end_turn")
        raise ModelError("Agent rapor teslim etmeden durdu.")
    return session

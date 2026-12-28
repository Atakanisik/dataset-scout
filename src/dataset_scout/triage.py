"""Günlük taramada bulunan yeni veri setlerinin toplu ön değerlendirmesi."""

from __future__ import annotations

import json
from typing import Literal

from pydantic import BaseModel, Field, ValidationError

from .config import Category, Config
from .llm import EVIDENCE_RULES, FALLBACK, ModelError, Usage, check_stop, is_verbatim
from .models import Dataset

BATCH = 8
MAX_DESCRIPTION = 5000

SYSTEM = f"""\
Biyomedikal sinyal işleme ve tıbbi görüntü analizi alanında deneyimli bir araştırmacısın. Bir araştırma grubu için yeni \
yayımlanan açık veri setlerini eliyorsun: hangisi zaman ayırmaya değer, hangisi değmez?

Her veri setini dört ölçütte 0-3 arası puanla:
- dokumantasyon: toplama protokolü, cihaz, değişkenler ne kadar açık anlatılmış?
- etiket_kalitesi: referans ölçüm / uzman etiketi / klinik tanı var mı, nasıl elde edilmiş?
- olcek: katılımcı ve kayıt sayısı, amacına göre yeterli mi? Kayıt sayısı değil bağımsız denek sayısı önemlidir.
- ozgunluk: birincil (yeni toplanmış) veri mi; aynı boşluğu dolduran başka açık veri azsa daha değerli.
Görüntü veri setlerinde ayrıca bak: hasta sayısı görüntü/kesit/parça (patch) sayısından ayrı verilmiş mi; \
etiket kimden geliyor (rapordan otomatik mi, tek okuyucu mu, uzman uzlaşısı mı, patolojiyle doğrulanmış mı); kaç \
merkez, cihaz veya tarayıcı var; ham format mı (DICOM, NIfTI, WSI) yoksa sıkıştırılmış JPEG/PNG mi; hazır eğitim/test \
ayrımı hasta düzeyinde mi; patolojide boyama ve büyütme belirtilmiş mi.
Bilgi yoksa o ölçüte 0 ver ve gerekçede "belirtilmemiş" de.

Karar:
- "degerli": yayımlanabilir özgün bir soruyu destekleyebilecek kalitede ve bunu kayıttaki bilgi gösteriyor.
- "izle": umut verici ama kritik bilgi eksik veya erişim kısıtlı.
- "ele": bilinen bir veri setinin yeniden yüklenmesi veya türevi, sentetik/oyuncak veri, belgesiz yükleme, \
yalnızca makale eki ya da kategoriyle ilgisiz.
Seçici ol: çoğu günlük yükleme "ele" olmalı. Yeniden yükleme (ör. MIT-BIH, PTB-XL, BraTS, LIDC-IDRI, TCGA veya Kaggle derlemesi kopyası) şüphesini uyarılara yaz.

{EVIDENCE_RULES}

Türkçe, kısa ve somut yaz. "Büyük potansiyel taşıyor" gibi içi boş cümle kurma."""


class Label(BaseModel):
    eksen: str
    degerler: list[str]


class Evaluation(BaseModel):
    key: str
    dokumantasyon: Literal[0, 1, 2, 3]
    etiket_kalitesi: Literal[0, 1, 2, 3]
    olcek: Literal[0, 1, 2, 3]
    ozgunluk: Literal[0, 1, 2, 3]
    karar: Literal["degerli", "izle", "ele"]
    icerik: str = Field(description="Veri setinde ne var: 1-2 cümle, yalnızca kayıttaki bilgi")
    gerekce: str = Field(description="Kararın gerekçesi: 1-3 cümle")
    calisma_fikri: str = Field(
        description="'degerli' ve 'izle' için: sınanabilir bir araştırma sorusu ve nasıl sınanacağı, 1-2 cümle. 'ele' için boş."
    )
    uyarilar: list[str] = Field(description="Sızıntı, yeniden yükleme, küçük örneklem, lisans, etik gibi sorunlar")
    alinti: str = Field(description="Kararı en çok destekleyen cümlenin kayıttan birebir kopyası; açıklama yoksa boş")

    siniflama: list[Label] = Field(
        description="Kaydın kategorisinde eksen tanımlıysa her eksen için, verilen değerlerden uyanlar. Eksen yoksa boş liste."
    )

    @property
    def labels(self) -> dict[str, list[str]]:
        return {x.eksen: x.degerler for x in self.siniflama}

    @property
    def puan(self) -> int:
        return self.dokumantasyon + self.etiket_kalitesi + self.olcek + self.ozgunluk


class Batch(BaseModel):
    degerlendirmeler: list[Evaluation]


def evaluate(client, cfg: Config, datasets: list[Dataset], categories: dict[str, list[str]], usage: Usage) -> dict[str, Evaluation]:
    out: dict[str, Evaluation] = {}
    for start in range(0, len(datasets), BATCH):
        chunk = datasets[start : start + BATCH]
        for _ in range(2):  # atlanan kayıt olursa yalnızca onlar için bir kez daha sorulur
            missing = [d for d in chunk if d.key not in out]
            if missing:
                out |= _evaluate_batch(client, cfg, missing, categories, usage)
    return out


def _evaluate_batch(client, cfg: Config, chunk: list[Dataset], categories: dict[str, list[str]], usage: Usage) -> dict[str, Evaluation]:
    prompt = describe(cfg, chunk, categories, MAX_DESCRIPTION)
    try:
        response = client.beta.messages.parse(
            model=cfg.model.triage,
            max_tokens=16000,
            system=SYSTEM,
            output_config={"effort": cfg.model.triage_effort},
            output_format=Batch,
            messages=[
                {
                    "role": "user",
                    "content": prompt,
                }
            ],
            **FALLBACK,
        )
    except ValidationError as e:
        raise ModelError("Model yarım kalmış bir değerlendirme döndürdü.") from e
    usage.add(response)
    check_stop(response, "end_turn")
    if response.parsed_output is None:
        raise ModelError("Model boş bir değerlendirme döndürdü.")
    out = {}
    for ev in response.parsed_output.degerlendirmeler:
        d = next((d for d in chunk if d.key == ev.key), None)
        if d is None:
            continue
        if quote_is_invented(ev, d):
            ev.alinti = ""
            ev.uyarilar.append("Modelin gösterdiği alıntı kayıtta bulunamadı ve çıkarıldı; bu değerlendirmeyi kaynaktan doğrulayın.")
        out[ev.key] = keep_known_labels(ev, cfg.categories[categories[d.key][0]])
    return out


def describe(cfg: Config, chunk: list[Dataset], categories: dict[str, list[str]], max_description: int) -> str:
    """Değerlendirilecek kayıtları, izin verilen sınıf adlarını ve talimatı metne döker."""
    first = {d.key: cfg.categories[categories[d.key][0]] for d in chunk}
    records = json.dumps(
        [d.as_dict(max_description) | {"kategori": first[d.key].name} for d in chunk], ensure_ascii=False, indent=1
    )
    axes = {c.name: {a.name: list(a.values) for a in c.axes} for c in first.values() if c.axes}
    return (
        f"<kayitlar>\n{records}\n</kayitlar>\n\n<eksenler>\n{json.dumps(axes, ensure_ascii=False)}\n</eksenler>\n\n"
        "Her kayıt için bir değerlendirme üret; key alanını aynen kopyala. siniflama alanında yalnızca o "
        "kaydın kategorisindeki eksen ve değer adlarını aynen kullan. Veri setinin gerçekten içerdiği "
        "görüntülere göre sınıfla, açıklamada sözü geçen her organ veya yönteme göre değil; "
        "hiçbiri uymuyorsa değerleri boş bırak."
    )


def quote_is_invented(ev: Evaluation, d: Dataset) -> bool:
    return bool(ev.alinti) and not is_verbatim(ev.alinti, f"{d.title} {d.description}")


def keep_known_labels(ev: Evaluation, category: Category) -> Evaluation:
    allowed = {a.name: a.values for a in category.axes}
    ev.siniflama = [
        Label(eksen=x.eksen, degerler=[v for v in dict.fromkeys(x.degerler) if v in allowed[x.eksen]])
        for x in ev.siniflama
        if x.eksen in allowed
    ]
    return ev

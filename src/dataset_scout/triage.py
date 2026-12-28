"""Günlük taramada bulunan yeni veri setlerinin toplu ön değerlendirmesi."""

from __future__ import annotations

import json
from typing import Literal

from pydantic import BaseModel, Field, ValidationError

from .config import Config
from .llm import EVIDENCE_RULES, FALLBACK, ModelError, Usage, check_stop, is_verbatim
from .models import Dataset

BATCH = 8
MAX_DESCRIPTION = 5000

SYSTEM = f"""\
Biyomedikal sinyal işleme ve veri bilimi alanında deneyimli bir araştırmacısın. Bir araştırma grubu için yeni \
yayımlanan açık veri setlerini eliyorsun: hangisi zaman ayırmaya değer, hangisi değmez?

Her veri setini dört ölçütte 0-3 arası puanla:
- dokumantasyon: toplama protokolü, cihaz, değişkenler ne kadar açık anlatılmış?
- etiket_kalitesi: referans ölçüm / uzman etiketi / klinik tanı var mı, nasıl elde edilmiş?
- olcek: katılımcı ve kayıt sayısı, amacına göre yeterli mi? Kayıt sayısı değil bağımsız denek sayısı önemlidir.
- ozgunluk: birincil (yeni toplanmış) veri mi; aynı boşluğu dolduran başka açık veri azsa daha değerli.
Bilgi yoksa o ölçüte 0 ver ve gerekçede "belirtilmemiş" de.

Karar:
- "degerli": yayımlanabilir özgün bir soruyu destekleyebilecek kalitede ve bunu kayıttaki bilgi gösteriyor.
- "izle": umut verici ama kritik bilgi eksik veya erişim kısıtlı.
- "ele": bilinen bir veri setinin yeniden yüklenmesi veya türevi, sentetik/oyuncak veri, belgesiz yükleme, \
yalnızca makale eki ya da kategoriyle ilgisiz.
Seçici ol: çoğu günlük yükleme "ele" olmalı. Yeniden yükleme (ör. MIT-BIH veya PTB-XL kopyası) şüphesini uyarılara yaz.

{EVIDENCE_RULES}

Türkçe, kısa ve somut yaz. "Büyük potansiyel taşıyor" gibi içi boş cümle kurma."""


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

    @property
    def puan(self) -> int:
        return self.dokumantasyon + self.etiket_kalitesi + self.olcek + self.ozgunluk


class Batch(BaseModel):
    degerlendirmeler: list[Evaluation]


def evaluate(client, cfg: Config, datasets: list[Dataset], usage: Usage) -> dict[str, Evaluation]:
    out: dict[str, Evaluation] = {}
    for start in range(0, len(datasets), BATCH):
        chunk = datasets[start : start + BATCH]
        for _ in range(2):  # atlanan kayıt olursa yalnızca onlar için bir kez daha sorulur
            missing = [d for d in chunk if d.key not in out]
            if missing:
                out |= _evaluate_batch(client, cfg, missing, usage)
    return out


def _evaluate_batch(client, cfg: Config, chunk: list[Dataset], usage: Usage) -> dict[str, Evaluation]:
    records = json.dumps([d.as_dict(MAX_DESCRIPTION) for d in chunk], ensure_ascii=False, indent=1)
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
                    "content": f"<kayitlar>\n{records}\n</kayitlar>\n\n"
                    "Her kayıt için bir değerlendirme üret; key alanını aynen kopyala.",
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
    by_key = {d.key: d for d in chunk}
    out = {}
    for ev in response.parsed_output.degerlendirmeler:
        d = by_key.get(ev.key)
        if d is None:
            continue
        if ev.alinti and not is_verbatim(ev.alinti, f"{d.title} {d.description}"):
            ev.alinti = ""
            ev.uyarilar.append("Modelin gösterdiği alıntı kayıtta bulunamadı ve çıkarıldı; bu değerlendirmeyi kaynaktan doğrulayın.")
        out[ev.key] = ev
    return out

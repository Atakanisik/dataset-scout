"""Raporları Markdown'a çevirir. Başlık, tarih, lisans ve linkler modelden değil kaynaktan gelen kayıttan yazılır."""

from __future__ import annotations

import re
from datetime import date

from .config import Config
from .models import Dataset
from .research import Report, Session, _texts, cited_refs
from .triage import Evaluation

KARAR = {"degerli": "Çalışmaya değer", "izle": "İzlemeye değer", "ele": "Elenenler"}


def safe(text: str | None) -> str:
    """Dış metnin Markdown'ı bozmasını ve GitHub'da birini etiketlemesini (@ad, #123) önler."""
    text = re.sub(r"\s+", " ", text or "").strip()
    text = re.sub(r"([\\`*_\[\]<>|])", r"\\\1", text)
    return re.sub(r"([@#])(?=\w)", "\\1\u200b", text)


def size(n: int | None) -> str:
    if not n:
        return "belirtilmemiş"
    value = float(n)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024
    raise AssertionError("unreachable")


def link(d: Dataset) -> str:
    title = d.title if len(d.title) <= 180 else d.title[:177] + "..."
    return f"[{safe(title)}](<{d.url}>)"


def meta(d: Dataset) -> str:
    return (
        f"`{d.source}` · {d.date_text} · lisans: {safe(d.license) or 'belirtilmemiş'} · "
        f"erişim: {safe(d.access) or 'belirtilmemiş'} · boyut: {size(d.size_bytes)}"
    )


def problems_section(problems: dict[str, str]) -> list[str]:
    if not problems:
        return []
    return ["## Taranamayan kaynaklar", "", "Bu kaynaklarda sonuçlar eksik olabilir:", ""] + [
        f"- `{name}`: {safe(why)}" for name, why in problems.items()
    ] + [""]


def daily(
    cfg: Config, today: date, found: list[tuple[Dataset, list[str]]], evaluations: dict[str, Evaluation], problems: dict[str, str], used_model: bool
) -> str:
    lines = [f"# Yeni veri setleri: {today.isoformat()}", ""]
    counts = ", ".join(f"{c.name}: {sum(k in cats for _, cats in found)}" for k, c in cfg.categories.items())
    lines += [f"{len(found)} yeni veri seti bulundu ({counts}).", ""]

    def names(cats: list[str]) -> str:
        return ", ".join(cfg.categories[c].name for c in cats)

    for karar in ("degerli", "izle"):
        group = [(d, cats, evaluations[d.key]) for d, cats in found if d.key in evaluations and evaluations[d.key].karar == karar]
        if not group:
            continue
        lines += [f"## {KARAR[karar]} ({len(group)})", ""]
        for d, cats, e in sorted(group, key=lambda x: -x[2].puan):
            lines += [f"### {link(d)}", "", f"**{names(cats)}** · {meta(d)}", "", safe(e.icerik), ""]
            lines += [
                f"**Puan {e.puan}/12** (dokümantasyon {e.dokumantasyon}, etiket kalitesi {e.etiket_kalitesi}, ölçek {e.olcek}, özgünlük {e.ozgunluk}). {safe(e.gerekce)}",
                "",
            ]
            if e.calisma_fikri:
                lines += [f"**Çalışma fikri:** {safe(e.calisma_fikri)}", ""]
            lines += [f"- Dikkat: {safe(u)}" for u in e.uyarilar] + ([""] if e.uyarilar else [])
            if e.alinti:
                lines += [f"> {safe(e.alinti)}", ""]

    rejected = [(d, evaluations[d.key]) for d, _ in found if d.key in evaluations and evaluations[d.key].karar == "ele"]
    if rejected:
        lines += ["<details>", f"<summary>{KARAR['ele']} ({len(rejected)})</summary>", ""]
        lines += [f"- {link(d)}: {safe(e.gerekce)}" for d, e in rejected] + ["", "</details>", ""]

    rest = [(d, cats) for d, cats in found if d.key not in evaluations]
    if rest:
        title = "Sırada bekleyenler" if used_model else "Bulunanlar"
        why = "Günlük sınır aşıldığı veya model bu kayıtları atladığı için sonraki çalıştırmaya kaldı." if used_model else "Model kullanılmadan listelendi; kalite değerlendirmesi yapılmadı."
        lines += [f"## {title} ({len(rest)})", "", why, ""]
        lines += [f"- {link(d)} · {names(cats)} · {meta(d)}" for d, cats in rest] + [""]
    lines += problems_section(problems)
    if evaluations:
        lines += ["---", "", "Değerlendirmeler yalnızca kaynakta yayımlanan açıklamaya dayanır; veri dosyaları açılıp incelenmedi.", ""]
    return "\n".join(lines)


def research(session: Session, goal: str) -> str:
    report: Report = session.report
    seen, months = session.catalog.seen, session.cfg.ask.recent_months
    reviews = [(seen[r.key], r) for r in report.veri_setleri if r.key in seen]
    lines = ["# Araştırma raporu", "", f"**Hedef:** {safe(goal)}", "", f"**Tarih:** {session.today.isoformat()}", "", safe(report.hedef_yorumu), ""]
    if session.unresolved:
        lines += ["> **Uyarı:** Bu rapor otomatik denetimden tam geçemedi. Şu noktaları kaynaktan doğrulayın:"]
        lines += [f"> - {safe(p)}" for p in session.unresolved] + [""]

    # Yeni/eski ayrımını model değil, kaydın tarihi belirler.
    recent = [x for x in reviews if x[0].date >= session.recent_since]
    older = [x for x in reviews if x[0].date < session.recent_since]
    for title, group in ((f"Son {months} ayda yayımlananlar", recent), ("Daha eski ama uygun olanlar", older)):
        lines += [f"## {title}", ""]
        if not group:
            lines += ["Hedefe uygun, önerilecek nitelikte veri seti bulunamadı.", ""]
        for d, r in group:
            lines += [f"### {link(d)}", "", meta(d), "", f"**İçerik:** {safe(r.icerik)}", "", f"**Hedefe uygunluk:** {safe(r.hedefe_uygunluk)}", ""]
            for label, items in (("Güçlü yönler", r.guclu_yonler), ("Sınırlılıklar", r.sinirliliklar)):
                if items:
                    lines += [f"**{label}:**", ""] + [f"- {safe(i)}" for i in items] + [""]
            for q in r.alintilar:
                lines += [f"> {safe(q)}", ""]

    lines += ["## Önerilen çalışmalar", ""]
    if not report.calismalar:
        lines += ["Eldeki veri setleriyle savunulabilir bir çalışma önerilemedi.", ""]
    level = {"yuksek": "yüksek", "orta": "orta", "dusuk": "düşük"}
    for i, s in enumerate(report.calismalar, 1):
        used = ", ".join(link(seen[k]) if k in seen else safe(k) for k in s.veri_setleri)
        lines += [f"### {i}. {safe(s.baslik)}", "", f"**Veri:** {used} · **Uygulanabilirlik:** {level[s.uygulanabilirlik]}", ""]
        for label, text in (
            ("Araştırma sorusu", s.arastirma_sorusu), ("Hipotez", s.hipotez), ("Yöntem", s.yontem), ("Değerlendirme", s.degerlendirme),
            ("Literatürdeki yeri", s.literaturdeki_yeri), ("Riskler", s.riskler),
        ):
            lines += [f"**{label}:** {safe(text)}", ""]

    papers = [session.literature.papers[r] for r in cited_refs(_texts(report)) if r in session.literature.papers]
    if papers:
        lines += ["## Kaynakça", ""]
        for p in papers:
            venue = f" *{safe(p.venue)}*." if p.venue else ""
            lines.append(f"- **{p.ref}** {safe(p.authors)} ({p.year or 't.y.'}). {safe(p.title)}.{venue} <{p.url}>")
        lines.append("")
    lines += ["## Kapsam ve sınırlar", "", safe(report.kapsam_notu), ""]
    lines += ["Değerlendirmeler yayımlanan açıklamalara ve makale özetlerine dayanır; veri dosyaları açılıp incelenmedi.", ""]
    return "\n".join(lines + problems_section(session.source_problems))

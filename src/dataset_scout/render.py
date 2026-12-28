"""Raporları Markdown'a çevirir. Başlık, tarih, lisans ve linkler modelden değil kaynaktan gelen kayıttan yazılır."""

from __future__ import annotations

import re
from datetime import date

from .config import Category, Config
from .models import Dataset
from .research import Report, Session, _texts, cited_refs
from .scan import ScanResult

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
    return ["## Eksik taranan kaynaklar", "", "Bu kaynaklarda gözden kaçan veri setleri olabilir:", ""] + [
        f"- `{name}`: {safe(why)}" for name, why in problems.items()
    ] + [""]


MISSING = "belirtilmemiş"


def branch(axis_name: str, values: list[str]) -> str:
    """Bir veri setinin eksendeki tek yeri: PET/BT gibi birden çok değer taşıyanlar kendi başlığında toplanır."""
    if not values:
        return f"{axis_name} {MISSING}"
    return values[0] if len(values) == 1 else f"Birden çok {axis_name.lower()}"


def tree(category: Category, items: list[Dataset], labels: dict[str, dict[str, list[str]]], entry, level: int = 3, depth: int = 0) -> list[str]:
    """Kategoriyi eksenlerine göre iç içe başlıklara böler (Radyoloji → BT → Göğüs)."""
    if depth == len(category.axes):
        return [line for d in items for line in entry(d)] + [""]
    axis = category.axes[depth]
    groups: dict[str, list[Dataset]] = {}
    for d in items:
        groups.setdefault(branch(axis.name, labels.get(d.key, {}).get(axis.name, [])), []).append(d)
    order = [*axis.values, f"Birden çok {axis.name.lower()}", f"{axis.name} {MISSING}"]
    lines = []
    for name in sorted(groups, key=order.index):
        lines += [f"{'#' * level} {name} ({len(groups[name])})", ""]
        lines += tree(category, groups[name], labels, entry, level + 1, depth + 1)
    return lines


def daily(cfg: Config, today: date, result: ScanResult, used_model: bool) -> str:
    found, evaluations, labels = result.found, result.evaluations, result.labels
    lines = [f"# Yeni veri setleri: {today.isoformat()}", "", f"{len(found)} yeni veri seti bulundu.", ""]
    by_karar = {k: sorted((d for d, _ in found if d.key in evaluations and evaluations[d.key].karar == k), key=lambda d: -evaluations[d.key].puan) for k in KARAR}
    if used_model:
        lines += [f"## {KARAR['degerli']} ({len(by_karar['degerli'])})", ""]
        lines += [f"- **{evaluations[d.key].puan}/12** {link(d)}" for d in by_karar["degerli"]] or ["Bugün bu düzeyde bir veri seti çıkmadı."]
        lines.append("")
    else:
        lines += ["Model kullanılmadan listelendi; kalite değerlendirmesi yapılmadı, alt başlıklar anahtar kelimeye göre.", ""]

    cats = dict((d.key, c) for d, c in found)

    def extras(d: Dataset) -> str:
        """Ayrıntısı başlıkta görünmeyen bilgiler: çoklu etiketler ve diğer kategoriler."""
        parts = [f"{axis}: {', '.join(v)}" for axis, v in labels.get(d.key, {}).items() if len(v) > 1]
        if others := cats[d.key][1:]:
            parts.append("ayrıca: " + ", ".join(cfg.categories[c].name for c in others))
        return "".join(f" · {p}" for p in parts)

    def full(d: Dataset) -> list[str]:
        e = evaluations[d.key]
        out = [f"**{link(d)}**", "", f"{meta(d)}{extras(d)}", "", safe(e.icerik), ""]
        out += [
            f"**{KARAR[e.karar]}, {e.puan}/12** (dokümantasyon {e.dokumantasyon}, etiket kalitesi {e.etiket_kalitesi}, "
            f"ölçek {e.olcek}, özgünlük {e.ozgunluk}). {safe(e.gerekce)}",
            "",
        ]
        if e.calisma_fikri:
            out += [f"**Çalışma fikri:** {safe(e.calisma_fikri)}", ""]
        out += [f"- Dikkat: {safe(u)}" for u in e.uyarilar] + ([""] if e.uyarilar else [])
        if e.alinti:
            out += [f"> {safe(e.alinti)}", ""]
        return out

    def short(d: Dataset) -> list[str]:
        return [f"- {link(d)} · {meta(d)}{extras(d)}"]

    shown = by_karar["degerli"] + by_karar["izle"] if used_model else [d for d, _ in found]
    for key, category in cfg.categories.items():
        items = [d for d in shown if cats[d.key][0] == key]
        if items:
            lines += [f"## {category.name} ({len(items)})", ""] + tree(category, items, labels, full if used_model else short)

    if by_karar["ele"]:
        lines += ["<details>", f"<summary>{KARAR['ele']} ({len(by_karar['ele'])})</summary>", ""]
        lines += [f"- {link(d)}: {safe(evaluations[d.key].gerekce)}" for d in by_karar["ele"]] + ["", "</details>", ""]
    if used_model and (rest := [d for d, _ in found if d.key not in evaluations]):
        lines += ["<details>", f"<summary>Sırada bekleyenler ({len(rest)})</summary>", ""]
        lines += ["Günlük sınır aşıldığı veya model bu kayıtları atladığı için sonraki çalıştırmaya kaldı.", ""]
        lines += [f"- {link(d)} · {cfg.categories[cats[d.key][0]].name}" for d in rest] + ["", "</details>", ""]
    lines += problems_section(result.problems)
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

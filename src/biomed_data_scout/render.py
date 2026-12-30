"""Turns reports into Markdown. Titles, dates, licenses and links come from the source record, never from the model."""

from __future__ import annotations

import re
from collections.abc import Callable
from datetime import date

from .config import Category, Config
from .i18n import translator
from .models import Dataset
from .research import Report, Session, _texts, cited_refs
from .scan import ScanResult

VERDICTS = {"worthwhile": "Worth working on", "watch": "Worth watching", "reject": "Rejected"}
Translate = Callable[[str], str]


def safe(text: str | None) -> str:
    """Keeps outside text from breaking the Markdown or pinging someone on GitHub (@name, #123)."""
    text = re.sub(r"\s+", " ", text or "").strip()
    text = re.sub(r"([\\`*_\[\]<>|])", r"\\\1", text)
    return re.sub(r"([@#])(?=\w)", "\\1\u200b", text)


def size(n: int | None) -> str | None:
    if not n:
        return None
    value = float(n)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024
    raise AssertionError("unreachable")


def link(d: Dataset) -> str:
    title = d.title if len(d.title) <= 180 else d.title[:177] + "..."
    return f"[{safe(title)}](<{d.url}>)" if d.url else safe(title)


def meta(d: Dataset, t: Translate) -> str:
    missing = t("not specified")
    return (
        f"`{d.source}` · {d.describe_date(t)} · {t('license')}: {safe(d.license) or missing} · "
        f"{t('access')}: {safe(t(d.access)) if d.access else missing} · {t('size')}: {size(d.size_bytes) or missing}"
    )


def problems_section(problems: dict[str, str], t: Translate) -> list[str]:
    if not problems:
        return []
    lines = [f"## {t('Sources not fully scanned')}", "", t("Datasets may have been missed in these sources:"), ""]
    for name, why in problems.items():
        for phrase in ("no Kaggle key", "result limit reached, there may be more", "some details could not be fetched"):
            why = why.replace(phrase, t(phrase))
        lines.append(f"- `{name}`: {safe(why)}")
    return lines + [""]


def unresolved_section(session: Session, t: Translate) -> list[str]:
    if not session.unresolved:
        return []
    head = f"> **{t('Warning')}:** {t('This report did not fully pass the automatic checks. Verify these points at the source:')}"
    return [head] + [f"> - {safe(p)}" for p in session.unresolved] + [""]


def references(session: Session, refs: list[str], t: Translate, full_text: set[str] = frozenset()) -> list[str]:
    papers = [session.literature.papers[r] for r in refs if r in session.literature.papers]
    if not papers:
        return []
    lines = [f"## {t('References')}", ""]
    for p in papers:
        venue = f" *{safe(p.venue)}*." if p.venue else ""
        read = f" ({t('full text read')})" if p.ref in full_text else ""
        lines.append(f"- **{p.ref}** {safe(p.authors)} ({p.year or t('n.d.')}). {safe(p.title)}.{venue} <{p.url}>{read}")
    return lines + [""]


def tree(category: Category, items: list[Dataset], labels: dict[str, dict[str, list[str]]], entry, t: Translate, level: int = 3, depth: int = 0) -> list[str]:
    """Splits a category into nested headings by its axes (Radiology → CT → Chest)."""
    if depth == len(category.axes):
        return [line for d in items for line in entry(d)] + [""]
    axis = category.axes[depth]
    # A dataset appears once: those with several values, such as PET/CT, share one heading.
    multiple, missing = f"{t(axis.name)}: {t('multiple')}", f"{t(axis.name)}: {t('not specified')}"
    groups: dict[str, list[Dataset]] = {}
    for d in items:
        values = labels.get(d.key, {}).get(axis.name, [])
        name = missing if not values else t(values[0]) if len(values) == 1 else multiple
        groups.setdefault(name, []).append(d)
    order = [*map(t, axis.values), multiple, missing]
    lines = []
    for name in sorted(groups, key=order.index):
        lines += [f"{'#' * level} {name} ({len(groups[name])})", ""]
        lines += tree(category, groups[name], labels, entry, t, level + 1, depth + 1)
    return lines


def daily(cfg: Config, today: date, result: ScanResult, used_model: bool) -> str:
    t = translator(cfg.language)
    found, evaluations, labels = result.found, result.evaluations, result.labels
    lines = [f"# {t('New datasets')}: {today.isoformat()}", "", t("{n} new datasets found.").format(n=len(found)), ""]
    by_verdict = {
        v: sorted((d for d, _ in found if d.key in evaluations and evaluations[d.key].verdict == v), key=lambda d: -evaluations[d.key].score)
        for v in VERDICTS
    }
    if used_model:
        best = by_verdict["worthwhile"]
        lines += [f"## {t(VERDICTS['worthwhile'])} ({len(best)})", ""]
        lines += [f"- **{evaluations[d.key].score}/12** {link(d)}" for d in best] or [t("No dataset reached this level today.")]
        lines.append("")
    else:
        lines += [t("Listed without a model: quality was not assessed and subheadings are based on keywords."), ""]

    cats = {d.key: c for d, c in found}

    def extras(d: Dataset) -> str:
        """What the heading cannot show: multiple labels and further categories."""
        parts = [f"{t(axis)}: {', '.join(map(t, v))}" for axis, v in labels.get(d.key, {}).items() if len(v) > 1]
        if others := cats[d.key][1:]:
            parts.append(f"{t('also in')}: " + ", ".join(t(cfg.categories[c].name) for c in others))
        return "".join(f" · {p}" for p in parts)

    def full(d: Dataset) -> list[str]:
        e = evaluations[d.key]
        scores = (("documentation", e.documentation), ("label quality", e.label_quality), ("scale", e.scale), ("originality", e.originality))
        out = [f"**{link(d)}**", "", f"{meta(d, t)}{extras(d)}", "", safe(e.content), ""]
        out += [f"**{t(VERDICTS[e.verdict])}, {e.score}/12** ({', '.join(f'{t(k)} {n}' for k, n in scores)}). {safe(e.rationale)}", ""]
        if e.study_idea:
            out += [f"**{t('Study idea')}:** {safe(e.study_idea)}", ""]
        out += [f"- {t('Caution')}: {safe(w)}" for w in e.warnings] + ([""] if e.warnings else [])
        if e.quote:
            out += [f"> {safe(e.quote)}", ""]
        return out

    def short(d: Dataset) -> list[str]:
        return [f"- {link(d)} · {meta(d, t)}{extras(d)}"]

    def folded(title: str, entries: list[str], note: str = "") -> list[str]:
        head = ["<details>", f"<summary>{t(title)} ({len(entries)})</summary>", ""]
        return head + ([t(note), ""] if note else []) + entries + ["", "</details>", ""]

    shown = by_verdict["worthwhile"] + by_verdict["watch"] if used_model else [d for d, _ in found]
    for key, category in cfg.categories.items():
        if items := [d for d in shown if cats[d.key][0] == key]:
            lines += [f"## {t(category.name)} ({len(items)})", ""] + tree(category, items, labels, full if used_model else short, t)

    if by_verdict["reject"]:
        lines += folded(VERDICTS["reject"], [f"- {link(d)}: {safe(evaluations[d.key].rationale)}" for d in by_verdict["reject"]])
    if used_model and (rest := [d for d, _ in found if d.key not in evaluations]):
        entries = [f"- {link(d)} · {t(cfg.categories[cats[d.key][0]].name)}" for d in rest]
        lines += folded("Waiting", entries, "Left for the next run because the daily limit was reached or the model skipped them.")
    lines += problems_section(result.problems, t)
    if evaluations:
        lines += ["---", "", t("Assessments rely only on the description published at the source; data files were not opened."), ""]
    return "\n".join(lines)


def research(session: Session, goal: str) -> str:
    t = translator(session.cfg.language)
    report: Report = session.report
    seen, months = session.catalog.seen, session.cfg.ask.recent_months
    reviews = [(seen[r.key], r) for r in report.datasets if r.key in seen]
    lines = [f"# {t('Research report')}", "", f"**{t('Goal')}:** {safe(goal)}", "", f"**{t('Date')}:** {session.today.isoformat()}", ""]
    lines += [safe(report.goal_interpretation), ""]
    lines += unresolved_section(session, t)

    # The record's date decides recent or older, not the model.
    recent = [x for x in reviews if x[0].date >= session.recent_since]
    older = [x for x in reviews if x[0].date < session.recent_since]
    for title, group in ((t("Published in the last {n} months").format(n=months), recent), (t("Older but suitable"), older)):
        lines += [f"## {title}", ""]
        if not group:
            lines += [t("No suitable dataset of recommendable quality was found."), ""]
        for d, r in group:
            lines += [f"### {link(d)}", "", meta(d, t), "", f"**{t('Content')}:** {safe(r.content)}", ""]
            lines += [f"**{t('Fit to the goal')}:** {safe(r.fit)}", ""]
            for label, items in (("Strengths", r.strengths), ("Limitations", r.limitations)):
                if items:
                    lines += [f"**{t(label)}:**", ""] + [f"- {safe(i)}" for i in items] + [""]
            for q in r.quotes:
                lines += [f"> {safe(q)}", ""]

    lines += [f"## {t('Proposed studies')}", ""]
    if not report.studies:
        lines += [t("No defensible study could be proposed with the available datasets."), ""]
    for i, s in enumerate(report.studies, 1):
        used = ", ".join(link(seen[k]) if k in seen else safe(k) for k in s.datasets)
        lines += [f"### {i}. {safe(s.title)}", "", f"**{t('Data')}:** {used} · **{t('Feasibility')}:** {t(s.feasibility)}", ""]
        for label, text in (
            ("Research question", s.research_question), ("Hypothesis", s.hypothesis), ("Method", s.method),
            ("Evaluation", s.evaluation), ("Related work", s.related_work), ("Risks", s.risks),
        ):
            lines += [f"**{t(label)}:** {safe(text)}", ""]

    lines += references(session, cited_refs(_texts(report)), t)
    lines += [f"## {t('Scope and limits')}", "", safe(report.scope_note), ""]
    lines += [t("Assessments rely on published descriptions and paper abstracts; data files were not opened."), ""]
    return "\n".join(lines + problems_section(session.source_problems, t))

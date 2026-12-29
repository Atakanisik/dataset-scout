"""Reports on a single dataset. Dates, versions, sizes and table figures are printed from what was fetched, not from the model."""

from __future__ import annotations

from collections.abc import Callable

from .dossier import DIMENSIONS, History, Ideas, Usability, report_refs
from .i18n import translator
from .models import Dataset
from .render import link, meta, problems_section, references, safe, size, unresolved_section
from .research import Session

Translate = Callable[[str], str]
DIMENSION_NAMES = {d: d.replace("_", " ") for d in DIMENSIONS}
BASIS = {"files": "seen in the files", "record": "stated by the source", "literature": "from the literature"}


def render(session: Session) -> str:
    t = translator(session.cfg.language)
    report = session.report
    title, body = {
        Usability: ("Usability of the dataset", _usability),
        History: ("History of the dataset", _history),
        Ideas: ("Research ideas for the dataset", _ideas),
    }[type(report)]
    d = session.catalog.seen.get(report.key)
    if d is None:  # only possible for a report that failed the checks
        raise ValueError(f"{report.key} was not opened, no report can be written.")
    lines = [f"# {t(title)}", "", f"**{link(d)}**", "", meta(d, t), ""]
    lines += [f"{t('Found at the source on')} {session.today.isoformat()}.", ""]
    lines += unresolved_section(session, t)
    lines += body(session, report, d, t)
    lines += references(session, report_refs(report), t, {ref for ref, x in session.evidence["texts"].items() if x["full_text"]})
    lines += [f"## {t('Scope and limits')}", "", safe(report.scope_note), ""]
    return "\n".join(lines + problems_section(session.source_problems, t))


def code(text: str) -> str:
    return f"`{text.replace(chr(96), chr(39))}`"


def _bullets(items: list[str]) -> list[str]:
    return [f"- {safe(i)}" for i in items] + [""] if items else []


def _paragraphs(t: Translate, *pairs: tuple[str, str]) -> list[str]:
    return [line for label, text in pairs if text for line in (f"**{t(label)}:** {safe(text)}", "")]


def _usability(s: Session, r: Usability, d: Dataset, t: Translate) -> list[str]:
    scored = [x for x in r.scores if x.score is not None]
    lines = [f"**{t('Verdict')}: {t(r.verdict)}** · {t('quality')} {sum(x.score for x in scored)}/{3 * len(scored)}", ""]
    lines += [safe(r.summary), "", f"**{t('Content')}:** {safe(r.content)}", ""]
    lines += [f"## {t('What it can be used for')}", ""]
    for x in r.usable_for:
        lines += [f"### {safe(x.task)}", ""] + _paragraphs(t, ("Why", x.why), ("How", x.how))
    if not r.usable_for:
        lines += [t("No use can be defended with what is known."), ""]
    lines += [f"## {t('What it cannot be used for')}", ""]
    for x in r.not_usable_for:
        lines += [f"### {safe(x.task)}", ""] + _paragraphs(t, ("Why not", x.why), ("What would be needed", x.fix))
    lines += [f"## {t('Quality')}", "", f"| {t('Dimension')} | {t('Score')} | {t('Basis')} | {t('Reason')} |", "|---|---|---|---|"]
    for x in sorted(r.scores, key=lambda x: DIMENSIONS.index(x.dimension)):
        score = f"{x.score}/3" if x.score is not None else t("cannot be judged")
        lines.append(f"| {t(DIMENSION_NAMES[x.dimension])} | {score} | {t(BASIS[x.basis])} | {safe(x.reason)} |")
    lines += [""] + _measured(s, d, t)
    if r.differences:
        lines += [f"## {t('Differences between description and data')}", ""] + _bullets(r.differences)
    if r.before_use:
        lines += [f"## {t('Before you start')}", ""] + _bullets(r.before_use)
    return lines + [x for q in r.quotes for x in (f"> {safe(q)}", "")]


def _measured(s: Session, d: Dataset, t: Translate) -> list[str]:
    """Figures computed by the program from the files themselves."""
    listings, tables = s.evidence["files"].get(d.key, {}), s.evidence["tables"].get(d.key, {})
    lines = [f"## {t('Measured from the files')}", ""]
    if not listings and not tables and not s.evidence["measures"].get(d.key):
        return lines + [t("The files could not be opened; everything above rests on the description and the literature."), ""]
    for where, x in listings.items():
        kinds = ", ".join(f"{n} {safe(k)}" for k, n in list(x["by_type"].items())[:8])
        parts = [f"{x['files']} {t('files')}" + (f" ({kinds})" if kinds else "")]
        if x["folders"]:
            parts.append(f"{x['folders']} {t('folders')}")
        if x["total_bytes"]:
            parts.append(size(x["total_bytes"]))
        if x["identical_files"]:
            parts.append(f"{t('surplus identical files')}: {x['identical_files']['surplus']}")
        if x["empty_files"]:
            parts.append(f"{t('empty files')}: {x['empty_files']}")
        lines.append(f"- {code(where or t('top level'))}: {' · '.join(parts)}")
    for path, x in tables.items():
        if not x["rows"]:
            continue
        part = f" ({t('only the first part was read')})" if "note" in x else ""
        parts = [f"{x['rows']} {t('rows')}, {x['columns']} {t('columns')}{part}", f"{t('duplicate rows')}: {x['duplicate_rows']}"]
        gaps = sorted((c for c in x["column_profiles"] if c["missing_percent"] > 0), key=lambda c: -c["missing_percent"])
        shown = ", ".join(f"{safe(c['name'])} {c['missing_percent']}%" for c in gaps[:6])
        parts.append(f"{t('missing values')}: {shown or t('none')}")
        for p in x.get("rows_per_person", [])[:2]:
            parts.append(f"{safe(p['column'])}: {p['distinct']} {t('distinct')}, {t('at most')} {p['max_rows_per_value']} {t('rows each')}")
        lines.append(f"- {code(path)}: {' · '.join(parts)}")
    return lines + _measures(s, d, t) + [""]


def _measures(s: Session, d: Dataset, t: Translate) -> list[str]:
    lines = []
    for x in s.evidence["measures"].get(d.key, []):
        part = f" ({t('only the first part was read')})" if "note" in x else ""
        if labels := x.get("labels"):
            shown = ", ".join(f"{safe(c['label'])} {c['rows']}" + (f"/{c['people']}" if "people" in c else "") for c in labels["counts"][:25])
            unit = f"{t('rows')}/{t('people')}" if labels["person"] else t("rows")
            more = " …" if labels["labels"] > 25 else ""
            lines.append(f"- {code(labels['count'])} ({unit}){part}: {shown}{more}")
        if o := x.get("overlap"):
            lines.append(f"- {t('Split by')} {code(o['split'])}{part}: {o['people']} {t('people')}, {t('in more than one part')}: {o['in_several_parts']}")
    return list(dict.fromkeys(lines))


def _history(s: Session, r: History, d: Dataset, t: Translate) -> list[str]:
    papers = s.literature.papers
    lines = [safe(r.summary), "", f"## {t('Origin')}", "", safe(r.origin), ""]
    lines += [f"## {t('Versions')}", ""]
    versions = s.evidence["versions"].get(d.key, [])
    lines += [f"- {v['date']}: {safe(v['version'])}" for v in versions] or [t("The source gives no version history.")]
    lines += ["", safe(r.changes), ""]
    if measured := _measures(s, d, t):
        lines += [f"## {t('Measured from the files')}", ""] + measured + [""]
    lines += [f"## {t('Studies that used it')} ({len(r.studies)})", ""]
    if since := s.evidence["since"]:
        lines += [f"**{t('Period covered')}:** {since} – {s.today.isoformat()}. {t('Older studies are left out, except the one that introduced the dataset.')}", ""]
    if not r.studies:
        lines += [t("No study using this dataset was found in the searches made."), ""]
    for x in sorted(r.studies, key=lambda x: (papers[x.ref].year or 9999) if x.ref in papers else 9999):
        p = papers.get(x.ref)
        full = s.evidence["texts"].get(x.ref, {}).get("full_text")
        head = f"{p.year or t('n.d.')} · {safe(p.title)} \\[{x.ref}\\]" if p else x.ref
        read = t("full text") if full else t("abstract only")
        cited = f" · {t('cited by')} {p.cited_by}" if p and p.cited_by is not None else ""
        lines += [f"### {head}", "", f"{t('Use')}: {t(x.use)} · {t('read')}: {read}{cited}", ""]
        lines += _paragraphs(t, ("Question asked", x.question), ("Findings", x.findings)) + [f"> {safe(x.quote)}", ""]
    lines += [f"## {t('What the literature adds up to')}", ""]
    lines += _paragraphs(
        t, ("Questions asked", r.questions_asked), ("Agreements and conflicts", r.agreements_and_conflicts), ("Problems in practice", r.practice_problems),
    )
    if r.not_asked:
        lines += [f"**{t('Not found in the literature searched')}:**", ""] + _bullets(r.not_asked)
    for ref, c in s.evidence["citations"].items():
        if ref in papers and c["years"]:
            lines += [f"**{t('Citations by year')} (\\[{ref}\\], OpenAlex):** " + ", ".join(f"{y}: {n}" for y, n in c["years"].items()), ""]
    return lines


def _ideas(s: Session, r: Ideas, d: Dataset, t: Translate) -> list[str]:
    seen = s.catalog.seen
    lines = [safe(r.summary), "", f"## {t('What has been done')}", "", safe(r.state_of_the_art), "", f"## {t('Open gaps')}", ""]
    for g in r.gaps:
        lines += [f"- **{safe(g.gap)}** {safe(g.evidence)}"]
    lines += ["", f"## {t('Ideas')} ({len(r.ideas)})", ""]
    for n, x in enumerate(r.ideas, 1):
        data = ", ".join(link(seen[k]) if k in seen else safe(k) for k in x.datasets)
        lines += [f"### {n}. {safe(x.title)}", ""]
        lines += [f"**{t('Novelty')}:** {t(x.novelty)} · **{t('Feasibility')}:** {t(x.feasibility)} · **{t('Data')}:** {data}", ""]
        lines += _paragraphs(
            t, ("Core idea", x.core_idea), ("Why it should work", x.rationale), ("Hypothesis", x.hypothesis),
            ("Signal and image processing", x.processing), ("Model", x.model), ("Evaluation", x.evaluation),
            ("Difference from the closest work", x.difference), ("Risks", x.risks), ("First step", x.first_step),
        )
        queries = "; ".join(f"“{safe(q)}”" for q in x.novelty_searches)
        closest = ", ".join(f"\\[{ref}\\]" for ref in x.closest_work)
        lines += [f"**{t('Novelty check')}:** {t('searches')}: {queries}. {t('Closest work')}: {closest}", ""]
    if r.discarded:
        lines += [f"## {t('Ideas dropped')}", ""] + [f"- **{safe(x.idea)}** {safe(x.why)}" for x in r.discarded] + [""]
    return lines

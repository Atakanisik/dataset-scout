"""Work on a single dataset: how usable it is, what has been done with it, and what could still be done.

Claude Code does the thinking; this module fetches the evidence, keeps it, and checks that the report rests on it.
"""

from __future__ import annotations

import json
import re
from typing import Literal

import httpx
from pydantic import BaseModel, Field

from . import files as datafiles
from .literature import Paper
from .llm import EVIDENCE_RULES, is_verbatim
from .models import normalize_doi
from .research import MAX_REJECTIONS, Session, cited_refs
from .sources import SourceUnavailable

COMMON = f"""\
- In the text, cite papers only as [P1], with refs returned by the commands. Do not write DOIs or links; the system adds them.
- Do not repeat dates, versions, license or size: the system prints them from the record. The same goes for the figures of the tables you profiled.

{EVIDENCE_RULES}

Write the report in the given report language; where that is not English, established technical terms may be given in English in parentheses. \
The readers are academics and students: short, plain, exact sentences, no generic advice."""

USABILITY = f"""\
You are an experienced biomedical data scientist who audits a dataset before anyone builds a study on it. Say what it can be \
used for, what it cannot, and how good it is. Do not flatter: a dataset that looks fine only because nothing was checked is not good.

How to judge:
- Look into the files, not only the description: the metadata table (labels, subject ids, age, sex, device), missing values, \
class balance, duplicate rows and identical files, how many recordings each person has.
- Compare what the description claims with what the files show; report every difference.
- Score each of the eight dimensions 0-3 (0 unusable, 1 weak, 2 adequate, 3 strong), once each. Leave the score null if there is \
nothing to judge it by; never guess. `basis`: "files" if you saw it in the files, "record" if the source only states it, "literature" if a paper shows it.
  documentation: protocol, devices, units and variables explained · label_quality: who labelled, how, agreement between raters, \
reference standard · completeness: missing values, promised files present, no duplicates · scale: independent subjects (not \
recordings or images) and cases in the smallest class · signal_or_image_quality: sampling rate, resolution, format, compression, artefacts · \
representativeness: sites, devices, age, sex, disease range · leakage_safety: can data be split by person, site and device · \
reuse: license, access, ethics approval.
- A use must name the task, the target variable in this dataset, why the data supports it, and the design that makes it valid \
(split by person, metric, comparison). A use that it does not support must name what is missing and what would fix it. Include the uses people would \
be tempted by, e.g. clinical claims, generalising to other devices, causal conclusions, segmentation without masks.
{COMMON}"""

HISTORY = f"""\
You are an academic writing the history of one dataset: where it came from, how it changed, who used it, what they asked and what \
they found. The reader wants to know what is already settled before starting a study.

How to work:
- Establish the origin: the paper that introduced it, who collected it and for what purpose.
- Look for users by every name the dataset goes by, most cited, newest and oldest, and through the papers citing the paper that introduced it.
- Include a paper only if its text shows that it used this dataset, not merely cited it. Cover the span of years and the different \
kinds of question; 6-15 papers for a well used dataset. If it has hardly been used, say so; that is a finding.
- `question` is what the authors asked, `findings` what they found, with their own numbers and how they split the data if stated. \
Every number in `findings` is checked against the paper's text: write it as the paper does, no rounding.
- `quote` is an exact sentence or part of one from the paper that shows how the dataset was used or what was found.
- If the session is limited to a period, `studies` covers only that period, plus the paper that introduced the dataset. Origin and \
versions are told in full. Say in the summary which period is covered, and what changed within it. `not_asked` must hold for all years: \
look for each such question with --all-years too, and drop it if an older study asked it.
- In the synthesis compare: which questions keep being asked, where results agree or conflict and why (split, version, metric), which \
practice makes results look better than they are, and what has not been asked. Results from different splits or versions are not comparable; say so.
{COMMON}"""

IDEAS = f"""\
You are a professor of biomedical engineering and of electrical and electronics engineering, an expert in signal and image \
processing, machine learning and deep learning, with a long record of publishing and reviewing. You propose novel research that this dataset makes possible.

What counts as an idea:
- It starts from a gap that you can show in the literature, not from a method looking for data. "Apply a transformer / CNN-LSTM / \
attention to this dataset" is not an idea unless a property of the signal, the image or the physiology calls for it.
- Say what is new and why it should work: the mechanism (physiology, physics of the measurement, statistics of the noise or labels), \
then the signal or image processing, then the model that follows from it.
- It must be possible with what the files really contain. Check that the labels, subject ids, channels and sampling rate it needs exist.
- Novelty is a claim to be tested. For every idea run at least two searches with different wording aimed at finding that it has \
already been done, read the closest papers, and state the difference in one sentence. If it has been done, move it to `discarded` and find another. \
Never write "for the first time"; write "I found no direct match in these searches, the closest work is [P3]".
- `novelty`: "high" is a new question or mechanism, "moderate" a known idea carried to where it has not been tested and might fail, \
"incremental" an improvement of an existing result. Most honest ideas are not "high".
- Method in enough detail to start: input and preprocessing with parameters, architecture and why, loss, training, strong simple \
baseline, ablation that shows the new part is what helps. The effort must suit the number of subjects.
- Evaluation: split by person, primary metric with confidence interval, statistical test, external validation where possible, and \
the result that would refute the hypothesis.
- `first_step`: a pilot of a few days that would show early that the idea does not work.
- 3-5 ideas that differ in kind (e.g. signal processing, learning method, evaluation, clinical question), best first. Fewer good ones beat more.
{COMMON}"""

DIMENSIONS = (
    "documentation", "label_quality", "completeness", "scale", "signal_or_image_quality", "representativeness", "leakage_safety", "reuse",
)


class Score(BaseModel):
    dimension: Literal[DIMENSIONS]
    score: int | None = Field(ge=0, le=3, description="0-3, or null if there is nothing to judge it by")
    basis: Literal["files", "record", "literature"]
    reason: str


class Use(BaseModel):
    task: str = Field(description="The task and its target variable in this dataset")
    why: str = Field(description="What in the data supports it")
    how: str = Field(description="Design that makes it valid: split, metric, comparison")


class Misuse(BaseModel):
    task: str
    why: str = Field(description="What is missing or would mislead")
    fix: str = Field(description="What would be needed, e.g. another dataset, new labels; or that it cannot be fixed")


class Usability(BaseModel):
    key: str = Field(description="The dataset's key")
    verdict: Literal["usable", "usable with care", "not recommended"]
    summary: str = Field(description="2-4 sentences: what it is, what it is good for, the main reservation")
    content: str = Field(description="What was measured, from whom, with which device and protocol, how many subjects, which labels")
    scores: list[Score] = Field(description="Each of the eight dimensions once")
    usable_for: list[Use]
    not_usable_for: list[Misuse]
    differences: list[str] = Field(description="Where the files or papers differ from the description; empty if none was found")
    before_use: list[str] = Field(description="Concrete things to check or do before starting")
    quotes: list[str] = Field(description="1-4 exact quotes from the record or the files read")
    scope_note: str = Field(description="What was not looked at and why")


class StudyUse(BaseModel):
    ref: str = Field(description="P#")
    use: Literal["introduced it", "main data", "external validation", "one of several datasets", "pretraining", "reuse of labels or subset"]
    question: str
    findings: str
    quote: str = Field(description="Exact quote from the paper's text or abstract")


class History(BaseModel):
    key: str = Field(description="The dataset's key")
    summary: str = Field(description="3-5 sentences: the whole story in short")
    origin: str = Field(description="Who collected it, when, for what purpose; the introducing paper as [P#] if there is one")
    changes: str = Field(description="What changed between versions, or that the source does not say")
    studies: list[StudyUse]
    questions_asked: str = Field(description="Synthesis of the questions, with [P#]")
    agreements_and_conflicts: str = Field(description="Synthesis of the findings, with [P#]")
    practice_problems: str = Field(description="How results were made to look better than they are, or not comparable, with [P#]")
    not_asked: list[str] = Field(description="Questions not found in the literature searched")
    scope_note: str = Field(description="Names and searches used, what could only be read as an abstract")


class Gap(BaseModel):
    gap: str
    evidence: str = Field(description="How the literature shows it, with [P#]")


class Idea(BaseModel):
    title: str
    novelty: Literal["high", "moderate", "incremental"]
    feasibility: Literal["high", "medium", "low"]
    core_idea: str = Field(description="What is new, in 2-4 sentences")
    rationale: str = Field(description="The mechanism: why it should work, from physiology, measurement physics or statistics")
    hypothesis: str
    datasets: list[str] = Field(description="Keys of the datasets to use")
    processing: str = Field(description="Signal or image processing with parameters")
    model: str = Field(description="Model, why this one, loss, training, baseline, ablation")
    evaluation: str
    difference: str = Field(description="How it differs from the closest work, with [P#]")
    closest_work: list[str] = Field(description="1-4 refs (P#), each opened with `read`")
    novelty_searches: list[str] = Field(description="At least two `papers` queries that were run to find this idea already done")
    risks: str = Field(description="What could go wrong, and the result that would refute it")
    first_step: str


class Discarded(BaseModel):
    idea: str
    why: str = Field(description="With [P#] if it has been done")


class Ideas(BaseModel):
    key: str = Field(description="The main dataset's key")
    summary: str = Field(description="2-4 sentences: the strongest idea and why")
    state_of_the_art: str = Field(description="What has been done with this data and in this field, with [P#]")
    gaps: list[Gap]
    ideas: list[Idea]
    discarded: list[Discarded] = Field(description="Ideas dropped because they exist already or the data does not support them")
    scope_note: str


KINDS: dict[str, tuple[str, type[BaseModel]]] = {"usability": (USABILITY, Usability), "history": (HISTORY, History), "ideas": (IDEAS, Ideas)}


# --- Steps: each returns what Claude reads and keeps it as evidence for the check.


def _show(data: dict) -> str:
    return json.dumps(data, ensure_ascii=False)


def _dataset(s: Session, key: str):
    if key not in s.read:
        raise ValueError(f"{key} is not open. Use `open` first.")
    return s.catalog.seen[key]


def _closed(e: Exception) -> str:
    if isinstance(e, SourceUnavailable):
        return f"Not available: {e}"
    try:
        host = e.request.url.host
    except RuntimeError:  # no request attached
        host = "the file server"
    if isinstance(e, httpx.HTTPStatusError):
        return f"Not available: {host} answered HTTP {e.response.status_code}."
    return f"Not available: {host} could not be reached ({type(e).__name__}). In a cloud session the network settings may not allow this host; tell the user its name."


def open_dataset(s: Session, reference: str) -> str:
    d = s.catalog.open(reference)
    s.log(f"reading: {d.key}")
    s.read.add(d.key)
    try:
        s.evidence["versions"][d.key] = s.catalog.source(d.source).versions(d)
    except Exception as e:
        s.log(f"version history not available: {type(e).__name__}")
    return _show(d.as_dict(18000) | {"versions": s.evidence["versions"].get(d.key, [])[-30:]})


def list_files(s: Session, key: str, inside: str | None = None, match: str | None = None) -> str:
    d = _dataset(s, key)
    source = s.catalog.source(d.source)
    s.log(f"listing files: {key} {inside or ''}")
    try:
        found = source.files(d)
        if inside and inside.lower().endswith(".zip"):
            archive = next((f for f in found if f.path == inside), None)
            if archive is None:
                raise ValueError(f"No such file: {inside}")
            found = datafiles.list_archive(s.catalog.http, archive)
        elif inside:
            prefix = inside.rstrip("/") + "/"
            found = [f for f in found if f.path.startswith(prefix) and f.path != prefix] or source.folder(d, prefix)
    except (SourceUnavailable, httpx.HTTPError) as e:
        return _closed(e)
    if match:
        found = [f for f in found if match.lower() in f.path.lower()]
        return _show({"matching": len(found), "paths": [{"path": f.path, "bytes": f.size} for f in found[:80]]})
    out = datafiles.summarize(source.with_checksums(found))
    s.evidence["files"].setdefault(key, {})[inside or ""] = {k: out[k] for k in ("files", "folders", "total_bytes", "by_type", "identical_files", "empty_files")}
    return _show(out)


def peek(s: Session, key: str, path: str) -> str:
    d = _dataset(s, key)
    source = s.catalog.source(d.source)
    s.log(f"reading file: {path}")
    try:
        outer = path.partition("!")[0]
        found = source.files(d)
        if not any(f.path == outer for f in found) and "/" in outer:
            found = source.folder(d, outer.rpartition("/")[0] + "/")
        out = datafiles.describe(path, *datafiles.read(s.catalog.http, found, path))
    except (SourceUnavailable, httpx.HTTPError) as e:
        return _closed(e)
    if "column_profiles" in out:
        s.evidence["tables"].setdefault(key, {})[path] = out
    s.evidence["contents"][f"{key} {path}"] = _show(out) if "text" not in out else out["text"]
    return _show(out)


def measure(s: Session, key: str, path: str, other: str | None, column: str | None, by: str | None, person: str | None, split: str | None) -> str:
    """Counts labels in a table, or checks whether people are kept apart by a ready-made split."""
    d = _dataset(s, key)
    source = s.catalog.source(d.source)
    if not column and not (person and split):
        raise ValueError("Give --count COLUMN, or --person COLUMN with --split COLUMN.")
    s.log(f"measuring: {path}")
    try:
        found = source.files(d)
        rows = datafiles.table(path, *(first := datafiles.read(s.catalog.http, found, path)))
        cut = first[1]
        if other:
            second = datafiles.read(s.catalog.http, found, other)
            rows, cut = datafiles.join(rows, datafiles.table(other, *second)), cut or second[1]
    except (SourceUnavailable, httpx.HTTPError) as e:
        return _closed(e)
    out: dict = {"path": path, "rows": len(rows)} | ({"note": "Only the first part of the table was read."} if cut else {})
    if column:
        out["labels"] = datafiles.count(rows, column, by, person)
    if person and split:
        out["overlap"] = datafiles.overlap(rows, person, split)
    s.evidence["measures"].setdefault(key, []).append(out)
    s.evidence["contents"][f"{key} {path} {column} {split}"] = _show(out)
    return _show(out)


def _period(s: Session, all_years: bool, from_year: int | None = None) -> str | None:
    """First day to search from: the session's own period (`start --years`) unless all years are asked for."""
    if all_years:
        s.evidence["all_years"] = True
        return None
    return max(filter(None, [s.evidence["since"], f"{from_year}-01-01" if from_year else None]), default=None)


def used_by(s: Session, key: str, names: list[str], sort: str, limit: int, from_year: int | None, all_years: bool = False) -> str:
    d = _dataset(s, key)
    s.log(f"searching papers that use: {', '.join(names) or d.title}")
    s.evidence["queries"] += names
    since = _period(s, all_years, from_year)
    return _show({"published_since": since or "any date"} | s.literature.using_dataset(d, max(1, min(limit, 20)), names, sort, since))


def cited_by(s: Session, ref: str, sort: str, limit: int, query: str | None, all_years: bool = False) -> str:
    s.log(f"searching papers that cite: {ref}")
    since = _period(s, all_years)
    out = {"published_since": since or "any date"} | s.literature.citing(_paper(s, ref), sort, max(1, min(limit, 20)), query, since)
    s.evidence["citations"][ref] = {"total": out["cited_by"], "years": out["citations_by_year"]}
    if query:
        s.evidence["queries"].append(query)
    return _show(out)


def _paper(s: Session, ref: str) -> Paper:
    if ref not in s.literature.papers:
        raise ValueError(f"{ref} is not among the papers returned so far.")
    return s.literature.papers[ref]


def read_paper(s: Session, ref: str, about: list[str], body: list[tuple[str, str]] | None, problem: str | None = None) -> str:
    s.log(f"reading paper: {ref}")
    p = _paper(s, ref)
    out = s.literature.read(p, about, body or [], problem)
    before = s.evidence["texts"].get(ref, {"full_text": False, "text": ""})
    s.evidence["texts"][ref] = {
        "full_text": out["full_text"] or before["full_text"],
        "text": before["text"] + "\n" + "\n".join(x["text"] for x in out["sections"]),
    }
    return _show(out)


# --- Check


def all_text(value) -> str:
    """Every sentence of the report; keys, quotes and queries are checked on their own."""
    if isinstance(value, BaseModel):
        skip = {"key", "quote", "quotes", "ref", "datasets", "closest_work", "novelty_searches"}
        return "\n".join(all_text(v) for k, v in value if k not in skip)
    if isinstance(value, list):
        return "\n".join(map(all_text, value))
    return value if isinstance(value, str) else ""


def report_refs(report: BaseModel) -> list[str]:
    named = [x.ref for x in getattr(report, "studies", [])] + [r for i in getattr(report, "ideas", []) for r in i.closest_work]
    return list(dict.fromkeys(named + cited_refs(all_text(report))))


def _numbers(text: str) -> dict[str, str]:
    """Numbers without separators or outer zeros, so that 0.853, 85.3% and %85,3 count as the same figure."""
    text = re.sub(r"\[P\d[^\]]*\]", " ", text)
    found = [n for n in re.findall(r"\d+(?:[.,·\u2009\u202f]\d+)*", text) if len(n) > 1]
    return {re.sub(r"\D", "", n).strip("0"): n for n in found}


def paper_text(s: Session, ref: str) -> str:
    p = s.literature.papers[ref]
    return f"{p.title} {p.year} {p.abstract} {s.evidence['texts'].get(ref, {}).get('text', '')}"


def find_problems(s: Session, report: BaseModel) -> list[str]:
    papers, out = s.literature.papers, []
    text = all_text(report)
    unknown = [r for r in report_refs(report) if r not in papers]
    out += [f"[{r}] is not among the papers returned by the commands." for r in unknown]
    if "http" in text or normalize_doi(text):
        out.append("The text contains a link or DOI; use only [P#] and dataset keys.")
    if report.key not in s.read:
        return out + [f"{report.key} was not opened with `open`."]
    if isinstance(report, Usability):
        out += _usability_problems(s, report)
    elif isinstance(report, History):
        out += _history_problems(s, report, unknown)
    else:
        out += _idea_problems(s, report, unknown)
    return out


def _usability_problems(s: Session, r: Usability) -> list[str]:
    out = []
    given = [x.dimension for x in r.scores]
    if sorted(given) != sorted(DIMENSIONS):
        out.append(f"scores must contain each dimension exactly once: {', '.join(DIMENSIONS)}.")
    seen_files = r.key in s.evidence["files"] or any(k.startswith(f"{r.key} ") for k in s.evidence["contents"])
    for x in r.scores:
        if x.basis == "files" and not seen_files:
            out.append(f"{x.dimension} is based on files, but no file of {r.key} was listed or read.")
        if x.basis == "literature" and not cited_refs(x.reason):
            out.append(f"{x.dimension} is based on literature, but its reason cites no [P#].")
    if r.verdict != "not recommended" and not r.usable_for:
        out.append("usable_for is empty although the verdict says it is usable.")
    if not r.not_usable_for:
        out.append("not_usable_for is empty; every dataset has uses that it does not support.")
    d = s.catalog.seen[r.key]
    source = " ".join([d.title, d.description, *(v for k, v in s.evidence["contents"].items() if k.startswith(f"{r.key} "))])
    out += [f"this quote is not verbatim in the record or the files read: {q[:150]!r}" for q in r.quotes if not is_verbatim(q, source)]
    if d.description and not r.quotes:
        out.append("At least one quote is needed.")
    return out


def _history_problems(s: Session, r: History, unknown: list[str]) -> list[str]:
    out = []
    refs = [x.ref for x in r.studies]
    out += [f"{ref} is listed twice." for ref in sorted({x for x in refs if refs.count(x) > 1})]
    if not s.evidence["queries"]:
        out.append("No search by the dataset's name was made (`used-by --name`).")
    since = s.evidence["since"]
    if since and r.not_asked and not s.evidence["all_years"]:
        out.append("not_asked must hold for all years, but only the chosen period was searched. Look for these questions with `used-by` or `cited-by --query`, adding --all-years.")
    for x in r.studies:
        if x.ref in unknown:
            continue
        year = s.literature.papers[x.ref].year
        if since and year and year < int(since[:4]) and x.use != "introduced it":
            out.append(f"{x.ref} is from {year}, before the chosen period (since {since}). Leave it out of `studies`; the synthesis may still cite it.")
        source = paper_text(s, x.ref)
        if not is_verbatim(x.quote, source):
            out.append(f"{x.ref}: this quote is not verbatim in the text that was read: {x.quote[:150]!r}")
        known = _numbers(source)
        if missing := [n for k, n in _numbers(x.findings).items() if k not in known]:
            out.append(f"{x.ref}: these numbers in findings are not in the text that was read: {', '.join(missing)}")
    return out


def _idea_problems(s: Session, r: Ideas, unknown: list[str]) -> list[str]:
    out = []
    ran = {q.strip().lower() for q in s.evidence["queries"]}
    if not r.ideas:
        out.append("ideas is empty.")
    for x in r.gaps:
        if not cited_refs(x.evidence):
            out.append(f"The gap '{x.gap[:80]}' needs evidence with at least one [P#].")
    for i in r.ideas:
        name = f"'{i.title[:80]}'"
        if not i.datasets:
            out.append(f"{name} names no dataset.")
        out += [f"{name} uses {k}, which was not opened." for k in i.datasets if k not in s.read]
        made = {q.strip().lower() for q in i.novelty_searches}
        if len(made) < 2:
            out.append(f"{name} needs at least two novelty searches.")
        out += [f"{name}: this search was not run: {q!r}" for q in sorted(made - ran)]
        if not i.closest_work:
            out.append(f"{name} names no closest work.")
        out += [f"{name}: {ref} was not opened with `read`." for ref in i.closest_work if ref not in unknown and ref not in s.evidence["texts"]]
        if not cited_refs(i.difference):
            out.append(f"{name}: difference must cite the closest work as [P#].")
    return out


def submit(s: Session, report: BaseModel) -> str:
    problems = find_problems(s, report)
    if problems and s.rejections < MAX_REJECTIONS:
        s.rejections += 1
        return "Not accepted. Fix these and submit the full report again:\n- " + "\n- ".join(problems)
    s.report, s.unresolved = report, problems
    return "Report accepted."

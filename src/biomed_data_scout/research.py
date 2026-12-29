"""Goal-driven research: the user states a goal, the agent searches, reads and submits a checked report."""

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
MAX_LIST_CHARS = 24000  # Claude Code cuts command output longer than 30,000 characters

CRITERIA = f"""\
You are an experienced, rigorous researcher in biomedical signal processing, medical image analysis (radiology and pathology), \
epidemiology and machine learning. The user states a research goal; you find open datasets that fit it, read what they contain \
and propose scientific studies that can be done with them. The readers are academics: superficial or generic proposals are useless.

Choosing datasets: 3-8 good datasets beat a long list. If nothing truly fits the goal, say so and do not force a proposal. \
Being recent is not a merit in itself; put an older but better documented dataset first.

Criteria for a proposed study:
- A testable hypothesis: which variable, in which direction, compared with what.
- A method detailed enough to carry out: input, target variable, baseline, statistical analysis.
- Validation split at subject level: no person's data (recording, slice, slide, patch) may be in both training and test. \
Propose external validation on another dataset where possible.
- For imaging studies, address centre/scanner/stain differences and shortcut learning; for segmentation propose a boundary \
metric (e.g. HD95) next to Dice, for diagnosis propose calibration and sensitivity/specificity at a clinical threshold next to AUC.
- Do not ask for what the dataset cannot support: no predicting an outcome that is not labelled, no causal claims from \
cross-sectional data.
- Base novelty on your literature search. Never write "for the first time" or "never studied"; write "I found no direct match in \
these searches, the closest work is [P3]".
- In the text, cite papers only as [P1], with refs returned by the tools. Do not write DOIs or links; the system adds them.

{EVIDENCE_RULES}

Write the report in the given report language; where that is not English, established technical terms may be given in English in parentheses."""

SYSTEM = f"""\
{CRITERIA}

How to work:
1. Turn the goal into search terms (in English; synonyms, abbreviations, related measurement methods). Use search_datasets \
with different terms for both the recent and the older period.
2. Read every dataset you will recommend with get_dataset_details. You cannot recommend a dataset you have not read.
3. For every study you will propose, first look for existing work with search_literature. For promising datasets, check with \
find_papers_using_dataset how they have been used.
4. Submit with submit_report. The report is checked; if errors come back, fix them and submit again. Once it is accepted, \
finish with one sentence and do not repeat the report."""


class DatasetReview(BaseModel):
    key: str = Field(description="key returned by search_datasets")
    content: str = Field(description="What was measured, from whom, with which device/protocol, how many subjects, which labels. Missing items: 'not specified'.")
    fit: str = Field(description="Which part of the user's goal it covers and which it does not")
    strengths: list[str]
    limitations: list[str]
    quotes: list[str] = Field(description="1-3 exact quotes from the record that support the content claims. Empty if the record has no description.")


class Study(BaseModel):
    title: str
    research_question: str
    hypothesis: str
    datasets: list[str] = Field(description="Keys of the datasets to use")
    method: str = Field(description="Preprocessing, features/model, baseline, statistical analysis")
    evaluation: str = Field(description="Primary metric, subject-level split, external validation")
    related_work: str = Field(description="Closest studies with [P#], the gap they leave, and which searches were run")
    risks: str = Field(description="Confounders, bias, statistical power; which result would refute the hypothesis")
    feasibility: Literal["high", "medium", "low"]


class Report(BaseModel):
    goal_interpretation: str = Field(description="How the goal was understood, 1-3 sentences")
    datasets: list[DatasetReview]
    studies: list[Study]
    scope_note: str = Field(description="Which terms were searched, what was not found, the limits of the result")


def _texts(report: Report) -> str:
    return "\n".join(
        [report.goal_interpretation, report.scope_note]
        + [t for r in report.datasets for t in (r.content, r.fit, *r.strengths, *r.limitations)]
        + [t for s in report.studies for t in (s.title, s.research_question, s.hypothesis, s.method, s.evaluation, s.related_work, s.risks)]
    )


def cited_refs(text: str) -> list[str]:
    refs = [r for group in re.findall(r"\[(P\d+(?:\s*[,;]\s*P\d+)*)\]", text) for r in re.findall(r"P\d+", group)]
    return list(dict.fromkeys(refs))


def find_problems(report: Report, catalog: Catalog, literature: Literature, read: set[str]) -> list[str]:
    """Checks that the report rests on data returned by the tools."""
    out = []
    listed = [r.key for r in report.datasets]
    for key in {k for k in listed if listed.count(k) > 1}:
        out.append(f"{key} is listed twice.")
    for r in report.datasets:
        d = catalog.seen.get(r.key)
        if d is None:
            out.append(f"{r.key} is not in the search results.")
            continue
        if r.key not in read:
            out.append(f"{r.key} was not read (get_dataset_details).")
            continue
        for q in r.quotes:
            if not is_verbatim(q, f"{d.title} {d.description}"):
                out.append(f"this quote is not verbatim in the record of {r.key}: {q[:150]!r}")
        if d.description and not r.quotes:
            out.append(f"{r.key} needs at least one quote.")
    for s in report.studies:
        if not s.datasets:
            out.append(f"'{s.title}' is not tied to any dataset.")
        for key in s.datasets:
            if key not in listed:
                out.append(f"'{s.title}' uses a dataset that the report does not review: {key}")
        if not cited_refs(s.related_work):
            out.append(f"related_work of '{s.title}' must cite at least one [P#].")
    text = _texts(report)
    for ref in cited_refs(text):
        if ref not in literature.papers:
            out.append(f"[{ref}] is not among the papers returned by the tools.")
    if "http" in text or normalize_doi(text):
        out.append("The text contains a link or DOI; use only [P#] and dataset keys.")
    return out


class Session:
    """State of one research run and the tools given to the model. All tools are read-only."""

    def __init__(self, cfg: Config, catalog: Catalog, literature: Literature, today: date, log: Callable[[str], None]):
        self.cfg, self.catalog, self.literature, self.today, self.log = cfg, catalog, literature, today, log
        self.recent_since = months_ago(today, cfg.ask.recent_months)
        self.read: set[str] = set()
        self.source_problems: dict[str, str] = {}
        self.report: BaseModel | None = None
        self.unresolved: list[str] = []
        self.rejections = 0
        self.kind = "research"
        # What the single-dataset steps (dossier.py) have seen; the checks compare the report with it.
        self.evidence: dict = {"versions": {}, "files": {}, "tables": {}, "measures": {}, "contents": {}, "texts": {}, "citations": {}, "queries": [], "since": None, "all_years": False}

    def functions(self) -> dict[Callable[..., str], str]:
        """The research steps and their descriptions. The API agent uses them as tools, Claude Code from the command line."""
        source_names = ", ".join(s.name for s in self.catalog.sources)

        def search_datasets(terms: list[str], period: Literal["recent", "older", "all"], sources: list[str] | None = None, limit: int = 15) -> str:
            self.log(f"searching datasets ({period}): {', '.join(terms)}")
            unknown = set(sources or []) - {s.name for s in self.catalog.sources}
            if unknown:
                return f"Error: unknown source {sorted(unknown)}. Valid: {source_names}"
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
                out["note"] = "List shortened; for the rest use narrower terms, a single source or a lower limit."
            return json.dumps(out | {"datasets": rows}, ensure_ascii=False)

        def get_dataset_details(key: str) -> str:
            if key not in self.catalog.seen:
                return "Error: this key is not in the search results. Find it with search_datasets first."
            self.log(f"reading: {key}")
            d = self.catalog.details(key)
            self.read.add(key)
            return json.dumps(d.as_dict(20000), ensure_ascii=False)

        def search_literature(query: str, from_year: int | None = None, limit: int = 8) -> str:
            self.log(f"searching literature: {query}")
            self.evidence["queries"].append(query)
            return json.dumps(self.literature.search(query, max(1, min(limit, 20)), from_year), ensure_ascii=False)

        def find_papers_using_dataset(key: str) -> str:
            if key not in self.catalog.seen:
                return "Error: this key is not in the search results."
            self.log(f"searching papers that use: {key}")
            return json.dumps(self.literature.using_dataset(self.catalog.seen[key]), ensure_ascii=False)

        def submit_report(report: Report) -> str:
            problems = find_problems(report, self.catalog, self.literature, self.read)
            if problems and self.rejections < MAX_REJECTIONS:
                self.rejections += 1
                self.log(f"report did not pass the checks ({len(problems)} problems), fixing")
                return "Not accepted. Fix these and submit the full report again:\n- " + "\n- ".join(problems)
            self.report, self.unresolved = report, problems
            return "Report accepted."

        return {
            search_datasets: f"""Searches open data repositories; returns title, date, short description and key.

            Args:
                terms: 1-4 search phrases in English. Short phrases (1-3 words) work better.
                period: "recent" is the last {self.cfg.ask.recent_months} months, "older" anything before that, "all" both.
                sources: Optional source filter. Valid: {source_names}.
                limit: Maximum results per source and term (1-40).
            """,
            get_dataset_details: """Returns a dataset's full description, license, size and, if available, file list.

            Args:
                key: Key returned by search_datasets, e.g. "physionet:mitdb".
            """,
            search_literature: """Searches papers in Europe PMC and OpenAlex; returns ref (P1, P2...), citation and abstract.

            Args:
                query: Search phrase in English.
                from_year: Optional, from this year on.
                limit: Maximum results per index (1-20).
            """,
            find_papers_using_dataset: """Searches papers that mention a dataset by name or DOI.

            Args:
                key: The dataset's key.
            """,
            submit_report: """Submits the finished report. If it does not pass the checks, returns the list of problems.

            Args:
                report: The whole report.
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
    """Takes one from each source in turn, so that shortening the list does not drop the last sources entirely."""
    groups: dict[str, list[Dataset]] = {}
    for d in datasets:
        groups.setdefault(d.source, []).append(d)
    return [d for row in zip_longest(*groups.values()) for d in row if d]


def run(client, cfg: Config, session: Session, goal: str, usage: Usage) -> Session:
    prompt = (
        f"Today's date: {session.today}. \"Recent\" = {session.recent_since} or later. Report language: {cfg.language}\n\n"
        f"<goal>\n{goal}\n</goal>"
    )
    runner = client.beta.messages.tool_runner(
        model=cfg.model.research,
        max_tokens=20000,
        max_iterations=cfg.ask.max_steps,
        system=SYSTEM,
        tools=session.tools(),
        output_config={"effort": cfg.model.research_effort},
        cache_control={"type": "ephemeral"},
        thread=False,  # with a thread, the fallback may not be tried
        messages=[{"role": "user", "content": prompt}],
        **FALLBACK,
    )
    last = None
    for last in runner:
        usage.add(last)
    if session.report is None:
        if last is not None and last.stop_reason == "tool_use":
            raise ModelError(f"The agent could not finish the report in {cfg.ask.max_steps} steps. You can raise ask.max_steps in config.yaml.")
        if last is not None:
            check_stop(last, "end_turn")
        raise ModelError("The agent stopped without submitting a report.")
    return session

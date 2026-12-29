"""Daily scan: find new records, drop those already reported, assess the rest."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

from .catalog import Catalog
from .config import Config
from .llm import ModelError, Usage
from .models import Dataset
from .triage import Evaluation, evaluate

STARTED = "_started"  # date of the first scan, in seen.json
FIRST_RUN_DAYS = 3


class SeenStore:
    """Datasets already reported. Committed to the repository so that nothing is reported twice."""

    def __init__(self, path: Path):
        self.path = path
        self.items: dict[str, str] = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}

    def window(self, today: date, days: int) -> date:
        """Start date of the scan. After a fresh install, weeks of backlog must not crowd out what is new."""
        started = date.fromisoformat(self.items.get(STARTED, today.isoformat()))
        return max(today - timedelta(days=days), started - timedelta(days=FIRST_RUN_DAYS))

    def add(self, datasets: list[Dataset], today: date) -> None:
        self.items.setdefault(STARTED, today.isoformat())
        for d in datasets:
            self.items.setdefault(d.seen_key, today.isoformat())
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.items, indent=0, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
        tmp.replace(self.path)


@dataclass
class ScanResult:
    found: list[tuple[Dataset, list[str]]]
    problems: dict[str, str]
    evaluations: dict[str, Evaluation] = field(default_factory=dict)
    # key -> {axis: values}, by the axes of its first category
    labels: dict[str, dict[str, list[str]]] = field(default_factory=dict)
    model_error: str | None = None

    def add(self, evaluations: dict[str, Evaluation]) -> None:
        self.evaluations |= evaluations
        for key, e in evaluations.items():
            # The model classifies better than keywords; where it leaves an axis empty, the keyword label stays.
            self.labels.setdefault(key, {}).update({axis: v for axis, v in e.labels.items() if v})


def collect(cfg: Config, catalog: Catalog, seen: SeenStore, since: date, categories: list[str], log: Callable[[str], None]) -> ScanResult:
    matched: dict[str, tuple[Dataset, list[str]]] = {}
    problems: dict[str, str] = {}
    capped: dict[str, list[str]] = {}
    for key in categories:
        category = cfg.categories[key]
        log(f"scanning: {category.name}")
        result = catalog.search(category.queries, since, None, cfg.scan.per_query_limit)
        problems |= result.problems
        for name, term in result.truncated:
            capped.setdefault(name, []).append(term)
        for d in result.datasets:
            if d.seen_key in seen.items:
                continue
            if d.source == "figshare":  # its search results have no description, which the filter needs
                try:
                    catalog.details(d.key)
                except Exception as e:
                    problems["figshare"] = f"some details could not be fetched: {type(e).__name__}"
            if category.matches(d):
                matched.setdefault(d.key, (d, []))[1].append(key)
    found = sorted(matched.values(), key=lambda x: x[0].latest_date, reverse=True)
    for name, terms in capped.items():
        note = f"result limit reached, there may be more: {', '.join(terms)}"
        problems[name] = f"{problems[name]}; {note}" if name in problems else note
    labels = {d.key: cfg.categories[cats[0]].classify(d) for d, cats in found}
    return ScanResult(found, problems, labels=labels)


def assess(client, cfg: Config, catalog: Catalog, result: ScanResult, usage: Usage, log: Callable[[str], None]) -> None:
    import anthropic

    chosen = choose(cfg, catalog, result, log)
    log(f"assessing {len(chosen)} datasets")
    try:
        categories = {d.key: cats for d, cats in result.found}
        result.add(evaluate(client, cfg, chosen, categories, usage))
    except (ModelError, anthropic.APIError) as e:
        result.model_error = str(e)


def choose(cfg: Config, catalog: Catalog, result: ScanResult, log: Callable[[str], None]) -> list[Dataset]:
    """Picks what to assess in this run and completes the descriptions."""
    # Whatever exceeds the limit is left for the next day; oldest first, so that nothing falls out of the scan window.
    chosen = sorted((d for d, _ in result.found), key=lambda d: d.latest_date)[: cfg.scan.max_evaluate]
    for d in chosen:
        try:
            catalog.details(d.key)
        except Exception as e:
            log(f"could not fetch details of {d.key} ({type(e).__name__}), assessing with the description at hand")
    return chosen

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import httpx

from .http import RETRY
from .models import Dataset, deduplicate
from .resolve import resolve
from .sources import Local, Source, SourceUnavailable


@dataclass
class SearchResult:
    datasets: list[Dataset]
    # source -> why it gave no result. Goes into the report; an incomplete scan is not hidden.
    problems: dict[str, str] = field(default_factory=dict)
    # (source, term): searches that hit the result limit, so there may be more
    truncated: list[tuple[str, str]] = field(default_factory=list)


class Catalog:
    """Searches all sources and keeps the records seen in this session."""

    def __init__(self, sources: list[Source]):
        self.sources = sources
        self.seen: dict[str, Dataset] = {}
        self.down: dict[str, str] = {}  # sources found to be down in this session are not waited for again

    def search(self, terms: list[str], since: date | None, until: date | None, limit: int, only: list[str] | None = None) -> SearchResult:
        chosen = [s for s in self.sources if not only or s.name in only]

        def run(source: Source) -> tuple[list[Dataset], str | None]:
            found: list[Dataset] = []
            if source.name in self.down:
                return found, self.down[source.name]
            try:
                source.truncated, source.warnings = [], []
                for d in source.search_many(terms, since, until, limit):
                    found.append(d)  # keep what was found if a later page fails
                return found, "; ".join(source.warnings) or None
            except SourceUnavailable as e:
                return found, str(e)
            except Exception as e:  # one broken source must not stop the others
                why = f"{type(e).__name__}: {str(e).splitlines()[0][:200] if str(e) else ''}"
                if isinstance(e, httpx.HTTPStatusError):  # the default message is mostly the query URL
                    why = f"HTTP {e.response.status_code} {e.response.reason_phrase}"
                if isinstance(e, httpx.TransportError) or (isinstance(e, httpx.HTTPStatusError) and e.response.status_code in RETRY):
                    self.down[source.name] = why
                return found, why

        # Sources run in parallel, requests to one source in sequence, so nobody is overloaded.
        with ThreadPoolExecutor(max_workers=max(len(chosen), 1)) as pool:
            results = list(pool.map(run, chosen))
        problems = {s.name: error for s, (_, error) in zip(chosen, results) if error}
        merged = deduplicate([d for found, _ in results for d in found])
        for i, d in enumerate(merged):
            merged[i] = self.seen.setdefault(d.key, d)
        return SearchResult(merged, problems, [(s.name, t) for s in chosen for t in s.truncated])

    @property
    def http(self):
        return self.sources[0].http

    def source(self, name: str) -> Source:
        if name == Local.name:
            return Local(self.http)
        found = next((s for s in self.sources if s.name == name), None)
        if found is None:
            raise ValueError(f"The source {name} is not enabled in config.yaml.")
        return found

    def details(self, key: str) -> Dataset:
        d = self.seen[key]
        return self.source(d.source).details(d)

    def open(self, reference: str) -> Dataset:
        """The record behind a link, DOI, key or folder, whether or not a search found it."""
        if reference in self.seen:
            return self.details(reference)
        if ("/" in reference or "\\" in reference) and Path(reference).expanduser().is_dir():
            name, id = Local.name, reference
        else:
            name, id = resolve(reference, [s.name for s in self.sources])
        try:
            d = self.source(name).fetch(id)
        except httpx.HTTPStatusError as e:
            if e.response.status_code not in (400, 404, 410):
                raise
            d = None
        if d is None:
            raise ValueError(f"No dataset found at {name} for {id}.")
        self.seen[d.key] = d
        return self.details(d.key)

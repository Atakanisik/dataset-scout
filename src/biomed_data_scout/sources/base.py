from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterator
from datetime import date

from ..files import File
from ..http import Http
from ..models import Dataset, contains_term


class SourceUnavailable(RuntimeError):
    """The source is not configured (e.g. no API key)."""


class Source(ABC):
    name: str

    def __init__(self, http: Http):
        self.http = http
        self.truncated: list[str] = []  # searches that hit the limit, so there may be more
        self.warnings: list[str] = []

    @abstractmethod
    def search(self, term: str, since: date | None, until: date | None, limit: int) -> list[Dataset]:
        """Datasets matching `term` with a date in [since, until]."""

    def search_many(self, terms: list[str], since: date | None, until: date | None, limit: int) -> Iterator[Dataset]:
        """Datasets matching any of the terms. Sources that support OR combine them in one query."""
        for term in terms:
            hits = self.search(term, since, until, limit)
            if len(hits) >= limit:
                self.truncated.append(term)
            yield from hits

    def details(self, dataset: Dataset) -> Dataset:
        """Completes the record for sources whose search omits the description."""
        return dataset

    def fetch(self, id: str) -> Dataset | None:
        """The record with this id, or None if the source has none."""
        raise SourceUnavailable(f"{self.name} records cannot be opened directly; use `find`.")

    def files(self, dataset: Dataset) -> list[File]:
        raise SourceUnavailable(f"{self.name} gives no file list; see the dataset's own page.")

    def folder(self, dataset: Dataset, path: str) -> list[File]:
        """Files in one folder ("name/"), for sources whose `files` shows only the top level."""
        raise SourceUnavailable(f"There is no folder {path} in the file list of {self.name}.")

    def with_checksums(self, files: list[File]) -> list[File]:
        """Fills in missing checksums where that is cheap enough; identical files are found by them."""
        return files

    def versions(self, dataset: Dataset) -> list[dict]:
        """[{"version": ..., "date": "YYYY-MM-DD"}], oldest first; empty if the source does not say."""
        return []


def in_range(d: Dataset, since: date | None, until: date | None) -> bool:
    return (since is None or d.latest_date >= since) and (until is None or d.latest_date <= until)


def rank_locally(datasets: list[Dataset], term: str, limit: int) -> list[Dataset]:
    """For sources without a search endpoint: title matches first, then the newest."""
    hits = [d for d in datasets if contains_term(d.search_text, term)]
    hits.sort(key=lambda d: (contains_term(d.title, term), d.latest_date), reverse=True)
    return hits[:limit]

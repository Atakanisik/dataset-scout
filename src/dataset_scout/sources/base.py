from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterator
from datetime import date

from ..http import Http
from ..models import Dataset, contains_term


class SourceUnavailable(RuntimeError):
    """Kaynak yapılandırılmamış (ör. API anahtarı yok)."""


class Source(ABC):
    name: str

    def __init__(self, http: Http):
        self.http = http
        self.truncated: list[str] = []  # sınıra dayanan, yani devamı olabilecek aramalar
        self.warnings: list[str] = []

    @abstractmethod
    def search(self, term: str, since: date | None, until: date | None, limit: int) -> list[Dataset]:
        """`term` ile eşleşen, tarihi [since, until] aralığındaki veri setleri."""

    def search_many(self, terms: list[str], since: date | None, until: date | None, limit: int) -> Iterator[Dataset]:
        """Terimlerin herhangi biriyle eşleşenler. OR destekleyen kaynaklar tek sorguda birleştirir."""
        for term in terms:
            hits = self.search(term, since, until, limit)
            if len(hits) >= limit:
                self.truncated.append(term)
            yield from hits

    def details(self, dataset: Dataset) -> Dataset:
        """Açıklaması eksik gelen kaynaklarda kaydı tamamlar."""
        return dataset


def in_range(d: Dataset, since: date | None, until: date | None) -> bool:
    return (since is None or d.latest_date >= since) and (until is None or d.latest_date <= until)


def rank_locally(datasets: list[Dataset], term: str, limit: int) -> list[Dataset]:
    """Arama ucu olmayan kaynaklar için: başlıkta geçenler önce, sonra yeniler."""
    hits = [d for d in datasets if contains_term(d.search_text, term)]
    hits.sort(key=lambda d: (contains_term(d.title, term), d.latest_date), reverse=True)
    return hits[:limit]

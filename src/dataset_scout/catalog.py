from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import date

import httpx

from .http import RETRY
from .models import Dataset, deduplicate
from .sources import Source, SourceUnavailable


@dataclass
class SearchResult:
    datasets: list[Dataset]
    # kaynak -> neden sonuç alınamadığı. Rapora yazılır; eksik tarama gizlenmez.
    problems: dict[str, str] = field(default_factory=dict)
    # (kaynak, terim): sonuç sınırına dayanan, yani devamı olabilecek aramalar
    truncated: list[tuple[str, str]] = field(default_factory=list)


class Catalog:
    """Tüm kaynaklarda arar ve bu oturumda görülen kayıtları tutar."""

    def __init__(self, sources: list[Source]):
        self.sources = sources
        self.seen: dict[str, Dataset] = {}
        self.down: dict[str, str] = {}  # bu oturumda çöktüğü görülen kaynaklar yeniden beklenmez

    def search(self, terms: list[str], since: date | None, until: date | None, limit: int, only: list[str] | None = None) -> SearchResult:
        chosen = [s for s in self.sources if not only or s.name in only]

        def run(source: Source) -> tuple[list[Dataset], str | None]:
            found: list[Dataset] = []
            if source.name in self.down:
                return found, self.down[source.name]
            try:
                source.truncated, source.warnings = [], []
                for d in source.search_many(terms, since, until, limit):
                    found.append(d)  # sonraki sayfada hata çıkarsa bulunanlar elde kalsın
                return found, "; ".join(source.warnings) or None
            except SourceUnavailable as e:
                return found, str(e)
            except Exception as e:  # bir kaynağın bozulması diğerlerini durdurmamalı
                why = f"{type(e).__name__}: {str(e).splitlines()[0][:200] if str(e) else ''}"
                if isinstance(e, httpx.TransportError) or (isinstance(e, httpx.HTTPStatusError) and e.response.status_code in RETRY):
                    self.down[source.name] = why
                return found, why

        # Kaynaklar paralel, tek kaynağa giden istekler sıralı: kimseye yüklenmiyoruz.
        with ThreadPoolExecutor(max_workers=max(len(chosen), 1)) as pool:
            results = list(pool.map(run, chosen))
        problems = {s.name: error for s, (_, error) in zip(chosen, results) if error}
        merged = deduplicate([d for found, _ in results for d in found])
        for i, d in enumerate(merged):
            merged[i] = self.seen.setdefault(d.key, d)
        return SearchResult(merged, problems, [(s.name, t) for s in chosen for t in s.truncated])

    def details(self, key: str) -> Dataset:
        d = self.seen[key]
        return next(s for s in self.sources if s.name == d.source).details(d)

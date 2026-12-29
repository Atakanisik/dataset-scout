from __future__ import annotations

from ..models import Dataset, clean_text, normalize_doi, parse_date
from .base import Source, in_range


class Mendeley(Source):
    """Note: the search parameter is `query`. A wrong parameter gives no error but returns the whole archive."""

    name = "mendeley"
    URL = "https://data.mendeley.com/api/research-data/search"
    MAX_PAGES = 10

    def search(self, term, since, until, limit):
        # The endpoint cannot sort or filter by date: go through the pages and filter here.
        out: list[Dataset] = []
        for page in range(1, self.MAX_PAGES + 1):
            data = self.http.get_json(self.URL, query=term, page=page, page_size=50)
            for r in data["records"]:
                d = self._convert(r)
                if d and in_range(d, since, until):
                    out.append(d)
            if len(out) >= limit or page * 50 >= data["total_records"] or not data["records"]:
                break
        return out[:limit]

    def _convert(self, r: dict) -> Dataset | None:
        published = parse_date(r.get("publication_date"))
        if not published or r.get("data_type") != "dataset":
            return None
        return Dataset(
            source=self.name,
            id=r["id"],
            title=clean_text(r["title"]),
            url=r["url"],
            date=published,
            date_kind="version",
            description=clean_text(r.get("description")),
            doi=normalize_doi((r.get("doi") or [None])[0]),
            access=r.get("access"),
            authors=[f"{c.get('first_name') or ''} {c.get('last_name') or ''}".strip() for c in r.get("contributors") or []],
            tags=r.get("categories") or [],
        )

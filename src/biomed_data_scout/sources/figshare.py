from __future__ import annotations

from ..models import Dataset, clean_text, is_supplement, normalize_doi, parse_date
from .base import Source, in_range


class Figshare(Source):
    name = "figshare"
    URL = "https://api.figshare.com/v2/articles"
    # These publishers upload every table and figure of a paper as a separate "dataset".
    # springernature is left out on purpose: that is where the real datasets of Scientific Data are.
    ARTICLE_PARTS = ("plos.", "tandf.", "frontiersin.", "sage.", "wiley.", "karger.", "acs.", "aacr.", "rs.")

    def search(self, term, since, until, limit):
        body = {
            "search_for": f':title: "{term}" OR :description: "{term}"',
            "item_type": 3,
            "page_size": min(limit * 2, 100),  # makale ekleri elenince azalacak
            "order": "published_date",
            "order_direction": "desc",
        }
        if since:
            body["published_since"] = since.isoformat()
        found = [self._convert(r) for r in self.http.post_json(self.URL + "/search", body)]
        return [d for d in found if d and in_range(d, since, until)][:limit]

    def _convert(self, r: dict) -> Dataset | None:
        title, published = clean_text(r["title"]), parse_date(r.get("published_date"))
        host = r["url_public_html"].removeprefix("https://")
        if not published or is_supplement(title) or host.startswith(self.ARTICLE_PARTS):
            return None
        return Dataset(
            source=self.name,
            id=str(r["id"]),
            title=title,
            url=r["url_public_html"],
            date=published,
            date_kind="version",
            doi=normalize_doi(r.get("doi")),
        )

    def details(self, dataset):
        if dataset.extra.get("detailed"):
            return dataset
        r = self.http.get_json(f"{self.URL}/{dataset.id}")
        dataset.description = clean_text(r.get("description"))
        dataset.license = (r.get("license") or {}).get("name")
        dataset.size_bytes = r.get("size")
        dataset.authors = [a["full_name"] for a in r.get("authors") or []]
        dataset.tags = r.get("tags") or []
        dataset.extra = {"detailed": True, "files": [f["name"] for f in (r.get("files") or [])[:30]]}
        return dataset

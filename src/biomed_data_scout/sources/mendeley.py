from __future__ import annotations

from ..files import File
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

    def _record(self, id: str) -> dict:
        return self.http.get_json(f"https://data.mendeley.com/public-api/datasets/{id}")

    def fetch(self, id):
        r = self._record(id)
        published = [parse_date(v["publish_date"]) for v in r.get("versions") or []] or [parse_date(r.get("publish_date"))]
        if not all(published):
            return None
        first, latest = min(published), max(published)
        return Dataset(
            source=self.name,
            id=r["id"],
            title=clean_text(r["name"]),
            url=f"https://data.mendeley.com/datasets/{r['id']}",
            date=first,
            version=str(r["version"]),
            version_date=latest if latest > first else None,
            description=clean_text(r.get("description")),
            doi=normalize_doi((r.get("doi") or {}).get("id")),
            license=(r.get("data_licence") or {}).get("short_name"),
            access="open" if r.get("available") else None,
            size_bytes=r.get("size"),
            authors=[f"{c.get('first_name') or ''} {c.get('last_name') or ''}".strip() for c in r.get("contributors") or []],
            tags=[c["label"] for c in r.get("categories") or [] if c.get("label")],
            extra={"linked_papers": [clean_text(a.get("title")) or a.get("doi") for a in r.get("articles") or []]},
        )

    def versions(self, dataset):
        rows = self._record(dataset.id).get("versions") or []
        return sorted(({"version": str(v["version"]), "date": v["publish_date"][:10]} for v in rows), key=lambda v: v["date"])

    def files(self, dataset):
        # Folders come as ids only; the prefix keeps files of the same name apart.
        out = []
        for f in self._record(dataset.id).get("files") or []:
            folder = f"{f['folder_id'][:8]}/" if f.get("folder_id") else ""
            details = f.get("content_details") or {}
            out.append(File(folder + f["filename"], f.get("size"), details.get("download_url"), details.get("sha256_hash")))
        return out

from __future__ import annotations

from ..models import Dataset, clean_text, is_supplement, normalize_doi, parse_date
from .base import Source


class Zenodo(Source):
    name = "zenodo"
    URL = "https://zenodo.org/api/records"

    def search(self, term, since, until, limit):
        # Tarih olarak kaydın Zenodo'ya girişi (created) kullanılır: publication_date'i yükleyen kişi elle yazar.
        q = f'"{term}"'
        if since or until:
            q += f" AND created:[{since or '*'} TO {until or '*'}]"
        out: list[Dataset] = []
        page = 1
        while len(out) < limit:
            # Anonim erişimde sayfa boyutu en fazla 25.
            data = self.http.get_json(self.URL, q=q, type="dataset", sort="bestmatch", size=25, page=page)
            hits = data["hits"]["hits"]
            out += [d for d in map(self._convert, hits) if d]
            if len(hits) < 25 or page >= 8:
                break
            page += 1
        return out[:limit]

    def _convert(self, r: dict) -> Dataset | None:
        m = r["metadata"]
        created = parse_date(r.get("created"))
        if not created or is_supplement(m["title"]):
            return None
        relations = (m.get("relations") or {}).get("version") or [{}]
        files = r.get("files") or []
        return Dataset(
            source=self.name,
            id=str(r["conceptrecid"]) if r.get("conceptrecid") else str(r["id"]),
            title=clean_text(m["title"]),
            url=f"https://zenodo.org/records/{r['id']}",
            date=created,
            date_kind="version" if relations[0].get("index") else "first",
            version=str(r["id"]),
            description=clean_text(m.get("description")),
            doi=normalize_doi(m.get("doi")),
            license=(m.get("license") or {}).get("id"),
            access=m.get("access_right"),
            size_bytes=sum(f.get("size") or 0 for f in files) or None,
            authors=[c["name"] for c in m.get("creators") or []],
            tags=m.get("keywords") or [],
            extra={"files": [f.get("key") for f in files[:30]]} if files else {},
        )

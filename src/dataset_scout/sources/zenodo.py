from __future__ import annotations

from ..models import Dataset, clean_text, is_article, is_supplement, normalize_doi, parse_date
from .base import Source


class Zenodo(Source):
    name = "zenodo"
    URL = "https://zenodo.org/api/records"

    PAGE = 25  # anonim erişimde izin verilen en büyük sayfa
    MAX_PAGES = 24

    def search(self, term, since, until, limit):
        return list(self.search_many([term], since, until, limit))

    def search_many(self, terms, since, until, limit):
        # Tarih olarak kaydın Zenodo'ya girişi (created) kullanılır: publication_date'i yükleyen kişi elle yazar.
        q = "(" + " OR ".join(f'"{t}"' for t in terms) + ")"
        if since or until:
            q += f" AND created:[{since or '*'} TO {until or '*'}]"
        budget, count = limit * len(terms), 0
        for page in range(1, self.MAX_PAGES + 1):
            hits = self.http.get_json(self.URL, q=q, type="dataset", sort="bestmatch", size=self.PAGE, page=page)["hits"]["hits"]
            for d in filter(None, map(self._convert, hits)):
                yield d
                count += 1
                if count >= budget:
                    self.truncated.append(", ".join(terms))
                    return
            if len(hits) < self.PAGE:
                return
        self.truncated.append(", ".join(terms))

    def _convert(self, r: dict) -> Dataset | None:
        m = r["metadata"]
        created = parse_date(r.get("created"))
        files = r.get("files") or []
        if not created or is_supplement(m["title"]) or is_article(m["title"], [f.get("key") or "" for f in files]):
            return None
        relations = (m.get("relations") or {}).get("version") or [{}]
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

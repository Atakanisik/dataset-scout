from __future__ import annotations

from ..files import File
from ..models import Dataset, clean_text, is_article, is_supplement, normalize_doi, parse_date
from .base import Source, SourceUnavailable


class Zenodo(Source):
    name = "zenodo"
    URL = "https://zenodo.org/api/records"

    PAGE = 25  # largest page allowed for anonymous access
    MAX_PAGES = 24

    def search(self, term, since, until, limit):
        return list(self.search_many([term], since, until, limit))

    def search_many(self, terms, since, until, limit):
        # The date is when the record entered Zenodo (created): publication_date is typed by the uploader.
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

    def _convert(self, r: dict, strict: bool = True) -> Dataset | None:
        m = r["metadata"]
        created = parse_date(r.get("created"))
        files = r.get("files") or []
        if not created or strict and (is_supplement(m["title"]) or is_article(m["title"], [f.get("key") or "" for f in files])):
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

    def fetch(self, id):
        r = self.http.get_json(f"{self.URL}/{id}")
        d = self._convert(r, strict=False)
        if d:
            related = (r["metadata"].get("related_identifiers") or [])[:10]
            d.extra |= {"related": [f"{x.get('relation')} {x.get('identifier')}" for x in related], "downloads": (r.get("stats") or {}).get("downloads")}
        return d

    def versions(self, dataset):
        hits = self.http.get_json(f"{self.URL}/{dataset.version}/versions", size=25)["hits"]["hits"]
        rows = [{"version": h["metadata"].get("version") or str(h["id"]), "date": h["created"][:10]} for h in hits]
        return sorted(rows, key=lambda v: v["date"])

    def files(self, dataset):
        files = self.http.get_json(f"{self.URL}/{dataset.version}").get("files") or []
        if not files and dataset.access != "open":
            raise SourceUnavailable(f"The files are not open on Zenodo ({dataset.access or 'restricted'}).")
        return [File(f["key"], f.get("size"), f["links"]["self"], f.get("checksum")) for f in files]

from __future__ import annotations

from ..models import Dataset, base_doi, clean_text, is_supplement, normalize_doi, parse_date
from .base import Source


class DataCite(Source):
    """DOI kayıt merkezi: Dryad, Dataverse, OSF, üniversite arşivleri gibi yüzlerce depoyu kapsar."""

    name = "datacite"
    URL = "https://api.datacite.org/dois"
    # Ayrı bağlayıcısı olan depolar burada tekrar gelmesin.
    COVERED = ("10.5281", "10.17632", "10.6084", "10.13026", "10.18112")

    def search(self, term, since, until, limit):
        return list(self.search_many([term], since, until, limit))

    def search_many(self, terms, since, until, limit):
        any_term = "(" + " OR ".join(f'"{t}"' for t in terms) + ")"
        q = f"(titles.title:{any_term} OR descriptions.description:{any_term} OR subjects.subject:{any_term})"
        q += f" AND NOT prefix:({' OR '.join(self.COVERED)})"
        if since or until:
            q += f" AND registered:[{since or '*'} TO {until or '*'}]"
        budget = min(limit * len(terms), 1000)
        params = {"query": q, "resource-type-id": "dataset", "page[size]": budget, "sort": "-created", "disable-facets": "true"}
        # DataCite yük altındayken hata vermeden eksik sonuç döndürebiliyor; bildirdiği toplamla karşılaştır.
        rows, total = [], 0
        for _ in range(2):
            data = self.http.get_json(self.URL, **params)
            if len(data["data"]) >= len(rows):
                rows, total = data["data"], data["meta"]["total"]
            if len(rows) >= min(total, budget):
                break
        else:
            self.warnings.append(f"{min(total, budget)} kayıttan yalnızca {len(rows)} tanesi alınabildi")
        if total > budget:
            self.truncated.append(", ".join(terms))
        yield from filter(None, map(self._convert, rows))

    def _convert(self, row: dict) -> Dataset | None:
        a = row["attributes"]
        doi, published = normalize_doi(a.get("doi")), parse_date(a.get("registered") or a.get("created"))
        title = clean_text(next((t.get("title") for t in a.get("titles") or []), ""))
        if not doi or not published or not title or doi.split("/")[0] in self.COVERED or is_supplement(title):
            return None
        publisher = a.get("publisher")
        return Dataset(
            source=self.name,
            id=base_doi(doi),  # her küçük sürümün ayrı DOI'si olabiliyor; aynı veri seti bir kez bildirilsin
            title=title,
            url=f"https://doi.org/{doi}",
            date=published,
            date_kind="registered",
            description=clean_text(" ".join(x.get("description") or "" for x in a.get("descriptions") or [])),
            doi=doi,
            license=next((x.get("rights") for x in a.get("rightsList") or [] if x.get("rights")), None),
            authors=[c["name"] for c in a.get("creators") or [] if c.get("name")],
            tags=[s["subject"] for s in a.get("subjects") or [] if s.get("subject")],
            extra={
                "publisher": publisher.get("name") if isinstance(publisher, dict) else publisher,
                "publication_year": a.get("publicationYear"),
            },
        )

from __future__ import annotations

from ..models import Dataset, base_doi, clean_text, is_supplement, normalize_doi, parse_date
from .base import Source


class DataCite(Source):
    """DOI registry: covers hundreds of repositories such as Dryad, Dataverse, OSF and university archives."""

    name = "datacite"
    URL = "https://api.datacite.org/dois"
    # Repositories with their own connector must not come up again here.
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
        # Under load DataCite can return partial results without an error; compare with the total it reports.
        rows, total = [], 0
        for _ in range(2):
            data = self.http.get_json(self.URL, **params)
            if len(data["data"]) >= len(rows):
                rows, total = data["data"], data["meta"]["total"]
            if len(rows) >= min(total, budget):
                break
        else:
            self.warnings.append(f"only {len(rows)} of {min(total, budget)} records could be fetched")
        if total > budget:
            self.truncated.append(", ".join(terms))
        yield from filter(None, map(self._convert, rows))

    def fetch(self, id):
        row = self.http.get_json(f"{self.URL}/{id}")["data"]
        d = self._convert(row, strict=False)
        if d:
            related = (row["attributes"].get("relatedIdentifiers") or [])[:10]
            d.extra["related"] = [f"{x.get('relationType')} {x.get('relatedIdentifier')}" for x in related]
        return d

    def _convert(self, row: dict, strict: bool = True) -> Dataset | None:
        a = row["attributes"]
        doi, published = normalize_doi(a.get("doi")), parse_date(a.get("registered") or a.get("created"))
        title = clean_text(next((t.get("title") for t in a.get("titles") or []), ""))
        if not doi or not published or not title or strict and (doi.split("/")[0] in self.COVERED or is_supplement(title)):
            return None
        publisher = a.get("publisher")
        return Dataset(
            source=self.name,
            id=base_doi(doi),  # every minor version can have its own DOI; report the dataset once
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

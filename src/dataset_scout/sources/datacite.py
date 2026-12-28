from __future__ import annotations

from ..models import Dataset, base_doi, clean_text, is_supplement, normalize_doi, parse_date
from .base import Source


class DataCite(Source):
    """DOI kayıt merkezi: Dryad, Dataverse, OSF, üniversite arşivleri gibi yüzlerce depoyu kapsar."""

    name = "datacite"
    URL = "https://api.datacite.org/dois"
    # Ayrı bağlayıcısı olan depolar burada tekrar gelmesin.
    COVERED = ("10.5281/", "10.17632/", "10.6084/", "10.13026/", "10.18112/")

    def search(self, term, since, until, limit):
        q = f'(titles.title:"{term}" OR descriptions.description:"{term}" OR subjects.subject:"{term}")'
        if since or until:
            q += f" AND registered:[{since or '*'} TO {until or '*'}]"
        data = self.http.get_json(
            self.URL, query=q, **{"resource-type-id": "dataset", "page[size]": min(limit * 3, 300), "sort": "-created"}
        )
        return [d for d in map(self._convert, data["data"]) if d][:limit]

    def _convert(self, row: dict) -> Dataset | None:
        a = row["attributes"]
        doi, published = normalize_doi(a.get("doi")), parse_date(a.get("registered") or a.get("created"))
        title = clean_text(next((t.get("title") for t in a.get("titles") or []), ""))
        if not doi or not published or not title or doi.startswith(self.COVERED) or is_supplement(title):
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

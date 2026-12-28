from __future__ import annotations

import os
from dataclasses import dataclass

from .http import Http
from .models import Dataset, clean_text, normalize_doi


@dataclass
class Paper:
    ref: str  # modelin kaynak gösterirken kullandığı kısa kimlik: P1, P2...
    title: str
    year: int | None
    venue: str | None
    authors: str
    doi: str | None
    url: str
    cited_by: int | None
    abstract: str

    def as_dict(self) -> dict:
        d = {k: v for k, v in self.__dict__.items() if v not in (None, "")}
        d["abstract"] = self.abstract[:1500] or "[özet yok]"
        return d


class Literature:
    """Europe PMC ve OpenAlex. Yalnızca buradan dönen makaleler kaynak gösterilebilir."""

    EPMC = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"
    OPENALEX = "https://api.openalex.org/works"

    def __init__(self, http: Http):
        self.http = http
        self.papers: dict[str, Paper] = {}

    def _add(self, **kw) -> Paper:
        for p in self.papers.values():
            if (kw["doi"] and p.doi == kw["doi"]) or p.title.lower() == kw["title"].lower():
                return p
        paper = Paper(ref=f"P{len(self.papers) + 1}", **kw)
        self.papers[paper.ref] = paper
        return paper

    def search(self, query: str, limit: int = 8, from_year: int | None = None) -> dict:
        papers, totals, problems = [], {}, {}
        for name, fn in (("europepmc", self._europepmc), ("openalex", self._openalex)):
            try:
                found, totals[name] = fn(query, limit, from_year)
                papers += found
            except Exception as e:
                problems[name] = f"{type(e).__name__}: {str(e)[:200]}"
        unique = list({p.ref: p for p in papers}.values())
        return {"query": query, "total_hits": totals, "problems": problems, "papers": [p.as_dict() for p in unique]}

    def using_dataset(self, d: Dataset, limit: int = 8) -> dict:
        """Veri setini DOI'si veya tam adıyla anan makaleler (Europe PMC tam metin araması)."""
        title = d.title.replace('"', "")
        query = f'"{title}"' + (f' OR "{d.doi}"' if d.doi else "")
        found, total = self._europepmc(query, limit, None)
        return {
            "total_hits": total,
            "note": "Yalnızca Europe PMC tarandı; biyomedikal dışı yayınlar ve veri setini farklı adla ananlar eksik olabilir.",
            "papers": [p.as_dict() for p in found],
        }

    def _europepmc(self, query, limit, from_year):
        q = f"({query})" + (f" AND FIRST_PDATE:[{from_year}-01-01 TO 3000-01-01]" if from_year else "")
        data = self.http.get_json(self.EPMC, query=q, format="json", resultType="core", pageSize=limit)
        out = []
        for r in data["resultList"]["result"]:
            doi = normalize_doi(r.get("doi"))
            out.append(
                self._add(
                    title=clean_text(r.get("title")).rstrip("."),
                    year=int(r["pubYear"]) if r.get("pubYear") else None,
                    venue=((r.get("journalInfo") or {}).get("journal") or {}).get("title")
                    or (r.get("bookOrReportDetails") or {}).get("publisher"),
                    authors=_short(r.get("authorString", "").rstrip(".").split(", ")),
                    doi=doi,
                    url=f"https://doi.org/{doi}" if doi else f"https://europepmc.org/article/{r['source']}/{r['id']}",
                    cited_by=r.get("citedByCount"),
                    abstract=clean_text(r.get("abstractText")),
                )
            )
        return out, data["hitCount"]

    def _openalex(self, query, limit, from_year):
        params = {"search": query, "per-page": limit}
        if from_year:
            params["filter"] = f"from_publication_date:{from_year}-01-01"
        if key := os.environ.get("OPENALEX_API_KEY"):
            params["api_key"] = key
        data = self.http.get_json(self.OPENALEX, **params)
        out = []
        for r in data["results"]:
            if not r.get("title"):
                continue
            words = [(i, w) for w, places in (r.get("abstract_inverted_index") or {}).items() for i in places]
            doi = normalize_doi(r.get("doi"))
            out.append(
                self._add(
                    title=clean_text(r["title"]).rstrip("."),
                    year=r.get("publication_year"),
                    venue=((r.get("primary_location") or {}).get("source") or {}).get("display_name"),
                    authors=_short([a["author"]["display_name"] for a in r.get("authorships") or []]),
                    doi=doi,
                    url=f"https://doi.org/{doi}" if doi else r["id"],
                    cited_by=r.get("cited_by_count"),
                    abstract=clean_text(" ".join(w for _, w in sorted(words))),
                )
            )
        return out, data["meta"]["count"]


def _short(names: list[str]) -> str:
    names = [n for n in names if n]
    return ", ".join(names[:3]) + (" vd." if len(names) > 3 else "")

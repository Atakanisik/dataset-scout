from __future__ import annotations

import os
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass

import httpx

from .http import Http
from .models import Dataset, clean_text, normalize_doi


@dataclass
class Paper:
    ref: str  # short id the model cites: P1, P2...
    title: str
    year: int | None
    venue: str | None
    authors: str
    doi: str | None
    url: str
    cited_by: int | None
    abstract: str
    pmcid: str | None = None  # full text is open at Europe PMC

    def as_dict(self) -> dict:
        d = {k: v for k, v in self.__dict__.items() if v not in (None, "")}
        d["abstract"] = self.abstract[:1500] or "[no abstract]"
        d.pop("pmcid", None)
        if self.pmcid:
            d["full_text"] = "open"
        return d


class Literature:
    """Europe PMC and OpenAlex. Only papers returned from here can be cited."""

    EPMC = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"
    OPENALEX = "https://api.openalex.org/works"

    def __init__(self, http: Http):
        self.http = http
        self.papers: dict[str, Paper] = {}

    def _add(self, **kw) -> Paper:
        for p in self.papers.values():
            if (kw["doi"] and p.doi == kw["doi"]) or p.title.lower() == kw["title"].lower():
                p.pmcid = p.pmcid or kw.get("pmcid")
                p.abstract = p.abstract or kw["abstract"]
                return p
        paper = Paper(ref=f"P{len(self.papers) + 1}", **kw)
        self.papers[paper.ref] = paper
        return paper

    def search(self, query: str, limit: int = 8, from_year: int | None = None) -> dict:
        papers, totals, problems = [], {}, {}
        for name, fn in (("europepmc", self._europepmc), ("openalex", self._openalex)):
            try:
                found, totals[name] = fn(query, limit, f"{from_year}-01-01" if from_year else None)
                papers += found
            except Exception as e:
                problems[name] = f"{type(e).__name__}: {str(e)[:200]}"
        unique = list({p.ref: p for p in papers}.values())
        return {"query": query, "total_hits": totals, "problems": problems, "papers": [p.as_dict() for p in unique]}

    def using_dataset(self, d: Dataset, limit: int = 8, names: list[str] | None = None, sort: str | None = None, since: str | None = None) -> dict:
        """Papers whose full text (Europe PMC) or title and abstract (OpenAlex) mention the dataset by DOI or name."""
        names = [n.replace('"', "") for n in names or []]
        quoted = [f'"{n}"' for n in names or [d.title.replace('"', "")]]
        papers: list[Paper] = []
        out = {"total_hits": {}, "problems": {}}
        searches = {"europepmc": lambda: self._europepmc(" OR ".join(quoted + ([f'"{d.doi}"'] if d.doi else [])), limit, since, sort)}
        if names:
            searches["openalex"] = lambda: self._openalex(" OR ".join(quoted), limit, since, sort)
        for index, search in searches.items():
            try:
                found, out["total_hits"][index] = search()
                papers += found
            except Exception as e:
                out["problems"][index] = f"{type(e).__name__}: {str(e)[:200]}"
        out["note"] = "Europe PMC searches full texts of biomedical papers, OpenAlex mostly titles and abstracts. A mention is not proof of use; papers calling the dataset by another name are missing."
        return out | {"papers": [p.as_dict() for p in {p.ref: p for p in papers}.values()]}

    def citing(self, paper: Paper, sort: str | None = None, limit: int = 8, query: str | None = None, since: str | None = None) -> dict:
        if not paper.doi:
            raise ValueError(f"{paper.ref} has no DOI, its citations cannot be looked up.")
        work = self.http.get_json(f"{self.OPENALEX}/doi:{paper.doi}", select="id,cited_by_count,counts_by_year")
        found, total = self._openalex(query, limit, since, sort, work["id"].rpartition("/")[2])
        years = {str(y["year"]): y["cited_by_count"] for y in reversed(work.get("counts_by_year") or [])}
        return {"cited_by": work["cited_by_count"], "citations_by_year": years, "matching": total, "papers": [p.as_dict() for p in found]}

    MAX_READ = 14000

    def read(self, paper: Paper, about: list[str], body: list[tuple[str, str]], problem: str | None = None) -> dict:
        """The abstract, the paragraphs that mention the given words, and then as much of the main sections as fits."""
        sections = [{"section": "Abstract", "text": paper.abstract or "[no abstract]"}]
        out = {"ref": paper.ref, "title": paper.title, "year": paper.year, "full_text": False, "sections": sections}
        if problem:
            return out | {"note": f"The full text could not be fetched now ({problem}); only the abstract was read. Try once more later."}
        if not body:
            return out | {"note": "No open full text at Europe PMC; only the abstract could be read. Say so where it matters."}
        words, room, used = [], self.MAX_READ, set()
        for phrase in map(str.lower, about):
            # A list of words given as one phrase matches nothing; look for the words then.
            whole = any(phrase in text.lower() for _, text in body)
            words += [phrase] if whole else [w for w in phrase.split() if len(w) > 3]

        def rank(i: int) -> int:
            title, text = body[i][0].lower(), body[i][1].lower()
            if matches := sum(w in text for w in words):
                return -matches
            for n, key in enumerate(("conclu", "result", "discussion", "limitation", "method", "material"), 1):
                if key in title:
                    return n
            return 9

        for i in sorted(range(len(body)), key=lambda i: (rank(i), i)):
            if len(body[i][1]) <= room:
                used.add(i)
                room -= len(body[i][1])
            if room < 200:
                break
        sections += [{"section": body[i][0], "text": body[i][1]} for i in sorted(used)]
        out["full_text"] = True
        if len(used) < len(body):
            out["note"] = f"{len(body) - len(used)} of {len(body)} paragraphs are not shown; use other --about words to see them."
        return out

    def full_text(self, paper: Paper) -> list[tuple[str, str]]:
        """[(section title, paragraph)] or empty if there is no open full text."""
        if not paper.pmcid and paper.doi:
            hits = self.http.get_json(self.EPMC, query=f'DOI:"{paper.doi}"', format="json", resultType="lite", pageSize=1)["resultList"]["result"]
            if hits and hits[0].get("isOpenAccess") == "Y":
                paper.pmcid = hits[0].get("pmcid")
        if not paper.pmcid:
            return []
        url = f"{self.EPMC.rpartition('/')[0]}/{paper.pmcid}/fullTextXML"
        try:
            # This server sometimes hangs, and a paper is often read twice with different words.
            root = ET.fromstring(self.http.cached(f"paper-{paper.pmcid}", lambda: self.http.request("GET", url, timeout=15).text, hours=720))
        except ET.ParseError:
            return []
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                return []
            raise
        out = []

        def walk(node, title: str) -> None:
            for child in node:
                if child.tag == "sec":
                    own = _plain(child.find("title"))
                    walk(child, f"{title} > {own}" if title and own else own or title)
                elif child.tag == "p":
                    out.append((title, _plain(child)))
                elif child.tag == "table-wrap":
                    rows = [" | ".join(_plain(c) for c in tr if c.tag in ("td", "th")) for tr in child.iter("tr")]
                    out.append((title, f"{_plain(child.find('label'))} {_plain(child.find('caption'))}\n" + "\n".join(rows)))
                elif child.tag in ("list", "list-item", "fig", "caption", "boxed-text", "disp-quote"):
                    walk(child, title)

        body = root.find(".//body")
        if body is not None:
            walk(body, "")
        return [(title, text[:6000]) for title, text in out if text.strip()]

    def _europepmc(self, query, limit, since, sort=None):
        q = f"({query})" + (f" AND FIRST_PDATE:[{since} TO 3000-01-01]" if since else "")
        order = {"cited": "CITED desc", "newest": "P_PDATE_D desc", "oldest": "P_PDATE_D asc"}.get(sort)
        extra = {"sort": order} if order else {}
        data = self.http.get_json(self.EPMC, query=q, format="json", resultType="core", pageSize=limit, **extra)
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
                    pmcid=r.get("pmcid") if r.get("isOpenAccess") == "Y" else None,
                )
            )
        return out, data["hitCount"]

    def _openalex(self, query, limit, since, sort=None, cites=None):
        params = {"per-page": limit}
        if query:
            params["search"] = query
        filters = [f"from_publication_date:{since}"] if since else []
        if cites:
            filters.append(f"cites:{cites}")
        if filters:
            params["filter"] = ",".join(filters)
        if order := {"cited": "cited_by_count:desc", "newest": "publication_date:desc", "oldest": "publication_date:asc"}.get(sort):
            params["sort"] = order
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


def _plain(node) -> str:
    return "" if node is None else re.sub(r"\s+", " ", "".join(node.itertext())).strip()


def _short(names: list[str]) -> str:
    names = [n for n in names if n]
    return ", ".join(names[:3]) + (" et al." if len(names) > 3 else "")

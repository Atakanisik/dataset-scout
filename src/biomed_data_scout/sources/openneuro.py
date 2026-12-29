from __future__ import annotations

from datetime import date

from ..files import File
from ..models import Dataset, clean_text, normalize_doi, parse_date
from .base import Source, SourceUnavailable, in_range, rank_locally

_FIELDS = "id created publishDate latestSnapshot{tag size description{Name Authors DatasetDOI License} summary{modalities subjects tasks}}"


class OpenNeuro(Source):
    name = "openneuro"
    URL = "https://openneuro.org/crn/graphql"

    def __init__(self, http):
        super().__init__(http)
        self._items: list[Dataset] = []
        self._cursor: str | None = None
        self._pages = 0
        self._exhausted = False

    def _load_until(self, since: date | None) -> None:
        """Records come newest first; only as many pages as needed are fetched."""
        while not self._exhausted and not (since and self._items and self._items[-1].date < since):
            query = (
                "query($after:String){datasets(first:100,after:$after,orderBy:{created:descending})"
                "{pageInfo{hasNextPage endCursor} edges{node{%s}}}}" % _FIELDS
            )
            body = {"query": query, "variables": {"after": self._cursor}}
            data = self.http.cached(f"openneuro-{self._pages}", lambda: self.http.post_json(self.URL, body))
            self._pages += 1
            # A single broken record produces "errors", but the rest still arrives.
            page = (data.get("data") or {}).get("datasets")
            if not page:
                raise RuntimeError(f"OpenNeuro returned nothing: {str(data.get('errors'))[:200]}")
            for edge in page["edges"]:
                d = self._convert((edge or {}).get("node"))
                if d:
                    self._items.append(d)
            self._cursor = page["pageInfo"]["endCursor"]
            self._exhausted = not page["pageInfo"]["hasNextPage"]

    def _convert(self, node: dict | None) -> Dataset | None:
        snap = (node or {}).get("latestSnapshot")
        if not snap:
            return None
        published = parse_date(node.get("publishDate") or node.get("created"))
        if not published:
            return None
        desc, summary = snap.get("description") or {}, snap.get("summary") or {}
        modalities, tasks = summary.get("modalities") or [], summary.get("tasks") or []
        subjects = len(summary.get("subjects") or [])
        return Dataset(
            source=self.name,
            id=node["id"],
            title=clean_text(desc.get("Name")) or node["id"],
            url=f"https://openneuro.org/datasets/{node['id']}",
            date=published,
            description=f"Modalities: {', '.join(modalities) or '?'}. Subjects: {subjects or '?'}. Tasks: {', '.join(tasks) or '?'}.",
            doi=normalize_doi(desc.get("DatasetDOI")),
            license=desc.get("License"),
            access="Open",
            size_bytes=snap.get("size"),
            authors=desc.get("Authors") or [],
            tags=modalities,
        )

    def search(self, term, since, until, limit):
        self._load_until(since)
        return rank_locally([d for d in self._items if in_range(d, since, until)], term, limit)

    def details(self, dataset):
        if "readme" in dataset.extra:
            return dataset
        query = "query($id:ID!){dataset(id:$id){latestSnapshot{readme}}}"
        data = self.http.post_json(self.URL, {"query": query, "variables": {"id": dataset.id}})
        snap = ((data.get("data") or {}).get("dataset") or {}).get("latestSnapshot") or {}
        dataset.description = f"{dataset.description} README: {clean_text(snap.get('readme')) or '[none]'}"
        dataset.extra["readme"] = "added to the description"
        return dataset

    def _dataset(self, id: str, fields: str) -> dict | None:
        data = self.http.post_json(self.URL, {"query": "query($id:ID!){dataset(id:$id){%s}}" % fields, "variables": {"id": id}})
        return (data.get("data") or {}).get("dataset")

    def fetch(self, id):
        return self._convert(self._dataset(id, _FIELDS))

    def versions(self, dataset):
        rows = (self._dataset(dataset.id, "snapshots{tag created}") or {}).get("snapshots") or []
        return sorted(({"version": s["tag"], "date": s["created"][:10]} for s in rows), key=lambda v: v["date"])

    def files(self, dataset):
        # Top level only; that is where BIDS keeps participants.tsv and the descriptions.
        return [f for _, f in self._list(dataset.id, None, "")]

    def folder(self, dataset, path):
        tree, done = None, ""
        for part in path.strip("/").split("/"):
            done += part + "/"
            tree = next((id for id, f in self._list(dataset.id, tree, done[: -len(part) - 1]) if f.path == done), None)
            if tree is None:
                raise SourceUnavailable(f"OpenNeuro has no folder {done}")
        return [f for _, f in self._list(dataset.id, tree, done)]

    def _list(self, id: str, tree: str | None, prefix: str) -> list[tuple[str, File]]:
        body = {
            "query": "query($id:ID!,$tree:String){dataset(id:$id){latestSnapshot{files(tree:$tree){id filename size directory urls}}}}",
            "variables": {"id": id, "tree": tree},
        }
        dataset = (self.http.post_json(self.URL, body).get("data") or {}).get("dataset") or {}
        rows = (dataset.get("latestSnapshot") or {}).get("files") or []
        return [(f["id"], File(prefix + f["filename"] + "/" * f["directory"], f.get("size"), (f.get("urls") or [None])[0])) for f in rows]

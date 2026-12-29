from __future__ import annotations

import re
from functools import cached_property
from urllib.parse import quote, unquote

import httpx

from ..files import MAX_BYTES, File
from ..models import Dataset, clean_text, normalize_doi, parse_date
from .base import Source, SourceUnavailable, in_range, rank_locally


class PhysioNet(Source):
    """PhysioNet has no search endpoint; all published projects come in one request."""

    name = "physionet"
    URL = "https://physionet.org/api/v1/project/published/"

    def _projects(self) -> list[dict]:
        return self.http.cached("physionet", lambda: self.http.get_json(self.URL))

    @cached_property
    def _catalog(self) -> list[Dataset]:
        versions: dict[str, list[dict]] = {}
        for p in self._projects():
            if p.get("resource_type") in ("Database", "Challenge") and parse_date(p.get("publish_date")):
                versions.setdefault(p["slug"], []).append(p)
        out = []
        for slug, items in versions.items():
            items.sort(key=lambda p: (bool(p.get("is_latest_version")), p["publish_date"]))
            latest = items[-1]
            first = min(parse_date(p["publish_date"]) for p in items)
            latest_date = parse_date(latest["publish_date"])
            out.append(
                Dataset(
                    source=self.name,
                    id=slug,
                    title=clean_text(latest["title"]),
                    url=f"https://physionet.org/content/{slug}/{latest['version']}/",
                    date=first,
                    version=latest["version"],
                    version_date=latest_date if latest_date > first else None,
                    description=clean_text(latest.get("abstract") or latest.get("short_description")),
                    doi=normalize_doi(latest.get("version_doi") or latest.get("core_doi")),
                    license=(latest.get("license") or {}).get("name"),
                    access=latest.get("access_policy"),
                    size_bytes=latest.get("main_storage_size"),
                    tags=latest.get("topics") or [],
                )
            )
        return out

    def search(self, term, since, until, limit):
        return rank_locally([d for d in self._catalog if in_range(d, since, until)], term, limit)

    def fetch(self, id):
        if id.startswith("10."):
            id = next((p["slug"] for p in self._projects() if id in map(normalize_doi, (p.get("version_doi"), p.get("core_doi")))), id)
        return next((d for d in self._catalog if d.id == id), None)

    def versions(self, dataset):
        rows = [p for p in self._projects() if p["slug"] == dataset.id and p.get("publish_date")]
        return [{"version": p["version"], "date": p["publish_date"][:10]} for p in sorted(rows, key=lambda p: p["publish_date"])]

    def files(self, dataset):
        out = {f.path: f for f in self.folder(dataset, "")}
        sums = out.get("SHA256SUMS.txt")
        if sums and sums.size < 1_500_000:  # lists every file, folders included; for big datasets it is too slow to fetch
            text = self.http.read_start(sums.url, MAX_BYTES)[0].decode("utf-8", "replace")
            for checksum, path in re.findall(r"^(\w{64})\s+(?:\./)?(.+?)\s*$", text, re.M):
                out.setdefault(path, File(path, None, self._base(dataset) + quote(path))).checksum = checksum
            out = {p: f for p, f in out.items() if not p.endswith("/")}
        return list(out.values())

    def _base(self, dataset):
        return f"https://physionet.org/files/{dataset.id}/{dataset.version}/"

    def folder(self, dataset, path):
        base = self._base(dataset)
        try:
            page = self.http.request("GET", base + quote(path)).text
        except httpx.HTTPStatusError as e:
            if e.response.status_code in (401, 403):
                raise SourceUnavailable(f"The files need approved access on PhysioNet ({dataset.access or 'restricted'}).") from None
            if e.response.status_code == 404:
                raise SourceUnavailable(f"PhysioNet has no folder {path}") from None
            raise
        rows = re.findall(r'<a href="([^"?]+)">[^<]*</a>\s+\d\d-\w{3}-\d{4} \d\d:\d\d\s+(\d+|-)', page)
        return [File(path + unquote(name), None if size == "-" else int(size), base + quote(path) + name) for name, size in rows]

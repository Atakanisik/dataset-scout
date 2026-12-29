from __future__ import annotations

from functools import cached_property

from ..models import Dataset, clean_text, normalize_doi, parse_date
from .base import Source, in_range, rank_locally


class PhysioNet(Source):
    """PhysioNet has no search endpoint; all published projects come in one request."""

    name = "physionet"
    URL = "https://physionet.org/api/v1/project/published/"

    @cached_property
    def _catalog(self) -> list[Dataset]:
        versions: dict[str, list[dict]] = {}
        for p in self.http.cached("physionet", lambda: self.http.get_json(self.URL)):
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

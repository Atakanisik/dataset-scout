from __future__ import annotations

import os

from ..models import Dataset, clean_text, parse_date
from .base import Source, SourceUnavailable, in_range


class Kaggle(Source):
    """Kaggle's list only gives the date of the last update; the first publication date is unknown."""

    name = "kaggle"
    URL = "https://www.kaggle.com/api/v1/datasets/list"
    MAX_PAGES = 5

    def _auth(self) -> dict:
        if token := os.environ.get("KAGGLE_API_TOKEN"):
            return {"headers": {"Authorization": f"Bearer {token}"}}
        user, key = os.environ.get("KAGGLE_USERNAME"), os.environ.get("KAGGLE_KEY")
        if user and key:
            return {"auth": (user, key)}
        raise SourceUnavailable("no Kaggle key (KAGGLE_API_TOKEN or KAGGLE_USERNAME + KAGGLE_KEY)")

    def search(self, term, since, until, limit):
        auth, out = self._auth(), []
        # With since, start from the newest; otherwise from the most relevant.
        sort = "updated" if since else "hottest"
        for page in range(1, self.MAX_PAGES + 1):
            rows = self.http.request("GET", self.URL, params={"search": term, "sortBy": sort, "page": page}, **auth).json()
            found = [d for d in map(self._convert, rows) if d]
            out += [d for d in found if in_range(d, since, until)]
            if not rows or len(out) >= limit or (since and found and found[-1].date < since):
                break
        return out[:limit]

    def _convert(self, r: dict) -> Dataset | None:
        updated = parse_date(r.get("lastUpdated"))
        if not updated or r.get("isPrivate"):
            return None
        return Dataset(
            source=self.name,
            id=r["ref"],
            title=clean_text(r.get("title")) or r["ref"],
            url=f"https://www.kaggle.com/datasets/{r['ref']}",
            date=updated,
            date_kind="updated",
            description=clean_text(r.get("description") or r.get("subtitle")),
            license=r.get("licenseName"),
            size_bytes=r.get("totalBytes"),
            authors=[r["creatorName"]] if r.get("creatorName") else [],
            tags=[t["name"] for t in r.get("tags") or [] if t.get("name")],
            extra={k: r.get(k) for k in ("usabilityRating", "downloadCount", "voteCount") if r.get(k) is not None},
        )

    def fetch(self, id):
        return next((d for d in self.search(id.rpartition("/")[2].replace("-", " "), None, None, 100) if d.id == id), None)

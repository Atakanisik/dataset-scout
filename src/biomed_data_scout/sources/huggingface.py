from __future__ import annotations

from urllib.parse import quote

from ..files import File
from ..models import Dataset, clean_text, parse_date
from .base import Source, SourceUnavailable, in_range


class HuggingFace(Source):
    name = "huggingface"
    URL = "https://huggingface.co/api/datasets"

    def search(self, term, since, until, limit):
        rows = self.http.get_json(self.URL, search=term, sort="createdAt", direction=-1, limit=200, full="true")
        found = [self._convert(r) for r in rows]
        return [d for d in found if d and in_range(d, since, until)][:limit]

    def _convert(self, r: dict) -> Dataset | None:
        created = parse_date(r.get("createdAt"))
        if not created or r.get("private") or r.get("disabled"):
            return None
        card = r.get("cardData") or {}
        license_ = card.get("license")
        return Dataset(
            source=self.name,
            id=r["id"],
            title=clean_text(card.get("pretty_name")) or r["id"],
            url=f"https://huggingface.co/datasets/{r['id']}",
            date=created,
            description=clean_text(r.get("description")),
            license=", ".join(license_) if isinstance(license_, list) else license_,
            access="gated" if r.get("gated") else "open",
            authors=[r["author"]] if r.get("author") else [],
            tags=[t for t in r.get("tags") or [] if not t.startswith(("region:", "format:", "library:"))],
            extra={"downloads": r.get("downloads"), "likes": r.get("likes")},
        )

    def details(self, dataset):
        if dataset.extra.get("detailed"):
            return dataset
        r = self.http.get_json(f"{self.URL}/{dataset.id}")
        files = [s["rfilename"] for s in r.get("siblings") or []]
        if "README.md" in files and not r.get("gated"):
            readme = self.http.request("GET", f"https://huggingface.co/datasets/{dataset.id}/raw/main/README.md").text
            dataset.description = clean_text(readme) or dataset.description
        dataset.size_bytes = r.get("usedStorage")
        dataset.extra |= {"detailed": True, "files": files[:30]}
        return dataset

    def fetch(self, id):
        return self._convert(self.http.get_json(f"{self.URL}/{id}"))

    def versions(self, dataset):
        commits = self.http.get_json(f"{self.URL}/{dataset.id}/commits/main")
        rows = [{"version": clean_text(c.get("title"))[:80], "date": c["date"][:10]} for c in commits]
        return sorted(rows, key=lambda v: v["date"])

    def files(self, dataset):
        if dataset.access == "gated":
            raise SourceUnavailable("The files need approved access on Hugging Face.")
        rows = self.http.get_json(f"{self.URL}/{dataset.id}/tree/main", recursive="true")
        base = f"https://huggingface.co/datasets/{dataset.id}/resolve/main/"
        return [File(f["path"], f.get("size"), base + quote(f["path"]), f.get("oid")) for f in rows if f["type"] == "file"]

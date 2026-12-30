"""A dataset in a folder on this computer: unpublished data, or a dataset that was already downloaded."""

from __future__ import annotations

import hashlib
from collections import Counter
from datetime import date
from pathlib import Path

from ..files import File, local_path
from ..models import Dataset, clean_text
from .base import Source, SourceUnavailable

DESCRIPTIONS = ("readme", "dataset_description", "description")
MAX_HASHED = 20_000_000_000  # bytes; beyond this, looking for identical files would take minutes


class Local(Source):
    """Not one of the searched sources: it is used only when the user gives a folder."""

    name = "local"

    def search(self, term, since, until, limit):
        return []

    @staticmethod
    def _paths(folder: Path) -> list[Path]:
        # Links are left out: they could lead out of the folder the user gave.
        inside = (p for p in sorted(folder.rglob("*")) if not any(part.startswith(".") for part in p.relative_to(folder).parts))
        return [p for p in inside if p.is_file() and not p.is_symlink()]

    def fetch(self, id):
        folder = Path(id).expanduser().resolve()
        paths = self._paths(folder)
        if not paths:
            raise SourceUnavailable(f"There are no files in {folder}.")
        texts = [p for p in paths if p.parent == folder and p.stem.lower() in DESCRIPTIONS and p.stat().st_size < 1_000_000]
        return Dataset(
            source=self.name,
            id=folder.name,
            title=folder.name,
            url="",
            date=date.fromtimestamp(max(p.stat().st_mtime for p in paths)),
            date_kind="modified",
            description=clean_text(" ".join(p.read_text(encoding="utf-8", errors="replace") for p in texts))[:20000],
            access="folder on this computer",
            size_bytes=sum(p.stat().st_size for p in paths),
            extra={"folder": str(folder)},
        )

    def files(self, dataset):
        folder = Path(dataset.extra["folder"])
        return [File(p.relative_to(folder).as_posix(), p.stat().st_size, p.as_uri()) for p in self._paths(folder)]

    def with_checksums(self, listed):
        files = [f for f in listed if f.checksum is None and f.size]  # what an archive lists has checksums already
        sizes = Counter(f.size for f in files)
        same = [f for f in files if sizes[f.size] > 1]
        if sum(f.size for f in same) <= MAX_HASHED:
            for f in files:
                f.checksum = f"only file of {f.size} bytes"
            for f in same:
                with open(local_path(f.url), "rb") as opened:
                    f.checksum = hashlib.file_digest(opened, "sha256").hexdigest()
        return listed

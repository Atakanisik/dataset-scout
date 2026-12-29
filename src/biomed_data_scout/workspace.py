"""State of the Claude Code flow: each step is a separate command, so intermediate results are kept on disk."""

from __future__ import annotations

import json
import os
import re
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict
from datetime import date
from pathlib import Path

from .literature import Paper
from .models import Dataset, parse_date
from .research import Session
from .scan import ScanResult
from .triage import Evaluation


def slugify(text: str) -> str:
    text = text.lower().replace("i̇", "i").translate(str.maketrans("çğıöşü", "cgiosu"))
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")[:50].strip("-") or "report"


def _dump(d: Dataset) -> dict:
    row = asdict(d)
    row["date"] = d.date.isoformat()
    row["version_date"] = d.version_date.isoformat() if d.version_date else None
    return row


def _load(row: dict) -> Dataset:
    return Dataset(**row | {"date": parse_date(row["date"]), "version_date": parse_date(row["version_date"])})


def _write(path: Path, data: dict) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)


@contextmanager
def locked(folder: Path) -> Iterator[None]:
    """Commands given at the same time wait their turn, or they would overwrite each other's results. The lock goes away when the process ends."""
    folder.mkdir(parents=True, exist_ok=True)
    with open(folder / ".lock", "w") as f:
        if os.name == "nt":
            import msvcrt
            import time

            while True:
                try:
                    msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                    break
                except OSError:
                    time.sleep(0.2)
        else:
            import fcntl

            fcntl.flock(f, fcntl.LOCK_EX)
        yield


def save_session(path: Path, goal: str, s: Session) -> None:
    _write(
        path,
        {
            "goal": goal,
            "today": s.today.isoformat(),
            "recent_months": s.cfg.ask.recent_months,
            "language": s.cfg.language,
            "datasets": [_dump(d) for d in s.catalog.seen.values()],
            "papers": [asdict(p) for p in s.literature.papers.values()],
            "read": sorted(s.read),
            "source_problems": s.source_problems,
            "rejections": s.rejections,
            "kind": s.kind,
            "evidence": s.evidence,
        },
    )


def load_session(path: Path, cfg, catalog, literature, log) -> tuple[str, Session]:
    if not path.exists():
        raise ValueError(f"Session not found: {path.name.removesuffix('.session.json')}. Open one with `start` first.")
    data = json.loads(path.read_text(encoding="utf-8"))
    cfg.ask.recent_months, cfg.language = data["recent_months"], data["language"]
    s = Session(cfg, catalog, literature, parse_date(data["today"]), log)
    catalog.seen = {d.key: d for d in map(_load, data["datasets"])}
    literature.papers = {p["ref"]: Paper(**p) for p in data["papers"]}
    s.read, s.source_problems, s.rejections = set(data["read"]), data["source_problems"], data["rejections"]
    # Sessions opened with an earlier version lack the newer fields.
    s.kind, s.evidence = data.get("kind", s.kind), s.evidence | data.get("evidence", {})
    return data["goal"], s


class Pending:
    """A daily scan that was collected but not yet published."""

    def __init__(self, path: Path, today: date, result: ScanResult, chosen: list[str], language: str):
        self.path, self.today, self.result, self.chosen, self.language = path, today, result, chosen, language

    def save(self) -> None:
        r = self.result
        _write(
            self.path,
            {
                "today": self.today.isoformat(),
                "found": [[_dump(d), cats] for d, cats in r.found],
                "problems": r.problems,
                "labels": r.labels,
                "evaluations": [e.model_dump() for e in r.evaluations.values()],
                "chosen": self.chosen,
                "language": self.language,
            },
        )

    @classmethod
    def load(cls, path: Path) -> Pending:
        if not path.exists():
            raise ValueError("No scan is waiting. Run `collect` first.")
        data = json.loads(path.read_text(encoding="utf-8"))
        evaluations = [Evaluation.model_validate(e) for e in data["evaluations"]]
        result = ScanResult(
            [(_load(d), cats) for d, cats in data["found"]], data["problems"], {e.key: e for e in evaluations}, labels=data["labels"]
        )
        return cls(path, parse_date(data["today"]), result, data["chosen"], data["language"])

    def waiting(self) -> list[Dataset]:
        by_key = {d.key: d for d, _ in self.result.found}
        return [by_key[k] for k in self.chosen if k not in self.result.evaluations]

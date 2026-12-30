"""Downloads the real datasets that the cases are prepared from."""

from __future__ import annotations

import csv
import io
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import yaml

from biomed_data_scout.http import Http

HERE = Path(__file__).parent


def load(chosen: list[str] | None = None) -> list[dict]:
    bases = yaml.safe_load((HERE / "bases.yaml").read_text(encoding="utf-8"))
    if unknown := set(chosen or []) - {b["id"] for b in bases}:
        raise SystemExit(f"Not in bases.yaml: {', '.join(sorted(unknown))}")
    return [b for b in bases if not chosen or b["id"] in chosen]


def rows_of(base: dict, raw: bytes) -> list[dict[str, str]]:
    table = [r for r in csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline="")) if any(r)]
    keep = [i for i, name in enumerate(table[0]) if name.strip()]
    rows = [{table[0][i].strip(): (r[i].strip() if i < len(r) else "") for i in keep} for r in table[1:]]
    for name, (column, pattern) in base.get("derive", {}).items():
        rows = [{name: re.sub(pattern, r"\1", r[column])} | r for r in rows]
    if missing := {base[k] for k in ("person", "record", "label")} - set(rows[0]):
        raise SystemExit(f"{base['id']}: no such column: {', '.join(missing)}. The table has: {', '.join(rows[0])}")
    return rows


def download(base: dict, folder: Path) -> None:
    http, target = Http(), folder / base["id"]
    target.mkdir(parents=True, exist_ok=True)

    def fetch(url: str, path: Path) -> None:
        if not path.exists():
            data, cut = http.read_start(url, 50_000_000)
            if cut or not data:
                raise SystemExit(f"{url} did not arrive completely. Run the command again.")
            path.write_bytes(data)

    fetch(base["url"], target / "table.csv")
    if spec := base.get("files"):
        (target / "files").mkdir(exist_ok=True)
        records = {r[base["record"]] for r in rows_of(base, (target / "table.csv").read_bytes())}
        with ThreadPoolExecutor(8) as pool:
            list(pool.map(lambda x: fetch(spec["url"].format(record=x), target / "files" / f"{x}{spec['suffix']}"), sorted(records)))


def read(base: dict, folder: Path) -> tuple[list[dict[str, str]], dict[str, bytes]]:
    source = folder / base["id"]
    if not (source / "table.csv").exists():
        raise SystemExit(f"{base['id']} is not downloaded. Run `prepare` first.")
    files = {}
    if spec := base.get("files"):
        files = {f"{spec['folder']}/{p.name}": p.read_bytes() for p in sorted((source / "files").iterdir())}
    return rows_of(base, (source / "table.csv").read_bytes()), files

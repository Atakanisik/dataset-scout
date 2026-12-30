"""Looks into a dataset's files without downloading the whole dataset: lists archives, profiles tables, shows text."""

from __future__ import annotations

import ast
import csv
import io
import re
import statistics
import zipfile
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import url2pathname

from .http import Http

MAX_BYTES = 15_000_000
MAX_TEXT = 6000
MAX_COLUMNS = 40
TABLES = (".csv", ".tsv", ".xlsx")
READABLE = (*TABLES, ".txt", ".md", ".json", ".yaml", ".yml", ".hea", ".xml", ".rst", ".log")
# WFDB and similar files are named without an extension.
READABLE_NAMES = {"README", "RECORDS", "ANNOTATORS", "CHANGES", "LICENSE"}
MISSING = {"", "na", "n/a", "nan", "null", "none", "?", "-", "."}
PERSON = re.compile(r"(patient|subject|participant|person|case|pid|animal|donor)", re.I)


@dataclass
class File:
    path: str
    size: int | None = None
    url: str | None = None
    checksum: str | None = None


class RemoteFile(io.RawIOBase):
    """A file on a server, read piece by piece. Lets zipfile open a multi-gigabyte archive by fetching only its index."""

    def __init__(self, http: Http, url: str):
        self.http, self.url, self.position = http, url, 0
        _, self.size = http.read_range(url, 0, 0)

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self.position

    def seek(self, offset: int, whence: int = 0) -> int:
        self.position = {0: 0, 1: self.position, 2: self.size}[whence] + offset
        return self.position

    def readinto(self, buffer) -> int:
        end = min(self.position + len(buffer), self.size)
        if end <= self.position:
            return 0
        data, _ = self.http.read_range(self.url, self.position, end - 1)
        buffer[: len(data)] = data
        self.position += len(data)
        return len(data)


def local_path(url: str) -> Path | None:
    return Path(url2pathname(urlsplit(url).path)) if url.startswith("file:") else None


def _archive(http: Http, file: File) -> zipfile.ZipFile:
    if path := local_path(file.url):
        return zipfile.ZipFile(path)
    return zipfile.ZipFile(io.BufferedReader(RemoteFile(http, file.url), 1 << 20))


def list_archive(http: Http, file: File) -> list[File]:
    with _archive(http, file) as z:
        return [File(f"{file.path}!{i.filename}", i.file_size, checksum=f"{i.CRC:08x}-{i.file_size}") for i in z.infolist() if not i.is_dir()]


def is_readable(path: str) -> bool:
    name = re.split(r"[/!]", path)[-1]
    return name.lower().endswith(READABLE) or name in READABLE_NAMES


def summarize(files: list[File], limit: int = 40) -> dict:
    """Counts by type, plus the readable files that are worth a look, metadata tables first."""
    folders = [f.path for f in files if f.path.endswith("/")]
    files = [f for f in files if not f.path.endswith("/")]
    names = [re.split(r"[/!]", f.path)[-1] for f in files]
    kinds = Counter(n.rpartition(".")[2].lower() if "." in n else "(none)" for n in names)
    same: dict[str, list[str]] = {}
    for f in files:
        if f.checksum and f.size != 0:
            same.setdefault(f.checksum, []).append(f.path)
    copies = [paths for paths in same.values() if len(paths) > 1]
    readable = [f for f in files if is_readable(f.path)]
    # Files near the top describe the dataset; thousands of per-record headers further down do not.
    readable.sort(key=lambda f: (len(re.split(r"[/!]", f.path)), not f.path.lower().endswith(TABLES), f.path))
    archives = [f for f in files if f.path.lower().endswith(".zip")]
    known = [f.size for f in files if f.size]
    return {
        "files": len(files),
        "folders": len(folders),
        "folder_examples": folders[:20],
        "total_bytes": sum(known) or None,
        "by_type": dict(kinds.most_common(15)),
        "identical_files": {"groups": len(copies), "surplus": sum(len(c) - 1 for c in copies), "examples": [c[:3] for c in copies[:4]]}
        if same
        else None,
        "empty_files": sum(f.size == 0 for f in files),
        "readable": [{"path": f.path, "bytes": f.size} for f in readable[:limit]],
        "zip_archives": [{"path": f.path, "bytes": f.size} for f in archives[:20]],
        "other_examples": [f.path for f in files if f not in readable and f not in archives][:15],
    }


def read(http: Http, files: list[File], path: str) -> tuple[bytes, bool]:
    """Returns (content, whether it was cut). "archive.zip!inner/file.csv" reads from inside an archive."""
    if path.lower().endswith(".zip"):
        raise ValueError(f"{path} is an archive. List it with `files --inside {path}`, then read {path}!name.")
    if not is_readable(path):
        raise ValueError(f"{path} is not a text file or table. Readable: {', '.join(READABLE)}")
    outer, _, inner = path.partition("!")
    file = next((f for f in files if f.path == outer), None)
    if file is None or not file.url:
        raise ValueError(f"No such file: {outer}. See `files` for the names.")
    if inner:
        with _archive(http, file) as z:
            if inner not in z.namelist():
                raise ValueError(f"{outer} contains no {inner}. See `files --inside {outer}`.")
            with z.open(inner) as f:
                data = f.read(MAX_BYTES + 1)
    elif local := local_path(file.url):
        with open(local, "rb") as f:
            data = f.read(MAX_BYTES + 1)
    else:
        return http.read_start(file.url, MAX_BYTES)
    return data[:MAX_BYTES], len(data) > MAX_BYTES


def describe(path: str, data: bytes, cut: bool) -> dict:
    if path.lower().endswith(TABLES):
        return {"path": path} | profile(_rows(path, data, cut)) | ({"note": f"Only the first {len(data):,} bytes were read; counts cover that part."} if cut else {})
    text = _decode(data)
    return {"path": path, "lines": text.count("\n") + 1, "cut": cut or len(text) > MAX_TEXT, "text": text[:MAX_TEXT]}


def _decode(data: bytes) -> str:
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("latin-1")


def _rows(path: str, data: bytes, cut: bool) -> list[list[str]]:
    if path.lower().endswith(".xlsx"):
        if cut:
            raise ValueError(f"{path} is too large to read.")
        import openpyxl

        with zipfile.ZipFile(io.BytesIO(data)) as z:  # a small file can unpack to gigabytes
            if sum(i.file_size for i in z.infolist()) > 20 * MAX_BYTES:
                raise ValueError(f"{path} is too large to read.")
        sheet = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True).worksheets[0]
        rows = [["" if v is None else str(v) for v in row] for row in sheet.iter_rows(values_only=True)]
        return [r for r in rows if any(r)]
    text = _decode(data)
    if cut:
        text = text.rpartition("\n")[0]
    first = text.split("\n", 1)[0]
    delimiter = "\t" if path.lower().endswith(".tsv") else max(",;\t|", key=first.count)
    csv.field_size_limit(MAX_BYTES)
    return [r for r in csv.reader(io.StringIO(text, newline=""), delimiter=delimiter) if any(r)]


def _number(value: str) -> float | None:
    try:
        return float(value)
    except ValueError:
        return None


def table(path: str, data: bytes, cut: bool) -> list[dict[str, str]]:
    if not path.lower().endswith(TABLES):
        raise ValueError(f"{path} is not a table.")
    rows = _rows(path, data, cut)
    return [dict(zip(rows[0], (v.strip() for v in r))) for r in rows[1:]] if rows else []


def join(rows: list[dict], other: list[dict]) -> list[dict]:
    """Adds the columns of `other`, matched on the first column name that both have and that is unique in `other`."""
    for name in rows[0] if rows and other else []:
        index = {r.get(name): r for r in other}
        if name in other[0] and len(index) == len(other):
            return [index.get(r.get(name), {}) | r for r in rows]
    raise ValueError("The two tables share no column that identifies the rows of the second one.")


def _column(rows: list[dict], name: str) -> str:
    if rows and name not in rows[0]:
        raise ValueError(f"No column {name!r}. Columns: {', '.join(rows[0])}")
    return name


def _labels(cell: str) -> list[str]:
    """One cell may hold several labels: "{'AFIB': 100, 'PVC': 0}", "['a', 'b']" or "a;b"."""
    if cell.lower() in MISSING:
        return ["(missing)"]
    if cell[0] in "{[(":
        try:
            value = ast.literal_eval(cell)
        except (ValueError, SyntaxError, MemoryError, RecursionError):
            return [cell]
        if isinstance(value, (dict, list, tuple, set)):
            return [str(v) for v in value] or ["(none)"]
    return [v.strip() for v in re.split(r"[;|]", cell) if v.strip()] or [cell]


def count(rows: list[dict], column: str, by: str | None = None, person: str | None = None) -> dict:
    """Rows per label, split by another column, and how many different people each label comes from."""
    for name in filter(None, (column, by, person)):
        _column(rows, name)
    total, split, people = Counter(), {}, {}
    for r in rows:
        for label in set(_labels(r[column])):
            total[label] += 1
            if by:
                split.setdefault(label, Counter())[r.get(by, "")] += 1
            if person:
                people.setdefault(label, set()).add(r.get(person, ""))
    out = []
    for label, n in total.most_common(80):
        row = {"label": label[:80], "rows": n}
        if person:
            row["people"] = len(people[label])
        if by:
            row["by"] = dict(sorted(split[label].items())[:30])
        out.append(row)
    return {"count": column, "by": by, "person": person, "labels": len(total), "counts": out}


def overlap(rows: list[dict], person: str, split: str) -> dict:
    """Whether the same person appears on both sides of a ready-made split."""
    _column(rows, person), _column(rows, split)
    parts: dict[str, set] = {}
    for r in rows:
        if r.get(person, "").lower() not in MISSING:
            parts.setdefault(r[person], set()).add(r.get(split, ""))
    shared = [p for p, v in parts.items() if len(v) > 1]
    return {"person": person, "split": split, "people": len(parts), "parts": len(set().union(*parts.values())) if parts else 0, "in_several_parts": len(shared), "examples": shared[:5]}


def profile(rows: list[list[str]]) -> dict:
    """What can be measured from a table: size, duplicates, missing values, distributions and rows per person."""
    if len(rows) < 2:
        return {"rows": 0, "columns": rows[0] if rows else []}
    header, body = [h.strip() or f"column {i + 1}" for i, h in enumerate(rows[0])], rows[1:]
    out = {
        "rows": len(body),
        "columns": len(header),
        "duplicate_rows": len(body) - len({tuple(r) for r in body}),
        "malformed_rows": sum(len(r) != len(header) for r in body),
        "column_profiles": [],
    }
    people = []
    for i, name in enumerate(header[:MAX_COLUMNS]):
        values = [r[i].strip() if i < len(r) else "" for r in body]
        present = [v for v in values if v.lower() not in MISSING]
        counts = Counter(present)
        column = {"name": name, "missing_percent": round(100 * (1 - len(present) / len(body)), 1), "distinct": len(counts)}
        numbers = [n for n in map(_number, present) if n is not None and n == n]
        if 0 < len(counts) <= 12:
            column["counts"] = dict(counts.most_common())
        elif present and len(numbers) == len(present):
            column |= {"min": min(numbers), "median": statistics.median(numbers), "max": max(numbers)}
        elif present:
            column["examples"] = [v[:60] for v in list(counts)[:3]]
        if PERSON.search(name) and len(counts) > 12:
            people.append({"column": name, "distinct": len(counts), "max_rows_per_value": max(counts.values()), "values_with_several_rows": sum(n > 1 for n in counts.values())})
        out["column_profiles"].append(column)
    if people:
        out["rows_per_person"] = people
    if len(header) > MAX_COLUMNS:
        out["more_columns"] = header[MAX_COLUMNS : MAX_COLUMNS + 60]
    return out

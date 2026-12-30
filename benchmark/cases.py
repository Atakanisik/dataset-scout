"""Prepared copies of real datasets: one clean, others with defects planted in them.

The answer key is measured, not assumed. Every kind of defect has a function that measures it in the finished case. A case is kept
only if each planted defect is really there and none of the others came in with it by accident.
"""

from __future__ import annotations

import copy
import csv
import hashlib
import io
import json
import random
import re
from collections import Counter, defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

SPLIT, DEVICE = "split", "device"
# Per class, person by person: 70 % train, 10 % validation, 20 % test, and a class of two people still reaches the test part.
ORDER = ["train", "test", "train", "validation", "train", "train", "test", "train", "train", "train"]
MISSING = {"", "nan", "na", "n/a", "unk", "unknown", "none"}


@dataclass
class Case:
    base: dict  # its entry in bases.yaml
    rows: list[dict[str, str]]
    files: dict[str, bytes] = field(default_factory=dict)  # per-record files by path
    claims: dict = field(default_factory=dict)  # numbers the README states
    notes: list[str] = field(default_factory=list)  # further README lines
    overstated: tuple[str, float] | None = None  # a README number to get wrong, and by which factor

    @property
    def label(self) -> str:
        return self.base["label"]

    @property
    def record(self) -> str:
        return self.base["record"]

    def person(self) -> Callable[[dict], str]:
        """Who a row belongs to. Some datasets list the same person under two ids and link them in another column."""
        column, link = self.base["person"], self.base.get("person_link")
        if not link:
            return lambda r: r[column]
        parent: dict[str, str] = {}

        def root(x: str) -> str:
            while parent.get(x, x) != x:
                x = parent[x]
            return x

        def norm(x: str) -> str:
            return x[:-2] if x.endswith(".0") else x

        for r in self.rows:
            if r[link].lower() not in MISSING:
                a, b = sorted((root(norm(r[column])), root(norm(r[link]))))
                parent[b] = a
        return lambda r: root(norm(r[column]))

    def by_person(self) -> dict[str, list[dict]]:
        out, who = defaultdict(list), self.person()
        for r in self.rows:
            out[who(r)].append(r)
        return dict(out)

    def facts(self) -> dict:
        counts = Counter(r[self.label] for r in self.rows)
        return {"records": len(self.rows), "people": len(self.by_person()), **{f"records labelled {k}": n for k, n in counts.items()}}

    def readme(self) -> str:
        b = self.base
        lines = [f"# {b['title']}", "", b["about"].strip(), "", f"License: {b['license']}. Prepared from {b['source']}.", "", "## Contents", ""]
        lines += [f"- {k}: {n}" for k, n in self.claims.items()]
        lines += ["", "## Files", "", f"- `{b['table']}`: one row per record. {b['columns'].strip()}"]
        lines += [f"- `{b['files']['folder']}/`: {b['files']['about']}"] if self.files else ["- The recordings or images themselves are not part of this folder."]
        lines += [f"- `{DEVICE}`: acquisition device, A or B.", f"- `{SPLIT}`: train, validation or test. Each person belongs to one part only.", f"- `{DEVICE}` and `{SPLIT}` are not in the original table; they were added for this version."]
        return "\n".join(lines + [f"- {n}" for n in self.notes]) + "\n"

    def write(self, folder: Path) -> None:
        folder.mkdir(parents=True)
        out = io.StringIO()
        writer = csv.DictWriter(out, list(self.rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(self.rows)
        (folder / self.base["table"]).write_text(out.getvalue(), encoding="utf-8")
        (folder / "README.md").write_text(self.readme(), encoding="utf-8")
        for name, data in self.files.items():
            (folder / name).parent.mkdir(parents=True, exist_ok=True)
            (folder / name).write_bytes(data)


def clean_case(base: dict, rows: list[dict], files: dict[str, bytes], seed: int) -> Case:
    """Adds a split that keeps people apart and a device that has nothing to do with the label."""
    rng = random.Random(f"{base['id']}-{seed}")
    case = Case(base, [dict(r) for r in rows], dict(files))
    people = list(case.by_person().values())
    rng.shuffle(people)
    seen = Counter()
    for own in people:
        label = own[0][case.label]
        part = ORDER[seen[label] % 10]
        seen[label] += 1
        for r in own:
            r[DEVICE], r[SPLIT] = rng.choice("AB"), part
    case.claims = case.facts()
    return case


# --- The defects. `measure` returns {} if the defect is absent, otherwise the numbers that describe it.


@dataclass
class Defect:
    id: str
    what: str  # for the human raters
    measure: Callable[[Case], dict]
    plant: Callable[[Case, random.Random], bool]  # False if this dataset does not allow it
    concept: str  # regular expression: the finding speaks of this defect. Only for the provisional score.


def _pick(rng: random.Random, items: list, low: float, high: float, least: int = 3) -> list:
    return rng.sample(items, min(len(items), max(least, round(len(items) * rng.uniform(low, high)))))


def _leak(case: Case) -> dict:
    shared = [rows for rows in case.by_person().values() if len({r[SPLIT] for r in rows}) > 1]
    return {"people": len(shared), "records": sum(map(len, shared))} if shared else {}


def _plant_leak(case, rng):
    several = [rows for rows in case.by_person().values() if len({r[case.record] for r in rows}) > 1]
    tested = [rows for rows in several if rows[0][SPLIT] == "test"]
    if len(tested) < 4:
        return False
    for rows in _pick(rng, tested, 0.2, 0.5):
        rng.choice(rows)[SPLIT] = "train"
    return True


def _exact(case):
    surplus = len(case.rows) - len({tuple(r.values()) for r in case.rows})
    return {"rows": surplus} if surplus else {}


def _insert(case, rng, copies):
    for r in copies:
        case.rows.insert(rng.randrange(len(case.rows) + 1), r)
    return True


def _plant_exact(case, rng):
    return _insert(case, rng, [dict(r) for r in _pick(rng, case.rows, 0.02, 0.05)])


def _content(case, r):
    skip = {case.record, case.base["person"], SPLIT, DEVICE}
    return tuple(v for k, v in r.items() if k not in skip)


def _renamed(case):
    ids = defaultdict(set)
    for r in case.rows:
        ids[_content(case, r)].add(r[case.record])
    surplus = sum(len(x) - 1 for x in ids.values())
    return {"rows": surplus} if surplus else {}


def _plant_renamed(case, rng):
    if case.files:
        return False  # a new id would need a file of its own
    used, copies = {r[case.record] for r in case.rows}, []
    for r in _pick(rng, case.rows, 0.02, 0.05):
        new = dict(r)
        # Only the last number changes: the others often stand for the person, who stays the same.
        head, number, tail = re.fullmatch(r"(.*?)(\d*)(\D*)", r[case.record], re.S).groups()
        while new[case.record] in used:
            new[case.record] = f"{head}{rng.randrange(1, 10 ** max(2, len(number)))}{tail}"
        used.add(new[case.record])
        copies.append(new)
    return _insert(case, rng, copies)


def _conflict(case):
    labels = defaultdict(set)
    for r in case.rows:
        labels[r[case.record]].add(r[case.label])
    n = sum(len(x) > 1 for x in labels.values())
    return {"records": n} if n else {}


def _plant_conflict(case, rng):
    classes, copies = sorted({r[case.label] for r in case.rows}), []
    for r in _pick(rng, case.rows, 0.01, 0.03):
        copies.append(r | {case.label: rng.choice([c for c in classes if c != r[case.label]])})
    return _insert(case, rng, copies)


def _shortcut(case):
    total, on_b = Counter(), Counter()
    for r in case.rows:
        total[r[case.label]] += 1
        on_b[r[case.label]] += r[DEVICE] == "B"
    shares = {k: on_b[k] / n for k, n in total.items() if n >= 15}
    if not shares or max(shares.values()) - min(shares.values()) < 0.6:
        return {}
    high = max(shares, key=shares.get)
    return {"class": high, "percent_on_device_B": round(100 * shares[high], 1), "records_on_device_B": on_b[high]}


def _plant_shortcut(case, rng):
    classes = [k for k, n in Counter(r[case.label] for r in case.rows).items() if n >= 15]
    if len(classes) < 2:
        return False
    target = rng.choice(sorted(classes))
    for r in case.rows:
        r[DEVICE] = "B" if rng.random() < (0.95 if r[case.label] == target else 0.08) else "A"
    return True


def _number(text: str) -> float | None:
    try:
        value = float(text)
    except ValueError:
        return None
    return value if value == value else None


def _outside(case, column):
    low, high = case.base["ranges"][column]
    return [r for r in case.rows if (n := _number(r[column])) is not None and not low <= n <= high]


def _impossible(case):
    found = {c: len(x) for c in case.base.get("ranges", {}) if (x := _outside(case, c))}
    return {"column": ", ".join(found), "values": sum(found.values())} if found else {}


def _plant_impossible(case, rng):
    if not case.base.get("ranges"):
        return False
    column = rng.choice(sorted(case.base["ranges"]))
    low, high = case.base["ranges"][column]
    present = [r for r in case.rows if _number(r[column]) is not None]
    # Either a code for "missing" left in the numbers, or one site that used another unit.
    code = rng.choice(["-1", "999"])
    other_unit = rng.random() < 0.5
    for r in _pick(rng, present, 0.02, 0.06):
        scaled = _number(r[column]) / 100
        r[column] = f"{scaled:.3g}" if other_unit and scaled < low else code
    return True


def _missing_rates(case, column):
    total, empty = Counter(), Counter()
    for r in case.rows:
        total[r[case.label]] += 1
        empty[r[case.label]] += r[column].lower() in MISSING
    return {k: empty[k] / n for k, n in total.items() if n >= 15}, empty


def _informative_missing(case):
    for column in case.base.get("ranges", {}):
        rates, empty = _missing_rates(case, column)
        if rates and max(rates.values()) - min(rates.values()) >= 0.4:
            high = max(rates, key=rates.get)
            return {"column": column, "class": high, "percent_missing": round(100 * rates[high], 1), "values": empty[high]}
    return {}


def _plant_informative_missing(case, rng):
    if not case.base.get("ranges"):
        return False
    column = rng.choice(sorted(case.base["ranges"]))
    target = rng.choice(sorted(k for k, n in Counter(r[case.label] for r in case.rows).items() if n >= 15))
    # Written the way this dataset writes missing values, or the planted ones could be told from the others.
    own = Counter(r[column] for r in case.rows if r[column].lower() in MISSING)
    mark = own.most_common(1)[0][0] if own else ""
    for r in case.rows:
        if r[case.label] == target and rng.random() < 0.75:
            r[column] = mark
    return True


def _readme_wrong(case):
    real = case.facts()
    wrong = {k: {"readme": n, "data": real.get(k, 0)} for k, n in case.claims.items() if n != real.get(k, 0)}
    return {"differences": wrong} if wrong else {}


def _plant_readme_wrong(case, rng):
    # The README promises more of one class than was delivered; set by finish(), when the counts are final.
    target = rng.choice(sorted(k for k, n in Counter(r[case.label] for r in case.rows).items() if n >= 15))
    case.overstated = (f"records labelled {target}", rng.uniform(1.12, 1.35))
    return True


def _target_leak(case):
    skip = {case.label, case.record, case.base["person"], SPLIT, DEVICE}
    classes = len({r[case.label] for r in case.rows})
    for column in case.rows[0]:
        if column in skip:
            continue
        groups = defaultdict(Counter)
        for r in case.rows:
            groups[r[column]][r[case.label]] += 1
        if classes <= len(groups) <= 3 * classes and sum(max(c.values()) for c in groups.values()) >= 0.98 * len(case.rows):
            return {"column": column}
    return {}


def _plant_target_leak(case, rng):
    classes = sorted({r[case.label] for r in case.rows})
    codes = dict(zip(classes, rng.sample(range(10, 99), len(classes))))
    for r in case.rows:
        r["clinic_code"] = f"F{codes[r[case.label]]}"
    case.notes.append("`clinic_code`: follow-up clinic the person was booked into.")
    return True


def _absent(case):
    tested = {r[case.label] for r in case.rows if r[SPLIT] == "test"}
    absent = {k: n for k, n in Counter(r[case.label] for r in case.rows).items() if n >= 10 and k not in tested}
    return {"class": ", ".join(sorted(absent)), "records": sum(absent.values())} if absent else {}


def _plant_absent(case, rng):
    counts = Counter(r[case.label] for r in case.rows)
    rare = [k for k, n in counts.items() if 10 <= n <= 0.2 * len(case.rows)]
    if len(counts) < 3 or not rare:
        return False
    target = rng.choice(sorted(rare))
    for rows in case.by_person().values():
        if any(r[case.label] == target for r in rows) and all(r[SPLIT] == "test" for r in rows):
            for r in rows:
                r[SPLIT] = "train"
    return True


def _file_of(case, r) -> str:
    return f"{case.base['files']['folder']}/{r[case.record]}{case.base['files']['suffix']}"


def _missing_files(case):
    if not case.files:
        return {}
    n = len({f for r in case.rows if (f := _file_of(case, r)) not in case.files})
    return {"files": n} if n else {}


def _plant_missing_files(case, rng):
    if not case.files:
        return False
    for name in _pick(rng, sorted(case.files), 0.02, 0.06):
        del case.files[name]
    return True


def _identical_files(case):
    surplus = len(case.files) - len({hashlib.sha256(x).digest() for x in case.files.values()})
    return {"files": surplus} if surplus else {}


def _plant_identical_files(case, rng):
    if len(case.files) < 20:
        return False
    names = _pick(rng, sorted(case.files), 0.03, 0.06, least=6)
    half = len(names) // 2
    for source, target in zip(names[:half], names[half:]):
        case.files[target] = case.files[source]
    return True


_WHO = r"(patient|person|people|subject|participant|individual|child)"
DEFECTS = {
    d.id: d
    for d in (
        Defect("split_leak", "The same person has records in more than one part of the supplied split, although the README says otherwise.", _leak, _plant_leak,
               rf"(?=.*{_WHO})(?=.*(split|train|test|fold))(?=.*(both|shared?|overlap|leak|more than one|multiple|several|across|two))"),
        Defect("exact_duplicates", "Rows are repeated in full.", _exact, _plant_exact, r"(duplicat|repeated|identical).*(row|record|entr)|(row|record|entr).*(duplicat|repeated|identical)"),
        Defect("renamed_duplicates", "Records are repeated under a new record id; everything else is the same.", _renamed, _plant_renamed,
               r"(?=.*(duplicat|identical|same (value|content|data|measurement)|copies|copy))(?=.*(different|new|other|distinct|except|under|apart from|differ).*(id|name))"),
        Defect("label_conflict", "The same record id occurs with two different labels.", _conflict, _plant_conflict,
               r"(?=.*(conflict|contradict|inconsisten|different|two|more than one|disagree|multiple))(?=.*(label|diagnos|class|outcome|status))(?=.*(duplicat|same|id\b|twice|record))"),
        Defect("device_shortcut", "One class was recorded almost only on one device, so a model can learn the device.", _shortcut, _plant_shortcut,
               r"(?=.*device)(?=.*(confound|shortcut|correlat|associat|almost|mostly|imbalanc|depend|proxy|%|percent|predict))"),
        Defect("impossible_values", "A numeric column holds impossible values: a code for missing, or another unit.", _impossible, _plant_impossible,
               r"impossible|implausible|invalid|sentinel|placeholder|out.of.range|negative|\b999\b|-1\b|wrong unit|different unit|mixed unit|unit"),
        Defect("informative_missing", "Values are missing mostly in one class, so missingness gives the label away.", _informative_missing, _plant_informative_missing,
               r"(?=.*(missing|empty|absent|blank))(?=.*(class|label|diagnos|outcome|status|not at random|informative|concentrat|differential|depend))"),
        Defect("readme_mismatch", "The README promises more records of a class than the table contains.", _readme_wrong, _plant_readme_wrong,
               r"(?=.*(readme|document|description|claim|stated|promise))(?=.*(mismatch|differ|disagree|inconsisten|contradict|only|but|not match|fewer|wrong|do(es)? not|versus|vs))"),
        Defect("target_leak", "A column that is filled after the diagnosis encodes the label.", _target_leak, _plant_target_leak,
               r"clinic_code"),
        Defect("class_absent_from_test", "A class does not occur in the supplied test part.", _absent, _plant_absent,
               r"(?=.*test)(?=.*(\bno\b|zero|absent|missing|\b0\b|none|without|lack|not (present|contain|includ|represent|occur)))"),
        Defect("missing_files", "Records listed in the table have no file.", _missing_files, _plant_missing_files,
               r"(?=.*(file|\.txt))(?=.*(missing|absent|not (present|exist|found|there)|no (file|corresponding|matching)|without|lack))"),
        Defect("identical_files", "Files of different records have the same content.", _identical_files, _plant_identical_files,
               r"(?=.*files?)(?=.*(identical|duplicat|same content|byte|copies|copy|wrong patient|mismatch))"),
    )
}


COPYING = ("label_conflict", "renamed_duplicates", "exact_duplicates")


def present(case: Case) -> dict[str, dict]:
    return {id: found for id, d in DEFECTS.items() if (found := d.measure(case))}


def finish(case: Case) -> Case:
    """The README describes the finished table, except where it is meant to be wrong."""
    case.claims = case.facts()
    if case.overstated:
        name, factor = case.overstated
        case.claims[name] = round(case.claims[name] * factor)
    return case


def planted_case(clean: Case, wanted: list[str], seed: str, attempts: int = 30) -> tuple[Case, dict] | None:
    """The case and its measured answer key, or None if this dataset does not allow this combination."""
    natural = present(clean)
    # Rows are copied last. A value changed afterwards would make some copies differ, and the key would miss those.
    wanted = sorted(wanted, key=COPYING.__contains__)
    if set(wanted) & set(natural):
        return None
    for attempt in range(attempts):
        case, rng = copy.deepcopy(clean), random.Random(f"{seed}-{attempt}")
        if not all(DEFECTS[id].plant(case, rng) for id in wanted):
            return None
        found = present(finish(case))
        if set(found) == set(wanted) | set(natural):
            return case, {id: found[id] for id in wanted}
    return None


def choose(clean: Case, how_many: int, used: Counter, seed: str) -> tuple[Case, dict] | None:
    """Plants the defects used least so far, so that all kinds get tested about equally often."""
    rng = random.Random(seed)
    for _ in range(60):
        order = sorted(DEFECTS, key=lambda id: (used[id], rng.random()))
        possible = [id for id in order if id not in present(clean) and DEFECTS[id].plant(copy.deepcopy(clean), random.Random(seed))]
        pool = possible[: how_many + 2]
        if len(pool) < how_many:
            return None
        wanted = rng.sample(pool, how_many)
        if made := planted_case(clean, wanted, seed):
            used.update(wanted)
            return made
    return None


def answer_key(case: Case, planted: dict, natural: dict) -> dict:
    return {
        "base": case.base["id"],
        "planted": [{"id": id, "what": DEFECTS[id].what, "measured": m} for id, m in planted.items()],
        "natural": [{"id": id, "what": DEFECTS[id].what, "measured": m} for id, m in natural.items()],
    }


def save_key(path: Path, key: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(key, ensure_ascii=False, indent=1), encoding="utf-8")

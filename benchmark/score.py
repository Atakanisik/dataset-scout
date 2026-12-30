"""Compares the reported problems with the answer keys.

The score that counts comes from two human raters who do not see which system wrote an answer. Until they are done there is only a
provisional score from keyword and number matching; it is for finding faults in the benchmark, not for publication.
"""

from __future__ import annotations

import csv
import random
import re
from collections import defaultdict
from pathlib import Path

from cases import DEFECTS

RATINGS = {"yes": 1.0, "partly": 0.5, "no": 0.0}


def numbers(text: str) -> set[float]:
    return {float(n.replace(",", "")) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text)}


def _values(measured) -> list[float]:
    if isinstance(measured, dict):
        return [n for v in measured.values() for n in _values(v)]
    return [float(measured)] if isinstance(measured, (int, float)) else []


def guess(defect: dict, answer: list[dict]) -> tuple[float, int | None]:
    """(1 the defect with a right number, 0.5 only its kind, 0 nothing; which finding)."""
    best: tuple[float, int | None] = (0.0, None)
    right = _values(defect["measured"])
    for i, finding in enumerate(answer):
        text = " ".join(finding.values())
        if not re.search(DEFECTS[defect["id"]].concept, text, re.I | re.S):
            continue
        # Percentages are often rounded, counts are not.
        exact = any(abs(a - b) <= (0.6 if b % 1 else 0) for a in numbers(text) for b in right) or not right
        if (score := 1.0 if exact else 0.5) > best[0]:
            best = score, i
    return best


def write_sheets(results: list[dict], keys: dict[str, dict], folder: Path, seed: int) -> None:
    """Two tables per rater, in random order and without the name of the system."""
    if any(folder.glob("rater-*.csv")):
        raise SystemExit(f"There are rating sheets in {folder} already. Move them away first; they are not overwritten.")
    folder.mkdir(parents=True, exist_ok=True)
    found, claims = [], []
    for r in (r for r in results if r["answer"] is not None):
        key = keys[r["case"]]
        listed = "\n".join(f"[{i + 1}] {x['problem']} | {x['where']} | {x['evidence']}" for i, x in enumerate(r["answer"])) or "(no problems reported)"
        for d in key["planted"]:
            found.append({"run": r["id"], "defect": d["id"], "what_was_planted": d["what"], "measured": str(d["measured"]), "reported": listed, "found (yes/partly/no)": ""})
        planted = "; ".join(f"{d['id']}: {d['measured']}" for d in key["planted"] + key["natural"]) or "none"
        for i, x in enumerate(r["answer"]):
            claims.append({"run": r["id"], "case": r["case"], "number": i + 1, **x, "known_defects": planted, "true (yes/partly/no)": ""})
    for rater in (1, 2):
        rng = random.Random(seed + rater)
        for name, rows in (("found", found), ("claims", claims)):
            if rows:
                with open(folder / f"rater-{rater}-{name}.csv", "w", newline="", encoding="utf-8-sig") as f:
                    writer = csv.DictWriter(f, list(rows[0]))
                    writer.writeheader()
                    writer.writerows(rng.sample(rows, len(rows)))


def read_sheets(folder: Path, name: str, column: str) -> list[dict[tuple[str, str], float]]:
    """One table of ratings for each rater who has filled in every row."""
    out = []
    for path in sorted(folder.glob(f"rater-*-{name}.csv")):
        with open(path, newline="", encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
        given = [r[column].strip().lower() for r in rows]
        if wrong := {g for g in given if g and g not in RATINGS}:
            raise SystemExit(f"{path.name}: use yes, partly or no, not {', '.join(sorted(wrong))}.")
        if rows and all(given):
            out.append({(r["run"], r.get("defect") or r["number"]): RATINGS[g] for r, g in zip(rows, given)})
    return out


def kappa(a: dict, b: dict) -> float | None:
    """Cohen's kappa with linear weights: agreement of the raters beyond chance."""
    pairs = [(a[k], b[k]) for k in a if k in b]
    if not pairs:
        return None
    off = sum(abs(x - y) for x, y in pairs) / len(pairs)
    chance = sum(abs(x - y) for x, _ in pairs for _, y in pairs) / len(pairs) ** 2
    return 1 - off / chance if chance else None


def interval(by_base: dict[str, list[float]], seed: int, draws: int = 5000) -> tuple[float, float] | None:
    """95 % bootstrap interval. Whole datasets are drawn, because cases of one dataset resemble each other."""
    groups = [v for v in by_base.values() if v]
    if len(groups) < 3:
        return None
    rng, means = random.Random(seed), []
    for _ in range(draws):
        values = [x for g in rng.choices(groups, k=len(groups)) for x in g]
        means.append(sum(values) / len(values))
    means.sort()
    return means[int(0.025 * draws)], means[int(0.975 * draws) - 1]


def _mean(values: list[float]) -> float | None:
    return sum(values) / len(values) if values else None


def _show(value: float | None, limits: tuple[float, float] | None = None) -> str:
    if value is None:
        return "-"
    return f"{100 * value:.0f} %" + (f" ({100 * limits[0]:.0f} to {100 * limits[1]:.0f})" if limits else "")


def score(results: list[dict], keys: dict[str, dict], sheets: Path, seed: int) -> str:
    raters = read_sheets(sheets, "found", "found (yes/partly/no)")
    truths = read_sheets(sheets, "claims", "true (yes/partly/no)")
    systems = sorted({r["system"] for r in results})
    points: dict[str, dict[tuple, float]] = defaultdict(dict)  # system -> (base, case, repeat, defect) -> 0..1
    claims: dict[str, list[float]] = defaultdict(list)
    for r in results:
        for d in keys[r["case"]]["planted"]:
            if len(raters) >= 2:
                value = _mean([x.get((r["id"], d["id"]), 0.0) for x in raters])
            else:
                value = guess(d, r["answer"] or [])[0]
            points[r["system"]][r["base"], r["case"], r["repeat"], d["id"]] = value  # a run without an answer found nothing
        for i in range(len(r["answer"] or [])):
            if given := [x[r["id"], str(i + 1)] for x in truths if (r["id"], str(i + 1)) in x]:
                claims[r["system"]].append(_mean(given))

    lines = ["# Result", ""]
    if len(raters) >= 2:
        k = kappa(*raters[:2])
        lines += [f"Rated by {len(raters)} people. Agreement on what was found (weighted kappa): {'not defined' if k is None else f'{k:.2f}'}.", ""]
    else:
        lines += ["**Provisional: keyword and number matching, not yet rated by two people. Not for publication.**", ""]
    lines += ["| System | Runs | No answer | Defects found (95 % interval) | Problems reported per clean case | Reported problems that are true | Median minutes | Mean USD |", "|---|---|---|---|---|---|---|---|"]
    for system in systems:
        own = [r for r in results if r["system"] == system]
        grouped = defaultdict(list)
        for (base, *_), value in points[system].items():
            grouped[base].append(value)
        clean = [len(r["answer"]) for r in own if r["answer"] is not None and not keys[r["case"]]["planted"]]
        minutes, cost = sorted(r["minutes"] for r in own if r["minutes"]), [r["usd"] for r in own if r["usd"]]
        per_clean = _mean(clean)
        lines.append(
            f"| {system} | {len(own)} | {sum(r['answer'] is None for r in own)} | {_show(_mean(list(points[system].values())), interval(grouped, seed))} | "
            f"{'-' if per_clean is None else f'{per_clean:.1f}'} | {_show(_mean(claims[system]))} | {minutes[len(minutes) // 2] if minutes else '-'} | "
            f"{f'{_mean(cost):.2f}' if cost else '-'} |"
        )
    lines += ["", "A defect counts 1 if found with the right extent, 0.5 if only its kind was named. Intervals need three datasets or more.", ""]

    for a, b in [(a, b) for i, a in enumerate(systems) for b in systems[i + 1 :]]:
        both = points[a].keys() & points[b].keys()
        grouped = defaultdict(list)
        for k in both:
            grouped[k[0]].append(points[a][k] - points[b][k])
        difference, limits = _mean([x for v in grouped.values() for x in v]), interval(grouped, seed)
        if difference is not None:
            text = f"{100 * difference:+.0f} points" + (f" (95 % interval {100 * limits[0]:+.0f} to {100 * limits[1]:+.0f})" if limits else "")
            lines += [f"**{a} minus {b}**, same defects, n = {len(both)}: {text}", ""]

    lines += ["## By defect", "", "| Defect | " + " | ".join(systems) + " |", "|---" * (len(systems) + 1) + "|"]
    for id in DEFECTS:
        cells = [[v for k, v in points[s].items() if k[3] == id] for s in systems]
        if any(cells):
            lines.append(f"| {id} | " + " | ".join(f"{_show(_mean(c))} (n = {len(c)})" if c else "-" for c in cells) + " |")

    lines += ["", "## Runs to look at", ""]
    odd = [f"- `{r['id']}` ({r['system']}, {r['case']}): {why}" for r in results for why in _oddities(r)]
    return "\n".join(lines + (odd or ["- none"])) + "\n"


def _oddities(r: dict) -> list[str]:
    out = [r["error"]] if r["error"] else []
    if r["looked_at_key"]:
        out.append("**touched the answer keys; exclude it**")
    if r["looked_at_original"]:
        out.append(f"asked for the original data files ({len(r['looked_at_original'])} times); exclude it if it compared the copy with them")
    if r.get("used_shared_folder"):
        out.append(f"used the system's temporary folder ({len(r['used_shared_folder'])} times); check that it did not read files of another run")
    return out

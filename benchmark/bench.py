"""Tests how well /check-usability finds defects that were planted in real datasets. See README.md in this folder.

    python3 benchmark/bench.py prepare | make | plan | run | sheets | score
"""

from __future__ import annotations

import argparse
import json
import os
import random
import subprocess
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]


def _use_own_packages() -> None:
    """Runs with the packages that scout.py installs."""
    import scout

    try:
        import biomed_data_scout, yaml  # noqa: F401, E401
    except ImportError:
        if not scout.PYTHON.exists():
            subprocess.run([sys.executable, HERE.parent / "scout.py", "--help"], check=True, stdout=subprocess.DEVNULL)
        raise SystemExit(subprocess.run([scout.PYTHON, __file__, *sys.argv[1:]], env=os.environ | {"PYTHONUTF8": "1"}).returncode) from None


def cmd_prepare(args, plan) -> None:
    import bases

    chosen = bases.load(plan["bases"])
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda b: bases.download(b, args.data / "bases"), chosen))
    print(f"{len(chosen)} datasets ready in {args.data / 'bases'}")


def cmd_make(args, plan) -> None:
    import bases
    import cases

    folder, keys = args.data / "cases", args.data / "keys"
    if folder.exists():
        raise SystemExit(f"{folder} exists already. Runs belong to their cases, so they are not replaced; use another --data folder.")
    used: Counter = Counter()
    for base in bases.load(plan["bases"]):
        for kind, how_many in plan["cases_per_base"].items():
            for n in range(1, how_many + 1):
                name = f"{base['id']}-{kind}-{n}"
                seed = f"{plan['seed']}-{name}"
                case, planted = cases.clean_case(base, *bases.read(base, args.data / "bases"), seed), {}
                natural = cases.present(case)
                if kind == "defective":
                    made = cases.choose(case, random.Random(seed).choice(plan["defects_per_case"]), used, seed)
                    if made is None:
                        raise SystemExit(f"{name}: no combination of defects fits this dataset.")
                    case, planted = made
                case.write(folder / name / base["id"])
                cases.save_key(keys / f"{name}.json", cases.answer_key(case, planted, natural))
                print(f"{name}: {', '.join(planted) or 'nothing planted'}" + (f" · there by nature: {', '.join(natural)}" if natural else ""))
    print("\nPlanted: " + ", ".join(f"{id} {used[id]}×" for id in cases.DEFECTS))
    print(f"Check the keys in {keys} by hand before you run anything.")


def _keys(args) -> dict[str, dict]:
    keys = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted((args.data / "keys").glob("*.json"))}
    if not keys:
        raise SystemExit("No cases yet. Run `make` first.")
    return keys


def _results(args) -> list[dict]:
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted((args.data / "results").glob("*/result.json"))]


def _jobs(args, plan) -> list[dict]:
    """What is still to be run. Runs that ended with an error are done again."""
    import bases
    import run

    done = {r["id"] for r in _results(args) if not r["error"] or r["error"].startswith("no valid JSON")}
    info, out = {b["id"]: b for b in bases.load(plan["bases"])}, []
    for case, key in _keys(args).items():
        base = info[key["base"]]
        for system in plan["systems"]:
            for repeat in range(1, plan["repeats"] + 1):
                job = {"id": run.run_id(case, system, repeat), "case": case, "base": base["id"], "folder": base["id"], "system": system, "repeat": repeat}
                job |= {"path": args.data / "cases" / case / base["id"], "use": base["use"], "origin": base["origin"], "model": plan["model"], "max_usd": plan["max_usd_per_run"]}
                if job["id"] not in done and (not args.only or args.only in case):
                    out.append(job)
    random.Random(plan["seed"]).shuffle(out)  # so that a change of conditions during the day does not hit one system only
    return out[: args.limit] if args.limit else out


def cmd_plan(args, plan) -> None:
    jobs, done = _jobs(args, plan), _results(args)
    cost = [r["usd"] for r in done if r["usd"]]
    print(f"{len(done)} runs recorded, {len(jobs)} to do: " + ", ".join(f"{n}× {s}" for s, n in Counter(j["system"] for j in jobs).items()))
    if cost:
        print(f"So far ${sum(cost):.2f}, ${sum(cost) / len(cost):.2f} per run. The rest would come to about ${len(jobs) * sum(cost) / len(cost):.0f}.")
    print(f"Upper limit for the rest: ${len(jobs) * plan['max_usd_per_run']:.0f}. On a Claude plan this counts toward your usage limit instead.")


def cmd_run(args, plan) -> None:
    import run

    jobs = _jobs(args, plan)
    if unknown := set(plan["systems"]) - set(run.SYSTEMS):
        raise SystemExit(f"Unknown system: {', '.join(unknown)}. Known: {', '.join(run.SYSTEMS)}")
    version = run.agent_version()
    if other := {r["agent_version"] for r in _results(args)} - {version}:
        raise SystemExit(f"Earlier runs used another version of the agent ({', '.join(v[:7] for v in other)}). Use another --data folder for a new version.")
    claude = subprocess.run(["claude", "--version"], capture_output=True, text=True, check=True).stdout.strip()
    for job in jobs:
        job |= {"agent_version": version, "claude_code": claude}
    print(f"{len(jobs)} runs, {args.parallel} at a time")
    run.run_all(jobs, args.data / "results", [str(args.data.resolve()), str(HERE)], plan["max_minutes_per_run"], args.parallel)


def cmd_sheets(args, plan) -> None:
    import score

    score.write_sheets(_results(args), _keys(args), args.data / "sheets", plan["seed"])
    print(f"Rating sheets are in {args.data / 'sheets'}: two for each rater.")


def cmd_score(args, plan) -> None:
    import score

    if not (results := _results(args)):
        raise SystemExit("No runs yet.")
    text = score.score(results, _keys(args), args.data / "sheets", plan["seed"])
    (args.data / "result.md").write_text(text, encoding="utf-8")
    print(text)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--plan", type=Path, default=HERE / "pilot.yaml")
    p.add_argument("--data", type=Path, default=HERE / "data", help="where datasets, cases, keys and results are kept")
    sub = p.add_subparsers(required=True)
    for name, fn, text in (
        ("prepare", cmd_prepare, "download the real datasets"),
        ("make", cmd_make, "prepare clean and defective copies with their answer keys"),
        ("plan", cmd_plan, "show what is still to run and what it costs"),
        ("run", cmd_run, "let the systems work on the cases; can be stopped and continued"),
        ("sheets", cmd_sheets, "write the tables for the two human raters"),
        ("score", cmd_score, "compare the answers with the keys"),
    ):
        s = sub.add_parser(name, help=text)
        s.set_defaults(fn=fn, limit=None, only=None)
        if name in ("plan", "run"):
            s.add_argument("--limit", type=int, help="at most this many runs now")
            s.add_argument("--only", help="only cases with this in their name")
        if name == "run":
            s.add_argument("--parallel", type=int, default=2)
    args = p.parse_args()
    import yaml

    args.fn(args, yaml.safe_load(args.plan.read_text(encoding="utf-8")))


if __name__ == "__main__":
    _use_own_packages()
    main()

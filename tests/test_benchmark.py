"""The benchmark must be right about its own answers: what is planted is there, and nothing else came in with it."""

import csv
import json
import random
import sys
from collections import Counter
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "benchmark"))

import cases  # noqa: E402
import run  # noqa: E402
import score  # noqa: E402

BASE = {
    "id": "toy", "title": "Toy", "table": "t.csv", "source": "nowhere", "license": "CC0", "person": "pid", "record": "rec", "label": "dx",
    "ranges": {"age": [0, 110]}, "about": "Toy data.", "columns": "`rec` is the record.", "use": "x", "origin": ["toy-origin"],
    "files": {"folder": "notes", "suffix": ".txt", "about": "one per record"},
}


def toy(files=False, link=False):
    rng, rows = random.Random(0), []
    for i in range(200):
        for k in range(1 + i % 3):
            rows.append({"rec": f"R{i:03}_{k}", "pid": f"P{i:03}", "dx": ("A", "B", "C")[(i % 10 > 5) + (i % 10 > 8)], "age": str(rng.randint(20, 80)), "x": f"{rng.random():.6f}"})
    base = {k: v for k, v in BASE.items() if files or k != "files"}
    if link:
        base = base | {"person_link": "other"}
        rows = [r | {"other": f"P{int(r['pid'][1:]) + 100:03}" if int(r["pid"][1:]) < 5 else ""} for r in rows]
    return cases.clean_case(base, rows, {f"notes/{r['rec']}.txt": r["rec"].encode() for r in rows} if files else {}, "s")


def test_clean_copy_has_no_defect_and_every_class_in_every_part():
    case = toy(files=True)
    assert cases.present(case) == {}
    assert {(r["dx"], r["split"]) for r in case.rows} >= {(c, p) for c in "ABC" for p in ("train", "test")}


@pytest.mark.parametrize("id", cases.DEFECTS)
def test_each_defect_can_be_planted_alone_and_is_measured(id):
    clean = toy(files=id != "renamed_duplicates")
    before = [dict(r) for r in clean.rows]
    case, planted = cases.planted_case(clean, [id], "seed")
    assert set(cases.present(case)) == {id} == set(planted) and planted[id]
    assert clean.rows == before and cases.present(clean) == {}  # the clean copy is untouched
    assert cases.planted_case(clean, [id], "seed")[1] == planted  # the same seed gives the same case


def test_two_ids_of_one_person_count_as_one():
    case = toy(link=True)
    assert len(case.by_person()) == 195 and cases.present(case) == {}
    next(r for r in case.rows if r["pid"] == "P100")["split"] = "x"
    assert cases.DEFECTS["split_leak"].measure(case)["people"] == 1


def test_planted_gaps_look_like_the_dataset_s_own():
    clean = toy()
    clean.rows[0]["age"] = clean.rows[1]["age"] = "nan"
    case, _ = cases.planted_case(clean, ["informative_missing"], "s")
    assert {r["age"] for r in case.rows if not r["age"].isdigit()} == {"nan"}


def test_values_change_before_rows_are_copied():
    clean = toy()
    for i in range(5):
        case, planted = cases.planted_case(clean, ["exact_duplicates", "renamed_duplicates", "informative_missing", "impossible_values"], f"s{i}")
        assert len({r["x"] for r in case.rows}) == len(clean.rows)  # x identifies the original row
        assert len(case.rows) - len(clean.rows) == planted["exact_duplicates"]["rows"] + planted["renamed_duplicates"]["rows"]
        assert {r["rec"][:5] for r in case.rows} == {r["rec"][:5] for r in clean.rows}


def test_defects_are_used_about_equally_often():
    used = Counter()
    for i in range(12):
        assert cases.choose(toy(files=i % 2 == 0), 2, used, f"s{i}")
    assert sum(used.values()) == 24 and max(used.values()) <= 5 and len(used) >= 10


def test_written_case_matches_its_readme(tmp_path):
    case, _ = cases.planted_case(toy(files=True), ["exact_duplicates"], "s")
    case.write(tmp_path / "toy")
    with open(tmp_path / "toy/t.csv", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert f"- records: {len(rows)}\n" in (tmp_path / "toy/README.md").read_text() and len(list((tmp_path / "toy/notes").iterdir())) == 400 - 1


FOUND = [{"problem": "The same patients occur in train and test, 12 people overlap", "where": "t.csv split", "evidence": "12 of 200"}]


def log(answer, *asked):
    events = [{"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Bash", "input": {"command": a}}]}} for a in asked]
    text = f"Done.\n```json\n{json.dumps(answer)}\n```" if answer is not None else "Done."
    events.append({"type": "result", "subtype": "success", "is_error": False, "result": text, "total_cost_usd": 1.0, "duration_ms": 60000, "modelUsage": {"m": {}}})
    return [json.dumps(e) for e in events]


def test_log_gives_the_answer_and_shows_forbidden_looks():
    r = run.read_log(log(FOUND, "ls /tmp/work-1/x", "curl http://Toy-Origin/x -o /tmp/x", "cat /secret/keys/a.json"), ["toy-origin"], ["/secret"])
    assert r["answer"] == FOUND and r["error"] is None and r["steps"] == 3 and len(r["looked_at_original"]) == len(r["looked_at_key"]) == len(r["used_shared_folder"]) == 1
    assert run.read_log(log(None), [], [])["error"] == "no valid JSON list in the reply"
    assert run.read_log(log([]), [], [])["answer"] == []
    assert run.read_log(["not json"], [], [])["error"] == "stopped before the end"


def test_guess_wants_the_right_number():
    leak = {"id": "split_leak", "measured": {"people": 12, "records": 30}}
    assert score.guess(leak, FOUND) == (1.0, 0)
    assert score.guess(leak | {"measured": {"people": 13}}, FOUND) == (0.5, 0)
    assert score.guess({"id": "missing_files", "measured": {"files": 12}}, FOUND) == (0.0, None)


def result(id, system, base, answer):
    return {"id": id, "case": f"{base}-1", "base": base, "system": system, "repeat": 1, "answer": answer, "error": None, "usd": 1.0, "minutes": 2.0, "looked_at_original": [], "looked_at_key": []}


def test_score_is_provisional_until_two_people_have_rated(tmp_path):
    keys = {f"{b}-1": {"planted": [{"id": "split_leak", "what": "w", "measured": {"people": 12}}], "natural": []} for b in "abc"}
    results = [result(f"{s}{b}", s, b, FOUND if s == "agent" else []) for b in "abc" for s in ("agent", "plain")]
    text = score.score(results, keys, tmp_path, 1)
    assert "Provisional" in text and "| agent | 3 | 0 | 100 % (100 to 100)" in text and "agent minus plain**, same defects, n = 3: +100 points" in text
    score.write_sheets(results, keys, tmp_path, 1)
    assert "agent" not in (tmp_path / "rater-1-found.csv").read_text(encoding="utf-8-sig").replace("agenta", "").replace("agentb", "").replace("agentc", "")
    with pytest.raises(SystemExit, match="not overwritten"):
        score.write_sheets(results, keys, tmp_path, 1)
    for path in tmp_path.glob("rater-*.csv"):
        rows = list(csv.DictReader(path.open(encoding="utf-8-sig")))
        column = next(c for c in rows[0] if "(yes/partly/no)" in c)
        for r in rows:
            r[column] = "yes" if r["run"].startswith("agent") and not ("rater-2-found" in path.name and r["run"] == "agenta") else "no"
        with path.open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    text = score.score(results, keys, tmp_path, 1)
    assert "Rated by 2 people" in text and "(weighted kappa): 0.67" in text and "| agent | 3 | 0 | 83 %" in text and "| 100 % |" in text


def test_interval_and_kappa():
    assert score.interval({"a": [1.0], "b": [0.0]}, 1) is None
    low, high = score.interval({k: [float(i % 2)] for i, k in enumerate("abcdefgh")}, 1)
    assert low < 0.5 < high
    assert score.kappa({1: 1.0, 2: 0.0}, {1: 1.0, 2: 0.0}) == 1 and score.kappa({1: 1.0, 2: 0.0}, {1: 0.0, 2: 1.0}) < 0


def test_task_does_not_name_any_defect():
    text = (run.TASK + run.ANSWER + run.PLAIN).lower()
    assert not any(w in text for w in ("duplicate", "split", "leak", "device", "missing", "conflict", "unit", "test set", "identical"))
    assert run.run_id("c", "agent", 1) != run.run_id("c", "plain", 1)

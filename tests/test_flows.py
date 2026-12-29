import json
import re
from datetime import date
from typing import get_args

import pytest

from biomed_data_scout import cli, dossier, render, render_dataset
from biomed_data_scout.catalog import Catalog
from biomed_data_scout.config import load
from biomed_data_scout.i18n import TR
from biomed_data_scout.literature import Literature
from biomed_data_scout.llm import ModelError, Usage
from biomed_data_scout.models import Dataset
from biomed_data_scout.research import Session, run
from biomed_data_scout.scan import ScanResult, SeenStore, assess, collect
from biomed_data_scout.sources import build

TODAY = date(2026, 12, 28)
ABSTRACT = "We recorded 12-lead ECG from 40 healthy adults at 500 Hz."


def rows():
    base = {"version": "1.0.0", "is_latest_version": True, "resource_type": "Database", "access_policy": "Open"}
    return [
        base | {"slug": "fresh", "title": "Fresh ECG", "abstract": ABSTRACT, "publish_date": "2026-12-26"},
        base | {"slug": "classic", "title": "Classic ECG", "abstract": "Old ECG recordings.", "publish_date": "2001-01-01"},
        base | {"slug": "dog", "title": "Canine ECG", "abstract": "x", "publish_date": "2026-12-27"},
    ]


def respond(request):
    if "physionet" in request.url.host:
        return rows()
    if "openalex" in request.url.host:
        return {"meta": {"count": 0}, "results": []}
    paper = {"id": "1", "source": "MED", "title": "Prior ECG work.", "pubYear": "2024", "doi": "10.1234/ABC", "authorString": "A B, C D.", "abstractText": "x"}
    return {"hitCount": 1, "resultList": {"result": [paper]}}


@pytest.fixture
def catalog(fake_http):
    return Catalog(build(["physionet"], fake_http(respond)))


def evaluation(key, quote=ABSTRACT, verdict="worthwhile", classification=None):
    return {
        "key": key, "documentation": 2, "label_quality": 1, "scale": 1, "originality": 2, "verdict": verdict, "content": "40 people.",
        "rationale": "Documented.", "study_idea": "Question?", "warnings": [], "quote": quote,
        "classification": classification or [],
    }


def as_text(*evaluations):
    return [{"type": "text", "text": json.dumps({"evaluations": list(evaluations)})}], "end_turn"


def scan(cfg, catalog, tmp_path):
    return collect(cfg, catalog, SeenStore(tmp_path / "seen.json"), date(2026, 12, 14), ["ecg"], lambda m: None)


def test_scan_finds_only_new_matching_and_remembers(cfg, catalog, tmp_path):
    result = scan(cfg, catalog, tmp_path)
    assert [d.id for d, _ in result.found] == ["fresh"]  # the old one and the excluded one are dropped
    SeenStore(tmp_path / "seen.json").add([d for d, _ in result.found], TODAY)
    assert scan(cfg, catalog, tmp_path).found == []


def test_first_run_starts_with_fresh_records_then_window_grows(tmp_path):
    store = SeenStore(tmp_path / "seen.json")
    assert store.window(TODAY, 14) == date(2026, 12, 25)
    store.add([], TODAY)
    again = SeenStore(tmp_path / "seen.json")
    assert again.window(date(2026, 12, 31), 14) == date(2026, 12, 25)
    assert again.window(date(2027, 2, 1), 14) == date(2027, 1, 18)


def test_triage_asks_again_for_skipped_records(cfg, catalog, tmp_path, fake_claude):
    result = scan(cfg, catalog, tmp_path)
    client, requests = fake_claude([as_text(), as_text(evaluation("physionet:fresh"), evaluation("physionet:invented"))])
    assess(client, cfg, catalog, result, Usage(), lambda m: None)
    assert list(result.evaluations) == ["physionet:fresh"] and len(requests) == 2
    text = render.daily(cfg, TODAY, result, True)
    assert "Worth working on (1)" in text and "6/12" in text and "https://physionet.org/content/fresh/1.0.0/" in text


def test_triage_removes_invented_quote(cfg, catalog, tmp_path, fake_claude):
    result = scan(cfg, catalog, tmp_path)
    client, _ = fake_claude([as_text(evaluation("physionet:fresh", "recorded from 4000 patients"))])
    assess(client, cfg, catalog, result, Usage(), lambda m: None)
    e = result.evaluations["physionet:fresh"]
    assert e.quote == "" and "not in the record" in e.warnings[0]


def test_triage_failure_is_reported(cfg, catalog, tmp_path, fake_claude):
    result = scan(cfg, catalog, tmp_path)
    client, _ = fake_claude([([], "refusal")])
    assess(client, cfg, catalog, result, Usage(), lambda m: None)
    assert result.model_error and not result.evaluations


AXES = [
    {"name": "Modality", "values": {"CT": ["ct"], "MRI": ["mri"]}},
    {"name": "Region", "values": {"Brain": ["brain"], "Lung": ["lung"]}},
]


@pytest.fixture
def imaging():
    from biomed_data_scout.config import Config

    raw = {"categories": {"r": {"name": "Radiology", "queries": ["CT"], "keywords": ["ct", "mri", "scan"], "axes": AXES}}, "sources": ["physionet"]}
    return Config.model_validate(raw)


def image_scan(cfg, *titles):
    found = [(Dataset("physionet", str(i), t, "u", TODAY, description=ABSTRACT), ["r"]) for i, t in enumerate(titles)]
    return ScanResult(found, {}, labels={d.key: cfg.categories["r"].classify(d) for d, _ in found})


def headings(text):
    return [line for line in text.splitlines() if line.startswith("#")][1:]


def test_images_are_nested_by_modality_then_region(imaging):
    result = image_scan(imaging, "Lung CT", "Brain MRI", "Brain CT and MRI", "Lung CT two", "CT set", "Some scan")
    assert headings(render.daily(imaging, TODAY, result, False)) == [
        "## Radiology (6)",
        "### CT (3)", "#### Lung (2)", "#### Region: not specified (1)",
        "### MRI (1)", "#### Brain (1)",
        "### Modality: multiple (1)", "#### Brain (1)",
        "### Modality: not specified (1)", "#### Region: not specified (1)",
    ]


def test_model_labels_override_keywords_but_cannot_invent_groups(imaging, catalog, fake_claude):
    result = image_scan(imaging, "Lung CT")
    catalog.seen = {d.key: d for d, _ in result.found}
    labels = [
        {"axis": "Modality", "values": ["MRI", "Hologram"]}, {"axis": "Region", "values": []}, {"axis": "Colour", "values": ["Blue"]},
    ]
    client, requests = fake_claude([as_text(evaluation("physionet:0", classification=labels))])
    assess(client, imaging, catalog, result, Usage(), lambda m: None)
    assert result.labels["physionet:0"] == {"Modality": ["MRI"], "Region": ["Lung"]}
    assert "Lung" in requests[0]["messages"][0]["content"]
    assert "### MRI (1)" in render.daily(imaging, TODAY, result, True)


def test_hitting_the_result_limit_is_reported(cfg, catalog, tmp_path):
    cfg.scan.per_query_limit = 1
    assert "limit reached" in scan(cfg, catalog, tmp_path).problems["physionet"]


def test_overflow_waits_for_next_run(cfg, catalog, tmp_path, fake_claude, monkeypatch, fake_http):
    cfg.scan.max_evaluate = 1
    a = Dataset("physionet", "a", "ECG a", "u", date(2026, 12, 15), description=ABSTRACT)
    b = Dataset("physionet", "b", "ECG b", "u", date(2026, 12, 27), description=ABSTRACT)
    catalog.seen = {d.key: d for d in (a, b)}
    result = ScanResult([(b, ["ecg"]), (a, ["ecg"])], {})
    client, _ = fake_claude([as_text(evaluation("physionet:a"))])
    assess(client, cfg, catalog, result, Usage(), lambda m: None)
    assert list(result.evaluations) == ["physionet:a"]
    assert "Waiting (1)" in render.daily(cfg, TODAY, result, True)


def call(name, **args):
    return [{"type": "tool_use", "id": f"toolu_{name}", "name": name, "input": args}], "tool_use"


def report(**changes):
    study = {
        "title": "Title", "research_question": "S", "hypothesis": "H", "datasets": ["physionet:fresh"], "method": "Y",
        "evaluation": "D", "related_work": "Closest is [P1]", "risks": "R", "feasibility": "medium",
    }

    def review(key, quote):
        return {"key": key, "content": "C", "fit": "U", "strengths": [], "limitations": [], "quotes": [quote]}

    base = {
        "goal_interpretation": "Reading", "scope_note": "Note", "studies": [study],
        "datasets": [review("physionet:fresh", ABSTRACT), review("physionet:classic", "Old ECG recordings.")],
    }
    return base | changes


STEPS = [
    call("search_datasets", terms=["ECG"], period="all"),
    call("get_dataset_details", key="physionet:fresh"),
    call("get_dataset_details", key="physionet:classic"),
    call("search_literature", query="ecg"),
]
DONE = ([{"type": "text", "text": "Done."}], "end_turn")


def research(cfg, catalog, fake_http, fake_claude, *last):
    session = Session(cfg, catalog, Literature(fake_http(respond)), TODAY, lambda m: None)
    client, requests = fake_claude([*STEPS, *last])
    run(client, cfg, session, "ECG @someone", Usage())
    return session, requests


def test_research_report_is_built_from_source_records(cfg, catalog, fake_http, fake_claude):
    session, requests = research(cfg, catalog, fake_http, fake_claude, call("submit_report", report=report()), DONE)
    text = render.research(session, "ECG @someone")
    recent, older = text.split("## Older but suitable")
    assert "Fresh ECG" in recent and "Classic ECG" not in recent and "Classic ECG" in older
    assert "**P1** A B, C D (2024). Prior ECG work. <https://doi.org/10.1234/abc>" in text
    assert "@someone" not in text  # nobody gets pinged on GitHub
    assert requests[0]["fallbacks"] == "default" and "thread" not in requests[0]


def test_fabricated_content_is_rejected_then_fixed(cfg, catalog, fake_http, fake_claude):
    bad = report()
    bad["datasets"][0]["quotes"] = ["recorded from 4000 patients"]
    bad["datasets"][1]["key"] = "physionet:invented"
    bad["studies"][0] |= {"related_work": "[P1, P9]", "method": "see 10.1000/invented"}
    session, requests = research(
        cfg, catalog, fake_http, fake_claude, call("submit_report", report=bad), call("submit_report", report=report()), DONE
    )
    feedback = requests[5]["messages"][-1]["content"][0]["content"]
    for expected in ("4000 patients", "physionet:invented", "[P9]", "DOI"):
        assert expected in feedback
    assert session.rejections == 1 and session.unresolved == []


def test_stubborn_report_carries_visible_warning(cfg, catalog, fake_http, fake_claude):
    bad = report()
    bad["studies"][0]["related_work"] = "no citation"
    session, _ = research(cfg, catalog, fake_http, fake_claude, *[call("submit_report", report=bad)] * 4, DONE)
    assert "This report did not fully pass the automatic checks" in render.research(session, "h")


def test_no_report_is_an_error(cfg, catalog, fake_http, fake_claude):
    with pytest.raises(ModelError, match="without submitting"):
        research(cfg, catalog, fake_http, fake_claude, DONE)
    cfg.ask.max_steps = 3
    with pytest.raises(ModelError, match="in 3 steps"):
        research(cfg, catalog, fake_http, fake_claude)


def test_render_neutralises_markup():
    assert render.safe("a|b <img> [x](y) @team #12").count("\\") == 5
    assert "@team" not in render.safe("@team")


def test_cli_scan_without_model(tmp_path, monkeypatch, pytestconfig, fake_http, capsys):
    monkeypatch.setattr(cli, "today_utc", lambda: TODAY)
    monkeypatch.setattr(cli.sources, "build", lambda names, http=None: build(["physionet"], fake_http(respond)))
    argv = ["--config", str(pytestconfig.rootpath / "config.yaml"), "--data", str(tmp_path / "d"), "--reports", str(tmp_path / "r"), "scan", "--no-llm"]
    assert cli.main(argv) == 0
    path = capsys.readouterr().out.strip()
    assert "Fresh ECG" in open(path, encoding="utf-8").read()
    assert cli.main(argv) == 0 and capsys.readouterr().out == ""  # nothing new in the second run


def test_cli_model_failure_does_not_mark_seen(tmp_path, monkeypatch, pytestconfig, fake_http, fake_claude):
    client, _ = fake_claude([([], "refusal")])
    monkeypatch.setattr(cli, "today_utc", lambda: TODAY)
    monkeypatch.setattr(cli, "make_client", lambda: client)
    monkeypatch.setattr(cli.sources, "build", lambda names, http=None: build(["physionet"], fake_http(respond)))
    argv = ["--config", str(pytestconfig.rootpath / "config.yaml"), "--data", str(tmp_path / "d"), "--reports", str(tmp_path / "r"), "scan"]
    assert cli.main(argv) == 1 and not (tmp_path / "d" / "seen.json").exists()


@pytest.fixture
def scout(tmp_path, monkeypatch, pytestconfig, fake_http, capsys):
    """The commands Claude Code uses: calls share only what is on disk, as if each were its own process."""
    monkeypatch.setattr(cli, "today_utc", lambda: TODAY)
    monkeypatch.setattr(cli.sources, "build", lambda names, http=None: build(["physionet"], fake_http(respond)))
    monkeypatch.setattr(cli, "Http", lambda **kw: fake_http(respond))

    def call(*args):
        base = ["--config", str(pytestconfig.rootpath / "config.yaml"), "--data", str(tmp_path / "d"), "--reports", str(tmp_path / "r")]
        code = cli.main([*base, *map(str, args)])
        out = capsys.readouterr()
        return code, out.out + out.err

    return call


def test_claude_code_research_flow(scout, tmp_path):
    _, out = scout("start", "ECG İle Ritim")
    session = out.split("session: ")[1].split()[0]
    assert session == "ecg-ile-ritim"
    file = tmp_path / "r.json"
    file.write_text(json.dumps(report()), encoding="utf-8")
    scout("find", "-s", session, "--period", "all", "ECG")
    code, out = scout("submit", "-s", session, file)
    assert code == 1 and "get_dataset_details" in out and "[P1]" in out  # cannot submit without reading and checking the literature
    for key in ("physionet:fresh", "physionet:classic"):
        scout("show", "-s", session, key)
    scout("papers", "-s", session, "ecg")
    code, out = scout("submit", "-s", session, file)
    text = open(out.split("report: ")[1].strip(), encoding="utf-8").read()
    assert code == 0 and "Fresh ECG" in text and "**P1** A B, C D (2024)" in text


def test_claude_code_daily_flow(scout, tmp_path):
    _, out = scout("collect", "--max", "1")
    assert "2 new datasets, 1 to assess" in out  # --max
    assert "physionet:dog" not in scout("next")[1]
    assert scout("publish")[0] == 1  # cannot publish before assessing
    file = tmp_path / "e.json"
    file.write_text(json.dumps({"evaluations": [evaluation("physionet:fresh", "4000 patients")]}))
    code, out = scout("evaluate", file)
    assert code == 1 and "not verbatim" in out
    file.write_text(json.dumps({"evaluations": [evaluation("physionet:fresh")]}))
    assert scout("evaluate", file)[0] == 0
    code, out = scout("publish")
    assert code == 0 and "Worth working on: 1" in out
    assert "1 new datasets" in scout("collect")[1]  # what was not assessed waits for the next run


def test_malformed_json_gets_a_useful_message(scout, tmp_path):
    scout("collect")
    file = tmp_path / "e.json"
    file.write_text('{"evaluations": [{"key": "physionet:fresh"}]}')
    code, out = scout("evaluate", file)
    assert code == 1 and "evaluations.0.verdict" in out


def test_rules_contain_criteria_and_schema(scout):
    assert "A testable hypothesis" in scout("rules", "research")[1] and '"hypothesis"' in scout("rules", "research")[1]
    assert "label_quality" in scout("rules", "triage")[1]


def test_session_survives_the_disk(cfg, catalog, tmp_path):
    from biomed_data_scout.workspace import load_session, save_session

    s = Session(cfg, catalog, Literature(None), TODAY, lambda m: None)
    s.catalog.search(["ECG"], None, None, 10)
    s.read.add("physionet:fresh")
    before = dict(catalog.seen)
    save_session(tmp_path / "x.session.json", "goal", s)
    goal, again = load_session(tmp_path / "x.session.json", cfg, Catalog([]), Literature(None), lambda m: None)
    assert goal == "goal" and again.catalog.seen == before and again.read == {"physionet:fresh"}


def test_long_search_results_fit_the_command_output_limit(cfg):
    many = [
        Dataset(source=s, id=str(i), title="T" * 200, description="d" * 2000, url="https://x", date=TODAY)
        for s in ("zenodo", "figshare") for i in range(100)
    ]

    class Found:
        problems, datasets = {}, many

    class Fake:
        sources = []
        search = staticmethod(lambda *a, **k: Found)

    text = Session(cfg, Fake(), Literature(None), TODAY, lambda m: None).call("search_datasets", ["x"], "all")
    out = json.loads(text)
    assert len(text) < 30000 and out["found"] == 200 and 20 < out["shown"] < 200 and "note" in out
    assert {d["key"].split(":")[0] for d in out["datasets"]} == {"zenodo", "figshare"}


def test_report_language_follows_the_request(scout, tmp_path):
    scout("collect", "--lang", "tr")
    assert "Report language: tr" in scout("next")[1]
    file = tmp_path / "e.json"
    file.write_text(json.dumps({"evaluations": [evaluation("physionet:fresh"), evaluation("physionet:dog", quote="")]}))
    scout("evaluate", file)
    text = open(scout("publish")[1].split("report: ")[1].split("\n")[0], encoding="utf-8").read()
    assert "# Yeni veri setleri" in text and "## EKG ve kalp (2)" in text and "Worth" not in text and "not specified" not in text


def test_turkish_covers_all_fixed_text(pytestconfig):
    source = (pytestconfig.rootpath / "src/biomed_data_scout/render.py").read_text(encoding="utf-8")
    source += (pytestconfig.rootpath / "src/biomed_data_scout/render_dataset.py").read_text(encoding="utf-8")
    texts = set(re.findall(r"""\bt\(["']([^"']+)["']\)""", source)) | set(render.VERDICTS.values())
    texts |= set(re.findall(r'\("([A-Z][^"]+)", [xr]\.', source)) | set(render_dataset.DIMENSION_NAMES.values()) | set(render_dataset.BASIS.values())
    for model, field in ((dossier.Usability, "verdict"), (dossier.StudyUse, "use"), (dossier.Idea, "novelty"), (dossier.Idea, "feasibility")):
        texts |= set(get_args(model.model_fields[field].annotation))
    cfg = load(pytestconfig.rootpath / "config.yaml")
    for category in cfg.categories.values():
        texts |= {category.name} | {a.name for a in category.axes} | {v for a in category.axes for v in a.values}
    assert len(texts) > 60 and texts - TR.keys() == set()

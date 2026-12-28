import json
from datetime import date

import pytest

from dataset_scout import cli, render
from dataset_scout.catalog import Catalog
from dataset_scout.literature import Literature
from dataset_scout.llm import ModelError, Usage
from dataset_scout.models import Dataset
from dataset_scout.research import Session, run
from dataset_scout.scan import ScanResult, SeenStore, assess, collect
from dataset_scout.sources import build

TODAY = date(2026, 12, 28)
ABSTRACT = "We recorded 12-lead ECG from 40 healthy adults at 500 Hz."


def rows():
    base = {"version": "1.0.0", "is_latest_version": True, "resource_type": "Database", "access_policy": "Open"}
    return [
        base | {"slug": "fresh", "title": "Fresh ECG", "abstract": ABSTRACT, "publish_date": "2026-12-20"},
        base | {"slug": "classic", "title": "Classic ECG", "abstract": "Old ECG recordings.", "publish_date": "2001-01-01"},
        base | {"slug": "dog", "title": "Canine ECG", "abstract": "x", "publish_date": "2026-12-21"},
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


def evaluation(key, quote=ABSTRACT, karar="degerli"):
    return {
        "key": key, "dokumantasyon": 2, "etiket_kalitesi": 1, "olcek": 1, "ozgunluk": 2, "karar": karar, "icerik": "40 kişi.",
        "gerekce": "Belgeli.", "calisma_fikri": "Soru?", "uyarilar": [], "alinti": quote,
    }


def as_text(*evaluations):
    return [{"type": "text", "text": json.dumps({"degerlendirmeler": list(evaluations)})}], "end_turn"


def scan(cfg, catalog, tmp_path):
    return collect(cfg, catalog, SeenStore(tmp_path / "seen.json"), TODAY, 14, ["ekg"], lambda m: None)


def test_scan_finds_only_new_matching_and_remembers(cfg, catalog, tmp_path):
    result = scan(cfg, catalog, tmp_path)
    assert [d.id for d, _ in result.found] == ["fresh"]  # eski ve "exclude" olan elendi
    SeenStore(tmp_path / "seen.json").add([d for d, _ in result.found], TODAY)
    assert scan(cfg, catalog, tmp_path).found == []


def test_triage_asks_again_for_skipped_records(cfg, catalog, tmp_path, fake_claude):
    result = scan(cfg, catalog, tmp_path)
    client, requests = fake_claude([as_text(), as_text(evaluation("physionet:fresh"), evaluation("physionet:uydurma"))])
    assess(client, cfg, catalog, result, Usage(), lambda m: None)
    assert list(result.evaluations) == ["physionet:fresh"] and len(requests) == 2
    text = render.daily(cfg, TODAY, result.found, result.evaluations, {}, True)
    assert "Çalışmaya değer (1)" in text and "Puan 6/12" in text and "https://physionet.org/content/fresh/1.0.0/" in text


def test_triage_removes_invented_quote(cfg, catalog, tmp_path, fake_claude):
    result = scan(cfg, catalog, tmp_path)
    client, _ = fake_claude([as_text(evaluation("physionet:fresh", "recorded from 4000 patients"))])
    assess(client, cfg, catalog, result, Usage(), lambda m: None)
    e = result.evaluations["physionet:fresh"]
    assert e.alinti == "" and "bulunamadı" in e.uyarilar[0]


def test_triage_failure_is_reported(cfg, catalog, tmp_path, fake_claude):
    result = scan(cfg, catalog, tmp_path)
    client, _ = fake_claude([([], "refusal")])
    assess(client, cfg, catalog, result, Usage(), lambda m: None)
    assert result.model_error and not result.evaluations


def test_overflow_waits_for_next_run(cfg, catalog, tmp_path, fake_claude, monkeypatch, fake_http):
    cfg.scan.max_evaluate = 1
    a = Dataset("physionet", "a", "ECG a", "u", date(2026, 12, 15), description=ABSTRACT)
    b = Dataset("physionet", "b", "ECG b", "u", date(2026, 12, 27), description=ABSTRACT)
    catalog.seen = {d.key: d for d in (a, b)}
    result = ScanResult([(b, ["ekg"]), (a, ["ekg"])], {})
    client, _ = fake_claude([as_text(evaluation("physionet:a"))])
    assess(client, cfg, catalog, result, Usage(), lambda m: None)
    assert list(result.evaluations) == ["physionet:a"]
    assert "Sırada bekleyenler (1)" in render.daily(cfg, TODAY, result.found, result.evaluations, {}, True)


def call(name, **args):
    return [{"type": "tool_use", "id": f"toolu_{name}", "name": name, "input": args}], "tool_use"


def report(**changes):
    study = {
        "baslik": "Başlık", "arastirma_sorusu": "S", "hipotez": "H", "veri_setleri": ["physionet:fresh"], "yontem": "Y",
        "degerlendirme": "D", "literaturdeki_yeri": "En yakın [P1]", "riskler": "R", "uygulanabilirlik": "orta",
    }

    def review(key, quote):
        return {"key": key, "icerik": "İ", "hedefe_uygunluk": "U", "guclu_yonler": [], "sinirliliklar": [], "alintilar": [quote]}

    base = {
        "hedef_yorumu": "Yorum", "kapsam_notu": "Not", "calismalar": [study],
        "veri_setleri": [review("physionet:fresh", ABSTRACT), review("physionet:classic", "Old ECG recordings.")],
    }
    return base | changes


STEPS = [
    call("search_datasets", terms=["ECG"], period="all"),
    call("get_dataset_details", key="physionet:fresh"),
    call("get_dataset_details", key="physionet:classic"),
    call("search_literature", query="ecg"),
]
DONE = ([{"type": "text", "text": "Bitti."}], "end_turn")


def research(cfg, catalog, fake_http, fake_claude, *last):
    session = Session(cfg, catalog, Literature(fake_http(respond)), TODAY, lambda m: None)
    client, requests = fake_claude([*STEPS, *last])
    run(client, cfg, session, "ECG @kisi", Usage())
    return session, requests


def test_research_report_is_built_from_source_records(cfg, catalog, fake_http, fake_claude):
    session, requests = research(cfg, catalog, fake_http, fake_claude, call("submit_report", report=report()), DONE)
    text = render.research(session, "ECG @kisi")
    recent, older = text.split("## Daha eski ama uygun olanlar")
    assert "Fresh ECG" in recent and "Classic ECG" not in recent and "Classic ECG" in older
    assert "**P1** A B, C D (2024). Prior ECG work. <https://doi.org/10.1234/abc>" in text
    assert "@kisi" not in text  # GitHub'da kimse etiketlenmesin
    assert requests[0]["fallbacks"] == "default" and "thread" not in requests[0]


def test_fabricated_content_is_rejected_then_fixed(cfg, catalog, fake_http, fake_claude):
    bad = report()
    bad["veri_setleri"][0]["alintilar"] = ["recorded from 4000 patients"]
    bad["veri_setleri"][1]["key"] = "physionet:uydurma"
    bad["calismalar"][0] |= {"literaturdeki_yeri": "[P1, P9]", "yontem": "bkz. 10.1000/uydurma"}
    session, requests = research(
        cfg, catalog, fake_http, fake_claude, call("submit_report", report=bad), call("submit_report", report=report()), DONE
    )
    feedback = requests[5]["messages"][-1]["content"][0]["content"]
    for expected in ("4000 patients", "physionet:uydurma", "[P9]", "DOI"):
        assert expected in feedback
    assert session.rejections == 1 and session.unresolved == []


def test_stubborn_report_carries_visible_warning(cfg, catalog, fake_http, fake_claude):
    bad = report()
    bad["calismalar"][0]["literaturdeki_yeri"] = "atıf yok"
    session, _ = research(cfg, catalog, fake_http, fake_claude, *[call("submit_report", report=bad)] * 4, DONE)
    assert "Bu rapor otomatik denetimden tam geçemedi" in render.research(session, "h")


def test_no_report_is_an_error(cfg, catalog, fake_http, fake_claude):
    with pytest.raises(ModelError, match="teslim etmeden"):
        research(cfg, catalog, fake_http, fake_claude, DONE)
    cfg.ask.max_steps = 3
    with pytest.raises(ModelError, match="3 adımda"):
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
    assert cli.main(argv) == 0 and capsys.readouterr().out == ""  # ikinci çalıştırmada yeni yok


def test_cli_model_failure_does_not_mark_seen(tmp_path, monkeypatch, pytestconfig, fake_http, fake_claude):
    client, _ = fake_claude([([], "refusal")])
    monkeypatch.setattr(cli, "today_utc", lambda: TODAY)
    monkeypatch.setattr(cli, "make_client", lambda: client)
    monkeypatch.setattr(cli.sources, "build", lambda names, http=None: build(["physionet"], fake_http(respond)))
    argv = ["--config", str(pytestconfig.rootpath / "config.yaml"), "--data", str(tmp_path / "d"), "--reports", str(tmp_path / "r"), "scan"]
    assert cli.main(argv) == 1 and not (tmp_path / "d" / "seen.json").exists()

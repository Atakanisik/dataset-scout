import json
from datetime import date

import httpx
import pytest

from biomed_data_scout.catalog import Catalog
from biomed_data_scout.sources import build
from biomed_data_scout.sources.datacite import DataCite
from biomed_data_scout.sources.figshare import Figshare
from biomed_data_scout.sources.kaggle import Kaggle
from biomed_data_scout.sources.mendeley import Mendeley
from biomed_data_scout.sources.openneuro import OpenNeuro
from biomed_data_scout.sources.physionet import PhysioNet
from biomed_data_scout.sources.zenodo import Zenodo

NEW = date(2026, 6, 1)


def physio(slug, version, day, latest=True, title="ECG db", kind="Database"):
    return {
        "slug": slug, "version": version, "publish_date": day, "is_latest_version": latest, "title": title,
        "abstract": "<p>ECG &amp; more</p>", "resource_type": kind, "access_policy": "Open", "version_doi": "10.13026/x", "topics": [],
    }


def test_physionet_new_version_of_old_dataset_is_not_presented_as_new(fake_http):
    rows = [
        physio("old", "1.0.0", "2015-01-01", latest=False), physio("old", "2.0.0", "2026-07-01"),
        physio("tool", "1.0.0", "2026-07-02", kind="Software"),
    ]
    found = PhysioNet(fake_http(lambda r: rows)).search("ecg", NEW, None, 10)
    assert [d.id for d in found] == ["old"]
    assert found[0].date == date(2015, 1, 1) and found[0].version_date == date(2026, 7, 1)
    assert found[0].url.endswith("/old/2.0.0/") and found[0].seen_key == "physionet:old@2.0.0"
    assert found[0].description == "ECG & more"


def test_mendeley_uses_query_parameter_pages_and_filters_by_date(fake_http):
    def reply(request):
        assert request.url.params["query"] == "ecg"
        page = int(request.url.params["page"])
        day = "2020-01-01T00:00:00Z" if page == 1 else "2026-07-01T00:00:00Z"
        return {"total_records": 60, "records": [{"id": f"r{page}", "title": "t", "url": "u", "publication_date": day, "data_type": "dataset", "doi": []}]}

    assert [d.id for d in Mendeley(fake_http(reply)).search("ecg", NEW, None, 10)] == ["r2"]


def test_openneuro_survives_broken_records_and_stops_paging(fake_http):
    calls = []

    def node(i, day):
        return {"node": {"id": i, "publishDate": day, "latestSnapshot": {"tag": "1", "description": {"Name": "EEG rest"}, "summary": {"modalities": ["eeg"], "subjects": ["1", "2"], "tasks": []}}}}

    def reply(request):
        calls.append(1)
        edges = [node("ds2", "2026-07-01T0"), {"node": {"id": "bad", "latestSnapshot": None}}, None, node("ds1", "2020-01-01T0")]
        return {"errors": [{"message": "404"}], "data": {"datasets": {"pageInfo": {"hasNextPage": True, "endCursor": "c"}, "edges": edges}}}

    source = OpenNeuro(fake_http(reply))
    found = source.search("eeg", NEW, None, 10)
    assert [d.id for d in found] == ["ds2"] and "Subjects: 2" in found[0].description
    assert len(calls) == 1


def test_zenodo_sends_date_filter_and_marks_versions(fake_http):
    def reply(request):
        assert "created:[2026-06-01 TO *]" in request.url.params["q"]
        rec = {"id": 5, "conceptrecid": "4", "created": "2026-07-01T0", "metadata": {"title": "ECG", "relations": {"version": [{"index": 1}]}}}
        return {"hits": {"hits": [rec, rec | {"metadata": {"title": "Supplementary file 1_x"}}]}}

    (d,) = Zenodo(fake_http(reply)).search("ECG", NEW, None, 10)
    assert d.date_kind == "version" and d.seen_key == "zenodo:4@5"


def test_figshare_drops_article_tables(fake_http):
    def row(i, host, title="ECG set"):
        return {"id": i, "title": title, "published_date": "2026-07-01T0", "url_public_html": f"https://{host}/x"}

    rows = [row(1, "plos.figshare.com"), row(2, "figshare.com"), row(3, "springernature.figshare.com"), row(4, "figshare.com", "Data Sheet 1_x")]
    assert [d.id for d in Figshare(fake_http(lambda r: rows)).search("ECG", NEW, None, 10)] == ["2", "3"]


def test_datacite_skips_repositories_with_their_own_connector(fake_http):
    def row(doi):
        return {"attributes": {"doi": doi, "registered": "2026-07-01T0", "titles": [{"title": "EMG set"}], "publisher": "Dryad", "descriptions": [{"description": "d"}]}}

    rows = {"meta": {"total": 2}, "data": [row("10.5281/zenodo.1"), row("10.5061/dryad.abc")]}
    (d,) = DataCite(fake_http(lambda r: rows)).search("EMG", NEW, None, 10)
    versioned = {"meta": {"total": 3}, "data": [row("10.82901/nemar.nm1.v1.0.8"), row("10.82901/nemar.nm1"), row("10.48324/dandi.000954/0.261228.1506")]}
    ids = {x.id for x in DataCite(fake_http(lambda r: versioned)).search("EMG", NEW, None, 10)}
    assert ids == {"10.82901/nemar.nm1", "10.48324/dandi.000954"}
    assert d.url == "https://doi.org/10.5061/dryad.abc" and d.extra["publisher"] == "Dryad"


def test_kaggle_labels_date_as_update(fake_http, monkeypatch):
    monkeypatch.setenv("KAGGLE_API_TOKEN", "t")

    def reply(request):
        assert request.headers["authorization"] == "Bearer t"
        return [{"ref": "a/b", "title": "ECG", "lastUpdated": "2026-07-01T0"}] if request.url.params["page"] == "1" else []

    (d,) = Kaggle(fake_http(reply)).search("ecg", NEW, None, 10)
    assert "last updated" in d.describe_date()


def test_missing_key_and_failures_are_reported_not_hidden(fake_http, monkeypatch):
    for k in ("KAGGLE_API_TOKEN", "KAGGLE_USERNAME", "KAGGLE_KEY"):
        monkeypatch.delenv(k, raising=False)
    calls = []

    def reply(request):
        if "zenodo" in request.url.host:
            calls.append(1)
            raise httpx.ConnectError("down")
        return [physio("db", "1", "2026-07-01")]

    catalog = Catalog(build(["physionet", "zenodo", "kaggle"], fake_http(reply, attempts=1)))
    for _ in range(2):
        result = catalog.search(["ECG"], NEW, None, 10)
        assert [d.id for d in result.datasets] == ["db"]
        assert set(result.problems) == {"zenodo", "kaggle"}
    assert len(calls) == 1  # a source that is down is not waited for in the second search


def test_unknown_source():
    with pytest.raises(ValueError, match="kagle"):
        build(["kagle"])


def test_retry_then_success(fake_http, monkeypatch):
    monkeypatch.setattr("time.sleep", lambda s: None)
    replies = [httpx.Response(429, headers={"retry-after": "1"}), httpx.Response(200, content=json.dumps({"ok": 1}))]
    assert fake_http(lambda r: replies.pop(0)).get_json("https://x") == {"ok": 1}


def test_datacite_retries_and_reports_partial_answers(fake_http):
    row = {"attributes": {"doi": "10.5061/a", "registered": "2026-07-01T0", "titles": [{"title": "Slides"}]}}
    calls = []

    def reply(request):
        calls.append(request.url.params["query"])
        return {"meta": {"total": 51}, "data": [row]}

    result = Catalog([DataCite(fake_http(reply))]).search(["wsi", "histology image"], NEW, None, 50)
    assert len(calls) == 2 and '"wsi" OR "histology image"' in calls[0]
    assert len(result.datasets) == 1 and "only 1 of 51" in result.problems["datacite"]


def test_zenodo_combines_terms_and_keeps_pages_found_before_an_error(fake_http):
    def reply(request):
        assert request.url.params["q"].startswith('("MRI" OR "CT scan")')
        if request.url.params["page"] == "2":
            return httpx.Response(400)
        return {"hits": {"hits": [{"id": i, "conceptrecid": str(i), "created": "2026-07-01T0", "metadata": {"title": f"MRI set {i}"}} for i in range(25)]}}

    result = Catalog([Zenodo(fake_http(reply))]).search(["MRI", "CT scan"], NEW, None, 50)
    assert len(result.datasets) == 25 and "400" in result.problems["zenodo"]

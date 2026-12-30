"""The three single-dataset commands: opening, looking into files, reading papers, and checking the report."""

import io
import json
import re
import zipfile
from datetime import date
from urllib.parse import unquote

import httpx
import pytest

from biomed_data_scout import cli, dossier, files
from biomed_data_scout.resolve import resolve
from biomed_data_scout.sources import ALL, build

TODAY = date(2026, 12, 28)
ABSTRACT = "We recorded 12-lead ECG from 40 healthy adults at 500 Hz."
TABLE = "patient_id,label,age\n" + "".join(f"{i // 2},{'AF' if i % 4 == 0 else 'NSR'},{'' if i % 5 == 0 else 40 + i}\n" for i in range(40))
FULL_TEXT = """<article><body>
<sec><title>Introduction</title><p>Rhythm matters.</p></sec>
<sec><title>Methods</title><sec><title>Data</title><p>We trained on MiniECG with a split by <italic>patient</italic>.</p></sec></sec>
<sec><title>Results</title><p>The AUROC was 0.853 on 1,234 recordings.</p></sec>
</body></article>"""


def make_zip():
    raw = io.BytesIO()
    with zipfile.ZipFile(raw, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("d/labels.csv", TABLE)
        for name in ("a", "b"):
            z.writestr(f"d/{name}.png", b"same picture")
        z.writestr("d/c.png", b"other picture")
    return raw.getvalue()


def serve(request, content: bytes):
    if span := re.match(r"bytes=(\d+)-(\d+)", request.headers.get("range", "")):
        first, last = int(span[1]), min(int(span[2]), len(content) - 1)
        return httpx.Response(206, content=content[first : last + 1], headers={"content-range": f"bytes {first}-{last}/{len(content)}"})
    return httpx.Response(200, content=content)


def respond(request):
    url = unquote(str(request.url))
    if url.endswith("/project/published/"):
        row = {
            "slug": "mini", "title": "MiniECG", "version": "1.1", "is_latest_version": True, "abstract": ABSTRACT, "resource_type": "Database",
            "publish_date": "2024-05-01", "version_doi": "10.13026/mini", "access_policy": "Open", "license": {"name": "CC BY"},
        }
        return httpx.Response(200, json=[row, row | {"version": "1.0", "publish_date": "2023-01-01", "is_latest_version": False}])
    if url.endswith("/files/mini/1.1/"):
        rows = [("data.zip", 500), ("labels.csv", len(TABLE)), ("README.txt", 30), ("rec/", "-")]
        lines = "".join(f'<a href="{n}">{n}</a>    03-Nov-2022 15:00    {size}\n' for n, size in rows)
        return httpx.Response(200, text=f'<pre><a href="../">../</a>\n{lines}</pre>')
    if url.endswith("/files/mini/1.1/rec/"):
        return httpx.Response(200, text='<a href="r1.hea">r1.hea</a>   03-Nov-2022 15:00   12\n')
    for name, content in (("data.zip", make_zip()), ("labels.csv", TABLE.encode()), ("README.txt", b"Labels by one cardiologist."), ("r1.hea", b"r1 2 500 5000")):
        if url.endswith(name):
            return serve(request, content)
    if "fullTextXML" in url:
        return httpx.Response(200, text=FULL_TEXT)
    if "europepmc" in url:
        paper = {
            "title": "Rhythm with MiniECG", "pubYear": "2024", "doi": "10.1234/a", "authorString": "A B.", "abstractText": "We used MiniECG.",
            "citedByCount": 3, "source": "MED", "id": "1", "pmcid": "PMC1", "isOpenAccess": "Y",
        }
        closed = paper | {"title": "Closed work", "doi": "10.1234/b", "pmcid": None, "isOpenAccess": "N", "abstractText": "Closed abstract, 91.5% accuracy."}
        rows = [closed] if "10.1234/b" in url else [paper, closed]
        return httpx.Response(200, json={"hitCount": 2, "resultList": {"result": rows}})
    if "/works/doi:" in url:
        return httpx.Response(200, json={"id": "https://openalex.org/W1", "cited_by_count": 3, "counts_by_year": [{"year": 2025, "cited_by_count": 2}, {"year": 2024, "cited_by_count": 1}]})
    if "openalex" in url:
        return httpx.Response(200, json={"meta": {"count": 0}, "results": []})
    raise AssertionError(url)


@pytest.fixture
def scout(tmp_path, monkeypatch, pytestconfig, fake_http, capsys):
    monkeypatch.setattr(cli, "today_utc", lambda: TODAY)
    monkeypatch.setattr(cli.sources, "build", lambda names, http=None: build(["physionet"], fake_http(respond)))
    monkeypatch.setattr(cli, "Http", lambda **kw: fake_http(respond))

    def call(*args):
        base = ["--config", str(pytestconfig.rootpath / "config.yaml"), "--data", str(tmp_path / "d"), "--reports", str(tmp_path / "r")]
        code = cli.main([*base, *map(str, args)])
        out = capsys.readouterr()
        return code, out.out + out.err

    def submit(session, report):
        file = tmp_path / "report.json"
        file.write_text(json.dumps(report), encoding="utf-8")
        code, out = call("submit", "-s", session, file)
        return code, open(out.split("report: ")[1].split("\n")[0], encoding="utf-8").read() if code == 0 else out

    call.submit = submit
    return call


@pytest.mark.parametrize(
    "reference, expected",
    [
        ("https://physionet.org/content/ptb-xl/1.0.3/", ("physionet", "ptb-xl")),
        ("https://doi.org/10.13026/kfzx-aw45", ("physionet", "10.13026/kfzx-aw45")),
        ("https://zenodo.org/records/8231412", ("zenodo", "8231412")),
        ("10.5281/zenodo.8231412", ("zenodo", "8231412")),
        ("https://data.mendeley.com/datasets/7fvgj4jsp7/3", ("mendeley", "7fvgj4jsp7")),
        ("10.17632/7fvgj4jsp7.3", ("mendeley", "7fvgj4jsp7")),
        ("https://figshare.com/articles/dataset/Some_name_2024/30838715/1", ("figshare", "30838715")),
        ("https://openneuro.org/datasets/ds004504/versions/1.0.9", ("openneuro", "ds004504")),
        ("https://huggingface.co/datasets/a-b/C.d", ("huggingface", "a-b/C.d")),
        ("https://www.kaggle.com/datasets/owner/some-set", ("kaggle", "owner/some-set")),
        ("https://doi.org/10.7937/9wkk-q141", ("datacite", "10.7937/9wkk-q141")),
        ("zenodo:123", ("zenodo", "123")),
    ],
)
def test_links_dois_and_keys_lead_to_the_source(reference, expected):
    assert resolve(reference, list(ALL)) == expected


def test_a_plain_name_is_not_guessed():
    with pytest.raises(ValueError, match="use `find`"):
        resolve("PTB-XL", list(ALL))


def test_table_profile_measures_what_matters():
    out = files.describe("labels.csv", TABLE.encode(), False)
    columns = {c["name"]: c for c in out["column_profiles"]}
    assert out["rows"] == 40 and columns["label"]["counts"] == {"NSR": 30, "AF": 10} and columns["age"]["missing_percent"] == 20.0
    assert out["rows_per_person"] == [{"column": "patient_id", "distinct": 20, "max_rows_per_value": 2, "values_with_several_rows": 20}]


def test_excel_table_is_read_unless_it_unpacks_too_large(monkeypatch):
    import openpyxl

    book, raw = openpyxl.Workbook(), io.BytesIO()
    for row in (["id", "label"], [1, "AF"], [2, None]):
        book.active.append(row)
    book.save(raw)
    out = files.describe("x.xlsx", raw.getvalue(), False)
    assert out["rows"] == 2 and out["column_profiles"][1]["missing_percent"] == 50.0
    monkeypatch.setattr(files, "MAX_BYTES", 10)
    with pytest.raises(ValueError, match="too large"):
        files.describe("x.xlsx", raw.getvalue(), False)


def test_cut_table_drops_the_half_row_and_says_so():
    out = files.describe("x.csv", b"a,b\n1,2\n3,4\n5,", True)
    assert out["rows"] == 2 and "Only the first" in out["note"]


def test_archive_is_read_without_downloading_it(fake_http):
    asked = []

    def handler(request):
        asked.append(request.headers["range"])
        return respond(request)

    archive = files.File("data.zip", 500, "https://x/data.zip")
    http = fake_http(handler)
    out = files.summarize(files.list_archive(http, archive))
    assert out["files"] == 4 and out["identical_files"]["surplus"] == 1 and all(r.startswith("bytes=") for r in asked)
    data, cut = files.read(http, [archive], "data.zip!d/labels.csv")
    assert data.decode() == TABLE and not cut


def test_unreachable_file_server_is_named(scout, monkeypatch, fake_http):
    def blocked(request):
        if str(request.url).endswith("labels.csv"):
            raise httpx.ProxyError("403 Forbidden", request=request)
        return respond(request)

    monkeypatch.setattr("time.sleep", lambda s: None)
    monkeypatch.setattr(cli.sources, "build", lambda names, http=None: build(["physionet"], fake_http(blocked)))
    scout("start", "mini", "--kind", "usability")
    scout("open", "-s", "mini", "physionet:mini")
    code, out = scout("peek", "-s", "mini", "physionet:mini", "labels.csv")
    assert code == 0 and "Not available: physionet.org could not be reached" in out


def test_binary_files_and_archives_are_refused_before_download(scout):
    scout("start", "mini", "--kind", "usability")
    scout("open", "-s", "mini", "physionet:mini")
    assert "files --inside data.zip" in scout("peek", "-s", "mini", "physionet:mini", "data.zip")[1]
    assert "not a text file" in scout("peek", "-s", "mini", "physionet:mini", "data.zip!d/a.png")[1]


def test_labels_in_one_cell_are_counted_with_their_people():
    text = "id,p,codes,fold\n1,a,\"{'AF': 100, 'PVC': 0}\",1\n2,a,\"{'AF': 50}\",2\n3,b,{},1\n4,,AF;SR,1\n"
    rows = files.table("x.csv", text.encode(), False)
    out = {c["label"]: c for c in files.count(rows, "codes", "fold", "p")["counts"]}
    assert out["AF"] == {"label": "AF", "rows": 3, "people": 2, "by": {"1": 2, "2": 1}} and out["PVC"]["rows"] == 1 and out["(none)"]["rows"] == 1
    assert files.overlap(rows, "p", "fold") | {"examples": []} == {"person": "p", "split": "fold", "people": 2, "parts": 2, "in_several_parts": 1, "examples": []}
    with pytest.raises(ValueError, match="No column 'x'"):
        files.count(rows, "x")


def test_split_is_checked_across_two_tables():
    folds, meta = [{"ID": "1", "fold": "1"}, {"ID": "2", "fold": "2"}], [{"ID": "2", "Case": "c"}, {"ID": "1", "Case": "c"}]
    assert files.overlap(files.join(folds, meta), "Case", "fold")["in_several_parts"] == 1
    with pytest.raises(ValueError, match="share no column"):
        files.join(folds, [{"other": "1"}])


def usability(**changes):
    scores = [{"dimension": d, "score": 2, "basis": "record", "reason": "ok"} for d in dossier.DIMENSIONS]
    scores[0] |= {"score": None}
    return {
        "key": "physionet:mini", "verdict": "usable with care", "summary": "s", "content": "c", "scores": scores,
        "usable_for": [{"task": "AF", "why": "w", "how": "h"}], "not_usable_for": [{"task": "Screening", "why": "w", "fix": "f"}],
        "differences": [], "before_use": ["b"], "quotes": ["40 healthy adults", "Labels by one cardiologist"], "scope_note": "n",
    } | changes


def test_usability_flow(scout):
    scout("start", "mini", "--kind", "usability", "--lang", "tr")
    code, out = scout("files", "-s", "mini", "physionet:mini")
    assert code == 1 and "Use `open` first" in out
    _, out = scout("open", "-s", "mini", "https://physionet.org/content/mini/1.1/")
    assert '"versions": [{"version": "1.0", "date": "2023-01-01"}, {"version": "1.1", "date": "2024-05-01"}]' in out
    code, out = scout.submit("mini", usability())
    assert code == 1 and "Labels by one cardiologist" in out  # the README was not read yet
    files_based = usability()
    files_based["scores"][1] |= {"basis": "files"}
    assert "no file of physionet:mini was listed" in scout.submit("mini", files_based)[1]
    assert '"folder_examples": ["rec/"]' in scout("files", "-s", "mini", "physionet:mini")[1]
    assert "rec/r1.hea" in scout("files", "-s", "mini", "physionet:mini", "--inside", "rec")[1]
    assert "500 5000" in scout("peek", "-s", "mini", "physionet:mini", "rec/r1.hea")[1]
    scout("files", "-s", "mini", "physionet:mini", "--inside", "data.zip")
    scout("peek", "-s", "mini", "physionet:mini", "README.txt")
    scout("peek", "-s", "mini", "physionet:mini", "labels.csv")
    scout("measure", "-s", "mini", "physionet:mini", "labels.csv", "--count", "label", "--person", "patient_id", "--split", "label")
    code, text = scout.submit("mini", files_based)
    assert "`label` (satır/kişi): NSR 30/20, AF 10/10" in text and "20 kişi, birden fazla bölümde olan: 10" in text
    assert code == 0 and "**Karar: dikkatle kullanılabilir** · kalite 14/21" in text and "değerlendirilemedi" in text
    assert "`labels.csv`: 40 satır, 3 sütun" in text and "age 20.0%" in text and "fazladan birebir aynı dosya: 1" in text


@pytest.mark.parametrize(
    "changes, problem",
    [
        ({"scores": []}, "each dimension exactly once"),
        ({"not_usable_for": []}, "not_usable_for is empty"),
        ({"usable_for": []}, "usable_for is empty"),
        ({"quotes": ["400 healthy adults"]}, "not verbatim"),
        ({"summary": "see [P9]"}, "[P9] is not among"),
        ({"key": "physionet:other"}, "was not opened"),
    ],
)
def test_unfounded_usability_report_is_sent_back(scout, changes, problem):
    scout("start", "mini", "--kind", "usability")
    scout("open", "-s", "mini", "physionet:mini")
    code, out = scout.submit("mini", usability(**changes))
    assert code == 1 and problem in out


def test_session_of_an_earlier_version_still_opens(scout, tmp_path):
    scout("start", "mini")
    path = tmp_path / "d/work/mini.session.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    del data["kind"], data["evidence"]
    path.write_text(json.dumps(data), encoding="utf-8")
    assert scout("open", "-s", "mini", "physionet:mini")[0] == 0


def history(**study):
    use = {"ref": "P1", "use": "main data", "question": "q", "findings": "AUROC 85.3% on 1234 recordings [P2]", "quote": "a split by patient"} | study
    return {
        "key": "physionet:mini", "summary": "s", "origin": "o", "changes": "c", "studies": [use], "questions_asked": "q",
        "agreements_and_conflicts": "a", "practice_problems": "p", "not_asked": ["x"], "scope_note": "n",
    }


def test_history_flow(scout):
    scout("start", "mini", "--kind", "history")
    scout("open", "-s", "mini", "physionet:mini")
    _, out = scout("used-by", "-s", "mini", "physionet:mini", "--name", "MiniECG", "--sort", "cited")
    assert '"ref": "P1"' in out and '"full_text": "open"' in out
    code, out = scout.submit("mini", history())
    assert code == 1 and "85.3%" not in out.split("not in the text")[0] and "85.3" in out and "quote is not verbatim" in out  # not read yet
    _, out = scout("read", "-s", "mini", "P1", "--about", "MiniECG")
    assert "Methods > Data" in out and "a split by patient" in out and '"full_text": true' in out
    assert "1 of 3 paragraphs" not in out and "MiniECG" in scout("read", "-s", "mini", "P1", "--about", "patient split AUROC")[1]
    assert '"full_text": false' in scout("read", "-s", "mini", "P2")[1]
    assert '"2024": 1, "2025": 2' in scout("cited-by", "-s", "mini", "P1")[1]
    code, out = scout.submit("mini", history(findings="AUROC 0.87"))
    assert code == 1 and "0.87" in out
    code, text = scout.submit("mini", history())
    assert code == 0 and "- 2023-01-01: 1.0" in text and "read: full text · cited by 3" in text and "2024: 1, 2025: 2" in text
    assert "**P1**" in text and "**P2**" in text and "(full text read)" in text


def test_history_can_be_limited_to_the_last_years(scout, monkeypatch, fake_http):
    urls = []
    monkeypatch.setattr(cli, "today_utc", lambda: date(2026, 12, 29))
    monkeypatch.setattr(cli, "Http", lambda **kw: fake_http(lambda r: urls.append(httpx.QueryParams(r.url.query)) or respond(r)))
    assert "since: 2025-12-29 (last 1 years)" in scout("start", "mini", "--kind", "history", "--years", "1")[1]
    scout("open", "-s", "mini", "physionet:mini")
    urls.clear()
    scout("used-by", "-s", "mini", "physionet:mini", "--name", "MiniECG")
    scout("cited-by", "-s", "mini", "P1")
    sent = [u.get("query", "") + u.get("filter", "") for u in urls]
    assert any("FIRST_PDATE:[2025-12-29" in x for x in sent)
    assert sum("from_publication_date:2025-12-29" in x for x in sent) == 2  # used-by and cited-by
    scout("read", "-s", "mini", "P1", "--about", "MiniECG")
    code, out = scout.submit("mini", history())
    assert code == 1 and "before the chosen period" in out and "adding --all-years" in out
    urls.clear()
    scout("used-by", "-s", "mini", "physionet:mini", "--name", "MiniECG", "--all-years")
    assert urls and not any("2025-12-29" in str(u) for u in urls)
    code, text = scout.submit("mini", history(use="introduced it"))
    assert code == 0 and "**Period covered:** 2025-12-29 – 2026-12-29." in text


def test_period_belongs_to_history(scout):
    assert scout("start", "mini", "--kind", "ideas", "--years", "5")[0] == 1
    assert scout("start", "mini", "--kind", "history", "--years", "0")[0] == 1


def test_paper_that_cannot_be_fetched_is_not_called_closed(scout, monkeypatch, fake_http):
    def hanging(request):
        if "fullTextXML" in str(request.url):
            raise httpx.ReadTimeout("slow", request=request)
        return respond(request)

    monkeypatch.setattr("time.sleep", lambda s: None)
    monkeypatch.setattr(cli, "Http", lambda **kw: fake_http(hanging))
    scout("start", "mini", "--kind", "history")
    scout("open", "-s", "mini", "physionet:mini")
    scout("papers", "-s", "mini", "MiniECG")
    code, out = scout("read", "-s", "mini", "P1")
    assert code == 0 and "could not be fetched now" in out and "No open full text" not in out


def ideas(**changes):
    idea = {
        "title": "Idea", "novelty": "moderate", "feasibility": "high", "core_idea": "c", "rationale": "r", "hypothesis": "h",
        "datasets": ["physionet:mini"], "processing": "p", "model": "m", "evaluation": "e", "difference": "unlike [P1]", "closest_work": ["P1"],
        "novelty_searches": ["first query", "second query"], "risks": "r", "first_step": "f",
    } | changes
    return {
        "key": "physionet:mini", "summary": "s", "state_of_the_art": "[P1]", "gaps": [{"gap": "g", "evidence": "[P1]"}], "ideas": [idea],
        "discarded": [{"idea": "old", "why": "done in [P2]"}], "scope_note": "n",
    }


def test_idea_must_survive_real_searches_and_reading(scout):
    scout("start", "mini", "--kind", "ideas")
    scout("open", "-s", "mini", "physionet:mini")
    scout("papers", "-s", "mini", "first query")
    code, out = scout.submit("mini", ideas())
    assert code == 1 and "this search was not run: 'second query'" in out and "P1 was not opened with `read`" in out
    scout("papers", "-s", "mini", "Second query")
    scout("read", "-s", "mini", "P1")
    code, out = scout.submit("mini", ideas(novelty_searches=["first query", "First query"], difference="new", datasets=["physionet:x"]))
    assert code == 1 and "at least two novelty searches" in out and "difference must cite" in out and "physionet:x, which was not opened" in out
    code, text = scout.submit("mini", ideas())
    assert code == 0 and "### 1. Idea" in text and "“second query”" in text and "## Ideas dropped" in text and "**P2**" in text


@pytest.mark.parametrize("kind", ["usability", "history", "ideas"])
def test_rules_exist_for_each_command(scout, kind):
    _, out = scout("rules", kind)
    assert "Evidence rules" in out and '"properties"' in out and len(out) < 30000


def test_skills_use_commands_that_exist(pytestconfig, scout):
    for skill in (pytestconfig.rootpath / ".claude/skills").glob("*/SKILL.md"):
        for command in set(re.findall(r"scout\.py ([a-z-]+)", skill.read_text(encoding="utf-8"))):
            with pytest.raises(SystemExit) as e:
                scout(command, "--help")
            assert e.value.code == 0, (skill, command)


def test_folder_on_this_computer(scout, tmp_path):
    folder = tmp_path / "my study"
    (folder / "rec").mkdir(parents=True)
    (folder / "README.md").write_text("Resting ECG of 20 adults.", encoding="utf-8")
    (folder / "labels.csv").write_text(TABLE, encoding="utf-8")
    (folder / "data.zip").write_bytes(make_zip())
    for name in ("a", "b", "c"):
        (folder / "rec" / f"{name}.dat").write_bytes(b"same" if name != "c" else b"else")
    (folder / "link.csv").symlink_to(tmp_path / "elsewhere.csv")
    scout("start", "mine", "--kind", "usability")
    code, out = scout("open", "-s", "mine", folder)
    assert code == 0 and '"key": "local:my study"' in out and "Resting ECG" in out
    _, out = scout("files", "-s", "mine", "local:my study")
    assert '"files": 6' in out and '"surplus": 1' in out and "link.csv" not in out
    assert '"surplus": 1' in scout("files", "-s", "mine", "local:my study", "--inside", "data.zip")[1]
    assert '"rows": 40' in scout("peek", "-s", "mine", "local:my study", "data.zip!d/labels.csv")[1]
    assert '"rows": 40' in scout("peek", "-s", "mine", "local:my study", "labels.csv")[1]
    assert "Not available" in scout("peek", "-s", "mine", "local:my study", "../report.json")[1]
    report = usability(key="local:my study", quotes=["Resting ECG of 20 adults"])
    code, text = scout.submit("mine", report)
    assert code == 0 and "**my study**" in text and "files last changed" in text and str(tmp_path) not in text

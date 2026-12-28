from datetime import date

import pytest
from pydantic import ValidationError

from dataset_scout.config import Config, load, months_ago
from dataset_scout.llm import is_verbatim
from dataset_scout.models import Dataset, clean_text, contains_term, deduplicate, is_supplement, normalize_doi


def ds(key="a:1", title="A long enough dataset title", **kw):
    source, id_ = key.split(":")
    return Dataset(source, id_, title, "https://x", kw.pop("date", date(2026, 1, 1)), **kw)


def test_term_matches_at_word_start_only():
    assert contains_term("Surface EMG signals", "emg")
    assert contains_term("electromyographic data", "electromyogra")
    assert not contains_term("our sEMG signals", "emg")
    assert not contains_term("dicecgold", "ecg")


@pytest.mark.parametrize("title", ["Data Sheet 1_Within-session.pdf", "Supplementary file 2_x", "Table_3.docx", "Additional file 1: foo"])
def test_article_supplements_are_recognised(title):
    assert is_supplement(title)


@pytest.mark.parametrize("title", ["Tabletop grasping EMG", "Image quality dataset", "Video-PSG: Neonatal Sleep Staging", "Presentation of ECG in athletes"])
def test_real_datasets_are_not_supplements(title):
    assert not is_supplement(title)


def test_deduplicate_by_doi_version_and_title():
    a = ds("figshare:1", doi="10.6084/m9.figshare.1.v1")
    b = ds("datacite:x", "Another title for the same thing", doi="10.6084/m9.figshare.1.v2")
    c = ds("zenodo:9", "A Long Enough Dataset Title!")
    d = ds("zenodo:10", "A genuinely different dataset")
    assert deduplicate([a, b, c, d]) == [a, d]


def test_clean_text_keeps_comparisons():
    assert clean_text("<p>age &lt; 65 and   p<0.05</p>") == "age < 65 and p<0.05"


def test_doi():
    assert normalize_doi("doi:10.18112/OpenNeuro.ds1.v1.0.0") == "10.18112/openneuro.ds1.v1.0.0"
    assert normalize_doi("none") is None


def test_months_ago_handles_short_months_and_year_change():
    assert months_ago(date(2026, 8, 31), 6) == date(2026, 2, 28)
    assert months_ago(date(2026, 3, 15), 6) == date(2025, 9, 15)
    assert months_ago(date(2026, 12, 28), 12) == date(2025, 12, 28)


def test_verbatim_ignores_typography_but_not_content():
    text = "We recorded 12‑lead ECGs from “healthy”  adults (n=40)."
    assert is_verbatim('12-lead ECGs from "healthy" adults', text)
    assert not is_verbatim("12-lead ECGs from 400 adults", text)
    assert not is_verbatim("", text)


def test_shipped_config_is_valid_and_typos_are_rejected(pytestconfig):
    cfg = load(pytestconfig.rootpath / "config.yaml")
    from dataset_scout.sources import build

    assert len(build(cfg.sources)) == len(cfg.sources)
    raw = cfg.model_dump() | {"soruces": []}
    with pytest.raises(ValidationError):
        Config.model_validate(raw)

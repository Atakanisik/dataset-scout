"""Finds which source and id a link, DOI or key points to."""

from __future__ import annotations

import re
from urllib.parse import unquote

from .models import normalize_doi

_LINKS = [
    ("physionet", r"physionet\.org/(?:content|files)/([\w-]+)"),
    ("openneuro", r"openneuro\.org/datasets/(ds\d+)"),
    ("openneuro", r"10\.18112/openneuro\.(ds\d+)"),
    ("mendeley", r"data\.mendeley\.com/(?:public-files/)?datasets/(\w+)"),
    ("mendeley", r"10\.17632/(\w+)"),
    ("zenodo", r"zenodo\.org/(?:api/)?records?/(\d+)"),
    ("zenodo", r"10\.5281/zenodo\.(\d+)"),
    ("figshare", r"figshare\.com/articles/(?:[^/]+/)*?(\d{5,})"),
    ("figshare", r"10\.6084/m9\.figshare\.(?:c\.)?(\d+)"),
    ("huggingface", r"huggingface\.co/datasets/([\w.-]+/[\w.-]+)"),
    ("kaggle", r"kaggle\.com/(?:datasets/)?([\w-]+/[\w-]+)"),
]


def resolve(reference: str, sources: list[str]) -> tuple[str, str]:
    text = unquote(reference.strip())
    name, _, rest = text.partition(":")
    if name in sources and rest:
        return name, rest
    for source, pattern in _LINKS:
        if m := re.search(pattern, text, re.I):
            return source, m[1]
    if doi := normalize_doi(text):
        return ("physionet" if doi.startswith("10.13026/") else "datacite"), doi
    raise ValueError(f"Not a dataset link, DOI, key or existing folder: {reference!r}. To look up a name, use `find`.")

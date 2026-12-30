from __future__ import annotations

import html
import re
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from datetime import date

# "first":      the record's first publication date is known
# "version":    date of this version, the dataset itself may be older
# "updated":    the source only gives the date of the last update
# "registered": date the DOI was registered, the data may be older
DATE_LABELS = {
    "first": "published",
    "version": "this version published",
    "updated": "last updated",
    "modified": "files last changed",
    "registered": "DOI registered, data may be older",
}


@dataclass
class Dataset:
    source: str
    id: str
    title: str
    url: str
    date: date
    date_kind: str = "first"
    description: str = ""
    doi: str | None = None
    license: str | None = None
    access: str | None = None
    size_bytes: int | None = None
    authors: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    version: str | None = None
    version_date: date | None = None  # if a new version came out after first publication
    extra: dict = field(default_factory=dict)

    @property
    def key(self) -> str:
        return f"{self.source}:{self.id}"

    @property
    def seen_key(self) -> str:
        """Includes the version, so that a new version can be reported again."""
        return f"{self.key}@{self.version}" if self.version else self.key

    @property
    def latest_date(self) -> date:
        return self.version_date or self.date

    def describe_date(self, t: Callable[[str], str] = str) -> str:
        text = f"{self.date.isoformat()} ({t(DATE_LABELS[self.date_kind])})"
        if self.version_date:
            text += f", {t('new version')} {self.version_date.isoformat()}"
        return text

    @property
    def search_text(self) -> str:
        return " ".join([self.title, self.description, " ".join(self.tags)])

    def as_dict(self, max_description: int | None = None) -> dict:
        d = {k: v for k, v in asdict(self).items() if v not in (None, "", [], {})}
        d.pop("date_kind", None)
        d.pop("version_date", None)
        d["date"] = self.describe_date()
        d["key"] = self.key
        if not self.description:
            d["description"] = "[no description at the source]"
        elif max_description and len(self.description) > max_description:
            d["description"] = self.description[:max_description] + " […description cut here]"
        return d


def clean_text(raw: str | None) -> str:
    """Strips HTML tags and collapses whitespace."""
    if not raw:
        return ""
    text = re.sub(r"<(script|style)\b.*?</\1>", " ", raw, flags=re.S | re.I)
    text = re.sub(r"</?[a-zA-Z][^>]*>", " ", text)
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def parse_date(raw: str | None) -> date | None:
    if not raw:
        return None
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", str(raw))
    if not m:
        return None
    try:
        return date(*map(int, m.groups()))
    except ValueError:
        return None


def normalize_doi(raw: str | None) -> str | None:
    if not raw:
        return None
    m = re.search(r"10\.\d{4,9}/\S+", str(raw))
    return m.group(0).rstrip(".,;)").lower() if m else None


def base_doi(doi: str) -> str:
    """Drops the version suffix: 10.1/abc.v1.0.8 -> 10.1/abc, dandi.000954/0.261228.1506 -> dandi.000954"""
    return re.sub(r"([./]v\d+(\.\d+)*|(?<=dandi\.\d{6})/\d+\.\d+\.\d+)$", "", doi)


def _pattern(phrase: str) -> str:
    """Matches from the start of a word ("radiograph" → "radiographs"). Phrases of up to 3 letters, such as "CT" or
    "EMG", count as whole words; otherwise "ct" would also match "ctDNA"."""
    words = r"[\s_-]+".join(re.escape(w) for w in phrase.lower().split())
    return rf"(?<![a-z0-9]){words}" + (r"s?(?![a-z0-9])" if len(phrase) <= 3 else "")


def contains_term(text: str, term: str) -> bool:
    """For search: does every word of the term occur in the text? They need not be adjacent."""
    text = text.lower()
    return all(re.search(_pattern(w), text) for w in term.split())


def contains_phrase(text: str, phrase: str) -> bool:
    """For filtering and classification: does the phrase occur in the text as is, words adjacent?"""
    return bool(re.search(_pattern(phrase), text.lower()))


# Paper supplements uploaded automatically to Figshare and Zenodo: not datasets in their own right.
_SUPPLEMENT = re.compile(
    r"^\s*(data ?sheet|supplementary|supplemental|supporting information|additional file"
    r"|(table|image|figure|presentation|video|appendix)[\s_]*s?\d+(?![a-z]))",
    re.I,
)


def is_supplement(title: str) -> bool:
    return bool(_SUPPLEMENT.match(title))


_ARTICLE_TITLE = re.compile(
    r"\b((systematic|scoping|narrative|literature|critical) review|review of the (recent )?literature|meta-analysis|case report|bibliometric)\b", re.I
)


def is_article(title: str, files: list[str] | None = None) -> bool:
    """A paper uploaded as a dataset: its title says review or case report, or it contains only text documents."""
    only_documents = bool(files) and all(f.lower().endswith((".pdf", ".doc", ".docx")) for f in files)
    return only_documents or bool(_ARTICLE_TITLE.search(title))


def deduplicate(datasets: list[Dataset]) -> list[Dataset]:
    """Keeps the first when the same DOI or title turns up in several sources."""
    seen: set[str] = set()
    out = []
    for d in datasets:
        title = re.sub(r"\W+", "", d.title.lower())
        marks = {d.key}
        if d.doi:
            marks.add("doi:" + base_doi(d.doi))
        if len(title) > 20:
            marks.add("title:" + title)
        if marks & seen:
            continue
        seen |= marks
        out.append(d)
    return out

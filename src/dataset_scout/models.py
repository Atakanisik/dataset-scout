from __future__ import annotations

import html
import re
from dataclasses import asdict, dataclass, field
from datetime import date

# "first":   kaydın ilk yayın tarihi biliniyor
# "version": eldeki sürümün tarihi, veri setinin aslı daha eski olabilir
# "updated": kaynak yalnızca son güncelleme tarihini veriyor
# "registered": DOI'nin kaydedildiği tarih, veri daha eski olabilir
DATE_LABELS = {
    "first": "yayın",
    "version": "bu sürümün yayını",
    "updated": "son güncelleme",
    "registered": "DOI kaydı, veri daha eski olabilir",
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
    version_date: date | None = None  # ilk yayından sonra yeni sürüm çıktıysa
    extra: dict = field(default_factory=dict)

    @property
    def key(self) -> str:
        return f"{self.source}:{self.id}"

    @property
    def seen_key(self) -> str:
        """Yeni sürüm yayımlandığında yeniden bildirilebilmesi için sürümü de içerir."""
        return f"{self.key}@{self.version}" if self.version else self.key

    @property
    def latest_date(self) -> date:
        return self.version_date or self.date

    @property
    def date_text(self) -> str:
        text = f"{self.date.isoformat()} ({DATE_LABELS[self.date_kind]})"
        if self.version_date:
            text += f", yeni sürüm {self.version_date.isoformat()}"
        return text

    @property
    def search_text(self) -> str:
        return " ".join([self.title, self.description, " ".join(self.tags)])

    def as_dict(self, max_description: int | None = None) -> dict:
        d = {k: v for k, v in asdict(self).items() if v not in (None, "", [], {})}
        d.pop("date_kind", None)
        d.pop("version_date", None)
        d["date"] = self.date_text
        d["key"] = self.key
        if not self.description:
            d["description"] = "[kaynakta açıklama yok]"
        elif max_description and len(self.description) > max_description:
            d["description"] = self.description[:max_description] + " […açıklama burada kısaltıldı]"
        return d


def clean_text(raw: str | None) -> str:
    """HTML etiketlerini atar, boşlukları sadeleştirir."""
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
    """Sürüm ekini atar: 10.1/abc.v1.0.8 -> 10.1/abc, dandi.000954/0.261228.1506 -> dandi.000954"""
    return re.sub(r"([./]v\d+(\.\d+)*|(?<=dandi\.\d{6})/\d+\.\d+\.\d+)$", "", doi)


def _pattern(phrase: str) -> str:
    """Kelime başından eşler ("radiograph" → "radiographs"). "CT", "EMG" gibi 3 harfe kadar olan ifadeler
    tam kelime sayılır, yoksa "ct" "ctDNA"yı da bulurdu."""
    words = r"[\s_-]+".join(re.escape(w) for w in phrase.lower().split())
    return rf"(?<![a-z0-9]){words}" + (r"s?(?![a-z0-9])" if len(phrase) <= 3 else "")


def contains_term(text: str, term: str) -> bool:
    """Arama için: terimin her kelimesi metinde geçiyor mu? Yan yana olmaları gerekmez."""
    text = text.lower()
    return all(re.search(_pattern(w), text) for w in term.split())


def contains_phrase(text: str, phrase: str) -> bool:
    """Süzme ve sınıflama için: ifade metinde aynen, yan yana geçiyor mu?"""
    return bool(re.search(_pattern(phrase), text.lower()))


# Figshare ve Zenodo'ya otomatik yüklenen makale ekleri: tek başına veri seti değiller.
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
    """Veri seti diye yüklenmiş makale: başlığı derleme/olgu sunumu ya da içinde yalnızca metin belgesi var."""
    only_documents = bool(files) and all(f.lower().endswith((".pdf", ".doc", ".docx")) for f in files)
    return only_documents or bool(_ARTICLE_TITLE.search(title))


def deduplicate(datasets: list[Dataset]) -> list[Dataset]:
    """Aynı DOI veya aynı başlık birden çok kaynakta çıkarsa ilkini tutar."""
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

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field

from .models import Dataset, contains_phrase, is_article

Effort = Literal["low", "medium", "high", "xhigh", "max"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Axis(Strict):
    """A subdivision of a category, e.g. "Modality" → {CT: [...], MRI: [...]}."""

    name: str
    values: dict[str, list[str]] = Field(min_length=1)

    def classify(self, d: Dataset) -> list[str]:
        """Looks at the title first: not every organ named in the description is what the dataset is about."""
        for text in (d.title, d.search_text):
            if hits := [v for v, words in self.values.items() if _any(text, words)]:
                return hits
        return []


class Category(Strict):
    name: str
    queries: list[str] = Field(min_length=1)
    keywords: list[str] = Field(min_length=1)
    context: list[str] = []
    exclude: list[str] = []
    axes: list[Axis] = []

    def matches(self, d: Dataset) -> bool:
        text = d.search_text
        if is_article(d.title) or not _any(text, self.keywords) or _any(text, self.exclude):
            return False
        # Context cannot be checked in a record without a description; leave it to the assessment instead of dropping it.
        return not self.context or len(d.description) < 60 or _any(text, self.context)

    def classify(self, d: Dataset) -> dict[str, list[str]]:
        return {axis.name: axis.classify(d) for axis in self.axes}


def _any(text: str, phrases: list[str]) -> bool:
    return any(contains_phrase(text, p) for p in phrases)


class Scan(Strict):
    days: int = Field(14, ge=1)
    per_query_limit: int = Field(50, ge=1)
    max_evaluate: int = Field(60, ge=1)


class Ask(Strict):
    recent_months: int = Field(6, ge=1)
    max_steps: int = Field(30, ge=5)


class Model(Strict):
    triage: str = "claude-opus-5-6"
    research: str = "claude-opus-5-6"
    triage_effort: Effort = "medium"
    research_effort: Effort = "high"


class Config(Strict):
    categories: dict[str, Category] = Field(min_length=1)
    sources: list[str] = Field(min_length=1)
    language: str = Field("en", min_length=2)
    scan: Scan = Scan()
    ask: Ask = Ask()
    model: Model = Model()


def load(path: Path) -> Config:
    return Config.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))


def months_ago(today: date, months: int) -> date:
    y, m = divmod(today.year * 12 + today.month - 1 - months, 12)
    for day in range(today.day, 0, -1):
        try:
            return date(y, m + 1, day)
        except ValueError:
            continue
    raise AssertionError("unreachable")

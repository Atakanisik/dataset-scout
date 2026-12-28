from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field

from .models import Dataset, contains_term

Effort = Literal["low", "medium", "high", "xhigh", "max"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Category(Strict):
    name: str
    queries: list[str] = Field(min_length=1)
    keywords: list[str] = Field(min_length=1)
    exclude: list[str] = []

    def matches(self, d: Dataset) -> bool:
        text = d.search_text
        return any(contains_term(text, k) for k in self.keywords) and not any(
            contains_term(text, k) for k in self.exclude
        )


class Scan(Strict):
    days: int = Field(14, ge=1)
    per_query_limit: int = Field(50, ge=1)
    max_evaluate: int = Field(40, ge=1)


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

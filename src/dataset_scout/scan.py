"""Günlük tarama: yeni kayıtları bul, daha önce bildirilenleri çıkar, kalanları değerlendir."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

import anthropic

from .catalog import Catalog
from .config import Config
from .llm import ModelError, Usage
from .models import Dataset
from .triage import Evaluation, evaluate


class SeenStore:
    """Daha önce bildirilen veri setleri. Depoya commit'lenir ki aynı kayıt iki kez bildirilmesin."""

    def __init__(self, path: Path):
        self.path = path
        self.items: dict[str, str] = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}

    def add(self, datasets: list[Dataset], today: date) -> None:
        for d in datasets:
            self.items.setdefault(d.seen_key, today.isoformat())
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.items, indent=0, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
        tmp.replace(self.path)


@dataclass
class ScanResult:
    found: list[tuple[Dataset, list[str]]]
    problems: dict[str, str]
    evaluations: dict[str, Evaluation] = field(default_factory=dict)
    model_error: str | None = None


def collect(cfg: Config, catalog: Catalog, seen: SeenStore, today: date, days: int, categories: list[str], log: Callable[[str], None]) -> ScanResult:
    since = today - timedelta(days=days)
    matched: dict[str, tuple[Dataset, list[str]]] = {}
    problems: dict[str, str] = {}
    for key in categories:
        category = cfg.categories[key]
        log(f"taranıyor: {category.name}")
        result = catalog.search(category.queries, since, None, cfg.scan.per_query_limit)
        problems |= result.problems
        for d in result.datasets:
            if d.seen_key in seen.items:
                continue
            if d.source == "figshare":  # arama sonucu açıklama içermiyor; süzmek için gerekli
                try:
                    catalog.details(d.key)
                except Exception as e:
                    problems["figshare"] = f"bazı ayrıntılar alınamadı: {type(e).__name__}"
            if category.matches(d):
                matched.setdefault(d.key, (d, []))[1].append(key)
    found = sorted(matched.values(), key=lambda x: x[0].latest_date, reverse=True)
    return ScanResult(found, problems)


def assess(client, cfg: Config, catalog: Catalog, result: ScanResult, usage: Usage, log: Callable[[str], None]) -> None:
    # Sınır aşılırsa kalanlar sonraki güne kalır; tarama penceresinden çıkmasınlar diye en eskiler önce.
    chosen = sorted((d for d, _ in result.found), key=lambda d: d.latest_date)[: cfg.scan.max_evaluate]
    for d in chosen:
        try:
            catalog.details(d.key)
        except Exception as e:
            log(f"{d.key} ayrıntısı alınamadı ({type(e).__name__}), eldeki açıklamayla değerlendiriliyor")
    log(f"{len(chosen)} veri seti değerlendiriliyor")
    try:
        result.evaluations = evaluate(client, cfg, chosen, usage)
    except (ModelError, anthropic.APIError) as e:
        result.model_error = str(e)

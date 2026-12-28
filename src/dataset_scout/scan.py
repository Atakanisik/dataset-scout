"""Günlük tarama: yeni kayıtları bul, daha önce bildirilenleri çıkar, kalanları değerlendir."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

from .catalog import Catalog
from .config import Config
from .llm import ModelError, Usage
from .models import Dataset
from .triage import Evaluation, evaluate


STARTED = "_started"  # seen.json'da ilk taramanın tarihi
FIRST_RUN_DAYS = 3


class SeenStore:
    """Daha önce bildirilen veri setleri. Depoya commit'lenir ki aynı kayıt iki kez bildirilmesin."""

    def __init__(self, path: Path):
        self.path = path
        self.items: dict[str, str] = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}

    def window(self, today: date, days: int) -> date:
        """Taramanın başlangıç tarihi. İlk kurulumda haftalarca birikmiş kayıt yeni çıkanların önüne geçmesin."""
        started = date.fromisoformat(self.items.get(STARTED, today.isoformat()))
        return max(today - timedelta(days=days), started - timedelta(days=FIRST_RUN_DAYS))

    def add(self, datasets: list[Dataset], today: date) -> None:
        self.items.setdefault(STARTED, today.isoformat())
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
    # key -> {eksen: değerler}; ilk kategorinin eksenlerine göre
    labels: dict[str, dict[str, list[str]]] = field(default_factory=dict)

    def add(self, evaluations: dict[str, Evaluation]) -> None:
        self.evaluations |= evaluations
        for key, e in evaluations.items():
            # Modelin sınıflaması anahtar kelimeden iyidir; boş bıraktığı eksende anahtar kelime kalır.
            self.labels.setdefault(key, {}).update({axis: v for axis, v in e.labels.items() if v})
    model_error: str | None = None


def collect(cfg: Config, catalog: Catalog, seen: SeenStore, since: date, categories: list[str], log: Callable[[str], None]) -> ScanResult:
    matched: dict[str, tuple[Dataset, list[str]]] = {}
    problems: dict[str, str] = {}
    capped: dict[str, list[str]] = {}
    for key in categories:
        category = cfg.categories[key]
        log(f"taranıyor: {category.name}")
        result = catalog.search(category.queries, since, None, cfg.scan.per_query_limit)
        problems |= result.problems
        for name, term in result.truncated:
            capped.setdefault(name, []).append(term)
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
    for name, terms in capped.items():
        note = f"sonuç sınırına ulaşıldı, devamı olabilir: {', '.join(terms)}"
        problems[name] = f"{problems[name]}; {note}" if name in problems else note
    labels = {d.key: cfg.categories[cats[0]].classify(d) for d, cats in found}
    return ScanResult(found, problems, labels=labels)


def assess(client, cfg: Config, catalog: Catalog, result: ScanResult, usage: Usage, log: Callable[[str], None]) -> None:
    import anthropic

    chosen = choose(cfg, catalog, result, log)
    log(f"{len(chosen)} veri seti değerlendiriliyor")
    try:
        categories = {d.key: cats for d, cats in result.found}
        result.add(evaluate(client, cfg, chosen, categories, usage))
    except (ModelError, anthropic.APIError) as e:
        result.model_error = str(e)


def choose(cfg: Config, catalog: Catalog, result: ScanResult, log: Callable[[str], None]) -> list[Dataset]:
    """Bu çalıştırmada değerlendirilecekleri seçer ve açıklamalarını tamamlar."""
    # Sınır aşılırsa kalanlar sonraki güne kalır; tarama penceresinden çıkmasınlar diye en eskiler önce.
    chosen = sorted((d for d, _ in result.found), key=lambda d: d.latest_date)[: cfg.scan.max_evaluate]
    for d in chosen:
        try:
            catalog.details(d.key)
        except Exception as e:
            log(f"{d.key} ayrıntısı alınamadı ({type(e).__name__}), eldeki açıklamayla değerlendiriliyor")
    return chosen

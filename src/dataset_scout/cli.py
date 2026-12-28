from __future__ import annotations

import argparse
import re
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import anthropic

from . import render, sources
from .catalog import Catalog
from .config import Config, load
from .http import Http
from .literature import Literature
from .llm import ModelError, Usage, make_client
from .research import Session, run
from .scan import SeenStore, assess, collect


def log(message: str) -> None:
    print(f"· {message}", file=sys.stderr, flush=True)


def today_utc() -> date:
    return datetime.now(timezone.utc).date()


def cmd_sources(args, cfg: Config) -> int:
    ok = True
    since = today_utc() - timedelta(days=90)
    for source in sources.build(cfg.sources):
        result = Catalog([source]).search(["ECG"], since, None, 5)
        if result.problems:
            ok = False
            print(f"✗ {source.name}: {result.problems[source.name]}")
        else:
            newest = max((d.latest_date for d in result.datasets), default=None)
            print(f"✓ {source.name}: son 90 günde 'ECG' için {len(result.datasets)} örnek sonuç, en yenisi {newest or '-'}")
    return 0 if ok else 1


def cmd_search(args, cfg: Config) -> int:
    since = today_utc() - timedelta(days=args.days) if args.days else None
    result = Catalog(sources.build(cfg.sources)).search(args.terms, since, None, args.limit)
    for d in sorted(result.datasets, key=lambda d: d.latest_date, reverse=True):
        print(f"{d.latest_date}  {d.source:<12} {d.title}\n{'':12}{d.url}")
    for name, why in result.problems.items():
        log(f"{name}: {why}")
    return 0


def cmd_scan(args, cfg: Config) -> int:
    today = today_utc()
    unknown = set(args.category or []) - set(cfg.categories)
    if unknown:
        raise ValueError(f"Bilinmeyen kategori: {', '.join(sorted(unknown))}. Geçerli olanlar: {', '.join(cfg.categories)}")
    catalog, seen = Catalog(sources.build(cfg.sources)), SeenStore(args.data / "seen.json")
    since = today - timedelta(days=args.days) if args.days else seen.window(today, cfg.scan.days)
    log(f"{since} ve sonrası taranıyor")
    result = collect(cfg, catalog, seen, since, args.category or list(cfg.categories), log)
    for name, why in result.problems.items():
        log(f"{name}: {why}")
    if len(result.problems) == len(cfg.sources):
        print("Hiçbir kaynağa ulaşılamadı.", file=sys.stderr)
        return 1
    if not result.found:
        log("yeni veri seti yok")
        return 0
    usage = Usage()
    if not args.no_llm:
        assess(make_client(), cfg, catalog, result, usage, log)
        log(f"model kullanımı: {usage}")
        if result.model_error:
            # Kayıtlar "görüldü" sayılmaz; bir sonraki çalıştırmada yeniden değerlendirilir.
            print(f"Model değerlendirmesi başarısız: {result.model_error}", file=sys.stderr)
            return 1
    text = render.daily(cfg, today, result, used_model=not args.no_llm)
    args.reports.mkdir(parents=True, exist_ok=True)
    path = _free_path(args.reports / f"{today.isoformat()}.md")
    path.write_text(text, encoding="utf-8")
    # Değerlendirilemeyenler "görüldü" sayılmaz, sonraki çalıştırmada sıraya girer.
    seen.add([d for d, _ in result.found if args.no_llm or d.key in result.evaluations], today)
    print(path)
    return 0


def cmd_ask(args, cfg: Config) -> int:
    if args.months:
        cfg.ask.recent_months = args.months
    http, usage = Http(), Usage()
    session = Session(cfg, Catalog(sources.build(cfg.sources, http)), Literature(http), today_utc(), log)
    try:
        run(make_client(), cfg, session, args.goal, usage)
    finally:
        log(f"model kullanımı: {usage}")
    text = render.research(session, args.goal)
    slug = re.sub(r"[^a-z0-9]+", "-", args.goal.lower().translate(str.maketrans("çğıöşü", "cgiosu"))).strip("-")[:50]
    args.reports.mkdir(parents=True, exist_ok=True)
    path = _free_path(args.reports / f"hedef-{session.today}-{slug or 'rapor'}.md")
    path.write_text(text, encoding="utf-8")
    print(text)
    log(f"kaydedildi: {path}")
    return 0


def _free_path(path: Path) -> Path:
    """Aynı gün ikinci kez çalıştırılırsa önceki raporun üstüne yazmaz."""
    candidate, n = path, 2
    while candidate.exists():
        candidate, n = path.with_stem(f"{path.stem}-{n}"), n + 1
    return candidate


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="scout", description="Açık bilimsel veri setlerini tarar ve değerlendirir.")
    p.add_argument("--config", type=Path, default=Path("config.yaml"))
    p.add_argument("--reports", type=Path, default=Path("reports"))
    p.add_argument("--data", type=Path, default=Path("data"))
    sub = p.add_subparsers(required=True)

    s = sub.add_parser("ask", help="hedefini söyle; uygun veri setlerini ve çalışma önerilerini al")
    s.add_argument("goal")
    s.add_argument("--months", type=int, help="'yeni' sayılan süre (varsayılan: config.yaml)")
    s.set_defaults(fn=cmd_ask)

    s = sub.add_parser("scan", help="kategorilerdeki yeni veri setlerini bul ve değerlendir")
    s.add_argument("--no-llm", action="store_true", help="modeli kullanmadan yalnızca listele (API anahtarı gerekmez)")
    s.add_argument("--days", type=int, help="kaç gün geriye bakılsın (varsayılan: config.yaml)")
    s.add_argument("--category", action="append", help="yalnızca bu kategori (birden çok kez verilebilir)")
    s.set_defaults(fn=cmd_scan)

    s = sub.add_parser("search", help="model kullanmadan doğrudan ara (API anahtarı gerekmez)")
    s.add_argument("terms", nargs="+")
    s.add_argument("--days", type=int)
    s.add_argument("--limit", type=int, default=10, help="kaynak başına sonuç")
    s.set_defaults(fn=cmd_search)

    sub.add_parser("sources", help="kaynakların çalışıp çalışmadığını sına").set_defaults(fn=cmd_sources)

    args = p.parse_args(argv)
    try:
        return args.fn(args, load(args.config))
    except anthropic.AuthenticationError:
        print("API anahtarı geçersiz.", file=sys.stderr)
    except anthropic.RateLimitError:
        print("API hız veya harcama sınırına takıldı; biraz sonra yeniden deneyin.", file=sys.stderr)
    except anthropic.APIStatusError as e:
        print(f"API hatası ({e.status_code}): {e.message}", file=sys.stderr)
    except anthropic.APIConnectionError:
        print("API'ye bağlanılamadı.", file=sys.stderr)
    except (ModelError, ValueError, FileNotFoundError) as e:
        print(f"Hata: {e}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())

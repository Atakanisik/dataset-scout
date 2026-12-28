from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from pydantic import BaseModel, ValidationError

from . import render, sources, triage
from .catalog import Catalog
from .config import Config, load
from .http import Http
from .literature import Literature
from .llm import ModelError, Usage, make_client
from .research import CRITERIA, Report, Session, run
from .scan import SeenStore, assess, choose, collect
from .workspace import Pending, load_session, locked, save_session, slugify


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
    catalog, seen = Catalog(sources.build(cfg.sources)), SeenStore(args.data / "seen.json")
    result = collect(cfg, catalog, seen, _since(args, cfg, seen, today), _categories(args, cfg), log)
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
    path = _save_daily(args, cfg, today, result, used_model=not args.no_llm)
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
    path = _write_research(args, session, args.goal)
    print(path.read_text(encoding="utf-8"))
    log(f"kaydedildi: {path}")
    return 0


def _write_research(args, session: Session, goal: str) -> Path:
    args.reports.mkdir(parents=True, exist_ok=True)
    path = _free_path(args.reports / f"hedef-{session.today}-{slugify(goal)}.md")
    path.write_text(render.research(session, goal), encoding="utf-8")
    return path


# --- Claude Code akışı: aynı arama, denetim ve rapor; düşünen taraf API yerine Claude Code'daki Claude.

BATCH = 6
MAX_DESCRIPTION = 3000  # bir grup, Claude Code'un komut çıktısı sınırına (30.000 karakter) sığsın


def cmd_rules(args, cfg: Config) -> int:
    text, model = (CRITERIA, Report) if args.kind == "research" else (triage.SYSTEM, triage.Batch)
    print(f"{text}\n\nTeslim edilecek JSON'un şeması:\n{json.dumps(model.model_json_schema(), ensure_ascii=False)}")
    return 0


def _read_json(path: Path, model: type[BaseModel]):
    try:
        return model.model_validate_json(path.read_text(encoding="utf-8"))
    except ValidationError as e:
        problems = [f"{'.'.join(map(str, x['loc'])) or 'dosya'}: {x['msg']}" for x in e.errors()[:15]]
        raise ValueError("JSON şemaya uymuyor:\n- " + "\n- ".join(problems)) from None


def _work(args) -> Path:
    return args.data / "work"


def cmd_start(args, cfg: Config) -> int:
    if args.months:
        cfg.ask.recent_months = args.months
    http = Http(cache=args.data / ".cache")
    session = Session(cfg, Catalog(sources.build(cfg.sources, http)), Literature(http), today_utc(), log)
    with locked(_work(args)):
        path = _free_path(_work(args) / f"{slugify(args.goal)}.session.json")
        save_session(path, args.goal, session)
    print(f"oturum: {path.name.removesuffix('.session.json')}")
    print(f"bugün: {session.today} · son dönem: {session.recent_since} ve sonrası · kaynaklar: {', '.join(cfg.sources)}")
    return 0


def _step(args, cfg: Config, action) -> int:
    http = Http(cache=args.data / ".cache")
    with locked(_work(args)):
        path = _work(args) / f"{args.session}.session.json"
        goal, session = load_session(path, cfg, Catalog(sources.build(cfg.sources, http)), Literature(http), log)
        code = action(session, goal)
        save_session(path, goal, session)
    return code


def cmd_find(args, cfg: Config) -> int:
    return _step(args, cfg, lambda s, _: print(s.call("search_datasets", args.terms, args.period, args.source, args.limit)) or 0)


def cmd_show(args, cfg: Config) -> int:
    return _step(args, cfg, lambda s, _: print(s.call("get_dataset_details", args.key)) or 0)


def cmd_papers(args, cfg: Config) -> int:
    return _step(args, cfg, lambda s, _: print(s.call("search_literature", args.query, args.from_year, args.limit)) or 0)


def cmd_used_by(args, cfg: Config) -> int:
    return _step(args, cfg, lambda s, _: print(s.call("find_papers_using_dataset", args.key)) or 0)


def cmd_submit(args, cfg: Config) -> int:
    report = _read_json(args.file, Report)

    def action(session: Session, goal: str) -> int:
        print(session.call("submit_report", report))
        if session.report is None:
            return 1
        print(f"rapor: {_write_research(args, session, goal)}")
        if session.unresolved:
            print("Uyarı: rapor denetimden tam geçmedi, sorunlar raporun başında yazıyor.")
        return 0

    return _step(args, cfg, action)


def cmd_collect(args, cfg: Config) -> int:
    today, seen = today_utc(), SeenStore(args.data / "seen.json")
    since = _since(args, cfg, seen, today)
    catalog = Catalog(sources.build(cfg.sources))
    with locked(_work(args)):
        result = collect(cfg, catalog, seen, since, _categories(args, cfg), log)
        if len(result.problems) == len(cfg.sources) and not result.found:
            print("Hiçbir kaynaktan sonuç alınamadı:")
            for name, why in result.problems.items():
                print(f"- {name}: {why}")
            return 1
        if args.max:
            cfg.scan.max_evaluate = args.max
        pending = Pending(_work(args) / "pending.json", today, result, [d.key for d in choose(cfg, catalog, result, log)])
        pending.save()
    print(f"{len(result.found)} yeni veri seti, {len(pending.chosen)} tanesi değerlendirilecek ({-(-len(pending.chosen) // BATCH)} grup).")
    for name, why in result.problems.items():
        print(f"- eksik kaynak {name}: {why}")
    return 0


def cmd_next(args, cfg: Config) -> int:
    pending = Pending.load(_work(args) / "pending.json")
    waiting = pending.waiting()
    if not waiting:
        print("Değerlendirilecek kayıt kalmadı. `publish` ile raporu yayımla.")
        return 0
    categories = {d.key: cats for d, cats in pending.result.found}
    print(f"Kalan: {len(waiting)}. Bu grup: {min(BATCH, len(waiting))}.\n")
    print(triage.describe(cfg, waiting[:BATCH], categories, MAX_DESCRIPTION))
    return 0


def cmd_evaluate(args, cfg: Config) -> int:
    batch = _read_json(args.file, triage.Batch)
    with locked(_work(args)):
        pending = Pending.load(_work(args) / "pending.json")
        found = {d.key: (d, cats) for d, cats in pending.result.found if d.key in pending.chosen}
        accepted, rejected = {}, []
        for e in batch.degerlendirmeler:
            if e.key not in found:
                rejected.append(f"{e.key}: bu taramada yok")
            elif triage.quote_is_invented(e, found[e.key][0]):
                rejected.append(f"{e.key}: alıntı kayıtta birebir geçmiyor: {e.alinti[:120]!r}")
            else:
                accepted[e.key] = triage.keep_known_labels(e, cfg.categories[found[e.key][1][0]])
        pending.result.add(accepted)
        pending.save()
    print(f"{len(accepted)} değerlendirme kabul edildi, {len(pending.waiting())} kayıt kaldı.")
    if rejected:
        print("Kabul edilmeyenler, düzeltip yeniden gönder:\n- " + "\n- ".join(rejected))
    return 1 if rejected else 0


def cmd_publish(args, cfg: Config) -> int:
    with locked(_work(args)):
        pending = Pending.load(_work(args) / "pending.json")
        result = pending.result
        if (waiting := pending.waiting()) and not args.partial:
            raise ValueError(f"{len(waiting)} kayıt değerlendirilmedi. `next` ile sürdür ya da `publish --partial` ile kalanları sonraki güne bırak.")
        if result.found:
            path = _save_daily(args, cfg, pending.today, result, used_model=True)
            counts = {k: sum(e.karar == k for e in result.evaluations.values()) for k in render.KARAR}
            print(f"rapor: {path}")
            print(", ".join(f"{render.KARAR[k]}: {n}" for k, n in counts.items()))
        else:
            print("Yeni veri seti yok, rapor yazılmadı.")
        pending.path.unlink()
    return 0


def _save_daily(args, cfg: Config, today: date, result, used_model: bool) -> Path:
    args.reports.mkdir(parents=True, exist_ok=True)
    path = _free_path(args.reports / f"{today.isoformat()}.md")
    path.write_text(render.daily(cfg, today, result, used_model), encoding="utf-8")
    # Değerlendirilemeyenler "görüldü" sayılmaz, sonraki çalıştırmada sıraya girer.
    SeenStore(args.data / "seen.json").add([d for d, _ in result.found if not used_model or d.key in result.evaluations], today)
    return path


def _categories(args, cfg: Config) -> list[str]:
    if unknown := set(args.category or []) - set(cfg.categories):
        raise ValueError(f"Bilinmeyen kategori: {', '.join(sorted(unknown))}. Geçerli olanlar: {', '.join(cfg.categories)}")
    return args.category or list(cfg.categories)


def _since(args, cfg: Config, seen: SeenStore, today: date) -> date:
    since = today - timedelta(days=args.days) if args.days else seen.window(today, cfg.scan.days)
    log(f"{since} ve sonrası taranıyor")
    return since


def _free_path(path: Path) -> Path:
    """Aynı gün ikinci kez çalıştırılırsa önceki raporun üstüne yazmaz."""
    candidate, n = path, 2
    while candidate.exists():
        first, dot, rest = path.name.partition(".")
        candidate, n = path.with_name(f"{first}-{n}{dot}{rest}"), n + 1
    return candidate


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="scout", description="Açık bilimsel veri setlerini tarar ve değerlendirir.")
    p.add_argument("--config", type=Path, default=Path("config.yaml"))
    p.add_argument("--reports", type=Path, default=Path("reports"))
    p.add_argument("--data", type=Path, default=Path("data"))
    sub = p.add_subparsers(required=True)

    s = sub.add_parser("ask", help="[API anahtarı ister] hedefini söyle; uygun veri setlerini ve çalışma önerilerini al")
    s.add_argument("goal")
    s.add_argument("--months", type=int, help="'yeni' sayılan süre (varsayılan: config.yaml)")
    s.set_defaults(fn=cmd_ask)

    s = sub.add_parser("scan", help="[API anahtarı ister, --no-llm hariç] kategorilerdeki yeni veri setlerini bul ve değerlendir")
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

    # Claude Code'un adım adım kullandığı komutlar (.claude/skills)
    s = sub.add_parser("rules", help="değerlendirme ölçütleri ve teslim şeması")
    s.add_argument("kind", choices=["research", "triage"])
    s.set_defaults(fn=cmd_rules)

    s = sub.add_parser("start", help="hedef araştırması için oturum aç")
    s.add_argument("goal")
    s.add_argument("--months", type=int)
    s.set_defaults(fn=cmd_start)

    def step(name: str, help: str, fn) -> argparse.ArgumentParser:
        s = sub.add_parser(name, help=help)
        s.add_argument("-s", "--session", required=True, help="start'ın yazdığı oturum adı")
        s.set_defaults(fn=fn)
        return s

    s = step("find", "oturumda veri seti ara", cmd_find)
    s.add_argument("terms", nargs="+", help="1-4 İngilizce ifade")
    s.add_argument("--period", choices=["recent", "older", "all"], default="recent")
    s.add_argument("--source", action="append")
    s.add_argument("--limit", type=int, default=15)
    step("show", "bir veri setinin tam kaydını oku", cmd_show).add_argument("key")
    s = step("papers", "makale ara", cmd_papers)
    s.add_argument("query")
    s.add_argument("--from-year", type=int)
    s.add_argument("--limit", type=int, default=8)
    step("used-by", "veri setini anan makaleleri bul", cmd_used_by).add_argument("key")
    step("submit", "raporu denetlet ve yaz", cmd_submit).add_argument("file", type=Path)

    s = sub.add_parser("collect", help="yeni veri setlerini topla, değerlendirmeyi beklet")
    s.add_argument("--days", type=int)
    s.add_argument("--category", action="append")
    s.add_argument("--max", type=int, help="bu sefer en fazla kaç kayıt değerlendirilsin")
    s.set_defaults(fn=cmd_collect)
    sub.add_parser("next", help="sıradaki değerlendirilecek grubu göster").set_defaults(fn=cmd_next)
    s = sub.add_parser("evaluate", help="bir grubun değerlendirmelerini denetlet ve kaydet")
    s.add_argument("file", type=Path)
    s.set_defaults(fn=cmd_evaluate)
    s = sub.add_parser("publish", help="günlük raporu yaz")
    s.add_argument("--partial", action="store_true", help="değerlendirilmeyenleri sonraki güne bırak")
    s.set_defaults(fn=cmd_publish)

    args = p.parse_args(argv)
    try:
        return args.fn(args, load(args.config))
    except (ModelError, ValueError, FileNotFoundError) as e:
        print(f"Hata: {e}", file=sys.stderr)
    except Exception as e:
        if (message := _api_error(e)) is None:
            raise
        print(message, file=sys.stderr)
    return 1


def _api_error(e: Exception) -> str | None:
    if "anthropic" not in sys.modules:
        return None
    import anthropic

    if isinstance(e, anthropic.AuthenticationError):
        return "API anahtarı geçersiz."
    if isinstance(e, anthropic.RateLimitError):
        return "API hız veya harcama sınırına takıldı; biraz sonra yeniden deneyin."
    if isinstance(e, anthropic.APIStatusError):
        return f"API hatası ({e.status_code}): {e.message}"
    if isinstance(e, anthropic.APIConnectionError):
        return "API'ye bağlanılamadı."
    return None


if __name__ == "__main__":
    sys.exit(main())

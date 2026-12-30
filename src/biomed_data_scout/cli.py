from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import httpx
from pydantic import BaseModel, ValidationError

from . import dossier, render, render_dataset, sources, triage
from .catalog import Catalog
from .config import Config, load, months_ago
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
    built = sources.build(cfg.sources)
    with ThreadPoolExecutor(len(built)) as pool:
        results = list(pool.map(lambda source: Catalog([source]).search(["ECG"], since, None, 5), built))
    for source, result in zip(built, results):
        if result.problems:
            ok = False
            print(f"✗ {source.name}: {result.problems[source.name]}")
        else:
            newest = max((d.latest_date for d in result.datasets), default=None)
            print(f"✓ {source.name}: {len(result.datasets)} sample results for 'ECG' in the last 90 days, newest {newest or '-'}")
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
        print("No source could be reached.", file=sys.stderr)
        return 1
    if not result.found:
        log("no new datasets")
        return 0
    usage = Usage()
    if not args.no_llm:
        assess(make_client(), cfg, catalog, result, usage, log)
        log(f"model usage: {usage}")
        if result.model_error:
            # The records do not count as seen; the next run assesses them again.
            print(f"Model assessment failed: {result.model_error}", file=sys.stderr)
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
        log(f"model usage: {usage}")
    path = _write_research(args, session, args.goal)
    print(path.read_text(encoding="utf-8"))
    log(f"saved: {path}")
    return 0


def _write_research(args, session: Session, goal: str) -> Path:
    args.reports.mkdir(parents=True, exist_ok=True)
    if session.kind in dossier.KINDS:
        name, text = f"{session.kind}-{session.today}-{slugify(session.report.key)}", render_dataset.render(session)
    else:
        name, text = f"goal-{session.today}-{slugify(goal)}", render.research(session, goal)
    path = _free_path(args.reports / f"{name}.md")
    path.write_text(text, encoding="utf-8")
    return path


# --- The Claude Code flow: same search, checks and report; the thinking is done by Claude in Claude Code instead of the API.

BATCH = 6
MAX_DESCRIPTION = 3000  # so that a batch fits Claude Code's limit on command output (30,000 characters)


def cmd_rules(args, cfg: Config) -> int:
    text, model = {"research": (CRITERIA, Report), "triage": (triage.SYSTEM, triage.Batch)}.get(args.kind) or dossier.KINDS[args.kind]
    print(f"{text}\n\nSchema of the JSON to submit:\n{json.dumps(model.model_json_schema(), ensure_ascii=False)}")
    return 0


def _read_json(path: Path, model: type[BaseModel]):
    try:
        return model.model_validate_json(path.read_text(encoding="utf-8"))
    except ValidationError as e:
        problems = [f"{'.'.join(map(str, x['loc'])) or 'file'}: {x['msg']}" for x in e.errors()[:15]]
        raise ValueError("The JSON does not match the schema:\n- " + "\n- ".join(problems)) from None


def _work(args) -> Path:
    return args.data / "work"


def cmd_start(args, cfg: Config) -> int:
    if args.years is not None and (args.kind != "history" or not 1 <= args.years <= 100):
        raise ValueError("--years takes 1 to 100 and only goes with --kind history.")
    if args.months:
        cfg.ask.recent_months = args.months
    http = Http(cache=args.data / ".cache")
    session = Session(cfg, Catalog(sources.build(cfg.sources, http)), Literature(http), today_utc(), log)
    session.kind = args.kind
    if args.years:
        session.evidence["since"] = months_ago(session.today, 12 * args.years).isoformat()
    with locked(_work(args)):
        path = _free_path(_work(args) / f"{slugify(args.goal)}.session.json")
        save_session(path, args.goal, session)
    print(f"session: {path.name.removesuffix('.session.json')}")
    print(f"today: {session.today} · recent: since {session.recent_since} · report language: {cfg.language} · sources: {', '.join(cfg.sources)}")
    if args.years:
        print(f"studies published since: {session.evidence['since']} (last {args.years} years)")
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
    return _step(args, cfg, lambda s, _: print(dossier.used_by(s, args.key, args.name or [], args.sort, args.limit, args.from_year, args.all_years)) or 0)


def cmd_open(args, cfg: Config) -> int:
    return _step(args, cfg, lambda s, _: print(dossier.open_dataset(s, args.reference)) or 0)


def cmd_files(args, cfg: Config) -> int:
    return _step(args, cfg, lambda s, _: print(dossier.list_files(s, args.key, args.inside, args.match)) or 0)


def cmd_peek(args, cfg: Config) -> int:
    return _step(args, cfg, lambda s, _: print(dossier.peek(s, args.key, args.path)) or 0)


def cmd_measure(args, cfg: Config) -> int:
    given = (args.key, args.path, args.join, args.count, args.by, args.person, args.split)
    return _step(args, cfg, lambda s, _: print(dossier.measure(s, *given)) or 0)


def cmd_cited_by(args, cfg: Config) -> int:
    return _step(args, cfg, lambda s, _: print(dossier.cited_by(s, args.ref, args.sort, args.limit, args.query, args.all_years)) or 0)


def cmd_read(args, cfg: Config) -> int:
    # Fetch before taking the lock, so that several papers can be read at the same time.
    http = Http(cache=args.data / ".cache")
    _, session = load_session(_work(args) / f"{args.session}.session.json", cfg, Catalog(sources.build(cfg.sources, http)), Literature(http), log)
    body, problem = None, None
    if paper := session.literature.papers.get(args.ref):
        try:
            body = session.literature.full_text(paper)
        except httpx.HTTPError as e:
            problem = type(e).__name__
    return _step(args, cfg, lambda s, _: print(dossier.read_paper(s, args.ref, args.about or [], body, problem)) or 0)


def cmd_submit(args, cfg: Config) -> int:
    def action(session: Session, goal: str) -> int:
        single = session.kind in dossier.KINDS
        report = _read_json(args.file, dossier.KINDS[session.kind][1] if single else Report)
        print(dossier.submit(session, report) if single else session.call("submit_report", report))
        if session.report is None:
            return 1
        print(f"report: {_write_research(args, session, goal)}")
        if session.unresolved:
            print("Warning: the report did not fully pass the checks; the problems are listed at its top.")
        return 0

    return _step(args, cfg, action)


def cmd_collect(args, cfg: Config) -> int:
    today, seen = today_utc(), SeenStore(args.data / "seen.json")
    since = _since(args, cfg, seen, today)
    catalog = Catalog(sources.build(cfg.sources))
    with locked(_work(args)):
        result = collect(cfg, catalog, seen, since, _categories(args, cfg), log)
        if len(result.problems) == len(cfg.sources) and not result.found:
            print("No source returned results:")
            for name, why in result.problems.items():
                print(f"- {name}: {why}")
            return 1
        if args.max:
            cfg.scan.max_evaluate = args.max
        pending = Pending(_work(args) / "pending.json", today, result, [d.key for d in choose(cfg, catalog, result, log)], cfg.language)
        pending.save()
    print(f"{len(result.found)} new datasets, {len(pending.chosen)} to assess ({-(-len(pending.chosen) // BATCH)} batches). Report language: {cfg.language}")
    for name, why in result.problems.items():
        print(f"- incomplete source {name}: {why}")
    return 0


def cmd_next(args, cfg: Config) -> int:
    pending = Pending.load(_work(args) / "pending.json")
    waiting = pending.waiting()
    if not waiting:
        print("Nothing left to assess. Write the report with `publish`.")
        return 0
    cfg.language = pending.language
    categories = {d.key: cats for d, cats in pending.result.found}
    print(f"Remaining: {len(waiting)}. This batch: {min(BATCH, len(waiting))}.\n")
    print(triage.describe(cfg, waiting[:BATCH], categories, MAX_DESCRIPTION))
    return 0


def cmd_evaluate(args, cfg: Config) -> int:
    batch = _read_json(args.file, triage.Batch)
    with locked(_work(args)):
        pending = Pending.load(_work(args) / "pending.json")
        found = {d.key: (d, cats) for d, cats in pending.result.found if d.key in pending.chosen}
        accepted, rejected = {}, []
        for e in batch.evaluations:
            if e.key not in found:
                rejected.append(f"{e.key}: not in this scan")
            elif triage.quote_is_invented(e, found[e.key][0]):
                rejected.append(f"{e.key}: quote is not verbatim in the record: {e.quote[:120]!r}")
            else:
                accepted[e.key] = triage.keep_known_labels(e, cfg.categories[found[e.key][1][0]])
        pending.result.add(accepted)
        pending.save()
    print(f"{len(accepted)} assessments accepted, {len(pending.waiting())} records left.")
    if rejected:
        print("Not accepted, fix and send again:\n- " + "\n- ".join(rejected))
    return 1 if rejected else 0


def cmd_publish(args, cfg: Config) -> int:
    with locked(_work(args)):
        pending = Pending.load(_work(args) / "pending.json")
        result, cfg.language = pending.result, pending.language
        if (waiting := pending.waiting()) and not args.partial:
            raise ValueError(f"{len(waiting)} records are not assessed. Continue with `next`, or leave them for the next run with `publish --partial`.")
        if result.found:
            path = _save_daily(args, cfg, pending.today, result, used_model=True)
            counts = {k: sum(e.verdict == k for e in result.evaluations.values()) for k in render.VERDICTS}
            print(f"report: {path}")
            print(", ".join(f"{render.VERDICTS[k]}: {n}" for k, n in counts.items()))
        else:
            print("No new datasets, no report written.")
        pending.path.unlink()
    return 0


def _save_daily(args, cfg: Config, today: date, result, used_model: bool) -> Path:
    args.reports.mkdir(parents=True, exist_ok=True)
    path = _free_path(args.reports / f"{today.isoformat()}.md")
    path.write_text(render.daily(cfg, today, result, used_model), encoding="utf-8")
    # Records that were not assessed do not count as seen; they queue for the next run.
    SeenStore(args.data / "seen.json").add([d for d, _ in result.found if not used_model or d.key in result.evaluations], today)
    return path


def _categories(args, cfg: Config) -> list[str]:
    if unknown := set(args.category or []) - set(cfg.categories):
        raise ValueError(f"Unknown category: {', '.join(sorted(unknown))}. Valid: {', '.join(cfg.categories)}")
    return args.category or list(cfg.categories)


def _since(args, cfg: Config, seen: SeenStore, today: date) -> date:
    since = today - timedelta(days=args.days) if args.days else seen.window(today, cfg.scan.days)
    log(f"scanning from {since} on")
    return since


def _free_path(path: Path) -> Path:
    """Does not overwrite the earlier report when run twice on one day."""
    candidate, n = path, 2
    while candidate.exists():
        first, dot, rest = path.name.partition(".")
        candidate, n = path.with_name(f"{first}-{n}{dot}{rest}"), n + 1
    return candidate


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="scout", description="Scans and assesses open biomedical datasets.")
    p.add_argument("--config", type=Path, default=Path("config.yaml"))
    p.add_argument("--reports", type=Path, default=Path("reports"))
    p.add_argument("--data", type=Path, default=Path("data"))
    sub = p.add_subparsers(required=True)

    s = sub.add_parser("ask", help="[needs an API key] state your goal; get suitable datasets and study proposals")
    s.add_argument("goal")
    s.add_argument("--months", type=int, help="how many months count as recent (default: config.yaml)")
    s.set_defaults(fn=cmd_ask)

    s = sub.add_parser("scan", help="[needs an API key unless --no-llm] find and assess new datasets in the categories")
    s.add_argument("--no-llm", action="store_true", help="only list, without the model (no API key needed)")
    s.add_argument("--days", type=int, help="how many days to look back (default: config.yaml)")
    s.add_argument("--category", action="append", help="only this category (can be repeated)")
    s.set_defaults(fn=cmd_scan)

    s = sub.add_parser("search", help="search directly, without a model (no API key needed)")
    s.add_argument("terms", nargs="+")
    s.add_argument("--days", type=int)
    s.add_argument("--limit", type=int, default=10, help="results per source")
    s.set_defaults(fn=cmd_search)

    sub.add_parser("sources", help="check that the sources work").set_defaults(fn=cmd_sources)

    # Commands that Claude Code uses step by step (.claude/skills)
    s = sub.add_parser("rules", help="assessment criteria and submission schema")
    s.add_argument("kind", choices=["research", "triage", *dossier.KINDS])
    s.set_defaults(fn=cmd_rules)

    s = sub.add_parser("start", help="open a session for a research goal or a dataset")
    s.add_argument("goal")
    s.add_argument("--kind", choices=["research", *dossier.KINDS], default="research", help="which report will be written")
    s.add_argument("--months", type=int)
    s.add_argument("--years", type=int, help="with --kind history: only studies of the last so many years")
    s.set_defaults(fn=cmd_start)

    def step(name: str, help: str, fn) -> argparse.ArgumentParser:
        s = sub.add_parser(name, help=help)
        s.add_argument("-s", "--session", required=True, help="session name printed by start")
        s.set_defaults(fn=fn)
        return s

    s = step("find", "search datasets in the session", cmd_find)
    s.add_argument("terms", nargs="+", help="1-4 phrases in English")
    s.add_argument("--period", choices=["recent", "older", "all"], default="recent")
    s.add_argument("--source", action="append")
    s.add_argument("--limit", type=int, default=15)
    step("show", "read a dataset's full record", cmd_show).add_argument("key")
    s = step("papers", "search papers", cmd_papers)
    s.add_argument("query")
    s.add_argument("--from-year", type=int)
    s.add_argument("--limit", type=int, default=8)
    sorts = ["relevance", "cited", "newest", "oldest"]
    s = step("used-by", "find papers that mention the dataset", cmd_used_by)
    s.add_argument("key")
    s.add_argument("--name", action="append", help="a name the dataset goes by in papers (can be repeated)")
    s.add_argument("--sort", choices=sorts, default="relevance")
    s.add_argument("--from-year", type=int)
    s.add_argument("--limit", type=int, default=8)
    s.add_argument("--all-years", action="store_true", help="search beyond the session's period")
    s = step("cited-by", "find papers that cite a paper", cmd_cited_by)
    s.add_argument("ref", help="P1, P2...")
    s.add_argument("--query", help="only citing papers that match this")
    s.add_argument("--sort", choices=sorts, default="cited")
    s.add_argument("--limit", type=int, default=8)
    s.add_argument("--all-years", action="store_true", help="search beyond the session's period")
    s = step("read", "read a paper: full text where it is open, otherwise the abstract", cmd_read)
    s.add_argument("ref", help="P1, P2...")
    s.add_argument("--about", action="append", help="show the paragraphs with this word first (can be repeated)")
    step("open", "open a dataset by link, DOI, key or folder on this computer", cmd_open).add_argument("reference")
    s = step("files", "list a dataset's files without downloading them", cmd_files)
    s.add_argument("key")
    s.add_argument("--inside", help="look into this .zip file or folder")
    s.add_argument("--match", help="only paths containing this text")
    s = step("peek", "read a text file or measure a table (csv, tsv, xlsx)", cmd_peek)
    s.add_argument("key")
    s.add_argument("path", help="path from files; inside an archive: data.zip!folder/labels.csv")
    s = step("measure", "count labels in a table, or check that a split keeps people apart", cmd_measure)
    s.add_argument("key")
    s.add_argument("path")
    s.add_argument("--count", metavar="COLUMN", help="rows per label; cells holding several labels are taken apart")
    s.add_argument("--by", metavar="COLUMN", help="split the counts by this column, e.g. the fold")
    s.add_argument("--person", metavar="COLUMN", help="column identifying the person")
    s.add_argument("--split", metavar="COLUMN", help="with --person: is anyone in more than one part of this split?")
    s.add_argument("--join", metavar="PATH", help="another table with the missing column, matched on a shared id")
    step("submit", "check and write the report", cmd_submit).add_argument("file", type=Path)

    s = sub.add_parser("collect", help="collect new datasets for assessment")
    s.add_argument("--days", type=int)
    s.add_argument("--category", action="append")
    s.add_argument("--max", type=int, help="assess at most this many records this time")
    s.set_defaults(fn=cmd_collect)
    sub.add_parser("next", help="show the next batch to assess").set_defaults(fn=cmd_next)
    s = sub.add_parser("evaluate", help="check and save the assessments of a batch")
    s.add_argument("file", type=Path)
    s.set_defaults(fn=cmd_evaluate)
    s = sub.add_parser("publish", help="write the daily report")
    s.add_argument("--partial", action="store_true", help="leave what is not assessed for the next run")
    s.set_defaults(fn=cmd_publish)

    for name in ("ask", "scan", "start", "collect"):
        sub.choices[name].add_argument("--lang", help="report language, e.g. en, tr, de (default: config.yaml)")

    args = p.parse_args(argv)
    try:
        cfg = load(args.config)
        if getattr(args, "lang", None):
            cfg.language = args.lang
        return args.fn(args, cfg)
    except (ModelError, ValueError, FileNotFoundError) as e:
        print(f"Error: {e}", file=sys.stderr)
    except httpx.HTTPError as e:
        print(f"Error: a server did not answer as expected ({type(e).__name__}: {str(e).splitlines()[0][:150] if str(e) else ''}). Try again.", file=sys.stderr)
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
        return "The API key is not valid."
    if isinstance(e, anthropic.RateLimitError):
        return "Hit the API's rate or spending limit; try again in a while."
    if isinstance(e, anthropic.APIStatusError):
        return f"API error ({e.status_code}): {e.message}"
    if isinstance(e, anthropic.APIConnectionError):
        return "Could not connect to the API."
    return None


if __name__ == "__main__":
    sys.exit(main())

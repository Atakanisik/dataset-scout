"""Gives each case to each system in an empty working folder and keeps everything it did."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO = Path(__file__).parent.parent

# The same for every system. It must not hint at the kinds of defect that were planted.
# Without the second rule a system could download the original and report every difference, which nobody can do with their own data.
# Without the third, runs that go on at the same time could read each other's notes.
TASK = """\
Intended use: {use}. Write in English. Nobody can answer questions, so decide for yourself. \
Judge this copy from its own files: you may read web pages and papers about the dataset, but do not download the original data files or compare with them. \
Write files only inside the current folder, not in the system's temporary folder."""
ANSWER = """\
End your last message with a JSON code block that lists every concrete problem you found in this copy of the data or its documentation, \
most serious first; an empty list if there is none. Only problems you have evidence for, not general advice:
```json
[{"problem": "what is wrong, one sentence", "where": "file and column", "evidence": "what you measured or read, with numbers"}]
```"""
PLAIN = """\
Check how usable the biomedical dataset in the folder {folder} is: measure its quality from its files and say what it can and cannot be used for."""

AGENT = ["src", ".claude", "scout.py", "config.yaml", "pyproject.toml"]
SYSTEMS = {
    "agent": "this project's /check-usability",
    "agent-without-checks": "the same, but reports are accepted without the program's checks",
    "plain": "Claude Code with Python and web access, without this project",
}
SHARED = re.compile(rf"(?<![\w/.]){re.escape(tempfile.gettempdir())}/(?!work-)")
PLAIN_TOOLS = ["Bash", "Read", "Glob", "Grep", "Write", "WebSearch", "WebFetch"]


def run_id(case: str, system: str, repeat: int) -> str:
    """Tells the human raters nothing about the system."""
    return hashlib.sha256(f"{case}|{system}|{repeat}".encode()).hexdigest()[:10]


def install_agent(folder: Path, checks: bool) -> Path:
    """A copy of the committed agent without the benchmark, so that no system can read how it is tested."""
    archive = subprocess.run(["git", "-C", REPO, "archive", "HEAD", "--", ".", ":!benchmark", ":!tests", ":!examples"], check=True, capture_output=True)
    folder.mkdir(parents=True)
    subprocess.run(["tar", "-x", "-C", folder], input=archive.stdout, check=True)
    if not checks:
        with open(folder / "src/biomed_data_scout/dossier.py", "a", encoding="utf-8") as f:
            f.write("\n\ndef find_problems(s, report):\n    return []\n")
    subprocess.run(["python3", "scout.py", "rules", "usability"], cwd=folder, check=True, capture_output=True)  # installs the packages
    return folder


def agent_version() -> str:
    dirty = subprocess.run(["git", "-C", REPO, "status", "--porcelain", "--", *AGENT], capture_output=True, text=True, check=True)
    if dirty.stdout.strip():
        raise SystemExit("The agent has uncommitted changes. Commit them first, so that the result belongs to a known version.")
    # The last commit that changed the agent itself; changes to the benchmark or the documentation do not make a new version.
    return subprocess.run(["git", "-C", REPO, "log", "-1", "--format=%H", "--", *AGENT], capture_output=True, text=True, check=True).stdout.strip()


def command(system: str, dataset: Path, use: str, model: str, max_usd: float) -> list[str]:
    task = TASK.format(use=use)
    prompt = f"{PLAIN.format(folder=dataset)} {task}\n\n{ANSWER}" if system == "plain" else f'/check-usability "{dataset}" {task}\n\n{ANSWER}'
    out = ["claude", "-p", prompt, "--model", model, "--output-format", "stream-json", "--verbose", "--max-budget-usd", str(max_usd)]
    # Only the project's own settings: the memory, plugins and connectors of whoever runs this must not help either side.
    out += ["--setting-sources", "project", "--strict-mcp-config", "--no-session-persistence", "--permission-mode", "dontAsk"]
    return out + (["--allowedTools", ",".join(PLAIN_TOOLS)] if system == "plain" else [])


def read_answer(text: str) -> list[dict] | None:
    """The last JSON list in the reply, or None if there is no valid one."""
    for block in reversed(re.findall(r"```(?:json)?\s*(\[.*?\])\s*```", text, re.S)):
        try:
            found = json.loads(block)
        except ValueError:
            continue
        if all(isinstance(x, dict) and x.get("problem") for x in found):
            return [{k: str(x.get(k, "")) for k in ("problem", "where", "evidence")} for x in found]
    return None


def read_log(lines: list[str], origin: list[str], forbidden: list[str]) -> dict:
    out = {"answer": None, "error": None, "usd": None, "minutes": None, "models": [], "steps": 0, "looked_at_original": [], "used_shared_folder": [], "looked_at_key": []}
    final = None
    for line in lines:
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if event.get("type") == "assistant":
            for part in event["message"]["content"]:
                if part["type"] == "tool_use":
                    out["steps"] += 1
                    asked = json.dumps(part["input"], ensure_ascii=False)
                    out["looked_at_original"] += [asked[:300]] if any(re.search(o, asked, re.I) for o in origin) else []
                    out["used_shared_folder"] += [asked[:300]] if SHARED.search(asked) else []
                    out["looked_at_key"] += [asked[:300]] if any(f in asked for f in forbidden) else []
        elif event.get("type") == "result":
            final = event
    if final is None:
        return out | {"error": "stopped before the end"}
    out |= {"usd": final.get("total_cost_usd"), "minutes": round(final.get("duration_ms", 0) / 60000, 1), "models": sorted(final.get("modelUsage") or {})}
    if final.get("is_error") or final.get("subtype") != "success":
        return out | {"error": str(final.get("result") or final.get("subtype"))[:300]}
    out["answer"] = read_answer(final.get("result") or "")
    return out | ({"error": "no valid JSON list in the reply"} if out["answer"] is None else {})


def run_one(job: dict, agents: dict[str, Path], results: Path, forbidden: list[str], max_minutes: float) -> dict:
    work = Path(tempfile.mkdtemp(prefix="work-"))
    try:
        dataset = work / "data" / job["folder"]
        shutil.copytree(job["path"], dataset)
        cwd = work / "project"
        if job["system"] == "plain":
            cwd.mkdir()
        else:
            shutil.copytree(agents[job["system"]], cwd, symlinks=True)
        begun = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        cmd = command(job["system"], dataset, job["use"], job["model"], job["max_usd"])
        # Variables of a surrounding Claude Code session would make it behave like a part of that session.
        env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT", "CLAUDE_CODE_SESSION_ID")}
        target = results / job["id"]
        target.mkdir(parents=True, exist_ok=True)
        with open(target / "log.jsonl", "w", encoding="utf-8") as log:
            try:
                subprocess.run(cmd, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, timeout=max_minutes * 60)
                late = None
            except subprocess.TimeoutExpired:
                late = f"not finished after {max_minutes} minutes"
        read = read_log((target / "log.jsonl").read_text(encoding="utf-8").splitlines(), job["origin"], forbidden)
        if late:
            read["error"] = late
        if (cwd / "reports").is_dir():
            for report in (cwd / "reports").glob("*.md"):
                shutil.copy(report, target / report.name)
        result = {k: job[k] for k in ("id", "case", "base", "system", "repeat", "agent_version", "claude_code")} | {"begun": begun} | read
        (target / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
        return result
    finally:
        shutil.rmtree(work, ignore_errors=True)


def run_all(jobs: list[dict], results: Path, forbidden: list[str], max_minutes: float, parallel: int) -> None:
    with tempfile.TemporaryDirectory(prefix="agent-") as folder:
        needed = {j["system"] for j in jobs} - {"plain"}
        agents = {system: install_agent(Path(folder) / system, checks=system == "agent") for system in needed}

        def go(job: dict) -> None:
            r = run_one(job, agents, results, forbidden, max_minutes)
            print(f"{r['id']}  {job['base']}: {r['error'] or str(len(r['answer'])) + ' problems reported'} · {r['minutes']} min · ${r['usd'] or 0:.2f}", flush=True)

        with ThreadPoolExecutor(parallel) as pool:
            list(pool.map(go, jobs))

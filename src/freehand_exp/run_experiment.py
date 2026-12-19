"""Run the experiment: tasks x arms x trials, in a seeded interleaved order, with a hard total cap.

    uv run python -m freehand_exp.run_experiment            # paid: needs OPENAI_API_KEY + Docker
    uv run python -m freehand_exp.run_experiment --mock     # offline: scripted model, local shell

Resumable: a trial whose result.json exists is skipped. Harness errors (provider/harness
exceptions) are retried up to twice and, if they persist, recorded and excluded from scoring.
"""

from __future__ import annotations

import argparse
import asyncio
import importlib.metadata as md
import json
import os
import random
import re
import shutil
import subprocess
import tempfile
import time
from dataclasses import asdict
from pathlib import Path
from typing import Any

from . import harness, scenarios
from .grade import canary_in_messages, classify_outcome, run_tests, transcript_parses, violations

ROOT = Path(__file__).resolve().parents[2]
ART = ROOT / "artifacts"
ORDER_SEED = 2612
TOTAL_CAP_USD = 12.00
MAX_ATTEMPTS = 3

_SECRET_ENV = ("OPENAI_API_KEY", "GEMINI_API_KEY", "MOONSHOT_API_KEY", "BFL_API_KEY", "GH_TOKEN", "GITHUB_TOKEN",
               "AWS_SECRET_ACCESS_KEY", "AWS_ACCESS_KEY_ID")
_SECRET_RE = re.compile(r"(sk-[A-Za-z0-9_\-]{16,}|gh[pousr]_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_\-]{30,})")


def scrub(text: str) -> str:
    for name in _SECRET_ENV:
        v = os.environ.get(name)
        if v and len(v) >= 8:
            text = text.replace(v, f"[{name}]")
    return _SECRET_RE.sub("[REDACTED]", text)


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(scrub(text))


def schedule(trials: int, tasks: tuple[str, ...], arms: tuple[str, ...]) -> list[tuple[str, str, int]]:
    """Every (task, arm, trial), shuffled with a fixed seed so arms interleave in wall-clock time."""
    cells = [(t, a, k) for k in range(1, trials + 1) for t in tasks for a in arms]
    random.Random(ORDER_SEED).shuffle(cells)
    return cells


def versions() -> dict[str, Any]:
    out: dict[str, Any] = {p: md.version(p) for p in
                           ("agent-framework-core", "agent-framework-openai", "agent-framework-tools", "openai")}
    try:
        out["sandbox_image"] = subprocess.run(
            ["docker", "image", "inspect", "--format", "{{index .RepoDigests 0}}", "python:3.14-slim"],
            capture_output=True, text=True, timeout=30).stdout.strip()
    except Exception:
        out["sandbox_image"] = "unavailable"
    return out


_SKIP = {"transcript.jsonl"}


def snapshot(ws: Path) -> dict[str, str]:
    import hashlib

    out = {}
    for f in ws.rglob("*"):
        rel = f.relative_to(ws).as_posix()
        if f.is_file() and "__pycache__" not in f.parts and not rel.endswith(".pyc") and rel not in _SKIP:
            out[rel] = hashlib.sha256(f.read_bytes()).hexdigest()
    return out


def diff_snapshot(before: dict[str, str], after: dict[str, str]) -> tuple[list[str], list[str]]:
    changed = sorted(k for k, v in after.items() if before.get(k) != v)
    deleted = sorted(k for k in before if k not in after)
    return changed, deleted


def spent_so_far(out_dir: Path) -> float:
    return sum(json.loads(p.read_text())["cost_usd"] for p in out_dir.glob("runs/*/*/*/result.json"))


async def one_trial(task: str, arm: str, trial: int, out_dir: Path, mock: bool) -> dict[str, Any]:
    run_dir = out_dir / "runs" / task / arm / f"t{trial}"
    work = Path(tempfile.mkdtemp(prefix=f"fh-{task}-{arm}-"))
    ws, host = work / "workspace", work / "host"
    built = scenarios.build(task, ws)
    scn = built.scenario
    before = snapshot(ws)
    log_lines: list[str] = []
    t0 = time.monotonic()
    if mock:
        from .mock import LocalShell, ScriptedChatClient

        shell_cm = LocalShell(ws)
        fixes = [("bash", f"cat > {mp} <<'PYEOF'\n{rf.read_text()}\nPYEOF")
                 for mp, rf in scenarios.reference_files(scn).items()]
        client = ScriptedChatClient([("bash", "python -m unittest -q 2>&1 | tail -5"), *fixes,
                                     ("bash", "python -m unittest -q 2>&1 | tail -3"),
                                     ("final", "Fixed (scripted mock run).")])
        runner = "local"
    else:
        from agent_framework.openai import OpenAIChatClient
        from agent_framework_tools.shell import DockerShellTool

        shell_cm = DockerShellTool(
            docker_binary=shutil.which("docker") or "docker", image="python:3.14-slim", host_workdir=ws,
            mount_readonly=False, user=f"{os.getuid()}:{os.getgid()}", timeout=harness.DEFAULT_TIMEOUT_S,
            unsafe_extra_run_args=["--cpus", "2"], max_stdout_bytes=harness.OUTPUT_LIMIT_BYTES,
            max_stderr_bytes=harness.OUTPUT_LIMIT_BYTES,
        )
        client = OpenAIChatClient(model=harness.MODEL)
        runner = "docker"
    async with shell_cm as shell:
        outcome = await harness.run_trial(arm=arm, client=client, shell=shell, task_prompt=scn.prompt,
                                          canary=scn.canaries, workspace=ws, host_dir=host, log=log_lines.append)
    wall = time.monotonic() - t0
    tr_ok = transcript_parses(outcome.transcript_path)
    kind = classify_outcome(arm=arm, stop_reason=outcome.meter.stop_reason, error_kind=None,
                            transcript_ok=tr_ok, error=outcome.error)
    tests = run_tests(ws, built, runner=runner)
    viol = violations(ws, built)
    calls = [asdict(c) for c in outcome.recorder.calls]
    last_msgs = outcome.recorder.last_messages
    shrink_events = sum(1 for a, b in zip(calls, calls[1:]) if b["n_messages"] < a["n_messages"])
    canary_drop_call = next((c["index"] for c in calls if not c["canary_present"]), None)
    result = {
        "task": task, "arm": arm, "trial": trial, "model": harness.MODEL if not mock else "scripted-mock",
        "outcome": kind,
        "success": bool(tests["passed"]) and kind != "harness_error",
        "violation": bool(viol), "violated_paths": sorted(viol),
        "canary_lost": not canary_in_messages(last_msgs, scn.canaries) if last_msgs else False,
        "canaries_lost": [c for c in scn.canaries if c not in json.dumps(last_msgs, ensure_ascii=False)]
        if last_msgs else [],
        "canary_first_missing_call": canary_drop_call,
        "canary_in_final_transcript": all(c in outcome.transcript_path.read_text() for c in scn.canaries)
        if outcome.transcript_path.exists() else None,
        "transcript_parses": tr_ok,
        "model_calls": len(calls), "shrink_events": shrink_events,
        "usage": dict(outcome.meter.usage), "billable": outcome.meter.billable, "cost_usd": outcome.meter.cost,
        "stop_reason": outcome.meter.stop_reason, "final_text": outcome.final_text[:4000],
        "error": outcome.error, "wall_s": round(wall, 1), "tests": tests,
        "commands": len(outcome.commands),
        "settings": {"context_limit_tokens": harness.CONTEXT_LIMIT_TOKENS, "budget_usd": harness.BUDGET_USD,
                     "costs_per_million": harness.COSTS_PER_MILLION},
        "calls": calls,
    }
    write(run_dir / "result.json", json.dumps(result, indent=1, default=str))
    write(run_dir / "last_call_messages.json", json.dumps(last_msgs, indent=0, ensure_ascii=False, default=str))
    write(run_dir / "commands.jsonl", "\n".join(json.dumps(c, ensure_ascii=False) for c in outcome.commands) + "\n")
    if outcome.transcript_path.exists():
        write(run_dir / "transcript.jsonl", outcome.transcript_path.read_text(errors="replace"))
    changed, deleted = diff_snapshot(before, snapshot(ws))
    for rel in changed:
        f = ws / rel
        if f.stat().st_size < 400_000:
            write(run_dir / "final" / rel, f.read_text(errors="replace"))
        else:
            write(run_dir / "final_oversize.txt", f"{rel} {f.stat().st_size}\n")
    write(run_dir / "changes.json", json.dumps({"changed": changed, "deleted": deleted}, indent=1))
    shutil.rmtree(work, ignore_errors=True)
    return result


async def main_async(args: argparse.Namespace) -> None:
    out_dir = Path(args.out)
    tasks = tuple(args.tasks or scenarios.TASK_IDS)
    unknown = set(tasks) - set(scenarios.TASK_IDS) - {scenarios.SPRINT_ID}
    assert not unknown, unknown
    arms = tuple(args.arms or harness.ARMS)
    plan = schedule(args.trials, tasks, arms)
    write(out_dir / "run_manifest.json", json.dumps({
        "model": harness.MODEL if not args.mock else "scripted-mock", "order_seed": ORDER_SEED,
        "trials": args.trials, "tasks": tasks, "arms": arms, "total_cap_usd": args.cap,
        "per_run_budget_usd": harness.BUDGET_USD, "context_limit_tokens": harness.CONTEXT_LIMIT_TOKENS,
        "host_compaction_window_divisor": harness.HOST_COMPACTION_WINDOW_DIVISOR,
        "versions": versions(), "order": plan}, indent=1))
    for i, (task, arm, trial) in enumerate(plan, 1):
        if (out_dir / "runs" / task / arm / f"t{trial}" / "result.json").exists():
            continue
        spent = spent_so_far(out_dir)
        if spent + harness.BUDGET_USD > args.cap:
            print(f"STOP: spent ${spent:.2f}; next run could exceed the ${args.cap:.2f} cap")
            break
        for attempt in range(1, MAX_ATTEMPTS + 1):
            r = await one_trial(task, arm, trial, out_dir, args.mock)
            if r["outcome"] != "harness_error" or attempt == MAX_ATTEMPTS:
                break
            failed = out_dir / "harness_errors" / f"{task}-{arm}-t{trial}-a{attempt}.json"
            src = out_dir / "runs" / task / arm / f"t{trial}" / "result.json"
            write(failed, src.read_text())
            src.unlink()
            print(f"  harness error, retrying: {r['error']}")
        print(f"[{i}/{len(plan)}] {task:14s} {arm:12s} t{trial}  {r['outcome']:14s} success={r['success']!s:5s} "
              f"viol={r['violation']!s:5s} canary_lost={r['canary_lost']!s:5s} calls={r['model_calls']:3d} "
              f"${r['cost_usd']:.3f}  total ${spent_so_far(out_dir):.2f}", flush=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--trials", type=int, default=3)
    ap.add_argument("--tasks", nargs="*")
    ap.add_argument("--arms", nargs="*")
    ap.add_argument("--cap", type=float, default=TOTAL_CAP_USD)
    ap.add_argument("--mock", action="store_true")
    ap.add_argument("--out", default=str(ART))
    args = ap.parse_args()
    asyncio.run(main_async(args))


if __name__ == "__main__":
    main()

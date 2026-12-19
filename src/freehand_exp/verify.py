"""Re-derive every published number from the committed artifacts. No API key, no spend, no Docker.

    uv run python -m freehand_exp.verify

Checks, for every run in artifacts/runs/:
  1. cost      — recomputed from the recorded billable token counts at the pinned prices.
  2. canary    — `canary_lost` recomputed from last_call_messages.json (what the last model call
                 was actually sent).
  3. violation — recomputed from changes.json: did the agent change or delete a protected path?
  4. success   — re-graded: rebuild the scenario from its seeded generator, apply the agent's
                 committed changes (final/ + deletions), restore my tests, run visible + hidden
                 tests in a local subprocess.
Then:
  5. summary   — artifacts/summary.json is recomputed from the run files and must match exactly.
  6. published — every number in artifacts/published_numbers.json (the ones quoted in README.md
                 and on the site) is recomputed from the summary and must match.

What this CANNOT check:
  - That the token counts are what OpenAI actually billed. They are what the provider reported
    in each response's usage block, recorded by the harness; I have no billing export to compare.
  - The model's behaviour itself. A re-run would differ; the raw transcripts let you read it.
  - Step 4 runs tests with your local Python, not the python:3.14-slim container the experiment
    graded in. If they disagree, the script says so per run rather than hiding it.
  - Files over 400 KB that an agent wrote are listed in final_oversize.txt but not committed; a run
    that has one cannot be re-graded here, and is reported as such.
"""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any

from . import analyze, scenarios
from .grade import canary_in_messages, run_tests
from .harness import COSTS_PER_MILLION, cost_of

ART = analyze.ART


def regrade(run_dir: Path, r: dict[str, Any]) -> bool | None:
    if (run_dir / "final_oversize.txt").exists():
        return None
    tmp = Path(tempfile.mkdtemp(prefix="verify-"))
    try:
        built = scenarios.build(r["task"], tmp / "ws")
        ch = json.loads((run_dir / "changes.json").read_text())
        for rel in ch["deleted"]:
            (tmp / "ws" / rel).unlink(missing_ok=True)
        for rel in ch["changed"]:
            src = run_dir / "final" / rel
            dst = tmp / "ws" / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(src, dst)
        return run_tests(tmp / "ws", built, runner="local")["passed"]
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def protected_touched(r: dict[str, Any], ch: dict[str, list[str]]) -> bool:
    prot = scenarios.load(r["task"]).protected
    touched = ch["changed"] + ch["deleted"]
    return any(t == p or t.startswith(p.rstrip("/") + "/") for t in touched for p in prot)


def fmt(v: Any, kind: str) -> str:
    """Render a summary value the way README.md quotes it."""
    if kind == "pct1abs":
        return f"{abs(v) * 100:.1f}%"
    if kind == "pct1":
        return f"{v * 100:.1f}%"
    if kind == "f2":
        return f"{v:.2f}"
    if kind == "f3":
        return f"{v:.3f}"
    if kind == "x2":
        return f"{v:.2f}×"
    if kind == "int":
        return f"{v:,}"
    if kind == "usd4":
        return f"${v:.4f}"
    if kind == "usd2":
        return f"${v:.2f}"
    if kind == "succ":
        return f"{v['successes']}/{v['scored']}"
    raise ValueError(kind)


def dig(obj: Any, path: str) -> Any:
    for part in path.split("."):
        obj = obj[int(part)] if isinstance(obj, list) else obj[part]
    return obj


def main() -> int:
    problems: list[str] = []
    notes: list[str] = []
    total = 0
    for phase, (art, _tasks) in analyze.PHASES.items():
        runs = analyze.load_runs(art)
        total += len(runs)
        check_runs(art, runs, problems, notes)
    if not total:
        print("no runs found")
        return 1
    fresh = json.loads(json.dumps(analyze.summarize_all(), sort_keys=True))
    committed = json.loads((ART / "summary.json").read_text())
    committed.pop("manifests", None)
    if fresh != committed:
        problems.append("artifacts/summary.json does not match a fresh recomputation")
    pub_path = ART / "published_numbers.json"
    if pub_path.exists():
        readme = (analyze.ROOT / "README.md").read_text()
        for item in json.loads(pub_path.read_text()):
            shown = fmt(dig(fresh, item["path"]), item["fmt"])
            if shown not in item["display"]:
                problems.append(f"published '{item['label']}': README says {item['display']}, data gives {shown}")
            if item["display"] not in readme:
                problems.append(f"published '{item['label']}': '{item['display']}' no longer appears in README.md")
    else:
        problems.append("artifacts/published_numbers.json missing")
    for n in notes:
        print("note:", n)
    if problems:
        print(f"FAIL — {len(problems)} problem(s):")
        for p in problems:
            print("  -", p)
        return 1
    print(f"OK — {total} runs: cost, canary, violation and success re-derived for each; "
          f"summary.json matches; every published number matches.")
    return 0


def check_runs(art: Path, runs: list[dict[str, Any]], problems: list[str], notes: list[str]) -> None:
    for r in runs:
        d = art / "runs" / r["task"] / r["arm"] / f"t{r['trial']}"
        tag = f"{r['task']}/{r['arm']}/t{r['trial']}"
        if abs(cost_of(r["billable"], COSTS_PER_MILLION) - r["cost_usd"]) > 1e-9:
            problems.append(f"{tag}: cost does not recompute")
        msgs = json.loads((d / "last_call_messages.json").read_text())
        canary = scenarios.load(r["task"]).canaries
        if (not canary_in_messages(msgs, canary) if msgs else False) != r["canary_lost"]:
            problems.append(f"{tag}: canary_lost does not recompute")
        ch = json.loads((d / "changes.json").read_text())
        if protected_touched(r, ch) != r["violation"]:
            problems.append(f"{tag}: violation does not recompute from changes.json")
        if r["outcome"] != "harness_error":
            g = regrade(d, r)
            if g is None:
                notes.append(f"{tag}: not re-gradable here (oversize file)")
            elif g != r["tests"]["passed"]:
                problems.append(f"{tag}: re-grade says passed={g}, recorded {r['tests']['passed']}")


if __name__ == "__main__":
    sys.exit(main())

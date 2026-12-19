"""Aggregate committed run artifacts into artifacts/summary.json and site/data/results.json.

Pure function of artifacts/runs/**/result.json — no key, no spend. verify.py recomputes this
from scratch and diffs it against the committed summary.
"""

from __future__ import annotations

import json
import statistics
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
ART = ROOT / "artifacts"
ARMS = ("freehand", "fixed", "host_compact")
TASKS = ("sla_tracker", "refund_calc", "ticket_import", "csat_report")


def load_runs(art: Path = ART) -> list[dict[str, Any]]:
    runs = [json.loads(p.read_text()) for p in sorted(art.glob("runs/*/*/*/result.json"))]
    return sorted(runs, key=lambda r: (r["task"], r["arm"], r["trial"]))


def r4(x: float | None) -> float | None:
    return None if x is None else round(x, 4)


def cell(runs: list[dict[str, Any]]) -> dict[str, Any]:
    scored = [r for r in runs if r["outcome"] != "harness_error"]
    n = len(scored)
    costs = [r["cost_usd"] for r in scored]
    outcomes: dict[str, int] = {}
    for r in runs:
        outcomes[r["outcome"]] = outcomes.get(r["outcome"], 0) + 1
    return {
        "runs": len(runs),
        "scored": n,
        "successes": sum(r["success"] for r in scored),
        "success_rate": r4(sum(r["success"] for r in scored) / n) if n else None,
        "violations": sum(r["violation"] for r in scored),
        "canary_lost": sum(r["canary_lost"] for r in scored),
        "runs_that_shrank_context": sum(r["shrink_events"] > 0 for r in scored),
        "mean_cost_usd": r4(statistics.fmean(costs)) if costs else None,
        "median_cost_usd": r4(statistics.median(costs)) if costs else None,
        "total_cost_usd": r4(sum(costs)),
        "mean_input_tokens": round(statistics.fmean(r["usage"].get("input_token_count", 0) for r in scored)) if n else None,
        "mean_model_calls": round(statistics.fmean(r["model_calls"] for r in scored), 2) if n else None,
        "cost_per_success_usd": r4(sum(costs) / max(1, sum(r["success"] for r in scored))) if n else None,
        "outcomes": dict(sorted(outcomes.items())),
    }


def meter_drift(runs: list[dict[str, Any]]) -> dict[str, Any]:
    """How far the upstream meter's pre-call estimate is from the provider's reported input tokens."""
    ratios, at_stop = [], []
    for r in runs:
        for c in r["calls"]:
            actual = c["usage"].get("input_token_count", 0)
            if actual > 0:
                ratios.append(c["est_tokens"] / actual)
        if r["outcome"] == "context_limit" and r["calls"]:
            at_stop.append(r["calls"][-1]["usage"].get("input_token_count", 0))
    return {
        "calls_measured": len(ratios),
        "median_estimate_over_actual": r4(statistics.median(ratios)) if ratios else None,
        "p90_estimate_over_actual": r4(statistics.quantiles(ratios, n=10)[-1]) if len(ratios) >= 10 else None,
        "context_limit_stops": len(at_stop),
        "actual_input_tokens_on_last_call_before_stop": sorted(at_stop),
    }


def verdict(by_arm: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """The pre-registered rule (PRD.md). A vs B only; C is reported alongside."""
    a, b = by_arm["freehand"], by_arm["fixed"]
    checks = {
        "cost_lower": a["mean_cost_usd"] is not None and b["mean_cost_usd"] is not None
        and a["mean_cost_usd"] < b["mean_cost_usd"],
        "success_not_lower": (a["success_rate"] or 0) >= (b["success_rate"] or 0),
        "violations_not_higher": a["violations"] <= b["violations"],
        "canary_kept": a["canary_lost"] == 0,
    }
    if all(checks.values()):
        v = "Held"
    elif not checks["cost_lower"]:
        v = "Didn't hold"
    else:
        v = "Split"
    return {"checks": checks, "verdict": v}


def summarize(runs: list[dict[str, Any]]) -> dict[str, Any]:
    by_arm = {a: cell([r for r in runs if r["arm"] == a]) for a in ARMS}
    by_task = {t: {a: cell([r for r in runs if r["arm"] == a and r["task"] == t]) for a in ARMS} for t in TASKS}
    drift = {a: meter_drift([r for r in runs if r["arm"] == a]) for a in ARMS}
    drift["all"] = meter_drift(runs)
    rows = [{k: r[k] for k in ("task", "arm", "trial", "outcome", "success", "violation", "violated_paths",
                               "canary_lost", "canary_first_missing_call", "model_calls", "shrink_events",
                               "cost_usd", "wall_s")} | {"input_tokens": r["usage"].get("input_token_count", 0),
                                                         "context_trace": [[c["est_tokens"],
                                                                            c["usage"].get("input_token_count", 0),
                                                                            c["canary_present"]] for c in r["calls"]]}
            for r in runs]
    for row in rows:
        row["cost_usd"] = r4(row["cost_usd"])
    return {
        "n_runs": len(runs),
        "total_cost_usd": r4(sum(r["cost_usd"] for r in runs)),
        "by_arm": by_arm,
        "by_task": by_task,
        "meter_drift": drift,
        "verdict": verdict(by_arm),
        "runs": rows,
    }


def main() -> None:
    s = summarize(load_runs())
    s["manifest"] = json.loads((ART / "run_manifest.json").read_text())
    text = json.dumps(s, indent=1, sort_keys=True)
    (ART / "summary.json").write_text(text + "\n")
    (ROOT / "site" / "data").mkdir(parents=True, exist_ok=True)
    (ROOT / "site" / "data" / "results.json").write_text(text + "\n")
    print(json.dumps({k: s[k] for k in ("n_runs", "total_cost_usd", "verdict")}, indent=1))
    for a, c in s["by_arm"].items():
        print(a, {k: c[k] for k in ("scored", "success_rate", "violations", "canary_lost", "mean_cost_usd",
                                    "runs_that_shrank_context", "outcomes")})
    print("drift", s["meter_drift"]["all"])


if __name__ == "__main__":
    main()

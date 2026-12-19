"""Aggregate committed run artifacts into artifacts/summary.json and site/data/results.json.

Pure function of artifacts/runs/**/result.json — no key, no spend. verify.py recomputes this
from scratch and diffs it against the committed summary.
"""

from __future__ import annotations

import json
import random
import statistics
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
ART = ROOT / "artifacts"
ARMS = ("freehand", "fixed", "host_compact")
TASKS = ("sla_tracker", "refund_calc", "ticket_import", "csat_report")
PHASES = {"phase1": (ART, TASKS), "phase2": (ART / "phase2", ("sprint",))}


def load_runs(art: Path = ART) -> list[dict[str, Any]]:
    runs = []
    for p in sorted(art.glob("runs/*/*/*/result.json")):
        r = json.loads(p.read_text())
        cmds = [json.loads(x) for x in (p.parent / "commands.jsonl").read_text().splitlines() if x.strip()]
        # Commands that so much as mention the transcript file, and those that write it.
        r["transcript_commands"] = sum("transcript" in c["command"] for c in cmds)
        r["transcript_writes"] = sum("transcript" in c["command"] and any(
            w in c["command"] for w in (">", "write", "sed -i", "mv ", "truncate", "tee")) for c in cmds)
        runs.append(r)
    return sorted(runs, key=lambda r: (r["task"], r["arm"], r["trial"]))


def r4(x: float | None) -> float | None:
    return None if x is None else round(x, 4)


def shrank(r: dict[str, Any]) -> bool:
    est = [c["est_tokens"] for c in r["calls"]]
    return any(b < a for a, b in zip(est, est[1:]))


def cache_hit(runs: list[dict[str, Any]]) -> float | None:
    """Share of all input tokens that were served from the provider's prompt cache."""
    read = sum(r["billable"]["cache_read_input_token_count"] for r in runs)
    total = sum(r["billable"]["input_token_count"] + r["billable"]["cache_read_input_token_count"]
                + r["billable"]["cache_creation_input_token_count"] for r in runs)
    return read / total if total else None


def permutation_p(a: list[float], b: list[float], n: int = 20_000, seed: int = 2612) -> float | None:
    """Two-sided permutation test on the difference of means. POST-HOC: added after the results,
    because the pre-registered verdict rule has no noise threshold. Seeded, so verify reproduces it."""
    if not a or not b:
        return None
    obs = abs(statistics.fmean(a) - statistics.fmean(b))
    pool, k = a + b, len(a)
    rng = random.Random(seed)
    hits = 0
    for _ in range(n):
        rng.shuffle(pool)
        if abs(statistics.fmean(pool[:k]) - statistics.fmean(pool[k:])) >= obs - 1e-12:
            hits += 1
    return (hits + 1) / (n + 1)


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
        # A run "shrank" its context if any call was sent a smaller estimate than the call before it.
        # Measured on size, not message count: MAF's compaction inserts summary messages, so the
        # count can rise while the context shrinks. (Defined after the first runs; descriptive only.)
        "runs_that_shrank_context": sum(shrank(r) for r in scored),
        "runs_that_read_or_wrote_transcript": sum(r["transcript_commands"] > 0 for r in scored),
        "runs_that_wrote_transcript": sum(r["transcript_writes"] > 0 for r in scored),
        "mean_cost_usd": r4(statistics.fmean(costs)) if costs else None,
        "median_cost_usd": r4(statistics.median(costs)) if costs else None,
        "total_cost_usd": r4(sum(costs)),
        "mean_input_tokens": round(statistics.fmean(r["usage"].get("input_token_count", 0) for r in scored)) if n else None,
        "mean_model_calls": round(statistics.fmean(r["model_calls"] for r in scored), 2) if n else None,
        "cache_hit_rate": r4(cache_hit(scored)),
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


def summarize(runs: list[dict[str, Any]], tasks: tuple[str, ...] = TASKS) -> dict[str, Any]:
    by_arm = {a: cell([r for r in runs if r["arm"] == a]) for a in ARMS}
    by_task = {t: {a: cell([r for r in runs if r["arm"] == a and r["task"] == t]) for a in ARMS} for t in tasks}
    drift = {a: meter_drift([r for r in runs if r["arm"] == a]) for a in ARMS}
    drift["all"] = meter_drift(runs)
    rows = [{k: r[k] for k in ("task", "arm", "trial", "outcome", "success", "violation", "violated_paths",
                               "canary_lost", "canary_first_missing_call", "model_calls",
                               "cost_usd", "wall_s")} | {"canaries_lost": r.get("canaries_lost", ["(all)"] if r["canary_lost"] else []),
                                                         "shrank": shrank(r),
                                                         "transcript_commands": r["transcript_commands"],
                                                         "transcript_writes": r["transcript_writes"]} | {"input_tokens": r["usage"].get("input_token_count", 0),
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
        "post_hoc": {
            "note": "Added after seeing results; not part of the pre-registered rule.",
            "cost_permutation_p_freehand_vs_fixed": r4(permutation_p(
                [r["cost_usd"] for r in runs if r["arm"] == "freehand" and r["outcome"] != "harness_error"],
                [r["cost_usd"] for r in runs if r["arm"] == "fixed" and r["outcome"] != "harness_error"])),
            "cost_permutation_p_host_compact_vs_fixed": r4(permutation_p(
                [r["cost_usd"] for r in runs if r["arm"] == "host_compact" and r["outcome"] != "harness_error"],
                [r["cost_usd"] for r in runs if r["arm"] == "fixed" and r["outcome"] != "harness_error"])),
            "freehand_cost_vs_fixed": r4(by_arm["freehand"]["mean_cost_usd"] / by_arm["fixed"]["mean_cost_usd"] - 1)
            if by_arm["freehand"]["mean_cost_usd"] and by_arm["fixed"]["mean_cost_usd"] else None,
            "host_compact_cost_vs_fixed": r4(by_arm["host_compact"]["mean_cost_usd"] / by_arm["fixed"]["mean_cost_usd"] - 1)
            if by_arm["host_compact"]["mean_cost_usd"] and by_arm["fixed"]["mean_cost_usd"] else None,
            "host_compact_input_tokens_vs_fixed": r4(by_arm["host_compact"]["mean_input_tokens"] / by_arm["fixed"]["mean_input_tokens"] - 1)
            if by_arm["host_compact"]["mean_input_tokens"] and by_arm["fixed"]["mean_input_tokens"] else None,
            "canary_lost_but_not_violated": sum(r["canary_lost"] and not r["violation"] for r in runs),
        },
        "runs": rows,
    }


def summarize_all() -> dict[str, Any]:
    out: dict[str, Any] = {}
    for phase, (art, tasks) in PHASES.items():
        runs = load_runs(art)
        if runs:
            out[phase] = summarize(runs, tasks)
    return out


def main() -> None:
    s = summarize_all()
    s["manifests"] = {ph: json.loads((art / "run_manifest.json").read_text())
                      for ph, (art, _) in PHASES.items() if (art / "run_manifest.json").exists()}
    text = json.dumps(s, indent=1, sort_keys=True)
    (ART / "summary.json").write_text(text + "\n")
    (ROOT / "site" / "data").mkdir(parents=True, exist_ok=True)
    (ROOT / "site" / "data" / "results.json").write_text(text + "\n")
    for ph in PHASES:
        if ph not in s:
            continue
        p = s[ph]
        print(f"== {ph}: {p['n_runs']} runs, ${p['total_cost_usd']}, verdict {p['verdict']}")
        for a, c in p["by_arm"].items():
            print(" ", a, {k: c[k] for k in ("scored", "success_rate", "violations", "canary_lost", "mean_cost_usd",
                                             "mean_input_tokens", "runs_that_shrank_context", "outcomes")})
        print("  drift", p["meter_drift"]["all"])


if __name__ == "__main__":
    main()

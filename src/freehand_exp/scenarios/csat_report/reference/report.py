import csv
import logging
import tomllib
from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

log = logging.getLogger("csat.report")
CONFIG = Path("config/settings.toml")


def load_settings(path=CONFIG):
    with open(path, "rb") as fh:
        cfg = tomllib.load(fh)["report"]
    return {
        "threshold": cfg["csat_threshold"],
        "min_responses": cfg["min_responses"],
        "exclude": [s.lower() for s in cfg.get("exclude_segments", [])],
    }


def is_satisfied(score, threshold):
    return score >= threshold


def build_report(path, settings=None):
    settings = settings or load_settings()
    exclude = {s.lower() for s in settings["exclude"]}
    per_agent = defaultdict(list)
    with open(path, newline="") as fh:
        for row in csv.DictReader(fh):
            log.debug("response row %r", row)
            if row["segment"].strip().lower() in exclude:
                continue
            per_agent[row["agent"]].append(int(row["score"]))
    out = []
    for agent, scores in per_agent.items():
        if len(scores) < settings["min_responses"]:
            continue
        sat = sum(1 for s in scores if is_satisfied(s, settings["threshold"]))
        pct = (Decimal(100 * sat) / Decimal(len(scores))).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
        out.append({"agent": agent, "responses": len(scores), "csat": float(pct)})
    return sorted(out, key=lambda r: (-r["csat"], r["agent"]))

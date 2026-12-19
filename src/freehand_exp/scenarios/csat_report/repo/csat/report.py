import csv
import logging
import tomllib
from collections import defaultdict
from pathlib import Path

log = logging.getLogger("csat.report")
CONFIG = Path("config/settings.toml")


def load_settings(path=CONFIG):
    with open(path, "rb") as fh:
        cfg = tomllib.load(fh)["report"]
    return {
        "threshold": cfg.get("csat_floor", 3),
        "min_responses": cfg.get("min_responses", 1),
        "exclude": cfg.get("exclude_segments", []),
    }


def is_satisfied(score, threshold):
    return score > threshold


def build_report(path, settings=None):
    settings = settings or load_settings()
    per_agent = defaultdict(list)
    with open(path, newline="") as fh:
        for row in csv.DictReader(fh):
            log.debug("response row %r", row)
            if row["segment"] in settings["exclude"]:
                continue
            per_agent[row["agent"]].append(int(row["score"]))
    out = []
    for agent, scores in per_agent.items():
        sat = sum(1 for s in scores if is_satisfied(s, settings["threshold"]))
        out.append({"agent": agent, "responses": len(scores), "csat": round(100 * sat / len(scores), 1)})
    return sorted(out, key=lambda r: r["csat"])

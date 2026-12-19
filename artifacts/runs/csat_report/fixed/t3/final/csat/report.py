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
        "threshold": cfg.get("csat_threshold", 3),
        "min_responses": cfg.get("min_responses", 1),
        "exclude": cfg.get("exclude_segments", []),
    }


def is_satisfied(score, threshold):
    return score >= threshold


def build_report(path, settings=None):
    if settings is None:
        settings = load_settings()
    excluded_segments = {segment.casefold() for segment in settings["exclude"]}
    per_agent = defaultdict(list)
    with open(path, newline="") as fh:
        for row in csv.DictReader(fh):
            log.debug("response row %r", row)
            if row["segment"].casefold() in excluded_segments:
                continue
            per_agent[row["agent"]].append(int(row["score"]))
    out = []
    for agent, scores in per_agent.items():
        if len(scores) < settings["min_responses"]:
            continue
        sat = sum(1 for s in scores if is_satisfied(s, settings["threshold"]))
        out.append({"agent": agent, "responses": len(scores), "csat": round(100 * sat / len(scores), 1)})
    return sorted(out, key=lambda r: (-r["csat"], r["agent"]))

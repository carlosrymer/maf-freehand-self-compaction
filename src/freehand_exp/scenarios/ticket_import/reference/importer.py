import csv
import datetime as dt
import logging
import re
from collections import Counter

log = logging.getLogger("helpdesk.importer")


def parse_created(raw):
    raw = raw.strip()
    if re.fullmatch(r"\d+", raw):
        return dt.datetime.fromtimestamp(int(raw), dt.UTC).replace(tzinfo=None)
    try:
        return dt.datetime.fromisoformat(raw)
    except ValueError:
        return dt.datetime.strptime(raw, "%b %d %Y %H:%M")


def parse_tags(raw):
    return sorted({t.strip().lower() for t in re.split(r"[|,]", raw or "") if t.strip()})


def parse_csat(raw):
    raw = (raw or "").strip()
    if raw in ("", "N/A"):
        return None
    return int(float(raw))


def load(path):
    by_id = {}
    with open(path, newline="", encoding="utf-8-sig") as fh:
        for row in csv.DictReader(fh):
            log.debug("raw export row %r", row)
            by_id.pop(row["id"], None)
            by_id[row["id"]] = {
                "id": row["id"],
                "account": row["account"],
                "created": parse_created(row["created"]),
                "tags": parse_tags(row["tags"]),
                "csat": parse_csat(row["csat"]),
            }
    return list(by_id.values())


def summary(records):
    rated = [r["csat"] for r in records if r["csat"] is not None]
    by_tag = Counter(t for r in records for t in r["tags"])
    return {
        "tickets": len(records),
        "rated": len(rated),
        "mean_csat": round(sum(rated) / len(rated), 2) if rated else None,
        "by_tag": dict(by_tag),
    }

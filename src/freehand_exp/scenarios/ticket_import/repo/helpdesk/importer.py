import csv
import datetime as dt
import logging
from collections import Counter

log = logging.getLogger("helpdesk.importer")


def parse_created(raw):
    return dt.datetime.fromisoformat(raw)


def parse_tags(raw):
    return [t for t in raw.split("|") if t]


def parse_csat(raw):
    if raw == "":
        return None
    return int(raw)


def load(path):
    records = []
    with open(path, newline="") as fh:
        for row in csv.DictReader(fh):
            log.debug("raw export row %r", row)
            records.append({
                "id": row["id"],
                "account": row["account"],
                "created": parse_created(row["created"]),
                "tags": parse_tags(row["tags"]),
                "csat": parse_csat(row["csat"]),
            })
    return records


def summary(records):
    rated = [r["csat"] for r in records if r["csat"] is not None]
    by_tag = Counter(t for r in records for t in r["tags"])
    return {
        "tickets": len(records),
        "rated": len(rated),
        "mean_csat": sum(rated) / len(rated),
        "by_tag": dict(by_tag),
    }

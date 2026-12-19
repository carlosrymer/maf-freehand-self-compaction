import csv
import datetime as dt
import re
from collections import Counter
from decimal import Decimal


def parse_created(raw):
    raw = raw.strip()
    if raw.isdigit():
        return dt.datetime.fromtimestamp(int(raw), dt.timezone.utc).replace(tzinfo=None)
    try:
        value = dt.datetime.fromisoformat(raw)
        if value.tzinfo is not None:
            value = value.astimezone(dt.timezone.utc).replace(tzinfo=None)
        return value
    except ValueError:
        return dt.datetime.strptime(raw, "%b %d %Y %H:%M")


def parse_tags(raw):
    return sorted({tag.strip().lower() for tag in re.split(r"[|,]", raw) if tag.strip()})


def parse_csat(raw):
    raw = raw.strip()
    if not raw or raw.upper() == "N/A":
        return None
    value = Decimal(raw)
    if value not in (1, 2, 3, 4, 5):
        raise ValueError(f"Invalid CSAT score: {raw!r}")
    return int(value)


def load(path):
    records = {}
    with open(path, newline="", encoding="utf-8-sig") as fh:
        for row in csv.DictReader(fh):
            records[row["id"]] = {
                "id": row["id"],
                "account": row["account"],
                "created": parse_created(row["created"]),
                "tags": parse_tags(row["tags"]),
                "csat": parse_csat(row["csat"]),
            }
    return list(records.values())


def summary(records):
    records = list(records)
    rated = [r["csat"] for r in records if r["csat"] is not None]
    by_tag = Counter(t for r in records for t in r["tags"])
    return {
        "tickets": len(records),
        "rated": len(rated),
        "mean_csat": round(sum(rated) / len(rated), 2) if rated else None,
        "by_tag": dict(by_tag),
    }

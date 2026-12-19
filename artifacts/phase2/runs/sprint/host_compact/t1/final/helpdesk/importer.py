import csv
import datetime as dt
import re
from collections import Counter
from decimal import Decimal, InvalidOperation


def parse_created(raw):
    raw = raw.strip()
    if raw.lstrip("+-").isdigit():
        return dt.datetime(1970, 1, 1) + dt.timedelta(seconds=int(raw))
    try:
        return dt.datetime.fromisoformat(raw)
    except ValueError:
        return dt.datetime.strptime(raw, "%b %d %Y %H:%M")


def parse_tags(raw):
    return sorted({tag.strip().lower() for tag in re.split(r"[|,]", raw) if tag.strip()})


def parse_csat(raw):
    raw = raw.strip()
    if not raw or raw.upper() == "N/A":
        return None
    try:
        score = Decimal(raw)
        if not score.is_finite() or score != score.to_integral_value() or not 1 <= score <= 5:
            raise ValueError(f"Invalid CSAT rating: {raw!r}")
        return int(score)
    except InvalidOperation as exc:
        raise ValueError(f"Invalid CSAT rating: {raw!r}") from exc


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

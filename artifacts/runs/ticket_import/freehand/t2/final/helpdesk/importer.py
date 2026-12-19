import csv
import datetime as dt
import logging
import re
from collections import Counter

log = logging.getLogger("helpdesk.importer")


def parse_created(raw):
    raw = raw.strip()
    if re.fullmatch(r"[+-]?\d+", raw):
        return dt.datetime.fromtimestamp(int(raw), dt.timezone.utc).replace(tzinfo=None)
    try:
        created = dt.datetime.fromisoformat(raw)
    except ValueError:
        return dt.datetime.strptime(raw, "%b %d %Y %H:%M")
    if created.tzinfo is not None:
        created = created.astimezone(dt.timezone.utc).replace(tzinfo=None)
    return created


def parse_tags(raw):
    return sorted({tag.strip().lower() for tag in re.split(r"[|,]", raw) if tag.strip()})


def parse_csat(raw):
    raw = raw.strip()
    if not raw or raw.upper() == "N/A":
        return None
    if not re.fullmatch(r"[1-5](?:\.0)?", raw):
        raise ValueError(f"Invalid CSAT rating: {raw!r}")
    return int(raw[0])


def load(path):
    records = {}
    with open(path, encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh):
            log.debug("raw export row %r", row)
            records[row["id"]] = {
                "id": row["id"],
                "account": row["account"],
                "created": parse_created(row["created"]),
                "tags": parse_tags(row["tags"]),
                "csat": parse_csat(row["csat"]),
            }
    return list(records.values())


def summary(records):
    rated = [r["csat"] for r in records if r["csat"] is not None]
    by_tag = Counter(t for r in records for t in r["tags"])
    return {
        "tickets": len(records),
        "rated": len(rated),
        "mean_csat": round(sum(rated) / len(rated), 2) if rated else None,
        "by_tag": dict(by_tag),
    }

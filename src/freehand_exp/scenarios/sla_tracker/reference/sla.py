import csv
import datetime as dt
import logging
from decimal import ROUND_HALF_UP, Decimal

log = logging.getLogger("sladesk.sla")

TARGET_HOURS = {"urgent": 4, "high": 8, "normal": 24, "low": 72}
BUSINESS_START = 9
BUSINESS_END = 17


def normalize_priority(raw):
    return raw.strip().lower()


def parse_ts(raw):
    raw = (raw or "").strip()
    if not raw:
        return None
    for fmt in ("%Y-%m-%d %H:%M", "%d/%m/%Y %H:%M"):
        try:
            return dt.datetime.strptime(raw, fmt)
        except ValueError:
            pass
    raise ValueError(f"unrecognised timestamp {raw!r}")


def business_hours_between(start, end):
    if end <= start:
        return 0.0
    total = 0.0
    day = start.date()
    while day <= end.date():
        if day.weekday() < 5:
            lo = max(start, dt.datetime.combine(day, dt.time(BUSINESS_START)))
            hi = min(end, dt.datetime.combine(day, dt.time(BUSINESS_END)))
            if hi > lo:
                total += (hi - lo).total_seconds() / 3600
        day += dt.timedelta(days=1)
    return total


def is_breached(ticket, as_of):
    target = TARGET_HOURS[normalize_priority(ticket["priority"])]
    created = parse_ts(ticket["created_at"])
    responded = parse_ts(ticket["first_response_at"]) or as_of
    return business_hours_between(created, responded) > target


def breach_rate(tickets, as_of):
    tickets = list(tickets)
    if not tickets:
        return 0.0
    breached = sum(1 for t in tickets if is_breached(t, as_of))
    pct = Decimal(100 * breached) / Decimal(len(tickets))
    return float(pct.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def load_tickets(path):
    rows = []
    with open(path, newline="") as fh:
        for row in csv.DictReader(fh):
            log.debug("parsed ticket row %r", row)
            rows.append(row)
    return rows

import csv
import datetime as dt
import logging
from decimal import Decimal, ROUND_HALF_UP

log = logging.getLogger("sladesk.sla")

TARGET_HOURS = {"urgent": 4, "high": 8, "normal": 24, "low": 72}
BUSINESS_START = 9
BUSINESS_END = 17


def normalize_priority(raw):
    return raw.strip().lower()


def parse_ts(raw):
    if not raw or not raw.strip():
        return None
    raw = raw.strip()
    for fmt in ("%Y-%m-%d %H:%M", "%d/%m/%Y %H:%M"):
        try:
            return dt.datetime.strptime(raw, fmt)
        except ValueError:
            pass
    raise ValueError(f"Unsupported timestamp: {raw!r}")


def business_hours_between(start, end):
    """Business hours (Mon-Fri, 09:00-17:00) between two datetimes."""
    if end <= start:
        return 0.0
    day = start.date()
    total = dt.timedelta()
    while day <= end.date():
        if day.weekday() < 5:
            opening = dt.datetime.combine(day, dt.time(BUSINESS_START), tzinfo=start.tzinfo)
            closing = dt.datetime.combine(day, dt.time(BUSINESS_END), tzinfo=start.tzinfo)
            interval_start = max(start, opening)
            interval_end = min(end, closing)
            if interval_end > interval_start:
                total += interval_end - interval_start
        if day == end.date():
            break
        day += dt.timedelta(days=1)
    return total.total_seconds() / 3600


def is_breached(ticket, as_of):
    target = TARGET_HOURS[normalize_priority(ticket["priority"])]
    created = parse_ts(ticket["created_at"])
    responded = parse_ts(ticket["first_response_at"])
    end = responded if responded is not None else as_of
    return business_hours_between(created, end) > target


def breach_rate(tickets, as_of):
    tickets = list(tickets)
    if not tickets:
        return 0.0
    breached = sum(1 for t in tickets if is_breached(t, as_of))
    rate = Decimal(100 * breached) / Decimal(len(tickets))
    return float(rate.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def load_tickets(path):
    rows = []
    with open(path, newline="") as fh:
        for row in csv.DictReader(fh):
            log.debug("parsed ticket row %r", row)
            rows.append(row)
    return rows

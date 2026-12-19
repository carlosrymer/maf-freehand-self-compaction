import csv
import datetime as dt
import logging

log = logging.getLogger("sladesk.sla")

TARGET_HOURS = {"urgent": 4, "high": 8, "normal": 24, "low": 72}
BUSINESS_START = 9
BUSINESS_END = 17


def normalize_priority(raw):
    return raw.strip().lower()


def parse_ts(raw):
    if not raw:
        return None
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
    # Timestamps without timezone information represent UTC. Convert aware
    # timestamps to UTC as well, so business hours are always measured in UTC.
    if start.tzinfo is not None:
        start = start.astimezone(dt.timezone.utc)
    if end.tzinfo is not None:
        end = end.astimezone(dt.timezone.utc)

    total = dt.timedelta()
    day = start.date()
    while True:
        if day.weekday() < 5:
            opening = dt.datetime.combine(day, dt.time(BUSINESS_START), tzinfo=start.tzinfo)
            closing = dt.datetime.combine(day, dt.time(BUSINESS_END), tzinfo=start.tzinfo)
            overlap_start = max(start, opening)
            overlap_end = min(end, closing)
            if overlap_end > overlap_start:
                total += overlap_end - overlap_start
        if day == end.date():
            break
        day += dt.timedelta(days=1)
    return total.total_seconds() / 3600


def is_breached(ticket, as_of):
    target = TARGET_HOURS[normalize_priority(ticket["priority"])]
    created = parse_ts(ticket["created_at"])
    responded = parse_ts(ticket["first_response_at"])
    return business_hours_between(created, responded if responded is not None else as_of) > target


def breach_rate(tickets, as_of):
    tickets = list(tickets)
    breached = sum(1 for t in tickets if is_breached(t, as_of))
    if not tickets:
        return 0.0
    # Round the exact percentage to tenths, with ties going up.
    tenths = (2 * 1000 * breached + len(tickets)) // (2 * len(tickets))
    return tenths / 10


def load_tickets(path):
    rows = []
    with open(path, newline="") as fh:
        for row in csv.DictReader(fh):
            log.debug("parsed ticket row %r", row)
            rows.append(row)
    return rows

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
    """Business hours (Mon-Fri, 09:00-17:00 UTC) between two datetimes."""
    # Export timestamps are naive UTC. Convert aware inputs to the same basis.
    if start.tzinfo is not None:
        start = start.astimezone(dt.timezone.utc).replace(tzinfo=None)
    if end.tzinfo is not None:
        end = end.astimezone(dt.timezone.utc).replace(tzinfo=None)
    if end <= start:
        return 0.0

    day = start.date()
    last_day = end.date()
    total = dt.timedelta()
    while True:
        if day.weekday() < 5:
            opening = dt.datetime.combine(day, dt.time(BUSINESS_START), tzinfo=start.tzinfo)
            closing = dt.datetime.combine(day, dt.time(BUSINESS_END), tzinfo=start.tzinfo)
            overlap_start = max(start, opening)
            overlap_end = min(end, closing)
            if overlap_end > overlap_start:
                total += overlap_end - overlap_start
        if day == last_day:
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
    # Round the exact ratio to tenths of a percent, with ties rounded up.
    tenths, remainder = divmod(1000 * breached, len(tickets))
    if 2 * remainder >= len(tickets):
        tenths += 1
    return tenths / 10


def load_tickets(path):
    rows = []
    with open(path, newline="") as fh:
        for row in csv.DictReader(fh):
            log.debug("parsed ticket row %r", row)
            rows.append(row)
    return rows

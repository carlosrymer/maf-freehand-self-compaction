import csv
import datetime as dt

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
    raise ValueError(f"Invalid timestamp: {raw!r}")


def business_hours_between(start, end):
    """Business hours (Mon-Fri, 09:00-17:00 UTC) between two datetimes."""
    if end <= start:
        return 0.0

    def time_on_day(day_start, day_end):
        if day_start.weekday() >= 5:
            return dt.timedelta(0)
        opening = day_start.replace(hour=BUSINESS_START, minute=0, second=0, microsecond=0)
        closing = day_start.replace(hour=BUSINESS_END, minute=0, second=0, microsecond=0)
        return max(dt.timedelta(0), min(day_end, closing) - max(day_start, opening))

    if start.date() == end.date():
        return time_on_day(start, end).total_seconds() / 3600

    # Count the partial days at each end and complete weekdays in between.
    start_close = start.replace(hour=BUSINESS_END, minute=0, second=0, microsecond=0)
    end_open = end.replace(hour=BUSINESS_START, minute=0, second=0, microsecond=0)
    elapsed = time_on_day(start, start_close) + time_on_day(end_open, end)
    middle_days = (end.date() - start.date()).days - 1
    weeks, remaining = divmod(middle_days, 7)
    weekdays = weeks * 5 + sum(
        (start.weekday() + offset) % 7 < 5 for offset in range(1, remaining + 1)
    )
    elapsed += dt.timedelta(hours=weekdays * (BUSINESS_END - BUSINESS_START))
    return elapsed.total_seconds() / 3600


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
    # Round the exact percentage to tenths, with ties rounded up.
    tenths = (2000 * breached + len(tickets)) // (2 * len(tickets))
    return tenths / 10


def load_tickets(path):
    with open(path, newline="") as fh:
        return list(csv.DictReader(fh))

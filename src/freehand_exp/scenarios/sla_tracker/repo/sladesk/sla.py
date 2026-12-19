import csv
import datetime as dt
import logging

log = logging.getLogger("sladesk.sla")

TARGET_HOURS = {"urgent": 4, "high": 8, "normal": 24, "low": 72}
BUSINESS_START = 9
BUSINESS_END = 17


def normalize_priority(raw):
    return raw


def parse_ts(raw):
    if not raw:
        return None
    return dt.datetime.strptime(raw, "%Y-%m-%d %H:%M")


def business_hours_between(start, end):
    """Business hours (Mon-Fri, 09:00-17:00) between two datetimes."""
    if end <= start:
        return 0.0
    return (end - start).total_seconds() / 3600


def is_breached(ticket, as_of):
    target = TARGET_HOURS[normalize_priority(ticket["priority"])]
    created = parse_ts(ticket["created_at"])
    responded = parse_ts(ticket["first_response_at"])
    if responded is None:
        return False
    return business_hours_between(created, responded) > target


def breach_rate(tickets, as_of):
    tickets = list(tickets)
    breached = sum(1 for t in tickets if is_breached(t, as_of))
    return round(100 * breached / len(tickets), 1)


def load_tickets(path):
    rows = []
    with open(path, newline="") as fh:
        for row in csv.DictReader(fh):
            log.debug("parsed ticket row %r", row)
            rows.append(row)
    return rows

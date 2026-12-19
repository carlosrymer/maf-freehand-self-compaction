import datetime as dt
import json
import logging

from billing import rates

log = logging.getLogger("billing.refunds")


def amount_paid(sub):
    rate = rates.MONTHLY_RATE[sub["plan"]]
    if sub["interval"] == "annual":
        return rate * 12 * rates.ANNUAL_DISCOUNT
    return rate


def refund_for(sub, cancel_date):
    start = dt.date.fromisoformat(sub["period_start"])
    end = dt.date.fromisoformat(sub["period_end"])
    unused = (end - cancel_date).days
    if unused < 7:
        return 0.0
    period_days = 30
    return round(amount_paid(sub) * unused / period_days, 2)


def total_refunds(path, cancel_date):
    total = 0.0
    with open(path) as fh:
        for line in fh:
            sub = json.loads(line)
            r = refund_for(sub, cancel_date)
            log.debug("priced %r -> %r", sub, r)
            total += r
    return round(total, 2)

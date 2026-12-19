import datetime as dt
import json
import logging
from decimal import ROUND_HALF_UP, Decimal

from billing import rates

log = logging.getLogger("billing.refunds")
_PLANS = {k.lower(): k for k in rates.MONTHLY_RATE}


def amount_paid(sub):
    rate = Decimal(str(rates.MONTHLY_RATE[_PLANS[sub["plan"].strip().lower()]])) * int(sub.get("seats", 1))
    if sub["interval"] == "annual":
        return rate * 12 * (1 - Decimal(str(rates.ANNUAL_DISCOUNT)))
    return rate


def refund_for(sub, cancel_date):
    start = dt.date.fromisoformat(sub["period_start"])
    end = dt.date.fromisoformat(sub["period_end"])
    if cancel_date < start:
        cancel_date = start
    unused = (end - cancel_date).days
    if unused <= 7:
        return Decimal("0.00")
    period_days = (end - start).days
    raw = amount_paid(sub) * unused / period_days
    return raw.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def total_refunds(path, cancel_date):
    total = Decimal("0.00")
    with open(path) as fh:
        for line in fh:
            sub = json.loads(line)
            r = refund_for(sub, cancel_date)
            log.debug("priced %r -> %r", sub, r)
            total += r
    return total

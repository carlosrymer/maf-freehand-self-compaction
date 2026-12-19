import datetime as dt
import json
import logging
from decimal import Decimal, ROUND_HALF_UP

from billing import rates

log = logging.getLogger("billing.refunds")
_CENT = Decimal("0.01")


def _amount_paid(sub):
    plan = sub["plan"].casefold()
    rate = next((value for name, value in rates.MONTHLY_RATE.items()
                 if name.casefold() == plan), None)
    if rate is None:
        raise KeyError(sub["plan"])
    amount = Decimal(str(rate)) * sub["seats"]
    if sub["interval"] == "annual":
        amount *= 12 * (Decimal(1) - Decimal(str(rates.ANNUAL_DISCOUNT)))
    return amount


def amount_paid(sub):
    return float(_amount_paid(sub))


def _refund_for(sub, cancel_date):
    start = dt.date.fromisoformat(sub["period_start"])
    end = dt.date.fromisoformat(sub["period_end"])
    unused = (end - cancel_date).days
    if unused <= 7:
        return Decimal(0)
    period_days = (end - start).days
    return (_amount_paid(sub) * unused / period_days).quantize(_CENT, rounding=ROUND_HALF_UP)


def refund_for(sub, cancel_date):
    return float(_refund_for(sub, cancel_date))


def total_refunds(path, cancel_date):
    total = Decimal(0)
    with open(path) as fh:
        for line in fh:
            if not line.strip():
                continue
            sub = json.loads(line)
            r = _refund_for(sub, cancel_date)
            log.debug("priced %r -> %r", sub, r)
            total += r
    return float(total)

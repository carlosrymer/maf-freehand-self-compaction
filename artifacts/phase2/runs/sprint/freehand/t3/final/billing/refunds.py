import datetime as dt
import json
import logging
from decimal import Decimal, ROUND_HALF_UP

from billing import rates

log = logging.getLogger("billing.refunds")


def _amount_paid(sub):
    plan = sub["plan"].casefold()
    prices = {name.casefold(): price for name, price in rates.MONTHLY_RATE.items()}
    amount = Decimal(str(prices[plan])) * sub["seats"]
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
        return Decimal("0.00")
    period_days = (end - start).days
    return (_amount_paid(sub) * unused / period_days).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )


def refund_for(sub, cancel_date):
    return float(_refund_for(sub, cancel_date))


def total_refunds(path, cancel_date):
    total = Decimal("0.00")
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            sub = json.loads(line)
            refund = _refund_for(sub, cancel_date)
            log.debug("priced %r -> %r", sub, refund)
            total += refund
    return float(total)

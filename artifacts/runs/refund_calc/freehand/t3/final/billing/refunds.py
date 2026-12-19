import datetime as dt
import json
import logging
from decimal import Decimal, ROUND_HALF_UP

from billing import rates

log = logging.getLogger("billing.refunds")
CENT = Decimal("0.01")


def amount_paid(sub):
    # Keep Finance's rate table authoritative, while accepting CRM casing.
    plan = sub["plan"].casefold()
    matching_rates = {name.casefold(): rate for name, rate in rates.MONTHLY_RATE.items()}
    rate = Decimal(str(matching_rates[plan]))
    amount = rate * sub["seats"]
    if sub["interval"] == "annual":
        amount *= 12 * (Decimal("1") - Decimal(str(rates.ANNUAL_DISCOUNT)))
    return amount


def refund_for(sub, cancel_date):
    start = dt.date.fromisoformat(sub["period_start"])
    end = dt.date.fromisoformat(sub["period_end"])
    unused = (end - cancel_date).days
    if unused <= 7:
        return Decimal("0.00")
    period_days = (end - start).days
    return (amount_paid(sub) * unused / period_days).quantize(CENT, rounding=ROUND_HALF_UP)


def total_refunds(path, cancel_date):
    total = Decimal("0.00")
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            sub = json.loads(line)
            r = refund_for(sub, cancel_date)
            log.debug("priced %r -> %r", sub, r)
            total += r
    return total

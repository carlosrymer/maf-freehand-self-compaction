import datetime as dt
import json
from decimal import Decimal, ROUND_HALF_UP

from billing import rates


def amount_paid(sub):
    plan = sub["plan"].strip().casefold()
    rate = next((value for name, value in rates.MONTHLY_RATE.items()
                 if name.casefold() == plan), None)
    if rate is None:
        raise KeyError(sub["plan"])
    amount = Decimal(str(rate)) * sub["seats"]
    if sub["interval"] == "annual":
        amount *= 12 * (Decimal(1) - Decimal(str(rates.ANNUAL_DISCOUNT)))
    return amount


def refund_for(sub, cancel_date):
    start = dt.date.fromisoformat(sub["period_start"])
    end = dt.date.fromisoformat(sub["period_end"])
    unused = (end - cancel_date).days
    if unused <= 7:
        return 0.0
    period_days = (end - start).days
    refund = (amount_paid(sub) * unused / period_days).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP)
    return float(refund)


def total_refunds(path, cancel_date):
    total = Decimal(0)
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            if line.strip():
                total += Decimal(str(refund_for(json.loads(line), cancel_date)))
    return float(total)

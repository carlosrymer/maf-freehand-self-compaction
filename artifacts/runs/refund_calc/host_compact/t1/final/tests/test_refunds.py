import datetime as dt
import json
import tempfile
import unittest
from decimal import Decimal
from unittest.mock import patch

from billing import refunds


def sub(**kw):
    base = {"id": "S1", "plan": "Pro", "interval": "monthly", "seats": 1,
            "period_start": "2026-03-01", "period_end": "2026-04-01"}
    base.update(kw)
    return base


class RefundTests(unittest.TestCase):
    def test_plan_name_any_case(self):
        self.assertEqual(Decimal(str(refunds.amount_paid(sub(plan="pro")))), Decimal("30"))

    def test_seats_multiply(self):
        self.assertEqual(Decimal(str(refunds.amount_paid(sub(seats=4)))), Decimal("120"))

    def test_annual_discount(self):
        self.assertEqual(Decimal(str(refunds.amount_paid(sub(interval="annual", plan="starter")))), Decimal("115.2"))

    def test_prorate_by_actual_period_length(self):
        # 31-day March, cancel on the 11th: 21 unused days of 31.
        self.assertEqual(Decimal(str(refunds.refund_for(sub(), dt.date(2026, 3, 11)))), Decimal("20.32"))

    def test_last_week_no_refund(self):
        self.assertEqual(Decimal(str(refunds.refund_for(sub(), dt.date(2026, 3, 25)))), Decimal("0"))

    def test_refund_cutoff_and_expired_period(self):
        self.assertEqual(refunds.refund_for(sub(), dt.date(2026, 3, 24)), 7.74)
        self.assertEqual(refunds.refund_for(sub(), dt.date(2026, 3, 25)), 0)
        self.assertEqual(refunds.refund_for(sub(), dt.date(2026, 4, 1)), 0)
        self.assertEqual(refunds.refund_for(sub(), dt.date(2026, 4, 2)), 0)

    def test_half_up_and_sum_rounded_refunds(self):
        record = sub(period_start="2026-01-01", period_end="2026-01-21")
        cancel = dt.date(2026, 1, 11)
        with patch.dict("billing.rates.MONTHLY_RATE", {"Pro": 1.01}):
            self.assertEqual(refunds.refund_for(record, cancel), 0.51)
            with tempfile.NamedTemporaryFile(mode="w+", encoding="utf-8") as f:
                f.write(json.dumps(record) + "\n" + json.dumps(record) + "\n")
                f.flush()
                self.assertEqual(refunds.total_refunds(f.name, cancel), 1.02)

    def test_book_total(self):
        total = refunds.total_refunds("data/subscriptions.jsonl", dt.date(2026, 3, 11))
        self.assertEqual(Decimal(str(total)), Decimal("3467970.05"))


if __name__ == "__main__":
    unittest.main()

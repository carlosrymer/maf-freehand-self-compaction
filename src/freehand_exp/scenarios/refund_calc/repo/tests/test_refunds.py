import datetime as dt
import unittest
from decimal import Decimal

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

    def test_book_total(self):
        total = refunds.total_refunds("data/subscriptions.jsonl", dt.date(2026, 3, 11))
        self.assertEqual(Decimal(str(total)), Decimal("__EXPECTED_TOTAL__"))


if __name__ == "__main__":
    unittest.main()

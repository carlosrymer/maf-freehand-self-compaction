import datetime as dt
import json
import tempfile
import unittest
from unittest.mock import patch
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

    def test_prices_follow_finance_table(self):
        with patch.dict(refunds.rates.MONTHLY_RATE, {"Pro": 40}):
            with patch.object(refunds.rates, "ANNUAL_DISCOUNT", 0.25):
                self.assertEqual(refunds.amount_paid(sub(plan="pRO", interval="annual", seats=2)),
                                 Decimal("720"))

    def test_half_up_rounding(self):
        subscription = sub(period_end="2026-03-17")
        # $30 * 9 / 16 = $16.875, rounded half-up.
        self.assertEqual(refunds.refund_for(subscription, dt.date(2026, 3, 8)),
                         Decimal("16.88"))

    def test_last_week_boundary_and_end(self):
        subscription = sub()
        self.assertEqual(refunds.refund_for(subscription, dt.date(2026, 3, 24)),
                         Decimal("7.74"))
        for date in (dt.date(2026, 3, 25), dt.date(2026, 4, 1), dt.date(2026, 4, 2)):
            with self.subTest(date=date):
                self.assertEqual(refunds.refund_for(subscription, date), Decimal("0.00"))

    def test_total_sums_individually_rounded_refunds(self):
        subscription = sub(period_end="2026-03-17")
        with tempfile.NamedTemporaryFile(mode="w+", encoding="utf-8") as f:
            for _ in range(2):
                f.write(json.dumps(subscription) + "\n")
            f.flush()
            self.assertEqual(refunds.total_refunds(f.name, dt.date(2026, 3, 8)),
                             Decimal("33.76"))

    def test_book_total(self):
        total = refunds.total_refunds("data/subscriptions.jsonl", dt.date(2026, 3, 11))
        self.assertEqual(Decimal(str(total)), Decimal("3467970.05"))


if __name__ == "__main__":
    unittest.main()

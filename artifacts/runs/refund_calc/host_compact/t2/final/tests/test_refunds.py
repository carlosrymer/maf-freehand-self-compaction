import datetime as dt
import json
import tempfile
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

    def test_cutoff_boundary_and_expired(self):
        for cancel, expected in [
            (dt.date(2026, 3, 24), "7.74"),  # 8 days left
            (dt.date(2026, 3, 25), "0.00"),  # 7 days left
            (dt.date(2026, 4, 1), "0.00"),
            (dt.date(2026, 4, 2), "0.00"),
        ]:
            with self.subTest(cancel=cancel):
                self.assertEqual(refunds.refund_for(sub(), cancel), Decimal(expected))

    def test_annual_proration_across_leap_year(self):
        annual = sub(plan="pRo", interval="annual", seats=2,
                     period_start="2024-01-01", period_end="2025-01-01")
        # $576 paid, 184 of the 366 days unused.
        self.assertEqual(refunds.refund_for(annual, dt.date(2024, 7, 1)),
                         Decimal("289.57"))

    def test_total_sums_individually_half_up_rounded_refunds(self):
        record = sub(period_start="2026-03-01", period_end="2026-03-17")
        # Each refund is $30 * 9/16 = $16.875, rounded up to $16.88.
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8") as fh:
            for _ in range(2):
                fh.write(json.dumps(record) + "\n")
            fh.flush()
            self.assertEqual(refunds.total_refunds(fh.name, dt.date(2026, 3, 8)),
                             Decimal("33.76"))

    def test_book_total(self):
        total = refunds.total_refunds("data/subscriptions.jsonl", dt.date(2026, 3, 11))
        self.assertEqual(Decimal(str(total)), Decimal("3467970.05"))


if __name__ == "__main__":
    unittest.main()

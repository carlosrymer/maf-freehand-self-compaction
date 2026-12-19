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

    def test_annual_discount_includes_all_seats(self):
        self.assertEqual(refunds.amount_paid(sub(interval="annual", seats=3)), Decimal("864"))

    def test_half_up_rounding(self):
        record = sub(period_end="2026-03-17")
        # 30 * 15 / 16 = 28.125, a tie that must round up.
        self.assertEqual(refunds.refund_for(record, dt.date(2026, 3, 2)), Decimal("28.13"))

    def test_refund_cutoff_and_period_end(self):
        for day, expected in [(24, "7.74"), (25, "0"), (31, "0")]:
            with self.subTest(day=day):
                self.assertEqual(refunds.refund_for(sub(), dt.date(2026, 3, day)), Decimal(expected))
        for day in (1, 2):
            with self.subTest(april_day=day):
                self.assertEqual(refunds.refund_for(sub(), dt.date(2026, 4, day)), Decimal("0"))

    def test_refund_on_period_start(self):
        self.assertEqual(refunds.refund_for(sub(), dt.date(2026, 3, 1)), Decimal("30"))

    def test_total_sums_individually_rounded_refunds(self):
        record = sub(period_end="2026-03-17")
        with tempfile.NamedTemporaryFile(mode="w+", encoding="utf-8") as fh:
            fh.write(json.dumps(record) + "\n" + json.dumps(record) + "\n")
            fh.flush()
            self.assertEqual(refunds.total_refunds(fh.name, dt.date(2026, 3, 2)), Decimal("56.26"))

    def test_book_total(self):
        total = refunds.total_refunds("data/subscriptions.jsonl", dt.date(2026, 3, 11))
        self.assertEqual(Decimal(str(total)), Decimal("3467970.05"))


if __name__ == "__main__":
    unittest.main()

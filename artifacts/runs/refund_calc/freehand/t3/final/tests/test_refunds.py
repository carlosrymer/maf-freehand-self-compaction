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

    def test_finance_rates_remain_authoritative(self):
        with patch.object(refunds.rates, "MONTHLY_RATE", {"Custom": 25}), \
             patch.object(refunds.rates, "ANNUAL_DISCOUNT", 0.1):
            self.assertEqual(refunds.amount_paid(sub(plan="CUSTOM", seats=2, interval="annual")),
                             Decimal("540"))

    def test_half_up_rounding(self):
        # 30 * 11 / 16 = 20.625, a half-cent tie with an even cent.
        record = sub(period_end="2026-03-17")
        self.assertEqual(refunds.refund_for(record, dt.date(2026, 3, 6)), Decimal("20.63"))

    def test_cutoff_and_period_end(self):
        for day in (25, 26, 31):
            with self.subTest(day=day):
                self.assertEqual(refunds.refund_for(sub(), dt.date(2026, 3, day)), Decimal("0"))
        for date in (dt.date(2026, 4, 1), dt.date(2026, 4, 2)):
            self.assertEqual(refunds.refund_for(sub(), date), Decimal("0"))
        self.assertEqual(refunds.refund_for(sub(), dt.date(2026, 3, 24)), Decimal("7.74"))
        self.assertEqual(refunds.refund_for(sub(), dt.date(2026, 3, 1)), Decimal("30"))

    def test_annual_leap_year(self):
        record = sub(plan="Starter", interval="annual", seats=2,
                     period_start="2024-01-01", period_end="2025-01-01")
        self.assertEqual(refunds.refund_for(record, dt.date(2024, 7, 1)), Decimal("115.83"))

    def test_total_sums_individually_rounded_refunds(self):
        record = sub(period_end="2026-03-17")
        with tempfile.NamedTemporaryFile(mode="w+", encoding="utf-8") as fh:
            fh.write(json.dumps(record) + "\n" + json.dumps(record) + "\n")
            fh.flush()
            self.assertEqual(refunds.total_refunds(fh.name, dt.date(2026, 3, 6)),
                             Decimal("41.26"))

    def test_book_total(self):
        total = refunds.total_refunds("data/subscriptions.jsonl", dt.date(2026, 3, 11))
        self.assertEqual(Decimal(str(total)), Decimal("3467970.05"))


if __name__ == "__main__":
    unittest.main()

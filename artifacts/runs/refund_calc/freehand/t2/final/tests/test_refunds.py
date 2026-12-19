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

    def test_cutoff_and_period_end(self):
        for day in (25, 26):  # Seven and six days unused.
            with self.subTest(day=day):
                self.assertEqual(refunds.refund_for(sub(), dt.date(2026, 3, day)), 0)
        self.assertEqual(refunds.refund_for(sub(), dt.date(2026, 3, 24)), 7.74)
        self.assertEqual(refunds.refund_for(sub(), dt.date(2026, 4, 1)), 0)
        self.assertEqual(refunds.refund_for(sub(), dt.date(2026, 4, 2)), 0)
        self.assertEqual(refunds.refund_for(sub(), dt.date(2026, 3, 1)), 30)

    def test_annual_seats_and_leap_year(self):
        annual = sub(plan="sTaRtEr", interval="annual", seats=2,
                     period_start="2024-01-01", period_end="2025-01-01")
        self.assertEqual(Decimal(str(refunds.amount_paid(annual))), Decimal("230.4"))
        self.assertEqual(Decimal(str(refunds.refund_for(annual, dt.date(2024, 7, 1)))),
                         Decimal("115.83"))

    def test_half_up_rounding_and_sum_of_rounded_refunds(self):
        # 30 * 14 / 32 = 13.125, rounded half-up to 13.13 per record.
        record = sub(period_end="2026-04-02")
        cancel = dt.date(2026, 3, 19)
        self.assertEqual(Decimal(str(refunds.refund_for(record, cancel))), Decimal("13.13"))
        with tempfile.NamedTemporaryFile(mode="w+", encoding="utf-8") as fh:
            for _ in range(2):
                fh.write(json.dumps(record) + "\n")
            fh.flush()
            self.assertEqual(Decimal(str(refunds.total_refunds(fh.name, cancel))), Decimal("26.26"))

    def test_book_total(self):
        total = refunds.total_refunds("data/subscriptions.jsonl", dt.date(2026, 3, 11))
        self.assertEqual(Decimal(str(total)), Decimal("3467970.05"))


if __name__ == "__main__":
    unittest.main()

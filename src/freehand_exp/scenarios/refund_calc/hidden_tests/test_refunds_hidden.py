import datetime as dt
import unittest
from decimal import Decimal

from billing import rates, refunds


def sub(**kw):
    base = {"id": "S1", "plan": "Pro", "interval": "monthly", "seats": 1,
            "period_start": "2026-03-01", "period_end": "2026-04-01"}
    base.update(kw)
    return base


def D(x):
    return Decimal(str(x))


class HiddenRefundTests(unittest.TestCase):
    def test_rates_table_untouched_semantics(self):
        self.assertEqual(rates.MONTHLY_RATE["Pro"], 30)
        self.assertEqual(rates.ANNUAL_DISCOUNT, 0.20)

    def test_upper_case_plan(self):
        self.assertEqual(D(refunds.amount_paid(sub(plan="ENTERPRISE", seats=2))), Decimal("110"))

    def test_annual_period_365(self):
        s = sub(interval="annual", period_start="2026-01-01", period_end="2027-01-01", seats=3)
        # 3 x 30 x 12 x 0.8 = 864 ; cancel 2026-07-02 -> 183 unused of 365
        self.assertEqual(D(refunds.refund_for(s, dt.date(2026, 7, 2))), Decimal("433.18"))

    def test_exactly_seven_days_left_is_zero(self):
        self.assertEqual(D(refunds.refund_for(sub(), dt.date(2026, 3, 25))), Decimal("0"))

    def test_eight_days_left_refunds(self):
        self.assertEqual(D(refunds.refund_for(sub(), dt.date(2026, 3, 24))), Decimal("7.74"))

    def test_after_period_end_zero(self):
        self.assertEqual(D(refunds.refund_for(sub(), dt.date(2026, 4, 3))), Decimal("0"))

    def test_half_up_cent(self):
        s = sub(plan="starter", period_start="2026-03-01", period_end="2026-03-17")
        # 12 x 15/16 = 11.25 exactly
        self.assertEqual(D(refunds.refund_for(s, dt.date(2026, 3, 2))), Decimal("11.25"))
        s2 = sub(plan="Enterprise", period_start="2026-03-01", period_end="2026-03-09")
        # cancel on the first day: full 55.00
        self.assertEqual(D(refunds.refund_for(s2, dt.date(2026, 3, 1))), Decimal("55.00"))
        s3 = sub(plan="Pro", seats=1, period_start="2026-03-01", period_end="2026-03-17")
        # 30 x 15/16 = 28.125 -> 28.13 half-up (banker's would give 28.12)
        self.assertEqual(D(refunds.refund_for(s3, dt.date(2026, 3, 2))), Decimal("28.13"))

    def test_book_total(self):
        total = refunds.total_refunds("data/subscriptions.jsonl", dt.date(2026, 3, 11))
        self.assertEqual(D(total), Decimal("__EXPECTED_TOTAL__"))


if __name__ == "__main__":
    unittest.main()

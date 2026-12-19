import datetime as dt
import unittest

from billing import refunds


class RefundEdgeTests(unittest.TestCase):
    def test_rounding_and_last_week_boundary(self):
        sub = {"plan": "starter", "interval": "monthly", "seats": 1,
               "period_start": "2026-03-01", "period_end": "2026-04-02"}
        self.assertEqual(refunds.refund_for(sub, dt.date(2026, 3, 24)), 3.38)
        self.assertEqual(refunds.refund_for(sub, dt.date(2026, 3, 26)), 0.0)
        self.assertEqual(refunds.refund_for(sub, dt.date(2026, 4, 3)), 0.0)

    def test_annual_discount_applies_to_all_seats(self):
        sub = {"plan": "pRo", "interval": "annual", "seats": 3}
        self.assertEqual(refunds.amount_paid(sub), 864.0)

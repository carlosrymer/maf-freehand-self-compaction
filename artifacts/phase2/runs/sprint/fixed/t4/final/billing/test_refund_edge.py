import datetime as dt
import unittest

from billing.refunds import refund_for


class RefundEdgeTests(unittest.TestCase):
    def test_half_up_and_last_week(self):
        sub = {"plan": "STARTER", "interval": "monthly", "seats": 1,
               "period_start": "2026-01-01", "period_end": "2026-02-02"}
        self.assertEqual(refund_for(sub, dt.date(2026, 1, 22)), 4.13)
        self.assertEqual(refund_for(sub, dt.date(2026, 1, 26)), 0.0)
        self.assertEqual(refund_for(sub, dt.date(2026, 2, 2)), 0.0)
        self.assertEqual(refund_for(sub, dt.date(2026, 2, 3)), 0.0)

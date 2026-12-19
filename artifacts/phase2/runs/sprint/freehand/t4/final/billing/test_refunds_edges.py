import datetime as dt
import unittest
from unittest.mock import patch

from billing import refunds


class RefundEdgeTests(unittest.TestCase):
    def test_half_up_and_cutoff(self):
        sub = {"plan": "pro", "interval": "monthly", "seats": 1,
               "period_start": "2026-03-01", "period_end": "2026-03-21"}
        with patch.dict(refunds.rates.MONTHLY_RATE, {"Pro": 1}):
            # 9/20 of $1 is $0.45, and 9/20 of $0.10 is $0.045.
            with patch.dict(refunds.rates.MONTHLY_RATE, {"Pro": 0.1}):
                self.assertEqual(refunds.refund_for(sub, dt.date(2026, 3, 12)), 0.05)
        self.assertEqual(refunds.refund_for(sub, dt.date(2026, 3, 14)), 0.0)
        self.assertEqual(refunds.refund_for(sub, dt.date(2026, 3, 22)), 0.0)

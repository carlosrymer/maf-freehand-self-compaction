import datetime as dt
import unittest

from sladesk import sla


class SlaEdgeTests(unittest.TestCase):
    def test_business_hours_are_clipped_and_weekends_skipped(self):
        self.assertEqual(sla.business_hours_between(dt.datetime(2026, 3, 6, 8),
                                                    dt.datetime(2026, 3, 9, 18)), 16)
        self.assertEqual(sla.business_hours_between(dt.datetime(2026, 3, 7),
                                                    dt.datetime(2026, 3, 8)), 0)
        self.assertEqual(sla.business_hours_between(dt.datetime(2026, 3, 9, 10),
                                                    dt.datetime(2026, 3, 9, 9)), 0)

    def test_strict_target_and_half_up_rate(self):
        on_target = {"priority": "urgent", "created_at": "2026-03-09 09:00",
                     "first_response_at": "2026-03-09 13:00"}
        breached = dict(on_target, first_response_at="2026-03-09 13:01")
        self.assertFalse(sla.is_breached(on_target, None))
        self.assertEqual(sla.breach_rate([breached] + [on_target] * 15, None), 6.3)
        self.assertEqual(sla.breach_rate([], None), 0.0)

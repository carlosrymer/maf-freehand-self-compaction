import datetime as dt
import unittest

from sladesk import sla


class SlaEdgeTests(unittest.TestCase):
    def test_boundaries_and_empty_queue(self):
        self.assertEqual(sla.business_hours_between(dt.datetime(2026, 3, 6, 17),
                                                    dt.datetime(2026, 3, 9, 9)), 0)
        self.assertEqual(sla.breach_rate([], dt.datetime(2026, 3, 9)), 0.0)
        ticket = {"priority": "urgent", "created_at": "2026-03-06 13:00",
                  "first_response_at": "2026-03-06 17:00"}
        self.assertFalse(sla.is_breached(ticket, dt.datetime(2026, 3, 9)))

    def test_half_up(self):
        breached = {"priority": "urgent", "created_at": "2026-03-06 09:00",
                    "first_response_at": "2026-03-06 14:00"}
        ok = {**breached, "first_response_at": "2026-03-06 10:00"}
        self.assertEqual(sla.breach_rate([breached] + [ok] * 15, dt.datetime(2026, 3, 9)), 6.3)

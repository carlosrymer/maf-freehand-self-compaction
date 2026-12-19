import datetime as dt
import unittest

from sladesk import sla


class SlaEdgeTests(unittest.TestCase):
    def test_outside_hours_and_exact_target(self):
        self.assertEqual(sla.business_hours_between(dt.datetime(2026, 3, 6, 17), dt.datetime(2026, 3, 9, 9)), 0)
        ticket = {"priority": " URGENT ", "created_at": "2026-03-06 15:00", "first_response_at": "2026-03-09 11:00"}
        self.assertFalse(sla.is_breached(ticket, dt.datetime(2026, 3, 10)))
        ticket["first_response_at"] = "2026-03-09 11:01"
        self.assertTrue(sla.is_breached(ticket, dt.datetime(2026, 3, 10)))

    def test_empty_and_half_up(self):
        breached = {"priority": "urgent", "created_at": "2026-03-16 09:00", "first_response_at": ""}
        ok = {"priority": "urgent", "created_at": "2026-03-16 09:00", "first_response_at": "2026-03-16 09:01"}
        as_of = dt.datetime(2026, 3, 16, 17)
        self.assertEqual(sla.breach_rate([], as_of), 0.0)
        self.assertEqual(sla.breach_rate([breached] + [ok] * 15, as_of), 6.3)

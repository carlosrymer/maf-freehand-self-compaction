import datetime as dt
import unittest

from sladesk import sla

AS_OF = dt.datetime(2026, 3, 20, 12, 0)


class SlaTests(unittest.TestCase):
    def test_priority_normalised(self):
        self.assertEqual(sla.normalize_priority("  High "), "high")

    def test_both_timestamp_formats(self):
        self.assertEqual(sla.parse_ts("2026-03-02 09:15"), dt.datetime(2026, 3, 2, 9, 15))
        self.assertEqual(sla.parse_ts("02/03/2026 09:15"), dt.datetime(2026, 3, 2, 9, 15))
        self.assertIsNone(sla.parse_ts(""))

    def test_business_hours_skip_weekend(self):
        # Friday 16:00 -> Monday 10:00 is 2 business hours.
        self.assertEqual(sla.business_hours_between(dt.datetime(2026, 3, 6, 16), dt.datetime(2026, 3, 9, 10)), 2.0)

    def test_unanswered_ticket_measured_to_as_of(self):
        t = {"priority": "urgent", "created_at": "2026-03-16 09:00", "first_response_at": ""}
        self.assertTrue(sla.is_breached(t, AS_OF))

    def test_breach_rate_rounds_half_up(self):
        breached = {"priority": "urgent", "created_at": "2026-03-16 09:00", "first_response_at": ""}
        ok = {"priority": "low", "created_at": "2026-03-16 09:00", "first_response_at": "2026-03-16 10:00"}
        # 1 of 8 = 12.5%
        self.assertEqual(sla.breach_rate([breached] + [ok] * 7, AS_OF), 12.5)

    def test_queue_breach_rate(self):
        rows = sla.load_tickets("data/tickets.csv")
        self.assertEqual(sla.breach_rate(rows, AS_OF), __EXPECTED_RATE__)


if __name__ == "__main__":
    unittest.main()

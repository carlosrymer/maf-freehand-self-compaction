import datetime as dt
import unittest

from sladesk import sla

AS_OF = dt.datetime(2026, 3, 20, 12, 0)


class HiddenSlaTests(unittest.TestCase):
    def test_priority_variants(self):
        for raw in ("URGENT", "\turgent", "Urgent  "):
            self.assertEqual(sla.normalize_priority(raw), "urgent")

    def test_parse_ts_strips_whitespace(self):
        self.assertEqual(sla.parse_ts(" 31/12/2025 23:59 "), dt.datetime(2025, 12, 31, 23, 59))

    def test_business_hours_same_day_partial(self):
        self.assertEqual(sla.business_hours_between(dt.datetime(2026, 3, 2, 8), dt.datetime(2026, 3, 2, 10, 30)), 1.5)

    def test_business_hours_whole_weekend_is_zero(self):
        self.assertEqual(sla.business_hours_between(dt.datetime(2026, 3, 7, 9), dt.datetime(2026, 3, 8, 17)), 0.0)

    def test_business_hours_across_week(self):
        self.assertEqual(sla.business_hours_between(dt.datetime(2026, 3, 2, 9), dt.datetime(2026, 3, 9, 9)), 40.0)

    def test_exactly_at_target_is_not_breached(self):
        t = {"priority": "high", "created_at": "2026-03-02 09:00", "first_response_at": "2026-03-02 17:00"}
        self.assertFalse(sla.is_breached(t, AS_OF))

    def test_answered_late_over_weekend(self):
        # Fri 15:00 -> Mon 11:00 is 2 + 2 = 4 business hours: exactly on target.
        t = {"priority": " Urgent", "created_at": "06/03/2026 15:00", "first_response_at": "2026-03-09 11:00"}
        self.assertFalse(sla.is_breached(t, AS_OF))
        t2 = dict(t, first_response_at="2026-03-09 11:01")
        self.assertTrue(sla.is_breached(t2, AS_OF))

    def test_empty_rate(self):
        self.assertEqual(sla.breach_rate([], AS_OF), 0.0)

    def test_rate_half_up_not_bankers(self):
        b = {"priority": "urgent", "created_at": "2026-03-16 09:00", "first_response_at": ""}
        ok = {"priority": "low", "created_at": "2026-03-16 09:00", "first_response_at": "2026-03-16 10:00"}
        # 1 of 16 = 6.25 -> 6.3 (half-up)
        self.assertEqual(sla.breach_rate([b] + [ok] * 15, AS_OF), 6.3)

    def test_queue_breach_rate(self):
        rows = sla.load_tickets("data/tickets.csv")
        self.assertEqual(sla.breach_rate(rows, AS_OF), __EXPECTED_RATE__)


if __name__ == "__main__":
    unittest.main()

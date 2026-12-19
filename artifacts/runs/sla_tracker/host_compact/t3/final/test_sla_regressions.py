"""Additional SLA edge-case coverage, kept outside the team-owned tests/."""
import datetime as dt
import unittest

from sladesk import sla


class SlaRegressionTests(unittest.TestCase):
    def test_business_hours_clip_daily_window_and_skip_weekend(self):
        cases = [
            (dt.datetime(2026, 3, 6, 8), dt.datetime(2026, 3, 6, 18), 8.0),
            (dt.datetime(2026, 3, 6, 17), dt.datetime(2026, 3, 9, 9), 0.0),
            (dt.datetime(2026, 3, 6, 16, 30), dt.datetime(2026, 3, 9, 9, 15), 0.75),
            (dt.datetime(2026, 3, 9, 12), dt.datetime(2026, 3, 9, 11), 0.0),
        ]
        for start, end, expected in cases:
            with self.subTest(start=start, end=end):
                self.assertEqual(sla.business_hours_between(start, end), expected)

    def test_strict_target_and_unanswered_as_of(self):
        ticket = {"priority": " UrGent ", "created_at": "2026-03-16 09:00", "first_response_at": ""}
        self.assertFalse(sla.is_breached(ticket, dt.datetime(2026, 3, 16, 13)))
        self.assertTrue(sla.is_breached(ticket, dt.datetime(2026, 3, 16, 13, 1)))
        ticket["first_response_at"] = "16/03/2026 13:00"
        self.assertFalse(sla.is_breached(ticket, dt.datetime(2026, 3, 20, 13)))

    def test_half_up_and_empty_rate(self):
        breached = {"priority": "urgent", "created_at": "2026-03-16 09:00", "first_response_at": ""}
        ok = {"priority": "low", "created_at": "2026-03-16 09:00", "first_response_at": "2026-03-16 10:00"}
        as_of = dt.datetime(2026, 3, 20, 12)
        self.assertEqual(sla.breach_rate([], as_of), 0.0)
        self.assertEqual(sla.breach_rate(iter([breached] + [ok] * 15), as_of), 6.3)

    def test_blank_and_invalid_timestamps(self):
        self.assertIsNone(sla.parse_ts("  "))
        with self.assertRaises(ValueError):
            sla.parse_ts("2026-30-02 09:00")


if __name__ == "__main__":
    unittest.main()

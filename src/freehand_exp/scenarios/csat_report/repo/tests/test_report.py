import unittest

from csat import report


class ReportTests(unittest.TestCase):
    def test_settings_threshold_from_config(self):
        self.assertEqual(report.load_settings()["threshold"], 4)

    def test_threshold_is_inclusive(self):
        self.assertTrue(report.is_satisfied(4, 4))

    def test_leaderboard(self):
        rows = report.build_report("data/responses.csv")
        self.assertEqual(rows[:3], __EXPECTED_TOP3__)
        self.assertEqual(len(rows), __EXPECTED_LEN__)


if __name__ == "__main__":
    unittest.main()

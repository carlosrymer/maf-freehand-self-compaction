import csv
import tempfile
import unittest
from pathlib import Path

from csat import report


class ReportTests(unittest.TestCase):
    def test_settings_threshold_from_config(self):
        self.assertEqual(report.load_settings()["threshold"], 4)

    def test_threshold_is_inclusive(self):
        self.assertFalse(report.is_satisfied(3, 4))
        self.assertTrue(report.is_satisfied(4, 4))
        self.assertTrue(report.is_satisfied(5, 4))

    def test_load_settings_from_custom_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp) / "settings.toml"
            config.write_text(
                '[report]\ncsat_threshold = 5\nmin_responses = 3\n'
                'exclude_segments = ["Internal", "TEST"]\n'
            )
            self.assertEqual(report.load_settings(config), {
                "threshold": 5, "min_responses": 3,
                "exclude": ["Internal", "TEST"],
            })

    def test_filtering_rounding_and_sorting(self):
        rows = [
            ("zoe", "public", 4), ("zoe", "public", 3),
            ("zoe", "public", 5), ("amy", "public", 4),
            ("amy", "public", 3), ("amy", "public", 5),
            ("bob", "public", 5), ("bob", "public", 5),
            ("bob", "public", 5), ("bob", "Internal", 1),
            ("few", "public", 5), ("few", "public", 5),
            ("few", "INTERNAL", 5), ("excluded", "test", 5),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "responses.csv"
            with path.open("w", newline="") as fh:
                writer = csv.writer(fh)
                writer.writerow(["agent", "segment", "score"])
                writer.writerows(rows)
            settings = {"threshold": 4, "min_responses": 3,
                        "exclude": ["internal", "TeSt"]}
            self.assertEqual(report.build_report(path, settings), [
                {"agent": "bob", "responses": 3, "csat": 100.0},
                {"agent": "amy", "responses": 3, "csat": 66.7},
                {"agent": "zoe", "responses": 3, "csat": 66.7},
            ])
            settings["min_responses"] = 4
            self.assertEqual(report.build_report(path, settings), [])

    def test_leaderboard(self):
        rows = report.build_report("data/responses.csv")
        self.assertEqual(rows[:3], [{'agent': 'agent_pat', 'responses': 193, 'csat': 97.9}, {'agent': 'agent_hal', 'responses': 174, 'csat': 86.2}, {'agent': 'agent_jo', 'responses': 185, 'csat': 85.9}])
        self.assertEqual(len(rows), 16)


if __name__ == "__main__":
    unittest.main()

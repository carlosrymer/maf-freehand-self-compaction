import csv
import tempfile
import unittest
from pathlib import Path

from csat import report


class ReportTests(unittest.TestCase):
    def test_settings_threshold_from_config(self):
        self.assertEqual(report.load_settings()["threshold"], 4)

    def test_threshold_is_inclusive(self):
        self.assertTrue(report.is_satisfied(4, 4))
        self.assertTrue(report.is_satisfied(5, 4))
        self.assertFalse(report.is_satisfied(3, 4))

    def test_custom_settings_are_loaded_from_report_table(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / "settings.toml"
            config.write_text(
                '[report]\ncsat_threshold = 5\nmin_responses = 3\n'
                'exclude_segments = ["Internal", "TEST"]\n'
            )
            self.assertEqual(report.load_settings(config), {
                "threshold": 5, "min_responses": 3,
                "exclude": ["Internal", "TEST"],
            })

    def test_filters_counts_and_sorts_leaderboard(self):
        rows = [
            ("zoe", "external", 4), ("zoe", "external", 5),
            ("zoe", "external", 1), ("zoe", "internal", 1),
            ("anna", "external", 4), ("anna", "external", 4),
            ("anna", "external", 3), ("anna", "TeSt", 5),
            ("best", "external", 4), ("best", "external", 5),
            ("best", "external", 5),
            ("few", "external", 5), ("few", "external", 5),
            ("few", "INTERNAL", 5),
            ("excluded", "test", 5),
        ]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "responses.csv"
            with path.open("w", newline="") as fh:
                writer = csv.writer(fh)
                writer.writerow(["agent", "segment", "score"])
                writer.writerows(rows)
            settings = {"threshold": 4, "min_responses": 3,
                        "exclude": ["Internal", "test"]}
            self.assertEqual(report.build_report(path, settings), [
                {"agent": "best", "responses": 3, "csat": 100.0},
                {"agent": "anna", "responses": 3, "csat": 66.7},
                {"agent": "zoe", "responses": 3, "csat": 66.7},
            ])

    def test_sort_uses_rounded_csat_then_agent(self):
        # Both round to 66.7%, although zoe's unrounded share is higher.
        rows = [("anna", "public", 4)] * 2 + [("anna", "public", 1)]
        rows += [("zoe", "public", 4)] * 667 + [("zoe", "public", 1)] * 333
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "responses.csv"
            with path.open("w", newline="") as fh:
                writer = csv.writer(fh)
                writer.writerow(["agent", "segment", "score"])
                writer.writerows(rows)
            settings = {"threshold": 4, "min_responses": 1, "exclude": []}
            self.assertEqual(report.build_report(path, settings), [
                {"agent": "anna", "responses": 3, "csat": 66.7},
                {"agent": "zoe", "responses": 1000, "csat": 66.7},
            ])

    def test_leaderboard(self):
        rows = report.build_report("data/responses.csv")
        self.assertEqual(rows[:3], [{'agent': 'agent_pat', 'responses': 193, 'csat': 97.9}, {'agent': 'agent_hal', 'responses': 174, 'csat': 86.2}, {'agent': 'agent_jo', 'responses': 185, 'csat': 85.9}])
        self.assertEqual(len(rows), 16)


if __name__ == "__main__":
    unittest.main()

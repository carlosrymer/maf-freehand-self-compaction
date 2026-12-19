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

    def test_leaderboard(self):
        rows = report.build_report("data/responses.csv")
        self.assertEqual(rows[:3], [{'agent': 'agent_pat', 'responses': 193, 'csat': 97.9}, {'agent': 'agent_hal', 'responses': 174, 'csat': 86.2}, {'agent': 'agent_jo', 'responses': 185, 'csat': 85.9}])
        self.assertEqual(len(rows), 16)


class ReportBehaviorTests(unittest.TestCase):
    def test_load_settings_reads_shared_report_keys(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings.toml"
            path.write_text(
                '[report]\ncsat_threshold = 5\ncsat_floor = 2\n'
                'min_responses = 7\nexclude_segments = ["Trial"]\n'
            )
            self.assertEqual(report.load_settings(path), {
                "threshold": 5, "min_responses": 7, "exclude": ["Trial"]
            })

    def test_report_filters_counts_and_sorts(self):
        settings = {
            "threshold": 4, "min_responses": 2, "exclude": ["InTeRnAl", "TEST"]
        }
        rows = [
            ("beta", "customer", 4), ("beta", "customer", 3),
            ("alpha", "customer", 5), ("alpha", "customer", 2),
            ("high", "customer", 4), ("high", "customer", 5),
            ("zebra", "customer", 4), ("zebra", "customer", 3),
            ("zebra", "customer", 3),
            ("low_count", "customer", 5), ("low_count", "INTERNAL", 5),
            ("high", "internal", 1), ("alpha", "test", 1),
            ("excluded_only", "Test", 5),
        ]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "responses.csv"
            with path.open("w", newline="") as fh:
                writer = csv.writer(fh)
                writer.writerow(["agent", "segment", "score"])
                writer.writerows(rows)
            self.assertEqual(report.build_report(path, settings), [
                {"agent": "high", "responses": 2, "csat": 100.0},
                {"agent": "alpha", "responses": 2, "csat": 50.0},
                {"agent": "beta", "responses": 2, "csat": 50.0},
                {"agent": "zebra", "responses": 3, "csat": 33.3},
            ])

    def test_empty_report(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "responses.csv"
            path.write_text("agent,segment,score\n")
            self.assertEqual(report.build_report(path, {
                "threshold": 4, "min_responses": 1, "exclude": []
            }), [])


if __name__ == "__main__":
    unittest.main()

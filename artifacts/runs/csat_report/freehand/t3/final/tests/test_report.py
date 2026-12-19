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


    def test_loads_all_report_settings_from_supplied_config(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / "settings.toml"
            config.write_text(
                '[report]\ncsat_threshold = 5\nmin_responses = 2\n'
                'exclude_segments = ["INTERNAL"]\n'
            )
            self.assertEqual(report.load_settings(config), {
                "threshold": 5, "min_responses": 2, "exclude": ["INTERNAL"]
            })

    def test_filter_threshold_rounding_and_sorting(self):
        settings = {"threshold": 4, "min_responses": 3, "exclude": ["InTeRnAl", "TeSt"]}
        responses = [
            ("zeta", "smb", 4), ("zeta", "smb", 3), ("zeta", "smb", 5),
            ("alpha", "smb", 4), ("alpha", "smb", 4), ("alpha", "smb", 2),
            ("best", "smb", 5), ("best", "smb", 4), ("best", "smb", 5),
            ("few", "smb", 4), ("few", "smb", 4), ("few", "internal", 5),
            ("alpha", "INTERNAL", 1), ("zeta", "test", 1),
            ("excluded", "TEST", 5), ("excluded", "Internal", 5),
        ]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "responses.csv"
            with path.open("w", newline="") as fh:
                writer = csv.writer(fh)
                writer.writerow(["agent", "segment", "score"])
                writer.writerows(responses)
            self.assertEqual(report.build_report(path, settings), [
                {"agent": "best", "responses": 3, "csat": 100.0},
                {"agent": "alpha", "responses": 3, "csat": 66.7},
                {"agent": "zeta", "responses": 3, "csat": 66.7},
            ])

    def test_threshold_boundaries(self):
        self.assertFalse(report.is_satisfied(3, 4))
        self.assertTrue(report.is_satisfied(4, 4))
        self.assertTrue(report.is_satisfied(5, 4))

    def test_empty_responses(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "responses.csv"
            path.write_text("agent,segment,score\n")
            settings = {"threshold": 4, "min_responses": 1, "exclude": []}
            self.assertEqual(report.build_report(path, settings), [])


if __name__ == "__main__":
    unittest.main()

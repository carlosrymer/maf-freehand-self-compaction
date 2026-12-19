import csv
import tempfile
import unittest
from pathlib import Path

from csat import report


class ReportRulesTests(unittest.TestCase):
    def write_responses(self, directory, rows):
        path = Path(directory) / "responses.csv"
        with path.open("w", newline="") as fh:
            writer = csv.writer(fh)
            writer.writerow(["agent", "segment", "score"])
            writer.writerows(rows)
        return path

    def test_filter_count_round_and_sort(self):
        rows = [
            ("zed", "customer", 4), ("zed", "customer", 3),
            ("amy", "customer", 5), ("amy", "customer", 1),
            ("best", "customer", 4), ("best", "customer", 5),
            ("third", "customer", 4), ("third", "customer", 4),
            ("third", "customer", 2),
            ("low", "customer", 5), ("low", "Internal", 5),
            ("excluded", "tEsT", 5), ("excluded", "INTERNAL", 5),
        ]
        settings = {"threshold": 4, "min_responses": 2, "exclude": ["INTERNAL", "Test"]}
        with tempfile.TemporaryDirectory() as directory:
            path = self.write_responses(directory, rows)
            self.assertEqual(report.build_report(path, settings), [
                {"agent": "best", "responses": 2, "csat": 100.0},
                {"agent": "third", "responses": 3, "csat": 66.7},
                {"agent": "amy", "responses": 2, "csat": 50.0},
                {"agent": "zed", "responses": 2, "csat": 50.0},
            ])

    def test_custom_threshold_and_empty_report(self):
        with tempfile.TemporaryDirectory() as directory:
            path = self.write_responses(directory, [("a", "customer", 4)])
            settings = {"threshold": 5, "min_responses": 1, "exclude": []}
            self.assertEqual(report.build_report(path, settings), [
                {"agent": "a", "responses": 1, "csat": 0.0},
            ])
            settings["min_responses"] = 2
            self.assertEqual(report.build_report(path, settings), [])

    def test_load_settings_from_custom_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings.toml"
            path.write_text('[report]\ncsat_threshold = 5\nmin_responses = 7\n'
                            'exclude_segments = ["Internal"]\n')
            self.assertEqual(report.load_settings(path), {
                "threshold": 5, "min_responses": 7, "exclude": ["Internal"],
            })


if __name__ == "__main__":
    unittest.main()

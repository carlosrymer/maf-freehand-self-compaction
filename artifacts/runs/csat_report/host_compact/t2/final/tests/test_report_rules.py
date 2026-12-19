import csv
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from csat import report


class ReportRuleTests(unittest.TestCase):
    def test_loads_shared_config_keys(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings.toml"
            path.write_text(
                '[report]\ncsat_threshold = 5\nmin_responses = 2\n'
                'exclude_segments = ["Internal"]\n', encoding="utf-8"
            )
            self.assertEqual(report.load_settings(path), {
                "threshold": 5, "min_responses": 2, "exclude": ["Internal"]
            })

    def test_inclusive_threshold(self):
        self.assertFalse(report.is_satisfied(3, 4))
        self.assertTrue(report.is_satisfied(4, 4))
        self.assertTrue(report.is_satisfied(5, 4))

    def test_exclusions_minimum_rounding_and_order(self):
        # Excluded responses cannot affect either the minimum or the CSAT.
        rows = [
            ("zeta", "customer", 4), ("zeta", "customer", 3),
            ("alpha", "customer", 5), ("alpha", "customer", 1),
            ("best", "customer", 4), ("best", "customer", 5),
            ("best", "INTERNAL", 1), ("best", "TeSt", 1),
            ("few", "customer", 5), ("few", "Internal", 5),
            ("third", "customer", 5), ("third", "customer", 2),
            ("third", "customer", 1),
            ("excluded", "test", 5),
        ]
        settings = {"threshold": 4, "min_responses": 2,
                    "exclude": ["internal", "TEST"]}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "responses.csv"
            with path.open("w", newline="", encoding="utf-8") as fh:
                writer = csv.writer(fh)
                writer.writerow(["agent", "segment", "score"])
                writer.writerows(rows)
            with patch.object(report, "load_settings", side_effect=AssertionError("unexpected load")):
                result = report.build_report(path, settings)
        self.assertEqual(result, [
            {"agent": "best", "responses": 2, "csat": 100.0},
            {"agent": "alpha", "responses": 2, "csat": 50.0},
            {"agent": "zeta", "responses": 2, "csat": 50.0},
            {"agent": "third", "responses": 3, "csat": 33.3},
        ])


if __name__ == "__main__":
    unittest.main()

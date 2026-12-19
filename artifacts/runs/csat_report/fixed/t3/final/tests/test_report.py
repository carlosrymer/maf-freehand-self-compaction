import tempfile
import unittest
from pathlib import Path

from csat import report


class ReportTests(unittest.TestCase):
    def test_settings_threshold_from_config(self):
        self.assertEqual(report.load_settings()["threshold"], 4)

    def test_settings_reads_report_keys(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings.toml"
            path.write_text(
                '[report]\ncsat_threshold = 5\ncsat_floor = 1\n'
                'min_responses = 2\nexclude_segments = ["Internal"]\n'
            )
            self.assertEqual(
                report.load_settings(path),
                {"threshold": 5, "min_responses": 2, "exclude": ["Internal"]},
            )

    def test_threshold_is_inclusive(self):
        self.assertFalse(report.is_satisfied(3, 4))
        self.assertTrue(report.is_satisfied(4, 4))
        self.assertTrue(report.is_satisfied(5, 4))

    def test_filters_counts_and_sorts(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "responses.csv"
            path.write_text(
                "agent,segment,score\n"
                "zeta,customer,3\n"
                "zeta,customer,2\n"
                "zeta,INTERNAL,1\n"
                "beta,customer,4\n"
                "beta,customer,5\n"
                "alpha,customer,3\n"
                "alpha,customer,2\n"
                "small,customer,5\n"
                "small,internal,5\n"
                "excluded,Internal,5\n"
            )
            rows = report.build_report(
                path, {"threshold": 3, "min_responses": 2, "exclude": ["InTeRnAl"]}
            )
            self.assertEqual(rows, [
                {"agent": "beta", "responses": 2, "csat": 100.0},
                {"agent": "alpha", "responses": 2, "csat": 50.0},
                {"agent": "zeta", "responses": 2, "csat": 50.0},
            ])

    def test_empty_report(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "responses.csv"
            path.write_text("agent,segment,score\n")
            self.assertEqual(report.build_report(path), [])

    def test_leaderboard(self):
        rows = report.build_report("data/responses.csv")
        self.assertEqual(rows[:3], [{'agent': 'agent_pat', 'responses': 193, 'csat': 97.9}, {'agent': 'agent_hal', 'responses': 174, 'csat': 86.2}, {'agent': 'agent_jo', 'responses': 185, 'csat': 85.9}])
        self.assertEqual(len(rows), 16)


if __name__ == "__main__":
    unittest.main()

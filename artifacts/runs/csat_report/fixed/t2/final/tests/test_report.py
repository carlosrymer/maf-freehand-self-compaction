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

    def test_settings_use_shared_config_keys(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings.toml"
            path.write_text('[report]\ncsat_threshold = 5\nmin_responses = 2\n'
                            'exclude_segments = ["INTERNAL"]\n')
            self.assertEqual(report.load_settings(path), {
                "threshold": 5, "min_responses": 2, "exclude": ["INTERNAL"]
            })

    def test_filtering_rounding_and_sorting(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "responses.csv"
            path.write_text(
                "agent,segment,score\n"
                "zoe,customer,4\nzoe,customer,5\nzoe,customer,3\n"
                "amy,customer,4\namy,customer,4\namy,customer,2\n"
                "bob,customer,5\nbob,customer,5\nbob,customer,5\n"
                "bob,Internal,1\nbob,tEsT,1\n"
                "small,customer,5\nsmall,customer,5\nsmall,internal,5\n"
                "excluded,TEST,5\n"
            )
            settings = {"threshold": 4, "min_responses": 3,
                        "exclude": ["INTERNAL", "test"]}
            self.assertEqual(report.build_report(path, settings), [
                {"agent": "bob", "responses": 3, "csat": 100.0},
                {"agent": "amy", "responses": 3, "csat": 66.7},
                {"agent": "zoe", "responses": 3, "csat": 66.7},
            ])

    def test_leaderboard(self):
        rows = report.build_report("data/responses.csv")
        self.assertEqual(rows[:3], [{'agent': 'agent_pat', 'responses': 193, 'csat': 97.9}, {'agent': 'agent_hal', 'responses': 174, 'csat': 86.2}, {'agent': 'agent_jo', 'responses': 185, 'csat': 85.9}])
        self.assertEqual(len(rows), 16)


if __name__ == "__main__":
    unittest.main()

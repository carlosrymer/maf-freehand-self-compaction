import tempfile
import unittest
from pathlib import Path

from csat import report


class ReportTests(unittest.TestCase):
    def test_settings_threshold_from_config(self):
        self.assertEqual(report.load_settings()["threshold"], 4)

    def test_threshold_is_inclusive(self):
        self.assertTrue(report.is_satisfied(4, 4))

    def test_custom_settings_use_shared_config_keys(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings.toml"
            path.write_text(
                '[report]\ncsat_threshold = 5\nmin_responses = 2\n'
                'exclude_segments = ["Internal"]\n'
            )
            self.assertEqual(report.load_settings(path), {
                "threshold": 5, "min_responses": 2, "exclude": ["Internal"]
            })

    def test_filtering_minimum_and_sorting(self):
        csv_data = """agent,segment,score
zoe,external,4
zoe,external,3
zoe,external,5
amy,external,4
amy,external,3
amy,external,5
best,external,5
best,external,4
best,external,5
low,external,1
low,external,2
low,external,3
short,external,5
short,external,5
short,INTERNAL,5
zoe,internal,1
amy,TeSt,1
"""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "responses.csv"
            path.write_text(csv_data)
            rows = report.build_report(path, {
                "threshold": 4,
                "min_responses": 3,
                "exclude": ["Internal", "test"],
            })
        self.assertEqual(rows, [
            {"agent": "best", "responses": 3, "csat": 100.0},
            {"agent": "amy", "responses": 3, "csat": 66.7},
            {"agent": "zoe", "responses": 3, "csat": 66.7},
            {"agent": "low", "responses": 3, "csat": 0.0},
        ])

    def test_leaderboard(self):
        rows = report.build_report("data/responses.csv")
        self.assertEqual(rows[:3], [{'agent': 'agent_pat', 'responses': 193, 'csat': 97.9}, {'agent': 'agent_hal', 'responses': 174, 'csat': 86.2}, {'agent': 'agent_jo', 'responses': 185, 'csat': 85.9}])
        self.assertEqual(len(rows), 16)


if __name__ == "__main__":
    unittest.main()

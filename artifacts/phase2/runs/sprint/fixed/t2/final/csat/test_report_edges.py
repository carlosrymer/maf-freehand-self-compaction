import tempfile
import unittest
from pathlib import Path

from csat import report


class ReportEdgeTests(unittest.TestCase):
    def test_exclusion_minimum_inclusive_threshold_and_tie_order(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "responses.csv"
            path.write_text("agent,segment,score\n"
                            "Z,customer,4\nZ,customer,5\n"
                            "A,customer,4\nA,customer,5\n"
                            "A,INTERNAL,1\nB,customer,5\n", encoding="utf-8")
            rows = report.build_report(path, {"threshold": 4, "min_responses": 2,
                                              "exclude": ["internal"]})
        self.assertEqual(rows, [{"agent": "A", "responses": 2, "csat": 100.0},
                                {"agent": "Z", "responses": 2, "csat": 100.0}])

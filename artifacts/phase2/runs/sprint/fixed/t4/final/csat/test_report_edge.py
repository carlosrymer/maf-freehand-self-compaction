import tempfile
import unittest
from pathlib import Path

from csat.report import build_report


class ReportEdgeTests(unittest.TestCase):
    def test_exclusion_minimum_and_ties(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "responses.csv"
            path.write_text("agent,segment,score\n"
                            "zoe,Customer,4\nzoe,customer,5\n"
                            "amy,customer,4\namy,customer,4\n"
                            "amy,INTERNAL,1\nsmall,customer,5\n", encoding="utf-8")
            result = build_report(path, {"threshold": 4, "min_responses": 2, "exclude": ["internal"]})
        self.assertEqual(result, [{"agent": "amy", "responses": 2, "csat": 100.0},
                                  {"agent": "zoe", "responses": 2, "csat": 100.0}])

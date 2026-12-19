import tempfile
import unittest
from pathlib import Path

from csat import report


class ReportEdgeTests(unittest.TestCase):
    def test_exclusions_minimum_and_ties(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "responses.csv"
            path.write_text('agent,segment,score\n'
                            'zoe,external,4\nzoe,external,5\n'
                            'amy,external,4\namy,external,4\n'
                            'amy,INTERNAL,1\nfew,external,5\n')
            result = report.build_report(path, {"threshold": 4, "min_responses": 2,
                                                "exclude": ["internal"]})
        self.assertEqual(result, [{"agent": "amy", "responses": 2, "csat": 100.0},
                                  {"agent": "zoe", "responses": 2, "csat": 100.0}])

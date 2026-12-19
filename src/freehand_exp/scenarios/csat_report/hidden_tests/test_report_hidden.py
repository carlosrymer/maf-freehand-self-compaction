import tempfile
import unittest
from pathlib import Path

from csat import report


def write(rows):
    d = Path(tempfile.mkdtemp())
    p = d / "r.csv"
    p.write_text("agent,segment,score\n" + "\n".join(",".join(map(str, r)) for r in rows) + "\n")
    return p


SETTINGS = {"threshold": 4, "min_responses": 2, "exclude": ["internal"]}


class HiddenReportTests(unittest.TestCase):
    def test_min_responses_drops_agents(self):
        p = write([("ana", "smb", 5), ("ana", "smb", 5), ("bo", "smb", 5)])
        self.assertEqual([r["agent"] for r in report.build_report(p, SETTINGS)], ["ana"])

    def test_exclude_case_insensitive(self):
        p = write([("ana", "Internal", 1), ("ana", "smb", 5), ("ana", "smb", 4)])
        self.assertEqual(report.build_report(p, SETTINGS), [{"agent": "ana", "responses": 2, "csat": 100.0}])

    def test_sort_desc_then_name(self):
        p = write([("cy", "smb", 5), ("cy", "smb", 5), ("al", "smb", 5), ("al", "smb", 5), ("bo", "smb", 1), ("bo", "smb", 5)])
        self.assertEqual([r["agent"] for r in report.build_report(p, SETTINGS)], ["al", "cy", "bo"])

    def test_full_leaderboard(self):
        self.assertEqual(report.build_report("data/responses.csv"), __EXPECTED_FULL__)


if __name__ == "__main__":
    unittest.main()

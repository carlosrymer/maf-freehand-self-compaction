import tempfile
import unittest
from pathlib import Path

from helpdesk import importer


class ImportEdgeTests(unittest.TestCase):
    def test_last_row_wins_and_unrated_summary(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "export.csv"
            path.write_text('\ufeffid,account,created,tags,csat\n'
                            '1,a,2026-03-05T14:02:00,old,5\n'
                            '1,b,Mar 5 2026 14:02,"SSO | sso, Bug",N/A\n', encoding="utf-8")
            records = importer.load(path)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["account"], "b")
        self.assertEqual(importer.summary(records), {
            "tickets": 1, "rated": 0, "mean_csat": None, "by_tag": {"bug": 1, "sso": 1}})
        self.assertEqual(importer.summary([]), {"tickets": 0, "rated": 0, "mean_csat": None, "by_tag": {}})

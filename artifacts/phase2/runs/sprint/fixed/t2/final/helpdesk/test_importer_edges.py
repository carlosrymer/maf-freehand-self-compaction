import tempfile
import unittest
from pathlib import Path

from helpdesk import importer


class ImporterEdgeTests(unittest.TestCase):
    def test_last_duplicate_wins_and_empty_ratings(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "export.csv"
            path.write_text('\ufeffid,account,created,tags,csat\n'
                            '1,old,1772719320,bug,5\n'
                            '1,new,Mar 5 2026 14:02," SSO, sso | API ",N/A\n',
                            encoding="utf-8")
            records = importer.load(path)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["account"], "new")
        self.assertEqual(records[0]["tags"], ["api", "sso"])
        self.assertEqual(importer.summary(records),
                         {"tickets": 1, "rated": 0, "mean_csat": None,
                          "by_tag": {"api": 1, "sso": 1}})
        self.assertIsNone(importer.summary([])["mean_csat"])

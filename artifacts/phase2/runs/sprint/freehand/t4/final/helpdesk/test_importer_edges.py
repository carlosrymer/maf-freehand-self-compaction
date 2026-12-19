import tempfile
import unittest
from pathlib import Path

from helpdesk import importer


class ImporterEdgeTests(unittest.TestCase):
    def test_last_row_wins_and_empty_ratings(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "export.csv"
            path.write_text('id,account,created,tags,csat\n'
                            '1,a,2026-03-05T14:02:00,bug,5\n'
                            '1,b,1772719320," SSO,bug|sso ",N/A\n',
                            encoding="utf-8-sig")
            records = importer.load(path)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["account"], "b")
        self.assertEqual(records[0]["tags"], ["bug", "sso"])
        self.assertEqual(importer.summary(records), {"tickets": 1, "rated": 0,
                                                    "mean_csat": None,
                                                    "by_tag": {"bug": 1, "sso": 1}})

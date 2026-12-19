import datetime as dt
import tempfile
from pathlib import Path
import unittest

from helpdesk import importer


class ImporterTests(unittest.TestCase):
    def test_created_formats(self):
        want = dt.datetime(2026, 3, 5, 14, 2)
        self.assertEqual(importer.parse_created("2026-03-05T14:02:00"), want)
        self.assertEqual(importer.parse_created("Mar 5 2026 14:02"), want)
        self.assertEqual(importer.parse_created("1772719320"), want)

    def test_tags(self):
        self.assertEqual(importer.parse_tags(" SSO| billing ,sso"), ["billing", "sso"])
        self.assertEqual(importer.parse_tags(""), [])

    def test_csat(self):
        self.assertEqual(importer.parse_csat("4.0"), 4)
        self.assertIsNone(importer.parse_csat("N/A"))

    def test_last_row_wins_and_bom(self):
        export = (
            "\ufeffid,account,created,tags,csat\n"
            "1,old,2026-03-05T14:02:00,old,5\n"
            "2,other,1772719320,SSO,1\n"
            '1,new,Mar 5 2026 14:02," SSO|billing,sso ",N/A\n'
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "export.csv"
            path.write_text(export, encoding="utf-8")
            records = importer.load(path)
        by_id = {record["id"]: record for record in records}
        self.assertEqual(len(records), 2)
        self.assertEqual(by_id["1"], {
            "id": "1", "account": "new", "created": dt.datetime(2026, 3, 5, 14, 2),
            "tags": ["billing", "sso"], "csat": None,
        })
        self.assertEqual(importer.summary(records), {
            "tickets": 2, "rated": 1, "mean_csat": 1.0,
            "by_tag": {"billing": 1, "sso": 2},
        })

    def test_empty_and_unrated_summary(self):
        self.assertEqual(importer.summary([]), {
            "tickets": 0, "rated": 0, "mean_csat": None, "by_tag": {},
        })
        self.assertEqual(importer.summary([{"csat": None, "tags": ["bug"]}]), {
            "tickets": 1, "rated": 0, "mean_csat": None, "by_tag": {"bug": 1},
        })

    def test_summary_rounds_mean(self):
        records = [{"csat": rating, "tags": []} for rating in (1, 2, 2)]
        self.assertEqual(importer.summary(records)["mean_csat"], 1.67)

    def test_csat_validation(self):
        self.assertIsNone(importer.parse_csat("  "))
        self.assertEqual(importer.parse_csat(" 5.0 "), 5)
        for raw in ("0", "6", "4.5"):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                importer.parse_csat(raw)

    def test_export_summary(self):
        s = importer.summary(importer.load("data/export.csv"))
        self.assertEqual(s["tickets"], 3765)
        self.assertEqual(s["rated"], 3028)
        self.assertEqual(s["mean_csat"], 3.32)


if __name__ == "__main__":
    unittest.main()

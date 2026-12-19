import datetime as dt
import tempfile
import unittest
from pathlib import Path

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

    def test_created_epoch_is_utc_and_naive(self):
        self.assertEqual(importer.parse_created("0"), dt.datetime(1970, 1, 1))
        self.assertEqual(importer.parse_created("-1"), dt.datetime(1969, 12, 31, 23, 59, 59))

    def test_empty_and_mixed_tags(self):
        self.assertEqual(importer.parse_tags(" | ,  |"), [])
        self.assertEqual(importer.parse_tags(" Bug, SSO | bug, API "), ["api", "bug", "sso"])

    def test_csat_missing_and_invalid(self):
        self.assertIsNone(importer.parse_csat("  "))
        self.assertIsNone(importer.parse_csat(" N/A "))
        for value in ("0", "6", "4.5"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                importer.parse_csat(value)

    def test_bom_duplicate_last_row_wins_and_summary(self):
        contents = (
            "id,account,created,tags,csat\n"
            '1,old,0,"old|tag",5\n'
            '2,other,Mar 5 2026 14:02,"tag,Tag",1\n'
            '1,new,2026-03-05T14:02:00,"New|new, tag",4.0\n'
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "export.csv"
            path.write_text(contents, encoding="utf-8-sig")
            records = importer.load(path)
        self.assertEqual(len(records), 2)
        by_id = {record["id"]: record for record in records}
        self.assertEqual(by_id["1"], {
            "id": "1", "account": "new", "created": dt.datetime(2026, 3, 5, 14, 2),
            "tags": ["new", "tag"], "csat": 4,
        })
        self.assertEqual(importer.summary(records), {
            "tickets": 2, "rated": 2, "mean_csat": 2.5, "by_tag": {"new": 1, "tag": 2},
        })

    def test_summary_without_ratings_and_rounding(self):
        self.assertEqual(importer.summary([]), {
            "tickets": 0, "rated": 0, "mean_csat": None, "by_tag": {},
        })
        self.assertEqual(importer.summary([{"tags": ["bug"], "csat": None}]), {
            "tickets": 1, "rated": 0, "mean_csat": None, "by_tag": {"bug": 1},
        })
        records = [{"tags": [], "csat": rating} for rating in (1, 2, 2)]
        self.assertEqual(importer.summary(records)["mean_csat"], 1.67)

    def test_export_summary(self):
        s = importer.summary(importer.load("data/export.csv"))
        self.assertEqual(s["tickets"], 3765)
        self.assertEqual(s["rated"], 3028)
        self.assertEqual(s["mean_csat"], 3.32)


if __name__ == "__main__":
    unittest.main()

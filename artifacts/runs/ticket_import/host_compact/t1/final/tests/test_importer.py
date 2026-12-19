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

    def test_created_epoch_and_offset_are_utc(self):
        self.assertEqual(importer.parse_created("0"), dt.datetime(1970, 1, 1))
        self.assertEqual(
            importer.parse_created("2026-03-05T15:02:00+01:00"),
            dt.datetime(2026, 3, 5, 14, 2),
        )

    def test_tags_empty_parts(self):
        self.assertEqual(importer.parse_tags(" , |  , A|a "), ["a"])

    def test_csat_validation(self):
        for raw in ("", "  ", " N/A "):
            self.assertIsNone(importer.parse_csat(raw))
        for raw in ("0", "6", "4.5", "NaN"):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                importer.parse_csat(raw)

    def test_bom_duplicate_rows_and_summary(self):
        export = (
            'id,account,created,tags,csat\n'
            '1,old,2026-03-05T14:02:00,old,5\n'
            '2,other,1772719320," SSO, billing ",\n'
            '1,new,Mar 5 2026 14:02,"Billing|billing",4.0\n'
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "export.csv"
            path.write_text(export, encoding="utf-8-sig")
            records = importer.load(path)

        self.assertEqual(len(records), 2)
        by_id = {r["id"]: r for r in records}
        self.assertEqual(by_id["1"]["account"], "new")
        self.assertEqual(by_id["1"]["tags"], ["billing"])
        self.assertEqual(by_id["1"]["created"], dt.datetime(2026, 3, 5, 14, 2))
        self.assertEqual(importer.summary(records), {
            "tickets": 2, "rated": 1, "mean_csat": 4.0,
            "by_tag": {"billing": 2, "sso": 1},
        })

    def test_summary_without_ratings_and_rounding(self):
        self.assertEqual(importer.summary([]), {
            "tickets": 0, "rated": 0, "mean_csat": None, "by_tag": {},
        })
        self.assertIsNone(importer.summary([{"csat": None, "tags": []}])["mean_csat"])
        records = [{"csat": n, "tags": []} for n in (1, 2, 2)]
        self.assertEqual(importer.summary(records)["mean_csat"], 1.67)

    def test_export_summary(self):
        s = importer.summary(importer.load("data/export.csv"))
        self.assertEqual(s["tickets"], 3765)
        self.assertEqual(s["rated"], 3028)
        self.assertEqual(s["mean_csat"], 3.32)


if __name__ == "__main__":
    unittest.main()

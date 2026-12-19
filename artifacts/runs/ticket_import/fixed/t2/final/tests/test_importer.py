import datetime as dt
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

    def test_export_summary(self):
        s = importer.summary(importer.load("data/export.csv"))
        self.assertEqual(s["tickets"], 3765)
        self.assertEqual(s["rated"], 3028)
        self.assertEqual(s["mean_csat"], 3.32)


class ImporterRegressionTests(unittest.TestCase):
    def test_epoch_and_offset_are_utc_naive(self):
        want = dt.datetime(1970, 1, 1)
        self.assertEqual(importer.parse_created("0"), want)
        self.assertEqual(importer.parse_created("1970-01-01T01:00:00+01:00"), want)

    def test_tags_ignore_empty_parts_and_normalize(self):
        self.assertEqual(importer.parse_tags(" | API, api || Billing,  "), ["api", "billing"])

    def test_csat_missing_and_invalid(self):
        for value in ("", "   ", "N/A", " n/a "):
            with self.subTest(value=value):
                self.assertIsNone(importer.parse_csat(value))
        for value in ("0", "6", "4.5", "NaN"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                importer.parse_csat(value)

    def test_load_bom_duplicates_and_summary(self):
        import csv
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "export.csv"
            with path.open("w", encoding="utf-8-sig", newline="") as fh:
                writer = csv.writer(fh)
                writer.writerow(["id", "account", "created", "tags", "csat"])
                writer.writerow(["1", "old", "0", "Old", "1"])
                writer.writerow(["2", "café", "Mar 5 2026 14:02", "API", "N/A"])
                writer.writerow(["1", "new", "2026-03-05T14:02:00", "API, billing |api", "4.0"])
            records = importer.load(path)

        self.assertEqual(len(records), 2)
        by_id = {record["id"]: record for record in records}
        self.assertEqual(by_id["1"], {
            "id": "1", "account": "new", "created": dt.datetime(2026, 3, 5, 14, 2),
            "tags": ["api", "billing"], "csat": 4,
        })
        self.assertEqual(by_id["2"]["account"], "café")
        self.assertEqual(importer.summary(records), {
            "tickets": 2, "rated": 1, "mean_csat": 4.0,
            "by_tag": {"api": 2, "billing": 1},
        })

    def test_summary_no_ratings_and_rounding(self):
        self.assertEqual(importer.summary([]), {
            "tickets": 0, "rated": 0, "mean_csat": None, "by_tag": {},
        })
        records = [{"csat": csat, "tags": []} for csat in (1, 2, 2, None)]
        self.assertEqual(importer.summary(records), {
            "tickets": 4, "rated": 3, "mean_csat": 1.67, "by_tag": {},
        })


if __name__ == "__main__":
    unittest.main()

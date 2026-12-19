import csv
import datetime as dt
import tempfile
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

    def test_load_bom_and_last_row_wins(self):
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8-sig", newline="") as fh:
            writer = csv.writer(fh)
            writer.writerow(["id", "account", "created", "tags", "csat"])
            writer.writerow(["1", "old", "2026-03-05T14:02:00", "old", "1"])
            writer.writerow(["2", "other", "1772719320", " SSO | Billing,sso ", "N/A"])
            writer.writerow(["1", "new", "Mar 5 2026 14:02", "Billing", "4.0"])
            fh.flush()
            records = importer.load(fh.name)

        self.assertEqual({r["id"]: r for r in records}, {
            "1": {"id": "1", "account": "new", "created": dt.datetime(2026, 3, 5, 14, 2),
                  "tags": ["billing"], "csat": 4},
            "2": {"id": "2", "account": "other", "created": dt.datetime(2026, 3, 5, 14, 2),
                  "tags": ["billing", "sso"], "csat": None},
        })
        self.assertEqual(importer.summary(records), {
            "tickets": 2, "rated": 1, "mean_csat": 4.0,
            "by_tag": {"billing": 2, "sso": 1},
        })

    def test_summary_empty_and_unrated(self):
        self.assertEqual(importer.summary([]),
                         {"tickets": 0, "rated": 0, "mean_csat": None, "by_tag": {}})
        self.assertEqual(importer.summary([{"csat": None, "tags": ["sso"]}]),
                         {"tickets": 1, "rated": 0, "mean_csat": None, "by_tag": {"sso": 1}})

    def test_summary_rounds_mean(self):
        records = [{"csat": rating, "tags": []} for rating in (1, 1, 2)]
        self.assertEqual(importer.summary(records)["mean_csat"], 1.33)

    def test_whitespace_and_invalid_csat(self):
        self.assertIsNone(importer.parse_csat("  "))
        self.assertEqual(importer.parse_csat(" 5.0 "), 5)
        for invalid in ("0", "6", "4.5"):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                importer.parse_csat(invalid)

    def test_tags_discard_empty_parts(self):
        self.assertEqual(importer.parse_tags(" | , "), [])
        self.assertEqual(importer.parse_tags(" A, a | B "), ["a", "b"])


if __name__ == "__main__":
    unittest.main()

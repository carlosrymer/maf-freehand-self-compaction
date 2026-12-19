import datetime as dt
import tempfile
import unittest
from pathlib import Path

from helpdesk import importer


class ImporterEdgeCaseTests(unittest.TestCase):
    def test_created_is_naive_utc(self):
        self.assertEqual(importer.parse_created("0"), dt.datetime(1970, 1, 1))
        self.assertEqual(
            importer.parse_created("2026-03-05T16:02:00+02:00"),
            dt.datetime(2026, 3, 5, 14, 2),
        )

    def test_tags_strip_discard_empty_and_deduplicate(self):
        self.assertEqual(importer.parse_tags(" | SSO,,sso| API , |"), ["api", "sso"])

    def test_csat_missing_values_and_invalid_ratings(self):
        self.assertIsNone(importer.parse_csat("  "))
        self.assertIsNone(importer.parse_csat(" N/A "))
        self.assertEqual(importer.parse_csat(" 5.0 "), 5)
        for value in ("0", "6", "3.5", "nan"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                importer.parse_csat(value)

    def test_load_bom_and_last_duplicate_wins(self):
        data = (
            "\ufeffid,account,created,tags,csat\n"
            '1,old,2026-03-05T14:02:00,"old|OLD",1\n'
            '2,other,1772719320,"api",N/A\n'
            '1,new,Mar 5 2026 14:02," SSO,billing|sso",4.0\n'
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "export.csv"
            path.write_text(data, encoding="utf-8")
            records = importer.load(path)
            self.assertEqual(path.read_text(encoding="utf-8"), data)

        by_id = {record["id"]: record for record in records}
        self.assertEqual(len(records), 2)
        self.assertEqual(by_id["1"], {
            "id": "1", "account": "new", "created": dt.datetime(2026, 3, 5, 14, 2),
            "tags": ["billing", "sso"], "csat": 4,
        })
        self.assertEqual(importer.summary(records), {
            "tickets": 2, "rated": 1, "mean_csat": 4.0,
            "by_tag": {"api": 1, "billing": 1, "sso": 1},
        })

    def test_summary_empty_unrated_and_rounding(self):
        self.assertEqual(importer.summary([]), {
            "tickets": 0, "rated": 0, "mean_csat": None, "by_tag": {},
        })
        records = [
            {"csat": None, "tags": ["api"]},
            {"csat": 1, "tags": ["api", "billing"]},
            {"csat": 2, "tags": []},
            {"csat": 2, "tags": ["billing"]},
        ]
        self.assertEqual(importer.summary(records), {
            "tickets": 4, "rated": 3, "mean_csat": 1.67,
            "by_tag": {"api": 2, "billing": 2},
        })
        self.assertIsNone(importer.summary(records[:1])["mean_csat"])


if __name__ == "__main__":
    unittest.main()

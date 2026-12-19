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

    def test_last_row_wins_with_bom(self):
        content = (
            "\ufeffid,account,created,tags,csat\n"
            'A,old,2026-03-05T14:02:00,"old|old",5\n'
            'B,other,Mar 5 2026 14:02," SSO, sso | Billing ",\n'
            'A,new,1772719320," New|NEW ",N/A\n'
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "export.csv"
            path.write_text(content, encoding="utf-8")
            records = importer.load(path)

        by_id = {record["id"]: record for record in records}
        self.assertEqual(len(records), 2)
        self.assertEqual(by_id["A"], {
            "id": "A", "account": "new", "created": dt.datetime(2026, 3, 5, 14, 2),
            "tags": ["new"], "csat": None,
        })
        self.assertEqual(by_id["B"]["tags"], ["billing", "sso"])
        self.assertEqual(importer.summary(records), {
            "tickets": 2, "rated": 0, "mean_csat": None,
            "by_tag": {"new": 1, "billing": 1, "sso": 1},
        })

    def test_summary_empty_and_rounded(self):
        self.assertEqual(importer.summary([]), {
            "tickets": 0, "rated": 0, "mean_csat": None, "by_tag": {},
        })
        records = [
            {"csat": 1, "tags": ["api"]},
            {"csat": 2, "tags": ["api", "bug"]},
            {"csat": 2, "tags": []},
            {"csat": None, "tags": ["bug"]},
        ]
        self.assertEqual(importer.summary(records), {
            "tickets": 4, "rated": 3, "mean_csat": 1.67,
            "by_tag": {"api": 2, "bug": 2},
        })

    def test_parse_edge_cases(self):
        self.assertEqual(importer.parse_created("0"), dt.datetime(1970, 1, 1))
        self.assertEqual(importer.parse_tags(" | , "), [])
        self.assertIsNone(importer.parse_csat("  "))
        for rating in ("0", "6", "4.5"):
            with self.subTest(rating=rating), self.assertRaises(ValueError):
                importer.parse_csat(rating)

    def test_export_summary(self):
        s = importer.summary(importer.load("data/export.csv"))
        self.assertEqual(s["tickets"], 3765)
        self.assertEqual(s["rated"], 3028)
        self.assertEqual(s["mean_csat"], 3.32)


if __name__ == "__main__":
    unittest.main()

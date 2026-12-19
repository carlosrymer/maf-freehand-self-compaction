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


class ImporterEdgeTests(unittest.TestCase):
    def test_tags_empty_and_mixed_separators(self):
        self.assertEqual(importer.parse_tags(" , |  "), [])
        self.assertEqual(importer.parse_tags("B| a, B | A"), ["a", "b"])

    def test_csat_validation(self):
        for rating in range(1, 6):
            self.assertEqual(importer.parse_csat(str(rating)), rating)
            self.assertEqual(importer.parse_csat(f"{rating}.0"), rating)
        self.assertIsNone(importer.parse_csat("  "))
        for invalid in ("0", "6", "4.5"):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                importer.parse_csat(invalid)

    def test_empty_and_unrated_summary(self):
        self.assertEqual(importer.summary([]), {
            "tickets": 0, "rated": 0, "mean_csat": None, "by_tag": {},
        })
        self.assertEqual(importer.summary([{"csat": None, "tags": ["api"]}]), {
            "tickets": 1, "rated": 0, "mean_csat": None, "by_tag": {"api": 1},
        })

    def test_load_last_row_wins_and_summary(self):
        import os
        import tempfile

        contents = (
            '\ufeffid,account,created,tags,csat\n'
            'a,old,2026-03-05T14:02:00,"Old|old",5\n'
            'b,other,Mar 5 2026 14:02,"API, billing",1\n'
            'a,new,1772719320," API|api ",4.0\n'
            'c,unrated,2026-03-05T14:02:00,,N/A\n'
            'd,third,2026-03-05T14:02:00,billing,2\n'
        )
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "export.csv")
            with open(path, "w", encoding="utf-8", newline="") as fh:
                fh.write(contents)
            records = importer.load(path)

        by_id = {record["id"]: record for record in records}
        self.assertEqual(len(records), 4)
        self.assertEqual(by_id["a"], {
            "id": "a", "account": "new", "created": dt.datetime(2026, 3, 5, 14, 2),
            "tags": ["api"], "csat": 4,
        })
        self.assertEqual(importer.summary(records), {
            "tickets": 4, "rated": 3, "mean_csat": 2.33,
            "by_tag": {"api": 2, "billing": 2},
        })


if __name__ == "__main__":
    unittest.main()

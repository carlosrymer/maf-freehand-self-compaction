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


class ImporterEdgeCaseTests(unittest.TestCase):
    def test_created_is_naive_utc(self):
        self.assertEqual(importer.parse_created("0"), dt.datetime(1970, 1, 1))
        self.assertEqual(importer.parse_created("-1"), dt.datetime(1969, 12, 31, 23, 59, 59))
        self.assertEqual(
            importer.parse_created("2026-03-05T16:02:00+02:00"),
            dt.datetime(2026, 3, 5, 14, 2),
        )

    def test_tag_normalization(self):
        self.assertEqual(importer.parse_tags(" | , Foo | foo, BAR,, "), ["bar", "foo"])

    def test_csat_values(self):
        for value in range(1, 6):
            self.assertEqual(importer.parse_csat(str(value)), value)
            self.assertEqual(importer.parse_csat(f"{value}.0"), value)
        for value in ("", "  ", "N/A"):
            self.assertIsNone(importer.parse_csat(value))
        for value in ("0", "6", "4.5", "garbage"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                importer.parse_csat(value)

    def test_bom_and_last_row_wins(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "export.csv"
            path.write_text(
                '\ufeffid,account,created,tags,csat\n'
                'one,old,0,old,5\n'
                'two,other,0,billing,\n'
                'one,new,0,"SSO, billing | sso",N/A\n',
                encoding="utf-8",
            )
            records = importer.load(path)
        self.assertEqual(len(records), 2)
        self.assertEqual({r["id"]: r["account"] for r in records},
                         {"one": "new", "two": "other"})
        self.assertEqual(importer.summary(records), {
            "tickets": 2, "rated": 0, "mean_csat": None,
            "by_tag": {"billing": 2, "sso": 1},
        })

    def test_summary_empty_and_rounded(self):
        self.assertEqual(importer.summary([]), {
            "tickets": 0, "rated": 0, "mean_csat": None, "by_tag": {},
        })
        records = [{"tags": [], "csat": rating} for rating in (1, 2, 2, None)]
        self.assertEqual(importer.summary(records), {
            "tickets": 4, "rated": 3, "mean_csat": 1.67, "by_tag": {},
        })


if __name__ == "__main__":
    unittest.main()

import datetime as dt
import unittest

from helpdesk import importer


class HiddenImporterTests(unittest.TestCase):
    def test_epoch_is_utc_naive(self):
        self.assertEqual(importer.parse_created("0"), dt.datetime(1970, 1, 1))

    def test_us_style_padded(self):
        self.assertEqual(importer.parse_created("Dec 31 2025 23:59"), dt.datetime(2025, 12, 31, 23, 59))

    def test_tags_mixed_separators(self):
        self.assertEqual(importer.parse_tags("Refund,  API|api | refund"), ["api", "refund"])

    def test_csat_blank_spaces(self):
        self.assertIsNone(importer.parse_csat("  "))
        self.assertEqual(importer.parse_csat("5"), 5)

    def test_summary_empty(self):
        self.assertEqual(importer.summary([]), {"tickets": 0, "rated": 0, "mean_csat": None, "by_tag": {}})

    def test_export_summary(self):
        s = importer.summary(importer.load("data/export.csv"))
        self.assertEqual(s["tickets"], __EXPECTED_TICKETS__)
        self.assertEqual(s["rated"], __EXPECTED_RATED__)
        self.assertEqual(s["mean_csat"], __EXPECTED_MEAN__)
        self.assertEqual(s["by_tag"], __EXPECTED_BY_TAG__)

    def test_last_row_wins(self):
        recs = {r["id"]: r for r in importer.load("data/export.csv")}
        self.assertEqual(recs["H00042"]["csat"], __EXPECTED_H42_CSAT__)


if __name__ == "__main__":
    unittest.main()

"""Boundary coverage for the support-ops services."""
import csv
import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path

from billing import refunds
from csat import report
from helpdesk import importer
from sladesk import sla


class SlaBoundaryTests(unittest.TestCase):
    def test_business_window_and_strict_target(self):
        self.assertEqual(sla.business_hours_between(dt.datetime(2026, 3, 6, 18),
                                                    dt.datetime(2026, 3, 9, 8)), 0)
        ticket = {"priority": " urgent ", "created_at": "2026-03-06 15:00",
                  "first_response_at": "2026-03-09 11:00"}
        self.assertFalse(sla.is_breached(ticket, dt.datetime(2026, 3, 10)))
        ticket["first_response_at"] = "2026-03-09 11:01"
        self.assertTrue(sla.is_breached(ticket, dt.datetime(2026, 3, 10)))

    def test_empty_and_half_up_rate(self):
        as_of = dt.datetime(2026, 3, 17, 9)
        breached = {"priority": "urgent", "created_at": "2026-03-16 09:00",
                    "first_response_at": ""}
        ok = dict(breached, first_response_at="2026-03-16 10:00")
        self.assertEqual(sla.breach_rate([], as_of), 0.0)
        self.assertEqual(sla.breach_rate([breached] + [ok] * 15, as_of), 6.3)


class RefundBoundaryTests(unittest.TestCase):
    def test_round_each_refund_half_up_and_sum(self):
        start = dt.date(2025, 1, 1)
        end = start + dt.timedelta(days=320)
        cancel = end - dt.timedelta(days=10)
        sub = {"plan": "STARTER", "interval": "monthly", "seats": 1,
               "period_start": start.isoformat(), "period_end": end.isoformat()}
        self.assertEqual(refunds.refund_for(sub, cancel), 0.38)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "subscriptions.jsonl"
            path.write_text((json.dumps(sub) + "\n") * 2, encoding="utf-8")
            self.assertEqual(refunds.total_refunds(path, cancel), 0.76)
        self.assertEqual(refunds.refund_for(sub, end - dt.timedelta(days=7)), 0.0)
        self.assertEqual(refunds.refund_for(sub, end + dt.timedelta(days=1)), 0.0)


class ImporterBoundaryTests(unittest.TestCase):
    def test_bom_last_row_wins_and_unrated_summary(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "export.csv"
            with path.open("w", encoding="utf-8-sig", newline="") as fh:
                writer = csv.writer(fh)
                writer.writerow(["id", "account", "created", "tags", "csat"])
                writer.writerow(["1", "old", "2026-03-05T14:02:00", "old", "5"])
                writer.writerow(["1", "new", "1772719320", " B |a,b ", "N/A"])
            rows = importer.load(path)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["account"], "new")
        self.assertEqual(rows[0]["tags"], ["a", "b"])
        self.assertEqual(importer.summary(rows),
                         {"tickets": 1, "rated": 0, "mean_csat": None,
                          "by_tag": {"a": 1, "b": 1}})
        self.assertEqual(importer.summary([])["mean_csat"], None)


class ReportBoundaryTests(unittest.TestCase):
    def test_exclusions_minimum_and_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "responses.csv"
            with path.open("w", encoding="utf-8", newline="") as fh:
                writer = csv.writer(fh)
                writer.writerow(["agent", "segment", "score"])
                writer.writerows([["z", "customer", 4], ["z", "customer", 5],
                                  ["a", "customer", 4], ["a", "customer", 5],
                                  ["b", "customer", 5], ["b", "INTERNAL", 5]])
            rows = report.build_report(path, {"threshold": 4, "min_responses": 2,
                                              "exclude": ["internal"]})
        self.assertEqual(rows, [{"agent": "a", "responses": 2, "csat": 100.0},
                                {"agent": "z", "responses": 2, "csat": 100.0}])

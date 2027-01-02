"""Exercise evidence reads without opening a database or calling a bank."""

import json
from contextlib import contextmanager
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from korenet_infrastructure.persistence.rail_evidence_store import RailEvidenceSqlStore
from korenet_infrastructure.persistence.sql_database import KoreNetSqlDatabase


class TestRailMonitoringMetricReadback(TestCase):
    def test_volatile_read_filters_orders_and_copies(self):
        db = object.__new__(KoreNetSqlDatabase)
        db._sql_available = False
        db._mem = SimpleNamespace(
            monitoring_metrics=[
                {
                    "metric_id": "old",
                    "recorded_at": "2026-01-01",
                    "metric_type": "rail",
                },
                {
                    "metric_id": "other",
                    "recorded_at": "2026-01-03",
                    "metric_type": "other",
                },
                {
                    "metric_id": "new",
                    "recorded_at": "2026-01-02",
                    "metric_type": "rail",
                    "evidence": {"bankBic": "TESTXX99"},
                },
            ]
        )
        rows = db.get_monitoring_metrics(metric_type="rail", limit=1)
        self.assertEqual([row["metric_id"] for row in rows], ["new"])
        rows[0]["evidence"]["bankBic"] = "CHANGED"
        self.assertEqual(
            db._mem.monitoring_metrics[2]["evidence"]["bankBic"], "TESTXX99"
        )
        self.assertEqual(db.get_monitoring_metrics(limit=0), [])
        with self.assertRaises(ValueError):
            db.get_monitoring_metrics(limit=-1)

    def test_sql_read_uses_parameters_and_does_not_invent_evidence(self):
        db = object.__new__(KoreNetSqlDatabase)
        db._sql_available = True
        payload = json.dumps({"evidence": {"bankBic": "TESTXX99"}})
        cursor = SimpleNamespace(
            description=[("metric_id",), ("metric_type",), ("data",)],
            fetchall=lambda: [("m1", "rail", payload), ("m2", "rail", "invalid json")],
        )

        @contextmanager
        def connect():
            yield SimpleNamespace(cursor=lambda: cursor)

        db._connect = connect
        calls = []
        db._exec = lambda cur, query, params: calls.append((query, params))
        rows = db.get_monitoring_metrics(metric_type="rail", limit=2)
        self.assertEqual(calls[0][1], ("rail", 2))
        self.assertIn("WHERE metric_type = %s", calls[0][0])
        self.assertEqual(rows[0]["data"], payload)
        self.assertEqual(rows[0]["evidence"]["bankBic"], "TESTXX99")
        self.assertNotIn("evidence", rows[1])

    def test_compatibility_store_uses_canonical_constructor(self):
        with patch.object(KoreNetSqlDatabase, "__init__", return_value=None) as init:
            RailEvidenceSqlStore(schema="monitoring")
        init.assert_called_once_with(connection_string="", database="monitoring")

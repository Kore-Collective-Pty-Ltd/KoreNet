"""Persistence boundary tests for production unified-settlement wiring."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from unified_settlement import korenet_wiring


class PersistenceWiringTests(unittest.TestCase):
    def test_sql_ledger_requires_canonical_sql_connection(self):
        with mock.patch.object(
            korenet_wiring, "_sql_connection_string", return_value=""
        ):
            with self.assertRaises(
                korenet_wiring.UnifiedSettlementPersistenceUnavailable
            ):
                korenet_wiring.SqlKoreLedger()

    def test_build_engine_never_falls_back_to_memory_ledger(self):
        with mock.patch.object(
            korenet_wiring, "_sql_connection_string", return_value=""
        ):
            with self.assertRaises(
                korenet_wiring.UnifiedSettlementPersistenceUnavailable
            ):
                korenet_wiring.build_engine()

    def test_unarmed_bank_route_has_no_internal_fallback(self):
        with (
            mock.patch.object(
                korenet_wiring, "SqlKoreLedger", return_value=mock.Mock()
            ),
            mock.patch.object(
                korenet_wiring, "SqlIdempotencyStore", return_value=mock.Mock()
            ),
            mock.patch.object(
                korenet_wiring.TrueLayerPayoutGateway, "enabled", return_value=False
            ),
            mock.patch.object(
                korenet_wiring.RailDispatcherBankGateway, "enabled", return_value=False
            ),
            mock.patch.object(
                korenet_wiring.KoreChainDLTGateway, "enabled", return_value=False
            ),
        ):
            engine, gateway = korenet_wiring.build_engine()
        self.assertIsNone(gateway)
        self.assertIsNone(engine.bank_gateway)
        self.assertTrue(engine.require_authenticated_bank_evidence)

    def test_unconfigured_state_store_is_not_durable_and_fails_closed(self):
        with mock.patch.object(
            korenet_wiring, "_sql_connection_string", return_value=""
        ):
            store = korenet_wiring.SqlSettlementStore()
        self.assertFalse(store.configured)
        self.assertFalse(store.durable)
        with self.assertRaises(korenet_wiring.UnifiedSettlementPersistenceUnavailable):
            store.save(object())
        with self.assertRaises(korenet_wiring.UnifiedSettlementPersistenceUnavailable):
            store.load(mock.Mock(instructions={}), "payment-1")

    def test_canonical_schema_uses_mssql_settlement_tables(self):
        self.assertIn(
            "settlement.unified_settlement_ledger", korenet_wiring.SqlKoreLedger._SCHEMA
        )
        self.assertIn(
            "settlement.unified_settlement_state",
            korenet_wiring.SqlSettlementStore._SCHEMA,
        )
        self.assertIn(
            "settlement.unified_settlement_idempotency",
            korenet_wiring.SqlIdempotencyStore._SCHEMA,
        )
        self.assertIn("SERIALIZABLE", korenet_wiring.SqlIdempotencyStore.__doc__)
        self.assertNotIn("JSONB", korenet_wiring.SqlKoreLedger._SCHEMA)
        self.assertNotIn("TIMESTAMPTZ", korenet_wiring.SqlSettlementStore._SCHEMA)

    def test_build_engine_wires_durable_idempotency_and_error_channels(self):
        ledger = mock.Mock()
        idempotency = mock.Mock()
        with (
            mock.patch.object(korenet_wiring, "SqlKoreLedger", return_value=ledger),
            mock.patch.object(
                korenet_wiring, "SqlIdempotencyStore", return_value=idempotency
            ) as idem_cls,
        ):
            engine, _gateway = korenet_wiring.build_engine()
        idem_cls.assert_called_once_with()
        self.assertIs(engine.idempotency, idempotency)
        self.assertIs(
            engine.error_router._event_bus, korenet_wiring.service_bus_error_publisher
        )
        self.assertIs(engine.error_router._teams, korenet_wiring.teams_error_publisher)


class CoreLedgerDispatchSafetyTests(unittest.TestCase):
    def _connector(self, gateway):
        connector = object.__new__(korenet_wiring.CoreLedgerBankConnector)
        connector.ledger = None
        connector.gateway = gateway
        connector._dsn = "fake-sql"
        connector._ok = True
        return connector

    def test_unknown_dispatch_outcome_is_terminal_for_automation(self):
        class RaisingGateway:
            source = "TEST_RAIL"

            def __init__(self):
                self.calls = 0

            def submit(self, candidate, instruction):
                self.calls += 1
                raise RuntimeError("network timeout after submit")

        gateway = RaisingGateway()
        connector = self._connector(gateway)
        instruction = mock.Mock(payment_id="payment-unknown", uetr="uetr-1")
        instruction.transaction = None
        candidate = mock.Mock()
        candidate.__dict__ = {"route_type": "SEPA", "eligible": True}
        completions = []

        with (
            mock.patch.object(
                connector,
                "_settled_bank_instructions",
                return_value=[(instruction, candidate)],
            ),
            mock.patch.object(connector, "_existing_dispatch", return_value=None),
            mock.patch.object(connector, "_insert_intent", return_value=True),
            mock.patch.object(connector, "_complete_dispatch") as complete,
        ):
            complete.side_effect = lambda *args: completions.append(args)
            report = connector.sync()

        self.assertEqual(gateway.calls, 1)
        self.assertEqual(report["unknown"], 1)
        self.assertEqual(completions[0][3], "UNKNOWN_OUTCOME")
        self.assertEqual(
            completions[0][4]["resolution"], "AUTHORITATIVE_INQUIRY_REQUIRED"
        )

    def test_existing_unknown_outcome_is_never_resubmitted_even_with_retry(self):
        class CountingGateway:
            source = "TEST_RAIL"

            def __init__(self):
                self.calls = 0

            def submit(self, candidate, instruction):
                self.calls += 1
                return {"accepted": True}

        gateway = CountingGateway()
        connector = self._connector(gateway)
        instruction = mock.Mock(payment_id="payment-unknown", uetr="uetr-1")
        candidate = mock.Mock()
        candidate.__dict__ = {"route_type": "SEPA", "eligible": True}
        existing = {"payment_id": "payment-unknown", "status": "UNKNOWN_OUTCOME"}

        with (
            mock.patch.object(
                connector,
                "_settled_bank_instructions",
                return_value=[(instruction, candidate)],
            ),
            mock.patch.object(connector, "_existing_dispatch", return_value=existing),
        ):
            report = connector.sync(retry_blocked=True)

        self.assertEqual(gateway.calls, 0)
        self.assertEqual(report["skipped"], 1)
        self.assertEqual(report["unknown"], 1)
        self.assertEqual(report["dispatched"], 0)

    def test_legacy_dispatch_skips_bank_confirmed_record(self):
        import json

        connector = self._connector(None)
        conn = mock.MagicMock()
        cursor = conn.cursor.return_value.__enter__.return_value
        cursor.fetchall.return_value = [
            (
                json.dumps(
                    {
                        "state": "SETTLED",
                        "external_refs": "bank-confirmed-reference",
                        "route": {"route_type": "SWIFT", "eligible": True},
                        "instruction": {"payment_id": "payment-already-credited"},
                    }
                ),
            )
        ]
        with mock.patch.object(connector, "_connect", return_value=conn):
            self.assertEqual(connector._settled_bank_instructions(), [])

    def test_dispatch_schema_is_canonical_sql_and_one_shot(self):
        schema = korenet_wiring.CoreLedgerBankConnector._SCHEMA
        self.assertIn("settlement.coreledger_bank_dispatches", schema)
        self.assertIn("CREATE UNIQUE INDEX UX_clbd_payment", schema)
        self.assertNotIn("public.coreledger_bank_dispatches", schema)

    def test_active_wiring_has_no_psycopg_dependency(self):
        import inspect

        source = inspect.getsource(korenet_wiring)
        self.assertNotIn("import psyco" + "pg2", source)
        self.assertNotIn("class PostgresKoreLedger", source)
        self.assertNotIn("class PostgresSettlementStore", source)


if __name__ == "__main__":
    unittest.main()

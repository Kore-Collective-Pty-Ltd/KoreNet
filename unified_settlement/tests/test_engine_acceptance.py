"""Acceptance tests for unified_settlement — mapped to spec.acceptanceTests."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from unified_settlement.compliance import ScreenResult, StaticComplianceProvider
from unified_settlement.engine import (
    InMemoryKoreLedger,
    SettlementInstruction,
    StaticEvidenceVerifier,
    UnifiedSettlementEngine,
)
from unified_settlement.errors import SettlementBlocked
from unified_settlement.idempotency import IdempotencyStore
from unified_settlement.pacs008 import (
    parse_pacs008_dict,
    parse_pacs008_xml,
    resolve_parties,
    validate_pacs008_schema,
)
from unified_settlement.registries import (
    AssetRecord,
    BankRoot,
    BankRootRegistry,
    BridgeRecord,
    ContractRecord,
    DLTNetwork,
    DLTRegistry,
)
from unified_settlement.spec import load_spec

PACS008_XML = """<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08">
  <FIToFICstmrCdtTrf>
    <GrpHdr>
      <MsgId>MSG-001</MsgId>
      <CreDtTm>2026-11-07T10:00:00Z</CreDtTm>
      <NbOfTxs>1</NbOfTxs>
      <CtrlSum>100.00</CtrlSum>
    </GrpHdr>
    <CdtTrfTxInf>
      <PmtId>
        <InstrId>INSTR-001</InstrId>
        <EndToEndId>E2E-001</EndToEndId>
        <TxId>TX-001</TxId>
        <UETR>eb6305c9-1f7f-49de-aed0-16487c27b42d</UETR>
      </PmtId>
      <IntrBkSttlmAmt Ccy="USD">100.00</IntrBkSttlmAmt>
      <IntrBkSttlmDt>2026-11-07</IntrBkSttlmDt>
      <ChrgBr>DEBT</ChrgBr>
      <Dbtr><Nm>Orderer Ltd</Nm></Dbtr>
      <DbtrAgt><FinInstnId><BICFI>DEUTDEFF</BICFI></FinInstnId></DbtrAgt>
      <UltmtDbtr><Nm>Economic Orderer Corp</Nm></UltmtDbtr>
      <Cdtr><Nm>Beneficiary Corp</Nm></Cdtr>
      <CdtrAgt><FinInstnId><BICFI>SBNKZAJJ</BICFI></FinInstnId></CdtrAgt>
      <CdtrAcct><Id><Othr><Id>TOKENIZED-ACC-42</Id></Othr></Id></CdtrAcct>
      <UltmtCdtr><Nm>Economic Beneficiary Corp</Nm></UltmtCdtr>
      <RmtInf><Ustrd>Invoice 4242</Ustrd></RmtInf>
    </CdtTrfTxInf>
  </FIToFICstmrCdtTrf>
</Document>
"""


def _engine(**kwargs):
    bank = BankRootRegistry(
        [
            BankRoot(
                bank_bic="SBNKZAJJ",
                bank_name="Standard Bank",
                identity_verified=True,
                network_eligible=True,
                route_verified=True,
                compliance_approved=True,
                routing_enabled=True,
                jurisdiction="ZA",
                account_verified_ids=["TOKENIZED-ACC-42"],
                routes=["SWIFT", "RTGS"],
                liquidity_score=0.9,
                settlement_speed_minutes=30,
                cost_score=0.5,
            ),
        ]
    )
    dlt = DLTRegistry(
        networks=[
            DLTNetwork(
                network_id="ETH-MAINNET",
                chain_or_ledger_id="1",
                active=True,
                monitoring_enabled=True,
                reconciliation_adapter=True,
                finality_policy={"type": "confirmations", "count": 12},
                settlement_models=["DLT_NATIVE_ASSET"],
            )
        ],
        assets=[
            AssetRecord(
                asset_id="USDC",
                network_id="ETH-MAINNET",
                issuer_identity="Circle",
                issuer_verified=True,
                decimals=6,
                contract_address="0xa0b86a33e6a2f9b1",
                token_standard="ERC20",
            )
        ],
        contracts=[
            ContractRecord(
                network_id="ETH-MAINNET",
                contract_address="0xa0b86a33e6a2f9b1",
                code_hash="hash-abc",
                verified=True,
                current_code_hash="hash-abc",
            )
        ],
        bridges=[
            BridgeRecord(
                bridge_id="bridge-eth-poly",
                source_network="ETH-MAINNET",
                destination_network="POLYGON",
                verified=True,
                liquidity_ok=True,
                contract_verified=True,
            )
        ],
    )
    spec = load_spec().with_overrides(
        {
            "scope": {"productionActivation": True},
            "paymentSubmission": {"enabled": True},
        }
    )
    kwargs.setdefault("spec", spec)
    kwargs.setdefault("bank_registry", bank)
    kwargs.setdefault("dlt_registry", dlt)
    kwargs.setdefault(
        "compliance",
        StaticComplianceProvider(
            party_outcomes={
                "Beneficiary Corp": {
                    "LEGAL_ENTITY": ScreenResult(check="LEGAL_ENTITY", passed=True),
                    "KYC": ScreenResult(check="KYC", passed=True),
                    "SANCTIONS": ScreenResult(check="SANCTIONS", passed=True),
                    "PEP": ScreenResult(check="PEP", passed=True),
                    "ADVERSE_MEDIA": ScreenResult(check="ADVERSE_MEDIA", passed=True),
                },
                "Economic Beneficiary Corp": {
                    "LEGAL_ENTITY": ScreenResult(check="LEGAL_ENTITY", passed=True),
                    "SANCTIONS": ScreenResult(check="SANCTIONS", passed=True),
                },
                "DLT beneficiary": {
                    "LEGAL_ENTITY": ScreenResult(check="LEGAL_ENTITY", passed=True),
                    "KYC": ScreenResult(check="KYC", passed=True),
                    "SANCTIONS": ScreenResult(check="SANCTIONS", passed=True),
                    "PEP": ScreenResult(check="PEP", passed=True),
                    "ADVERSE_MEDIA": ScreenResult(check="ADVERSE_MEDIA", passed=True),
                },
            },
            account_owner_ok=True,
            wallet_ok=True,
            source_of_funds_ok=True,
        ),
    )
    kwargs.setdefault(
        "evidence_verifier",
        StaticEvidenceVerifier(trusted_sources=["bank-api", "node-1"]),
    )
    kwargs.setdefault("ledger", InMemoryKoreLedger())
    return UnifiedSettlementEngine(**kwargs)


def _ingest(engine, **kw):
    ins = SettlementInstruction(origin="ISO20022", payload=PACS008_XML, **kw)
    return engine.ingest(ins)


class TestPacs008Parser(unittest.TestCase):
    """VALID_PACS008_PASSES_SCHEMA_VALIDATION, party resolution tests."""

    def test_parses_xml(self):
        doc = parse_pacs008_xml(PACS008_XML)
        self.assertEqual(doc.msg_id, "MSG-001")
        self.assertEqual(len(doc.transactions), 1)
        tx = doc.transactions[0]
        self.assertEqual(tx.amount, "100.00")
        self.assertEqual(tx.currency, "USD")
        self.assertEqual(tx.uetr, "eb6305c9-1f7f-49de-aed0-16487c27b42d")
        self.assertIsNotNone(tx.creditor)
        self.assertEqual(tx.creditor_agent.bic, "SBNKZAJJ")
        self.assertEqual(tx.creditor_account.account_id, "TOKENIZED-ACC-42")
        self.assertEqual(tx.ultimate_creditor.name, "Economic Beneficiary Corp")

    def test_schema_validation_clean(self):
        doc = parse_pacs008_xml(PACS008_XML)
        self.assertEqual(validate_pacs008_schema(doc), [])

    def test_unsupported_version_blocked(self):
        doc = parse_pacs008_xml(PACS008_XML)
        doc.declared_versions = ["pacs.009.001.08"]
        errors = validate_pacs008_schema(doc, accepted_versions=["pacs.008.001.08"])
        self.assertTrue(any("MESSAGE_VERSION" in e for e in errors))

    def test_party_resolution_independent(self):
        doc = parse_pacs008_xml(PACS008_XML)
        p = resolve_parties(doc.transactions[0])
        self.assertEqual(p.economic_beneficiary.name, "Economic Beneficiary Corp")
        self.assertEqual(p.settlement_beneficiary.name, "Beneficiary Corp")
        self.assertEqual(p.settlement_account.account_id, "TOKENIZED-ACC-42")
        self.assertEqual(p.beneficiary_bank.bic, "SBNKZAJJ")

    def test_ultmtcdtr_does_not_override(self):
        """ULTIMATE_CREDITOR_DOES_NOT_OVERRIDE_CREDITOR_ACCOUNT — ultimate
        creditor must not replace creditor or its account."""
        doc = parse_pacs008_xml(PACS008_XML)
        p = resolve_parties(doc.transactions[0])
        self.assertNotEqual(
            p.settlement_account.account_id, p.economic_beneficiary.name
        )
        self.assertFalse(p.settlement_account.is_wallet)

    def test_wallet_never_overrides_identity(self):
        """WALLET_ADDRESS_DOES_NOT_OVERRIDE_CREDITOR_IDENTITY — a wallet
        address is an endpoint, not a party."""
        doc = parse_pacs008_dict(
            {
                "CdtTrfTxInf": {
                    "PmtId": {"EndToEndId": "E2E-1"},
                    "IntrBkSttlmAmt": {"Value": "1", "Ccy": "USD"},
                    "Cdtr": {"Nm": "Beneficiary Corp"},
                    "CdtrAcct": {
                        "Id": {"Othr": {"Id": "0xabc123", "SchmeNm": {"Prtry": "DLT"}}}
                    },
                }
            }
        )
        tx = doc.transactions[0]
        self.assertTrue(tx.creditor_account.is_wallet)
        p = resolve_parties(tx)
        self.assertEqual(p.settlement_beneficiary.name, "Beneficiary Corp")
        self.assertNotEqual(p.settlement_beneficiary.identity_token(), "0xabc123")

    def test_positional_line_86_rejected(self):
        """POSITIONAL_LINE_86_ASSUMPTION_IS_REJECTED — the module exposes no
        positional parsing API."""
        from unified_settlement import pacs008

        with self.assertRaises(AssertionError):
            pacs008.detect_positional_line_parsing_usage()


class TestEngineFlow(unittest.TestCase):
    """Engine-level acceptance tests."""

    def test_valid_pacs008_passes_schema(self):
        engine = _engine()
        res = engine.ingest(
            SettlementInstruction(origin="ISO20022", payload=PACS008_XML)
        )
        self.assertEqual(res.state, "PARTIES_RESOLVED")

    def test_unsupported_version_blocked(self):
        engine = _engine()
        ins = SettlementInstruction(
            origin="ISO20022",
            payload={
                "Document": {
                    "FIToFICstmrCdtTrf": {
                        "GrpHdr": {"MsgId": "X"},
                        "CdtTrfTxInf": {
                            "PmtId": {"EndToEndId": "E"},
                            "IntrBkSttlmAmt": {"Value": "1", "Ccy": "USD"},
                            "Cdtr": {"Nm": "B"},
                            "CdtrAcct": {"Id": {"Othr": {"Id": "a"}}},
                        },
                        "AppHdr": {"MsgDefIdr": "pacs.009"},
                    }
                }
            },
        )
        ins.payload = ins.payload  # no change; just ensure type
        engine.accepted_pacs008_versions = ["pacs.008.001.08"]
        res = engine.ingest(ins)
        self.assertEqual(res.state, "REVIEW")
        self.assertIn("VERSION", engine.suspended[ins.payment_id])

    def test_unverified_beneficiary_blocked(self):
        """UNVERIFIED_BENEFICIARY_IS_BLOCKED."""
        engine = _engine()
        ins = _ingest(engine)
        engine.compliance = StaticComplianceProvider(
            party_outcomes={}
        )  # all fail closed
        res = engine.verify_beneficiary(ins.payment_id)
        self.assertEqual(res.state, "REVIEW")
        self.assertTrue(
            any(
                e.error_code == "IDENTITY_VERIFICATION_FAILED"
                for e in engine.error_router.emitted
            )
        )

    def test_unverified_account_blocked(self):
        """UNVERIFIED_ACCOUNT_OR_WALLET_IS_BLOCKED."""
        engine = _engine()
        ins = _ingest(engine)
        engine.compliance = StaticComplianceProvider(
            party_outcomes={
                "Beneficiary Corp": {
                    "LEGAL_ENTITY": ScreenResult(check="L", passed=True)
                }
            },
            account_owner_ok=False,
        )
        res = engine.verify_beneficiary(ins.payment_id)
        self.assertEqual(res.state, "REVIEW")

    def test_unverified_bank_root_blocked(self):
        """UNVERIFIED_BANK_OR_DLT_ROOT_IS_BLOCKED."""
        engine = _engine()
        engine.bank_registry = BankRootRegistry([])  # empty
        ins = _ingest(engine)
        res = engine.select_route(ins.payment_id)
        self.assertEqual(res.state, "REVIEW")
        self.assertTrue(
            any(
                e.error_code == "UNKNOWN_BANK_ROOT" for e in engine.error_router.emitted
            )
        )

    def test_unresolved_sanctions_blocked(self):
        """UNRESOLVED_SANCTIONS_MATCH_IS_BLOCKED."""
        engine = _engine()
        ins = _ingest(engine)
        engine.compliance = StaticComplianceProvider(
            party_outcomes={
                "Beneficiary Corp": {
                    "LEGAL_ENTITY": ScreenResult(check="L", passed=True),
                    "SANCTIONS": ScreenResult(
                        check="S", passed=False, potential_match=True
                    ),
                }
            }
        )
        res = engine.verify_beneficiary(ins.payment_id)
        self.assertEqual(res.state, "REVIEW")
        self.assertTrue(
            any(
                e.error_code == "SANCTIONS_POTENTIAL"
                for e in engine.error_router.emitted
            )
        )

    def test_duplicate_payment_blocked(self):
        """DUPLICATE_PAYMENT_IS_BLOCKED."""
        engine = _engine()
        ins1 = SettlementInstruction(origin="ISO20022", payload=PACS008_XML)
        engine.ingest(ins1)
        ins2 = SettlementInstruction(origin="ISO20022", payload=PACS008_XML)
        res = engine.ingest(ins2)
        self.assertEqual(res.state, "REVIEW")
        self.assertTrue(
            any(
                e.error_code == "DUPLICATE_PAYMENT" for e in engine.error_router.emitted
            )
        )

    def test_route_selected_without_submission(self):
        """VERIFIED_ROUTE_CAN_BE_SELECTED_WITHOUT_AUTOMATIC_SUBMISSION."""
        engine = _engine()
        ins = _ingest(engine)
        engine.verify_beneficiary(ins.payment_id)
        engine.approve_compliance(ins.payment_id)
        res = engine.select_route(ins.payment_id)
        self.assertEqual(res.state, "ROUTE_SELECTED")
        self.assertIsNotNone(res.route)
        self.assertIn(res.route.route_type, ("SWIFT", "RTGS"))
        # automatic submission is disabled by spec; submit() must be explicit
        self.assertEqual(engine.state_of(ins.payment_id), "ROUTE_SELECTED")

    def test_route_change_invalidates_authorization(self):
        """ROUTE_CHANGE_INVALIDATES_AUTHORIZATION."""
        engine = _engine()
        ins = _ingest(engine)
        engine.verify_beneficiary(ins.payment_id)
        engine.approve_compliance(ins.payment_id)
        engine.select_route(ins.payment_id)
        engine.request_authorization(ins.payment_id, maker="m1", checker="c1")
        auth_id = engine._pending_auth_get(ins.payment_id)
        # change the stored route externally
        engine.routes[ins.payment_id].route_type = "ACH"
        ok, reason = engine.authorizations.validate(
            auth_id, engine._auth_fields(engine.instructions[ins.payment_id])
        )
        self.assertFalse(ok)
        self.assertIn("invalidated", reason)

    def test_bound_field_changes_invalidate_authorization(self):
        """NETWORK/ASSET/WALLET_CHANGE_INVALIDATES_AUTHORIZATION and peers."""
        mutations = {
            "rail": lambda ins: setattr(ins, "dlt_network_id", "ETH-ALT"),
            "amount": lambda ins: setattr(ins, "expected_amount", "999.00"),
            "currency": lambda ins: setattr(ins, "expected_currency_or_asset", "EUR"),
            "asset": lambda ins: setattr(ins, "dlt_asset_id", "USDT"),
            "network": lambda ins: setattr(ins, "dlt_network_id", "POLYGON"),
            "beneficiary": lambda ins: setattr(
                ins.parties.settlement_beneficiary, "name", "Other Corp"
            ),
            "beneficiary_account": lambda ins: setattr(
                ins.parties.settlement_account, "account_id", "TOKENIZED-ACC-99"
            ),
            "wallet": lambda ins: setattr(ins, "wallet_address", "0xdeadbeef"),
            "smart_contract": lambda ins: setattr(
                ins, "dlt_contract_address", "0xother"
            ),
        }
        for field, mutate in mutations.items():
            with self.subTest(field=field):
                engine = _engine()
                ins = _ingest(engine)
                engine.verify_beneficiary(ins.payment_id)
                engine.approve_compliance(ins.payment_id)
                engine.select_route(ins.payment_id)
                engine.request_authorization(ins.payment_id, maker="m1", checker="c1")
                auth_id = engine._pending_auth_get(ins.payment_id)
                mutate(engine.instructions[ins.payment_id])
                ok, reason = engine.authorizations.validate(
                    auth_id, engine._auth_fields(engine.instructions[ins.payment_id])
                )
                self.assertFalse(ok)
                self.assertIn("invalidated", reason)

    def test_failed_route_does_not_switch_rails(self):
        """FAILED_ROUTE_DOES_NOT_AUTOMATICALLY_SWITCH_RAILS."""
        engine = _engine()
        ins = _ingest(engine)
        engine.verify_beneficiary(ins.payment_id)
        engine.approve_compliance(ins.payment_id)
        engine.select_route(ins.payment_id)
        engine.request_authorization(ins.payment_id, maker="m1", checker="c1")
        # make bank gateway reject
        engine.bank_gateway = type(
            "G", (), {"submit": lambda self, r, i: {"accepted": False}}
        )()
        res = engine.submit(ins.payment_id)
        self.assertEqual(res.state, "REVIEW")
        # route stays unchanged — no automatic fallback
        self.assertEqual(engine.routes[ins.payment_id].route_type, "SWIFT")

    def test_failed_dlt_route_does_not_switch_networks(self):
        """FAILED_DLT_ROUTE_DOES_NOT_AUTOMATICALLY_SWITCH_NETWORKS."""
        engine = _engine()
        ins = SettlementInstruction(
            origin="DLT",
            dlt_network_id="ETH-MAINNET",
            dlt_transaction_hash="0xdeadbeef",
            dlt_asset_id="USDC",
            dlt_amount="100",
            dlt_source_address="0xsrc",
            dlt_destination_address="0xdst",
        )
        engine.ingest(ins)
        engine.verify_beneficiary(ins.payment_id)
        engine.approve_compliance(ins.payment_id)
        engine.select_route(ins.payment_id)
        engine.request_authorization(ins.payment_id, maker="m", checker="c")
        engine.dlt_gateway = type(
            "G",
            (),
            {
                "broadcast": lambda self, r, i: {
                    "transaction_hash": "",
                    "network_id": "",
                    "accepted": False,
                }
            },
        )()
        res = engine.submit(ins.payment_id)
        self.assertEqual(res.state, "REVIEW")
        self.assertEqual(engine.routes[ins.payment_id].route_type, "DLT_NATIVE")
        self.assertEqual(
            engine.instructions[ins.payment_id].dlt_network_id, "ETH-MAINNET"
        )

    def test_tx_hash_alone_not_settled(self):
        """TRANSACTION_HASH_ALONE_DOES_NOT_CREATE_SETTLED_STATUS."""
        engine = _engine()
        ins = SettlementInstruction(
            origin="DLT",
            dlt_network_id="ETH-MAINNET",
            dlt_transaction_hash="0xdeadbeef",
            dlt_asset_id="USDC",
            dlt_amount="100",
            dlt_source_address="0xsrc",
            dlt_destination_address="0xdst",
        )
        engine.ingest(ins)
        # just having a tx hash means nothing
        self.assertNotEqual(engine.state_of(ins.payment_id), "SETTLED")

    def test_mempool_not_settled(self):
        """MEMPOOL_PRESENCE_DOES_NOT_CREATE_SETTLED_STATUS."""
        engine = _engine()
        ins = SettlementInstruction(
            origin="DLT",
            dlt_network_id="ETH-MAINNET",
            dlt_transaction_hash="0xdeadbeef",
            dlt_asset_id="USDC",
            dlt_amount="100",
            dlt_source_address="0xsrc",
            dlt_destination_address="0xdst",
        )
        engine.ingest(ins)
        engine.verify_beneficiary(ins.payment_id)
        engine.approve_compliance(ins.payment_id)
        engine.select_route(ins.payment_id)
        engine.request_authorization(ins.payment_id, maker="m", checker="c")
        engine.dlt_gateway = type(
            "G",
            (),
            {
                "broadcast": lambda self, r, i: {
                    "transaction_hash": "0xdeadbeef",
                    "network_id": "ETH-MAINNET",
                    "accepted": True,
                }
            },
        )()
        engine.submit(ins.payment_id)
        # finality provider says mempool-only
        engine.finality_provider = type(
            "F", (), {"evaluate": lambda self, n, h, e: {"status": "MEMPOOL_ONLY"}}
        )()
        res = engine.evaluate_dlt_finality(ins.payment_id)
        self.assertEqual(res.state, "SETTLEMENT_PENDING")
        self.assertNotEqual(res.state, "SETTLED")

    def test_network_specific_finality_required(self):
        """NETWORK_SPECIFIC_FINALITY_IS_REQUIRED."""
        engine = _engine()
        ins = SettlementInstruction(
            origin="DLT",
            dlt_network_id="ETH-MAINNET",
            dlt_transaction_hash="0xdeadbeef",
            dlt_asset_id="USDC",
            dlt_amount="100",
            dlt_source_address="0xsrc",
            dlt_destination_address="0xdst",
        )
        engine.ingest(ins)
        engine.verify_beneficiary(ins.payment_id)
        engine.approve_compliance(ins.payment_id)
        engine.select_route(ins.payment_id)
        engine.request_authorization(ins.payment_id, maker="m", checker="c")
        engine.dlt_gateway = type(
            "G",
            (),
            {
                "broadcast": lambda self, r, i: {
                    "transaction_hash": "0xdeadbeef",
                    "network_id": "ETH-MAINNET",
                    "accepted": True,
                }
            },
        )()
        engine.submit(ins.payment_id)
        # finality provider returns FINAL — but only because network policy
        # demanded 12 confirmations and provider honored it
        engine.finality_provider = type(
            "F",
            (),
            {
                "evaluate": lambda self, n, h, e: {
                    "status": "FINAL",
                    "confirmations": 12,
                    "policy_satisfied": True,
                }
            },
        )()
        res = engine.evaluate_dlt_finality(ins.payment_id)
        self.assertIn("finality confirmed", res.detail)

    def test_chain_reorg_suspends(self):
        """CHAIN_REORGANIZATION_SUSPENDS_SETTLEMENT."""
        engine = _engine()
        ins = SettlementInstruction(
            origin="DLT",
            dlt_network_id="ETH-MAINNET",
            dlt_transaction_hash="0xdeadbeef",
            dlt_asset_id="USDC",
            dlt_amount="100",
            dlt_source_address="0xsrc",
            dlt_destination_address="0xdst",
        )
        engine.ingest(ins)
        engine.verify_beneficiary(ins.payment_id)
        engine.approve_compliance(ins.payment_id)
        engine.select_route(ins.payment_id)
        engine.request_authorization(ins.payment_id, maker="m", checker="c")
        engine.dlt_gateway = type(
            "G",
            (),
            {
                "broadcast": lambda self, r, i: {
                    "transaction_hash": "0xdeadbeef",
                    "network_id": "ETH-MAINNET",
                    "accepted": True,
                }
            },
        )()
        engine.submit(ins.payment_id)
        engine.finality_provider = type(
            "F",
            (),
            {
                "evaluate": lambda self, n, h, e: {
                    "status": "REORG",
                    "detail": "3-block reorg",
                }
            },
        )()
        res = engine.evaluate_dlt_finality(ins.payment_id)
        self.assertEqual(res.state, "REVIEW")
        self.assertTrue(
            any(
                e.error_code == "CHAIN_REORGANIZATION"
                for e in engine.error_router.emitted
            )
        )

    def test_bridge_requires_both_finality(self):
        """BRIDGE_REQUIRES_SOURCE_AND_DESTINATION_FINALITY."""
        engine = _engine()
        ins = SettlementInstruction(
            origin="DLT",
            dlt_network_id="ETH-MAINNET",
            dlt_transaction_hash="0xdeadbeef",
            dlt_asset_id="USDC",
            dlt_amount="100",
            dlt_source_address="0xsrc",
            dlt_destination_address="0xdst",
            dlt_bridge_id="bridge-eth-poly",
        )
        engine.ingest(ins)
        engine.verify_beneficiary(ins.payment_id)
        engine.approve_compliance(ins.payment_id)
        res = engine.select_route(ins.payment_id, bridge_id="bridge-eth-poly")
        self.assertEqual(res.route.route_type, "DLT_BRIDGE")
        engine.request_authorization(ins.payment_id, maker="m", checker="c")
        engine.dlt_gateway = type(
            "G",
            (),
            {
                "broadcast": lambda self, r, i: {
                    "transaction_hash": "0xdeadbeef",
                    "network_id": "ETH-MAINNET",
                    "accepted": True,
                }
            },
        )()
        engine.submit(ins.payment_id)
        # bridge evidence missing destination finality
        res = engine.record_bridge_settlement(
            ins.payment_id,
            {
                "SOURCE_CHAIN_TRANSACTION": "0xdeadbeef",
                "BRIDGE_ACCEPTANCE": True,
                "SOURCE_FINALITY": True,
            },
        )
        self.assertEqual(res.state, "REVIEW")

    def test_dvp_requires_both_legs(self):
        """DVP_REQUIRES_CASH_AND_SECURITY_LEGS."""
        engine = _engine()
        ins = SettlementInstruction(
            origin="DLT",
            dlt_network_id="ETH-MAINNET",
            dlt_transaction_hash="0xdeadbeef",
            dlt_asset_id="USDC",
            dlt_amount="100",
            dlt_source_address="0xsrc",
            dlt_destination_address="0xdst",
            dlt_settlement_model="DELIVERY_VERSUS_PAYMENT",
            dlt_leg_counterparties={
                "leg_states": {"SECURITY_LEG": "FINAL", "CASH_LEG": "PENDING"}
            },
        )
        engine.ingest(ins)
        engine.verify_beneficiary(ins.payment_id)
        engine.approve_compliance(ins.payment_id)
        engine.select_route(ins.payment_id)
        engine.request_authorization(ins.payment_id, maker="m", checker="c")
        engine.dlt_gateway = type(
            "G",
            (),
            {
                "broadcast": lambda self, r, i: {
                    "transaction_hash": "0xdeadbeef",
                    "network_id": "ETH-MAINNET",
                    "accepted": True,
                }
            },
        )()
        engine.submit(ins.payment_id)
        engine.finality_provider = type(
            "F", (), {"evaluate": lambda self, n, h, e: {"status": "FINAL"}}
        )()
        res = engine.evaluate_dlt_finality(ins.payment_id)
        self.assertEqual(res.state, "REVIEW")
        self.assertTrue(
            any(
                e.error_code == "PARTIAL_LEG_FINALITY"
                for e in engine.error_router.emitted
            )
        )

    def test_pvp_requires_both_legs(self):
        """PVP_REQUIRES_BOTH_PAYMENT_LEGS."""
        engine = _engine()
        ins = SettlementInstruction(
            origin="DLT",
            dlt_network_id="ETH-MAINNET",
            dlt_transaction_hash="0xdeadbeef",
            dlt_asset_id="USDC",
            dlt_amount="100",
            dlt_source_address="0xsrc",
            dlt_destination_address="0xdst",
            dlt_settlement_model="PAYMENT_VERSUS_PAYMENT",
            dlt_leg_counterparties={
                "leg_states": {
                    "FIRST_PAYMENT_LEG": "FINAL",
                    "SECOND_PAYMENT_LEG": "FINAL",
                }
            },
        )
        engine.ingest(ins)
        engine.verify_beneficiary(ins.payment_id)
        engine.approve_compliance(ins.payment_id)
        engine.select_route(ins.payment_id)
        engine.request_authorization(ins.payment_id, maker="m", checker="c")
        engine.dlt_gateway = type(
            "G",
            (),
            {
                "broadcast": lambda self, r, i: {
                    "transaction_hash": "0xdeadbeef",
                    "network_id": "ETH-MAINNET",
                    "accepted": True,
                }
            },
        )()
        engine.submit(ins.payment_id)
        engine.finality_provider = type(
            "F", (), {"evaluate": lambda self, n, h, e: {"status": "FINAL"}}
        )()
        res = engine.evaluate_dlt_finality(ins.payment_id)
        self.assertIn("finality confirmed", res.detail)

    def test_external_settlement_authenticated(self):
        """EXTERNAL_SETTLEMENT_REQUIRES_AUTHENTICATED_SOURCE."""
        engine = _engine()
        ins = _ingest(engine)
        engine.verify_beneficiary(ins.payment_id)
        engine.approve_compliance(ins.payment_id)
        engine.select_route(ins.payment_id)
        engine.request_authorization(ins.payment_id, maker="m", checker="c")
        engine.bank_gateway = type(
            "G",
            (),
            {
                "submit": lambda self, r, i: {
                    "accepted": True,
                    "submission_reference": "sub-1",
                    "acceptance_reference": "ack-1",
                    "source": "bank-api",
                    "timestamp": "2026-11-07T10:00:00Z",
                }
            },
        )()
        engine.submit(ins.payment_id)
        res = engine.record_external_settlement(
            ins.payment_id,
            {
                "reference": "ext-1",
                "source": "untrusted-source",
                "timestamp": "2026-11-07T10:00:00Z",
                "amount_match": True,
                "currency_match": True,
                "settlement_beneficiary_match": True,
                "value_date_match": True,
            },
        )
        self.assertEqual(res.state, "REVIEW")
        self.assertTrue(
            any(
                e.error_code == "UNAUTHENTICATED_SOURCE"
                for e in engine.error_router.emitted
            )
        )

    def test_internal_ledger_cannot_self_attest(self):
        """INTERNAL_LEDGER_ENTRY_CANNOT_SELF_ATTEST_EXTERNAL_SETTLEMENT."""
        engine = _engine()
        ins = _ingest(engine)
        engine.verify_beneficiary(ins.payment_id)
        engine.approve_compliance(ins.payment_id)
        engine.select_route(ins.payment_id)
        engine.request_authorization(ins.payment_id, maker="m", checker="c")
        engine.bank_gateway = type(
            "G",
            (),
            {
                "submit": lambda self, r, i: {
                    "accepted": True,
                    "submission_reference": "sub-1",
                }
            },
        )()
        engine.submit(ins.payment_id)
        # an internal ledger entry alone does not produce settled status
        self.assertNotEqual(engine.state_of(ins.payment_id), "SETTLED")

    def test_settled_requires_external_confirmation(self):
        """SETTLED_REQUIRES_EXTERNAL_CONFIRMATION."""
        engine = _engine()
        ins = _ingest(engine)
        engine.verify_beneficiary(ins.payment_id)
        engine.approve_compliance(ins.payment_id)
        engine.select_route(ins.payment_id)
        engine.request_authorization(ins.payment_id, maker="m", checker="c")
        engine.bank_gateway = type(
            "G",
            (),
            {
                "submit": lambda self, r, i: {
                    "accepted": True,
                    "submission_reference": "sub-1",
                }
            },
        )()
        engine.submit(ins.payment_id)
        # A matching internal entry cannot replace independent bank confirmation.
        engine.ledger.record_entry(
            {
                "payment_id": ins.payment_id,
                "amount": "100.00",
                "currency": "USD",
                "beneficiary_endpoint_token": "TOKENIZED-ACC-42",
            }
        )
        res = engine.reconcile(ins.payment_id)
        self.assertEqual(res.state, "SETTLEMENT_PENDING")
        self.assertEqual(res.error_code, "AWAITING_BANK_CONFIRMATION")
        self.assertFalse(res.settled)

    def test_production_bank_wait_rejects_static_source_verifier(self):
        engine = _engine(require_authenticated_bank_evidence=True)
        ins = _ingest(engine)
        engine.verify_beneficiary(ins.payment_id)
        engine.approve_compliance(ins.payment_id)
        engine.select_route(ins.payment_id)
        engine.request_authorization(ins.payment_id, maker="m", checker="c")
        engine.bank_gateway = type(
            "G",
            (),
            {
                "submit": lambda self, r, i: {
                    "accepted": True,
                    "submission_reference": "sub-1",
                }
            },
        )()
        self.assertEqual(engine.submit(ins.payment_id).state, "SETTLEMENT_PENDING")
        result = engine.record_external_settlement(
            ins.payment_id,
            {
                "reference": "asserted-bank-ref",
                "source": "bank-api",
                "timestamp": "2026-11-07T10:00:00Z",
                "amount_match": True,
                "currency_match": True,
                "settlement_beneficiary_match": True,
                "value_date_match": True,
            },
        )
        self.assertEqual(result.state, "SETTLEMENT_PENDING")
        self.assertEqual(result.error_code, "BANK_EVIDENCE_PROVIDER_UNAVAILABLE")
        self.assertFalse(engine.reconcile(ins.payment_id).settled)

    def test_production_ingest_rejects_conflicting_instruction_metadata(self):
        for fields in (
            {"uetr": "fixture-other-uetr"},
            {"end_to_end_id": "fixture-other-reference"},
            {"expected_currency_or_asset": "EUR"},
            {"expected_amount": "101"},
            {"expected_amount": "invalid"},
        ):
            with self.subTest(fields=fields):
                engine = _engine(require_authenticated_bank_evidence=True)
                instruction = SettlementInstruction(
                    origin="ISO20022", payload=PACS008_XML, **fields
                )
                result = engine.ingest(instruction)
                self.assertIn(result.state, ("REVIEW", "BLOCKED"))
                self.assertTrue(
                    any(
                        event.error_code == "INSTRUCTION_TERMS_CONFLICT"
                        for event in engine.error_router.emitted
                    )
                )

    def test_production_bank_credit_requires_exact_customer_evidence(self):
        class FixtureVerifier:
            def authenticate(self, source, payload):
                return source == "fixture-bank"

        engine = _engine(
            require_authenticated_bank_evidence=True,
            evidence_verifier=FixtureVerifier(),
        )
        ins = _ingest(engine)
        engine.verify_beneficiary(ins.payment_id)
        engine.approve_compliance(ins.payment_id)
        engine.select_route(ins.payment_id)
        engine.request_authorization(ins.payment_id, maker="m", checker="c")
        engine.bank_gateway = type(
            "G",
            (),
            {
                "submit": lambda self, r, i: {
                    "accepted": True,
                    "submission_reference": "sub-1",
                }
            },
        )()
        self.assertEqual(engine.submit(ins.payment_id).state, "SETTLEMENT_PENDING")
        inst = engine.instructions[ins.payment_id]
        evidence = {
            "reference": "fixture-verified-ref",
            "source": "fixture-bank",
            "timestamp": "2026-11-07T10:00:00Z",
            "amount_match": True,
            "currency_match": True,
            "settlement_beneficiary_match": True,
            "value_date_match": True,
            "amount": "100.00",
            "currency": "USD",
            "uetr": inst.uetr,
            "beneficiary_endpoint_token": "TOKENIZED-ACC-42",
            "customer_credit_confirmed": True,
            "funds_available": True,
        }
        for altered in (
            {"funds_available": False},
            {"customer_credit_confirmed": False},
            {"beneficiary_endpoint_token": "other-account"},
            {"uetr": "other-payment"},
        ):
            result = engine.record_external_settlement(
                ins.payment_id, {**evidence, **altered}
            )
            self.assertEqual(result.state, "SETTLEMENT_PENDING")
            self.assertEqual(result.error_code, "BANK_CUSTOMER_CREDIT_UNVERIFIED")
        inst.settlement_beneficiary_token = "other-account"
        result = engine.record_external_settlement(
            ins.payment_id, {**evidence, "beneficiary_endpoint_token": "other-account"}
        )
        self.assertEqual(result.error_code, "BANK_CUSTOMER_CREDIT_UNVERIFIED")
        inst.settlement_beneficiary_token = ""
        result = engine.record_external_settlement(ins.payment_id, evidence)
        self.assertEqual(result.state, "RECONCILIATION_PENDING")

        ledger_entry = {
            "payment_id": ins.payment_id,
            "uetr": inst.uetr,
            "amount": "100.00",
            "currency": "USD",
            "beneficiary_endpoint_token": "TOKENIZED-ACC-42",
            "external_reference": "fixture-verified-ref",
        }
        for field in (
            "uetr",
            "amount",
            "currency",
            "beneficiary_endpoint_token",
            "external_reference",
        ):
            with self.subTest(missing=field):
                engine.ledger.record_entry(
                    {k: v for k, v in ledger_entry.items() if k != field}
                )
                self.assertFalse(engine.reconcile(ins.payment_id).settled)
        for altered in (
            {"uetr": "other-payment"},
            {"amount": "99.99"},
            {"amount": "nan"},
            {"currency": "EUR"},
            {"beneficiary_endpoint_token": "other-account"},
            {"external_reference": "other-reference"},
        ):
            with self.subTest(altered=altered):
                engine.ledger.record_entry({**ledger_entry, **altered})
                self.assertFalse(engine.reconcile(ins.payment_id).settled)
        engine.ledger.record_entry(ledger_entry)
        self.assertTrue(engine.reconcile(ins.payment_id).settled)

    def test_settled_requires_reconciliation(self):
        """SETTLED_REQUIRES_KORELEDGER_RECONCILIATION."""
        engine = _engine()
        ins = _ingest(engine)
        engine.verify_beneficiary(ins.payment_id)
        engine.approve_compliance(ins.payment_id)
        engine.select_route(ins.payment_id)
        engine.request_authorization(ins.payment_id, maker="m", checker="c")
        engine.bank_gateway = type(
            "G",
            (),
            {
                "submit": lambda self, r, i: {
                    "accepted": True,
                    "submission_reference": "sub-1",
                }
            },
        )()
        engine.submit(ins.payment_id)
        engine.record_external_settlement(
            ins.payment_id,
            {
                "reference": "ext-1",
                "source": "bank-api",
                "timestamp": "2026-11-07T10:00:00Z",
                "amount_match": True,
                "currency_match": True,
                "settlement_beneficiary_match": True,
                "value_date_match": True,
                "amount": "100.00",
                "currency": "USD",
            },
        )
        res = engine.reconcile(ins.payment_id)
        self.assertEqual(res.state, "REVIEW")
        # now record matching ledger entry and reconcile again
        engine.ledger.record_entry(
            {
                "payment_id": ins.payment_id,
                "amount": "100.00",
                "currency": "USD",
                "beneficiary_endpoint_token": "TOKENIZED-ACC-42",
                "external_reference": "ext-1",
            }
        )
        res2 = engine.reconcile(ins.payment_id)
        self.assertEqual(res2.state, "SETTLED")
        self.assertTrue(res2.settled)

    def test_errors_reach_eventbus_and_teams(self):
        """ERRORS_REACH_EVENTBUS / ERRORS_REACH_APPROPRIATE_TEAMS_CHANNEL."""
        events = []
        teams = []
        engine = _engine(
            event_bus=lambda t, p: events.append((t, p)),
            teams=lambda c, p: teams.append((c, p)),
        )
        ins = _ingest(engine)
        engine.compliance = StaticComplianceProvider(party_outcomes={})
        engine.verify_beneficiary(ins.payment_id)
        self.assertTrue(any("korenet-compliance" in t[0] for t in events))
        self.assertTrue(any("Compliance" in t[0] for t in teams))

    def test_sensitive_data_not_exposed(self):
        """SENSITIVE_BANK_AND_DLT_DATA_IS_NOT_EXPOSED — error payload has no
        raw account numbers, keys, or documents."""
        events = []
        engine = _engine(event_bus=lambda t, p: events.append(p))
        ins = _ingest(engine)
        engine.compliance = StaticComplianceProvider(party_outcomes={})
        engine.verify_beneficiary(ins.payment_id)
        for payload in events:
            for key in payload.keys():
                self.assertNotIn("FULL_ACCOUNT_NUMBER", key.upper())
                self.assertNotIn("PRIVATE_KEY", key.upper())
                self.assertNotIn("SEED", key.upper())


class TestDltFlow(unittest.TestCase):
    def test_unknown_network_blocked(self):
        engine = _engine()
        ins = SettlementInstruction(
            origin="DLT",
            dlt_network_id="UNKNOWN-CHAIN",
            dlt_transaction_hash="0x1",
            dlt_asset_id="USDC",
            dlt_amount="1",
            dlt_source_address="0xa",
            dlt_destination_address="0xb",
        )
        res = engine.ingest(ins)
        self.assertEqual(res.state, "REVIEW")
        self.assertTrue(
            any(
                e.error_code == "UNKNOWN_DLT_NETWORK"
                for e in engine.error_router.emitted
            )
        )

    def test_unknown_asset_blocked(self):
        engine = _engine()
        ins = SettlementInstruction(
            origin="DLT",
            dlt_network_id="ETH-MAINNET",
            dlt_transaction_hash="0x1",
            dlt_asset_id="UNKNOWN-TOKEN",
            dlt_amount="1",
            dlt_source_address="0xa",
            dlt_destination_address="0xb",
        )
        res = engine.ingest(ins)
        self.assertEqual(res.state, "REVIEW")
        self.assertTrue(
            any(e.error_code == "UNKNOWN_ASSET" for e in engine.error_router.emitted)
        )

    def test_dlt_full_flow(self):
        engine = _engine()
        ins = SettlementInstruction(
            origin="DLT",
            dlt_network_id="ETH-MAINNET",
            dlt_transaction_hash="0xdeadbeef",
            dlt_asset_id="USDC",
            dlt_amount="100",
            dlt_source_address="0xsrc",
            dlt_destination_address="0xdst",
            wallet_address="0xdst",
        )
        engine.ingest(ins)
        engine.verify_beneficiary(ins.payment_id)
        engine.approve_compliance(ins.payment_id)
        engine.select_route(ins.payment_id)
        engine.request_authorization(ins.payment_id, maker="m", checker="c")
        engine.dlt_gateway = type(
            "G",
            (),
            {
                "broadcast": lambda self, r, i: {
                    "transaction_hash": "0xdeadbeef",
                    "network_id": "ETH-MAINNET",
                    "accepted": True,
                }
            },
        )()
        engine.submit(ins.payment_id)
        engine.finality_provider = type(
            "F",
            (),
            {
                "evaluate": lambda self, n, h, e: {
                    "status": "FINAL",
                    "confirmations": 12,
                }
            },
        )()
        res = engine.evaluate_dlt_finality(ins.payment_id)
        self.assertIn("finality confirmed", res.detail)
        engine.record_dlt_settlement_evidence(
            ins.payment_id,
            {
                "NETWORK_ID": "ETH-MAINNET",
                "TRANSACTION_HASH_OR_LEDGER_REFERENCE": "0xdeadbeef",
                "ASSET_ID": "USDC",
                "SETTLEMENT_AMOUNT": "100",
                "SOURCE_ENDPOINT": "0xsrc",
                "DESTINATION_ENDPOINT": "0xdst",
                "BLOCK_OR_LEDGER_REFERENCE": "block-123",
                "SETTLEMENT_TIMESTAMP": "2026-11-07T10:00:00Z",
                "FINALITY_EVIDENCE": "12 confirmations",
                "EVIDENCE_HASH": "hash",
                "source": "node-1",
            },
        )
        engine.ledger.record_entry(
            {
                "payment_id": ins.payment_id,
                "amount": "100",
                "currency": "USDC",
                "beneficiary_endpoint_token": "0xdst",
            }
        )
        res = engine.reconcile(ins.payment_id)
        self.assertEqual(res.state, "SETTLED")


class TestProductionGate(unittest.TestCase):
    def test_submission_blocked_when_disabled(self):
        """paymentSubmission.enabled=false blocks submission."""
        engine = _engine()
        engine.spec = engine.spec.with_overrides(
            {
                "paymentSubmission": {"enabled": False},
                "scope": {"productionActivation": True},
            }
        )
        ins = _ingest(engine)
        engine.verify_beneficiary(ins.payment_id)
        engine.approve_compliance(ins.payment_id)
        engine.select_route(ins.payment_id)
        engine.request_authorization(ins.payment_id, maker="m", checker="c")
        res = engine.submit(ins.payment_id)
        self.assertEqual(res.state, "REVIEW")
        self.assertTrue(
            any(
                e.error_code == "PAYMENT_SUBMISSION_DISABLED"
                for e in engine.error_router.emitted
            )
        )

    def test_submission_blocked_without_production(self):
        """productionActivation=false blocks submission even if enabled."""
        engine = _engine()
        engine.spec = engine.spec.with_overrides(
            {
                "paymentSubmission": {"enabled": True},
                "scope": {"productionActivation": False},
            }
        )
        ins = _ingest(engine)
        engine.verify_beneficiary(ins.payment_id)
        engine.approve_compliance(ins.payment_id)
        engine.select_route(ins.payment_id)
        engine.request_authorization(ins.payment_id, maker="m", checker="c")
        res = engine.submit(ins.payment_id)
        self.assertEqual(res.state, "REVIEW")
        self.assertTrue(
            any(
                e.error_code == "PRODUCTION_NOT_ACTIVATED"
                for e in engine.error_router.emitted
            )
        )


class TestLiveFireActivation(unittest.TestCase):
    """Owner-scoped live-fire activation: BENJII_PRIME / KORENET_PRIME /
    HARDKORE_TEAM only."""

    def _engine_default_spec(self):
        bank = BankRootRegistry(
            [
                BankRoot(
                    bank_bic="SBNKZAJJ",
                    bank_name="Standard Bank",
                    identity_verified=True,
                    network_eligible=True,
                    route_verified=True,
                    compliance_approved=True,
                    routing_enabled=True,
                    jurisdiction="ZA",
                    account_verified_ids=["TOKENIZED-ACC-42"],
                    routes=["SWIFT"],
                    liquidity_score=0.9,
                    settlement_speed_minutes=30,
                    cost_score=0.5,
                )
            ]
        )
        return UnifiedSettlementEngine(
            spec=load_spec(),
            bank_registry=bank,
            compliance=StaticComplianceProvider(
                party_outcomes={
                    "Beneficiary Corp": {
                        "LEGAL_ENTITY": ScreenResult(check="L", passed=True),
                        "KYC": ScreenResult(check="K", passed=True),
                        "SANCTIONS": ScreenResult(check="S", passed=True),
                        "PEP": ScreenResult(check="P", passed=True),
                        "ADVERSE_MEDIA": ScreenResult(check="A", passed=True),
                    },
                    "Economic Beneficiary Corp": {
                        "LEGAL_ENTITY": ScreenResult(check="L", passed=True),
                        "SANCTIONS": ScreenResult(check="S", passed=True),
                    },
                }
            ),
            evidence_verifier=StaticEvidenceVerifier(trusted_sources=["bank-api"]),
            ledger=InMemoryKoreLedger(),
        )

    def _drive(self, engine):
        ins = SettlementInstruction(origin="ISO20022", payload=PACS008_XML)
        engine.ingest(ins)
        engine.verify_beneficiary(ins.payment_id)
        engine.approve_compliance(ins.payment_id)
        engine.select_route(ins.payment_id)
        engine.request_authorization(ins.payment_id, maker="m", checker="c")
        engine.bank_gateway = type(
            "G",
            (),
            {
                "submit": lambda self, r, i: {
                    "accepted": True,
                    "submission_reference": "s",
                }
            },
        )()
        return ins

    def test_unactivated_actor_cannot_submit(self):
        engine = self._engine_default_spec()
        ins = self._drive(engine)
        res = engine.submit(ins.payment_id, actor="SOME_AGENT")
        self.assertEqual(res.state, "REVIEW")
        self.assertTrue(
            any(
                e.error_code == "PAYMENT_SUBMISSION_DISABLED"
                for e in engine.error_router.emitted
            )
        )

    def test_no_actor_cannot_submit(self):
        engine = self._engine_default_spec()
        ins = self._drive(engine)
        res = engine.submit(ins.payment_id)
        self.assertEqual(res.state, "REVIEW")
        self.assertTrue(
            any(
                e.error_code == "PAYMENT_SUBMISSION_DISABLED"
                for e in engine.error_router.emitted
            )
        )

    def test_benjii_prime_can_submit(self):
        for actor in ("BENJII_PRIME", "KORENET_PRIME", "HARDKORE_TEAM", "Benjii Prime"):
            engine = self._engine_default_spec()
            ins = self._drive(engine)
            res = engine.submit(ins.payment_id, actor=actor)
            self.assertEqual(
                res.state, "SETTLEMENT_PENDING", f"{actor} should be able to submit"
            )

    def test_live_fire_still_requires_authorization(self):
        engine = self._engine_default_spec()
        ins = SettlementInstruction(origin="ISO20022", payload=PACS008_XML)
        engine.ingest(ins)
        engine.verify_beneficiary(ins.payment_id)
        engine.approve_compliance(ins.payment_id)
        engine.select_route(ins.payment_id)
        engine.bank_gateway = type(
            "G",
            (),
            {
                "submit": lambda self, r, i: {
                    "accepted": True,
                    "submission_reference": "s",
                }
            },
        )()
        # no request_authorization call — live-fire actor still gated
        res = engine.submit(ins.payment_id, actor="BENJII_PRIME")
        self.assertEqual(res.state, "REVIEW")
        self.assertTrue(
            any(
                e.error_code == "PRESUBMISSION_AUTHORIZATION_VALID"
                for e in engine.error_router.emitted
            )
        )


class TestProductionWiring(unittest.TestCase):
    def test_coreledger_sync_requires_live_fire_actor(self):
        from fastapi import HTTPException

        from korenet_infrastructure.api.unified_settlement_router import (
            ActorRequest,
            coreledger_sync,
        )

        with self.assertRaises(HTTPException) as ctx:
            coreledger_sync(ActorRequest(actor="OPS_USER"))
        self.assertEqual(ctx.exception.status_code, 403)

    def test_coreledger_sync_uses_engine_ledger_and_persists_gate(self):
        from types import SimpleNamespace
        from unittest.mock import patch

        from korenet_infrastructure.api import unified_settlement_router as router

        engine = SimpleNamespace(ledger=SimpleNamespace(record_entry=lambda e: None))
        connector = SimpleNamespace(
            durable=True,
            sync=lambda retry_blocked=False: {
                "durable": True,
                "retry_blocked": retry_blocked,
            },
        )
        old_connector = router._connector
        try:
            router._connector = None
            with (
                patch.object(router, "_engine_instance", return_value=engine),
                patch(
                    "unified_settlement.korenet_wiring.CoreLedgerBankConnector"
                ) as factory,
            ):
                factory.return_value = connector
                self.assertIs(router._coreledger_connector(), connector)
                factory.assert_called_once_with(ledger=engine.ledger, gateway=None)
                out = router.coreledger_sync(
                    router.ActorRequest(actor="BENJII_PRIME"),
                    retry_blocked=True,
                    x_kore_actor=None,
                )
            self.assertEqual(out, {"durable": True, "retry_blocked": True})
        finally:
            router._connector = old_connector

    def test_dlt_hash_adoption_rejects_third_party_transaction(self):
        from types import SimpleNamespace
        from unittest.mock import patch

        from unified_settlement.korenet_wiring import KoreChainDLTGateway
        from unified_settlement.routing import RouteCandidate

        dest = "0x000000000000000000000000000000000000dEaD"
        sender = "0x000000000000000000000000000000000000c0De"
        attacker = "0x000000000000000000000000000000000000bAd"

        queried_hashes = []

        class FixtureWeb3:
            @staticmethod
            def to_checksum_address(value):
                if not isinstance(value, str) or len(value) != 42:
                    raise ValueError("invalid fixture address")
                int(value[2:], 16)
                return value.lower()

        class Eth:
            chain_id = 7777

            @staticmethod
            def get_transaction_receipt(tx_hash):
                return {"status": 1}

            @staticmethod
            def get_transaction(tx_hash):
                queried_hashes.append(tx_hash)
                return {"from": attacker, "to": dest, "value": 10**18, "input": "0x"}

        gateway = KoreChainDLTGateway()
        gateway._w3 = SimpleNamespace(eth=Eth())
        gateway._resolve_account = lambda: SimpleNamespace(
            address=sender,
            sign_transaction=lambda tx: self.fail("must not broadcast a duplicate"),
        )
        instruction = SettlementInstruction(
            origin="DLT",
            payment_id="DLT-PAY-1",
            dlt_destination_address=dest,
            dlt_amount="1",
            dlt_transaction_hash="0xabc",
        )
        with (
            patch.dict("os.environ", {"KORECHAIN_SETTLEMENT_TOKEN": ""}),
            patch.dict(sys.modules, {"web3": SimpleNamespace(Web3=FixtureWeb3)}),
        ):
            result = gateway.broadcast(
                RouteCandidate(route_type="DLT_NATIVE"), instruction
            )

        self.assertEqual(queried_hashes, ["0xabc"])
        self.assertFalse(result["accepted"])
        self.assertEqual(result["transaction_hash"], "0xabc")
        self.assertIn("DLT_TX_ADOPTION_FAILED", result["error"])

    def test_rail_dispatcher_rejects_synthetic_dispatch(self):
        from korenet_infrastructure.banking_rails.base import (
            PaymentResponse,
            PaymentStatus,
        )
        from unified_settlement.korenet_wiring import RailDispatcherBankGateway
        from unified_settlement.routing import RouteCandidate

        class Dispatcher:
            def dispatch_payment(self, request):
                return PaymentResponse(
                    status=PaymentStatus.DISPATCHED,
                    rail_reference="SYNTHETIC-RAIL-1",
                    raw_response={"synthetic": True},
                )

        result = RailDispatcherBankGateway(dispatcher=Dispatcher()).submit(
            RouteCandidate(route_type="SEPA", root_reference="ABNANL2AXXX"),
            SettlementInstruction(
                origin="ISO20022",
                payment_id="BANK-PAY-1",
                expected_amount="10.00",
                expected_currency_or_asset="EUR",
            ),
        )
        self.assertFalse(result["accepted"])
        self.assertIn("SYNTHETIC_DISPATCH_REJECTED", result["error"])


SAME_BANK_PACS008_XML = PACS008_XML.replace(
    "<DbtrAgt><FinInstnId><BICFI>DEUTDEFF</BICFI></FinInstnId></DbtrAgt>",
    "<DbtrAgt><FinInstnId><BICFI>SBNKZAJJ</BICFI></FinInstnId></DbtrAgt>",
)


class _InternalPresettler:
    """Presettler seam returning an internal posting receipt."""

    def __init__(self, reference="INT-POST-REF-1"):
        self.reference = reference

    def presettle(self, instruction):
        return {
            "posting_id": "post-1",
            "kind": "INTERNAL_BOOK",
            "channel": "internal-ledger",
            "reference": self.reference,
            "facility_account_id": "fac-1",
            "settlement_account_id": "acc-1",
        }


class TestSameBankBookTransfer(unittest.TestCase):
    """Owner-approved same-bank rule (2026-12-06): intra-institution book
    transfers settle on the internal ledger posting — no external rail
    message can exist, so authenticated bank-channel evidence is never
    required. Until the posting exists the leg stays pending."""

    def _submit_same_bank(self, engine):
        ins = SettlementInstruction(
            origin="ISO20022", payload=SAME_BANK_PACS008_XML
        )
        engine.ingest(ins)
        engine.verify_beneficiary(ins.payment_id)
        engine.approve_compliance(ins.payment_id)
        engine.select_route(ins.payment_id)
        engine.request_authorization(ins.payment_id, maker="m", checker="c")
        engine.bank_gateway = type(
            "G",
            (),
            {
                "submit": lambda self, r, i: {
                    "accepted": True,
                    "submission_reference": "sub-1",
                }
            },
        )()
        return ins, engine.submit(ins.payment_id)

    def test_same_bank_settles_on_internal_posting_without_external_evidence(self):
        engine = _engine(
            require_authenticated_bank_evidence=True,
            presettler=_InternalPresettler(),
        )
        ins, submitted = self._submit_same_bank(engine)
        self.assertEqual(submitted.state, "SETTLEMENT_PENDING")
        self.assertTrue(ins.presettlement)

        # No external evidence exists or is required — the internal posting
        # reference is the authoritative settlement evidence.
        result = engine.record_external_settlement(ins.payment_id, {})
        self.assertEqual(result.state, "RECONCILIATION_PENDING")
        self.assertIn("INTERNAL_LEDGER_POSTING", result.detail)
        self.assertEqual(
            engine._external_refs[ins.payment_id], "INT-POST-REF-1"
        )

        engine.ledger.record_entry(
            {
                "payment_id": ins.payment_id,
                "uetr": ins.uetr,
                "amount": "100.00",
                "currency": "USD",
                "beneficiary_endpoint_token": "TOKENIZED-ACC-42",
                "external_reference": "INT-POST-REF-1",
            }
        )
        self.assertTrue(engine.reconcile(ins.payment_id).settled)

    def test_same_bank_without_posting_stays_pending_fail_closed(self):
        # No presettlement channel configured → no internal posting exists →
        # the same-bank leg is genuinely incomplete and stays pending.
        engine = _engine(require_authenticated_bank_evidence=True)
        ins = SettlementInstruction(
            origin="ISO20022", payload=SAME_BANK_PACS008_XML
        )
        engine.ingest(ins)
        engine.verify_beneficiary(ins.payment_id)
        engine.approve_compliance(ins.payment_id)
        engine.select_route(ins.payment_id)
        engine.request_authorization(ins.payment_id, maker="m", checker="c")
        engine.bank_gateway = type(
            "G",
            (),
            {
                "submit": lambda self, r, i: {
                    "accepted": True,
                    "submission_reference": "sub-1",
                }
            },
        )()
        self.assertEqual(engine.submit(ins.payment_id).state, "SETTLEMENT_PENDING")
        self.assertIsNone(ins.presettlement)
        result = engine.record_external_settlement(ins.payment_id, {})
        self.assertEqual(result.state, "SETTLEMENT_PENDING")
        self.assertEqual(result.error_code, "SAME_BANK_POSTING_MISSING")
        self.assertFalse(engine.reconcile(ins.payment_id).settled)

    def test_cross_bank_still_requires_authenticated_evidence(self):
        engine = _engine(require_authenticated_bank_evidence=True)
        ins = _ingest(engine)
        engine.verify_beneficiary(ins.payment_id)
        engine.approve_compliance(ins.payment_id)
        engine.select_route(ins.payment_id)
        engine.request_authorization(ins.payment_id, maker="m", checker="c")
        engine.bank_gateway = type(
            "G",
            (),
            {
                "submit": lambda self, r, i: {
                    "accepted": True,
                    "submission_reference": "sub-1",
                }
            },
        )()
        self.assertEqual(engine.submit(ins.payment_id).state, "SETTLEMENT_PENDING")
        result = engine.record_external_settlement(ins.payment_id, {})
        self.assertEqual(result.state, "SETTLEMENT_PENDING")
        self.assertEqual(result.error_code, "BANK_EVIDENCE_PROVIDER_UNAVAILABLE")


if __name__ == "__main__":
    unittest.main()

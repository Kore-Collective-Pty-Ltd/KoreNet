"""Tests for the QUEST Hyperledger Quantum spec-backed module."""

from __future__ import annotations

import json
import socket
import sys
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from korenet_infrastructure.sovereign.quest_hyperledger_quantum import (
    QuestHyperledgerQuantum,
    QuestSpecError,
    get_quest_hyperledger_quantum,
    load_spec,
)


@pytest.fixture(autouse=True)
def _forbid_network(monkeypatch):
    # create_connection is the high-level entry used by requests/urllib;
    # socket.socketpair (used by FastAPI's in-process TestClient) is untouched.
    monkeypatch.setattr(
        socket,
        "create_connection",
        Mock(side_effect=AssertionError("Network access is forbidden in unit tests")),
    )


@pytest.fixture
def spec_dict() -> dict:
    return {
        "schemaVersion": "1.0",
        "configurationId": "QUEST-HYPERLEDGER-QUANTUM-001",
        "configurationDate": "2026-11-01",
        "system": {
            "name": "Q.U.E.S.T. Hyperledger Quantum",
            "version": "3.0.0",
            "developedBy": ["Livinci Codex Labs", "General Benjii", "KoreChain DAO"],
            "status": "GLOBAL_PRODUCTION_ACTIVE",
        },
        "liquidityArchitecture": {
            "smartContractPools": {
                "crypto": ["BTC", "ETH", "USDT", "CBDC", "KORE"],
                "fiat": ["USD", "EUR", "CNY", "JPY", "ALL_ISO"],
                "commodities": ["GOLD_RESERVES", "SILVER", "OIL"],
                "bonds": ["SURETY_BONDS", "PROMISSORY_NOTES"],
                "depth": "$1.2T_TVL",
            },
            "paymentRails": {
                "traditional": ["SWIFT", "FEDWIRE", "SEPA", "UPI"],
                "digital": ["WISE", "STRIPE", "PAYPAL", "ALIPAY"],
                "blockchain": ["KorePayX", "KoreVault", "KoreNow"],
            },
        },
        "insurance": {
            "provider": "Lloyd's of London",
            "policy": "QUEST-GLOBAL-INSURANCE-2024",
            "coverage": {
                "transactionFailure": "$50B_AGGREGATE",
                "cyberRisk": "$20B_COVER",
                "custodialBreach": "$10B_PER_EVENT",
                "regulatoryDispute": "$5B_BACKING",
            },
            "claims": {
                "automatedPayout": "INSTANT_AI_REVIEW",
                "arbitration": "KoreDAO_DISPUTE_RESOLUTION",
            },
        },
        "koreIntegration": {
            "wallets": ["KoreSafe", "KoreVault"],
            "settlement": ["KoreNow", "KorePayX"],
            "banking": ["KoreBank", "KoreBonds"],
            "identity": ["KoreID"],
            "governance": ["KoreDAO_Society"],
            "forex": ["KoreFX"],
            "infrastructure": ["KoreSat"],
        },
        "compliance": {
            "preTrade": ["KoreID_5.0", "FATF_SCREEN", "OFAC_CHECK"],
            "postTrade": ["AUTOMATED_TAX_FILING", "TRAVEL_RULE_ENGINE"],
            "reporting": ["FINCEN", "EU_AMLD6", "APAC_CTF"],
        },
        "smartContracts": {
            "type": "Quantum-Resistant",
            "features": [
                "AUTO_SETTLEMENT",
                "MULTISIG_ESCROW",
                "GOLD_BACKED_REDEMPTION",
                "CROSS_BORDER_COMPLIANCE",
            ],
            "security": "ZK-SNARKS_PROOF",
        },
        "dashboard": {
            "features": [
                "REAL_TIME_LIQUIDITY_MAP",
                "INSURANCE_COVERAGE_TRACKER",
                "MULTI_ASSET_CONVERTER",
                "SETTLEMENT_SLIP_GENERATOR",
            ],
            "access": ["WEB", "MOBILE", "API", "BANK_INTEGRATION"],
        },
        "deployment": {
            "phase": "GLOBAL_SCALE",
            "exchanges": ["BINANCE", "COINBASE", "KRAKEN"],
            "banks": ["JPMORGAN", "HSBC", "GOLDMAN_SACHS"],
            "sovereign": ["US_FED", "ECB", "PBOC"],
        },
    }


@pytest.fixture
def spec_path(tmp_path, spec_dict, monkeypatch) -> Path:
    path = tmp_path / "quest-hyperledger-quantum-001.json"
    path.write_text(json.dumps(spec_dict), encoding="utf-8")
    monkeypatch.setenv("QUEST_HYPERLEDGER_SPEC_PATH", str(path))
    get_quest_hyperledger_quantum.cache_clear()
    return path


@pytest.fixture
def scaffold_dir(tmp_path, monkeypatch) -> Path:
    d = tmp_path / "scaffold"
    monkeypatch.setenv("KORENET_DEV_VOLATILE", "true")
    monkeypatch.setenv("KORENET_SCAFFOLD_DATA_DIR", str(d))
    return d


@pytest.fixture
def module(spec_path, scaffold_dir) -> QuestHyperledgerQuantum:
    return get_quest_hyperledger_quantum()


# ─── Spec loading — fail closed ────────────────────────────────────────────


def test_load_spec_happy_path(spec_path):
    spec = load_spec(spec_path)
    assert spec["configurationId"] == "QUEST-HYPERLEDGER-QUANTUM-001"
    assert spec["system"]["version"] == "3.0.0"


def test_load_spec_fails_closed_when_missing(tmp_path, monkeypatch):
    missing = tmp_path / "absent.json"
    monkeypatch.setenv("QUEST_HYPERLEDGER_SPEC_PATH", str(missing))
    get_quest_hyperledger_quantum.cache_clear()
    with pytest.raises(QuestSpecError, match="not found"):
        load_spec()


def test_load_spec_rejects_wrong_configuration_id(tmp_path, spec_dict):
    spec_dict["configurationId"] = "WRONG"
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(spec_dict), encoding="utf-8")
    with pytest.raises(QuestSpecError, match="configurationId"):
        load_spec(path)


def test_load_spec_rejects_missing_section(tmp_path, spec_dict):
    del spec_dict["insurance"]
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(spec_dict), encoding="utf-8")
    with pytest.raises(QuestSpecError, match="missing required sections"):
        load_spec(path)


def test_load_spec_rejects_empty_pool_group(tmp_path, spec_dict):
    spec_dict["liquidityArchitecture"]["smartContractPools"]["bonds"] = []
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(spec_dict), encoding="utf-8")
    with pytest.raises(QuestSpecError, match="smartContractPools"):
        load_spec(path)


def test_load_spec_rejects_missing_coverage_key(tmp_path, spec_dict):
    del spec_dict["insurance"]["coverage"]["cyberRisk"]
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(spec_dict), encoding="utf-8")
    with pytest.raises(QuestSpecError, match="insurance.coverage"):
        load_spec(path)


# ─── Registry accessors ────────────────────────────────────────────────────


def test_liquidity_map_returns_declared_values(module):
    m = module.liquidity_map()
    assert "KORE" in m["pools"]["crypto"]
    assert m["declaredDepth"] == "$1.2T_TVL"
    assert "declared" in m["note"].lower()


def test_payment_rails_and_declaration(module):
    rails = module.payment_rails()
    assert rails["blockchain"] == ["KorePayX", "KoreVault", "KoreNow"]
    assert module.rail_declared("SWIFT")
    assert module.rail_declared("korepayx")
    assert not module.rail_declared("NOT-A-RAIL")


def test_insurance_compliance_deployment(module):
    ins = module.insurance()
    assert ins["coverage"]["transactionFailure"] == "$50B_AGGREGATE"
    comp = module.compliance_policy()
    assert comp["preTrade"] == ["KoreID_5.0", "FATF_SCREEN", "OFAC_CHECK"]
    dep = module.deployment_registry()
    assert dep["phase"] == "GLOBAL_SCALE"
    assert "ECB" in dep["sovereign"]


# ─── Multi-asset converter ─────────────────────────────────────────────────


def test_convert_same_asset_is_identity(module):
    q = module.convert(100.0, "USD", "USD")
    assert q["status"] == "QUOTED"
    assert Decimal(q["rate"]) == Decimal("1")
    assert Decimal(q["converted"]) == Decimal("100")


def test_convert_rejects_non_positive(module):
    q = module.convert(0, "USD", "EUR")
    assert q["status"] == "REJECTED"


def test_convert_fail_closed_without_feed(module):
    q = module.convert(100.0, "USD", "EUR")
    assert q["status"] == "RATE_FEED_UNAVAILABLE"
    assert "converted" not in q


def test_convert_uses_declared_feed(module, monkeypatch):
    monkeypatch.setenv("QUEST_FX_RATES_JSON", json.dumps({"USD/EUR": 0.9}))
    q = module.convert(100.0, "USD", "EUR")
    assert q["status"] == "QUOTED"
    assert Decimal(q["converted"]) == Decimal("90")


def test_convert_uses_inverse_declared_feed(module, monkeypatch):
    monkeypatch.setenv("QUEST_FX_RATES_JSON", json.dumps({"EUR/USD": 1.1}))
    q = module.convert(110.0, "USD", "EUR")
    assert q["status"] == "QUOTED"
    assert Decimal(q["converted"]) == Decimal("100")


@pytest.mark.parametrize("bad", ["NaN", "Infinity", "-Infinity", 0, -1.1, "abc"])
def test_convert_refuses_broken_fx_feed(module, monkeypatch, bad):
    monkeypatch.setenv("QUEST_FX_RATES_JSON", json.dumps({"USD/EUR": bad}))
    with pytest.raises(QuestSpecError, match="FX rate"):
        module.convert(100.0, "USD", "EUR")


def test_convert_rejects_non_finite_amount(module):
    assert module.convert(float("nan"), "USD", "USD")["status"] == "REJECTED"


# ─── Settlement slips ──────────────────────────────────────────────────────


def test_settlement_slip_records_sealed_intent(module):
    slip = module.generate_settlement_slip(
        originator="KoreTreasury",
        beneficiary="KoreVault",
        amount=5000.0,
        currency="USD",
        rail="SWIFT",
        reference="TEST-REF-1",
    )
    assert slip["status"] == "RECORDED_INTENT"
    assert len(slip["sovereignSeal"]) == 64
    assert slip["compliancePolicy"]["preTrade"]
    assert module.get_slip(slip["slipId"])["slipId"] == slip["slipId"]


def test_settlement_slip_rejects_undeclared_rail(module):
    with pytest.raises(QuestSpecError, match="not declared"):
        module.generate_settlement_slip(
            originator="A",
            beneficiary="B",
            amount=1.0,
            currency="USD",
            rail="FAKE-RAIL",
        )


def test_settlement_slip_rejects_invalid_input(module):
    with pytest.raises(QuestSpecError):
        module.generate_settlement_slip(
            originator="", beneficiary="B", amount=1.0, currency="USD", rail="SWIFT"
        )
    with pytest.raises(QuestSpecError):
        module.generate_settlement_slip(
            originator="A", beneficiary="B", amount=-5.0, currency="USD", rail="SWIFT"
        )


# ─── Diagnostics ───────────────────────────────────────────────────────────


def test_diagnostics_pass_on_valid_spec(module):
    report = module.run_diagnostics()
    assert report["overall"] == "PASS"
    assert report["failureCount"] == 0
    assert {c["check"] for c in report["checks"]} == {
        "smart_contract_pools",
        "payment_rails",
        "insurance_coverage",
        "compliance_policy",
        "smart_contracts",
        "dashboard_contract",
        "deployment_registry",
    }
    assert report["correlationId"].startswith("QHQ-")


def test_diagnostics_fail_with_recommended_actions(module):
    module.spec["deployment"]["banks"] = []
    report = module.run_diagnostics()
    assert report["overall"] == "FAIL"
    failed = [c for c in report["checks"] if c["result"] == "FAIL"]
    assert failed[0]["check"] == "deployment_registry"
    assert failed[0]["recommendedAction"]


# ─── Router surface ────────────────────────────────────────────────────────


def test_router_endpoints(spec_path, scaffold_dir):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from korenet_infrastructure.api.quest_hyperledger_router import router

    app = FastAPI()
    app.include_router(router)
    client = TestClient(app)

    assert client.get("/api/v1/quest-hyperledger/spec").status_code == 200
    assert (
        client.get("/api/v1/quest-hyperledger/liquidity-map").json()["declaredDepth"]
        == "$1.2T_TVL"
    )
    assert (
        client.get("/api/v1/quest-hyperledger/diagnostics").json()["overall"] == "PASS"
    )

    r = client.post(
        "/api/v1/quest-hyperledger/convert",
        json={"from": "USD", "to": "EUR", "amount": 100},
    )
    assert r.status_code == 503
    assert r.json()["detail"]["status"] == "RATE_FEED_UNAVAILABLE"


def test_router_fails_closed_on_missing_spec(tmp_path, monkeypatch):
    monkeypatch.setenv("QUEST_HYPERLEDGER_SPEC_PATH", str(tmp_path / "nope.json"))
    get_quest_hyperledger_quantum.cache_clear()

    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from korenet_infrastructure.api.quest_hyperledger_router import router

    app = FastAPI()
    app.include_router(router)
    client = TestClient(app)

    r = client.get("/api/v1/quest-hyperledger/spec")
    assert r.status_code == 503
    assert r.json()["detail"]["error"] == "quest_hyperledger_spec_unavailable"

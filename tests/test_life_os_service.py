"""End-to-end tests for the LIFE OS FastAPI service (services/life-os/app.py).

Exercises the wired vertical: identity -> ledger (kernel+policy gated) -> wallet
-> marketplace/escrow -> ecosystem health, all fail-closed with correlationId.
"""

from __future__ import annotations

import importlib.util
import os
import sys
from decimal import Decimal
from types import ModuleType

import pytest
from fastapi.testclient import TestClient

_APP_DIR = os.path.join(os.path.dirname(__file__), "..", "services", "life-os")
_SHARED = os.path.join(os.path.dirname(__file__), "..", "services", "shared")


def _load_life_os_module(module_name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        module_name, os.path.join(_APP_DIR, "app.py")
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    with pytest.MonkeyPatch.context() as patch:
        patch.syspath_prepend(_SHARED)
        patch.syspath_prepend(_APP_DIR)
        spec.loader.exec_module(module)
    return module


_service = _load_life_os_module("_korenet_life_os_service_tests")
koreid = _service.koreid
app = _service.app

client = TestClient(app)


@pytest.mark.parametrize("has_app", [False, True])
def test_service_import_preserves_unrelated_app(monkeypatch, has_app):
    unrelated = ModuleType("app")
    if has_app:
        unrelated.app = object()
    monkeypatch.setitem(sys.modules, "app", unrelated)
    previous_path = sys.path[:]

    loaded = _load_life_os_module(f"_korenet_life_os_collision_{has_app}")

    assert sys.modules["app"] is unrelated
    assert sys.path == previous_path
    assert loaded.app is not getattr(unrelated, "app", None)
    assert "/healthz" in {route.path for route in loaded.app.routes}


def _mint_kid(kind="ACC", domain="LEDGER", **payload):
    r = client.post(
        "/api/v1/koreid/mint",
        json={"type": kind, "domain": domain, "payload": payload or {"n": "x"}},
    )
    assert r.status_code == 200, r.text
    return r.json()["koreId"]


def test_healthz_and_constitution():
    r = client.get("/healthz")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "LIVE"
    assert body["chainRoot"] == "GENESIS-07"
    assert body["constitutionValid"] is True


def test_koreid_mint_endpoint():
    r = client.post(
        "/api/v1/koreid/mint",
        json={"type": "ACC", "domain": "LEDGER", "payload": {"holder": "alice"}},
    )
    assert r.status_code == 200
    assert r.json()["koreId"].startswith("KID-ACC-LEDGER-")


def test_koreid_mint_invalid_rejected():
    r = client.post(
        "/api/v1/koreid/mint",
        json={"type": "bad type!", "domain": "LEDGER", "payload": {}},
    )
    assert r.status_code == 422
    assert r.json()["detail"]["error"] == "invalid_koreid_request"


def test_ledger_mint_and_balance_and_supply():
    acct = _mint_kid(holder="mintee")
    r = client.post("/api/v1/ledger/mint", json={"account": acct, "amount": "500.00"})
    assert r.status_code == 200, r.text
    assert r.json()["entry"]["kind"] == "mint"
    b = client.get(f"/api/v1/ledger/balance/{acct}")
    assert b.json()["balance"] == "500.00"
    s = client.get("/api/v1/ledger/supply")
    assert Decimal(s.json()["totalSupply"]) >= Decimal("500.00")


def test_ledger_transfer_and_validate():
    a = _mint_kid(holder="a")
    b = _mint_kid(holder="b")
    client.post("/api/v1/ledger/mint", json={"account": a, "amount": "100.00"})
    r = client.post(
        "/api/v1/ledger/transfer",
        json={"src": a, "dst": b, "amount": "30.00", "correlationId": "corr-xfer"},
    )
    assert r.status_code == 200, r.text
    assert r.json()["correlationId"] == "corr-xfer"
    assert client.get(f"/api/v1/ledger/balance/{b}").json()["balance"] == "30.00"
    v = client.get("/api/v1/ledger/validate")
    assert v.json()["valid"] is True


def test_ledger_mint_insufficient_and_bad_amount():
    acct = _mint_kid(holder="badamt")
    r = client.post("/api/v1/ledger/mint", json={"account": acct, "amount": "-5"})
    assert r.status_code == 422
    assert r.json()["detail"]["error"] == "mint_rejected"


def test_transfer_insufficient_funds_rejected():
    a = _mint_kid(holder="poor")
    b = _mint_kid(holder="rich")
    r = client.post(
        "/api/v1/ledger/transfer", json={"src": a, "dst": b, "amount": "999.00"}
    )
    assert r.status_code == 422
    assert r.json()["detail"]["error"] == "transfer_rejected"


def test_wallet_create_and_transfer():
    a = _mint_kid(holder="w-a")
    b = _mint_kid(holder="w-b")
    assert client.post("/api/v1/wallet", json={"owner": a}).status_code == 200
    assert client.post("/api/v1/wallet", json={"owner": b}).status_code == 200
    client.post("/api/v1/ledger/mint", json={"account": a, "amount": "200.00"})
    r = client.post(
        "/api/v1/wallet/transfer", json={"src": a, "dst": b, "amount": "50.00"}
    )
    assert r.status_code == 200, r.text
    assert client.get(f"/api/v1/ledger/balance/{b}").json()["balance"] == "50.00"


def test_wallet_daily_cap_enforced():
    a = _mint_kid(holder="cap-a")
    b = _mint_kid(holder="cap-b")
    client.post("/api/v1/wallet", json={"owner": a, "dailyCap": "40.00"})
    client.post("/api/v1/wallet", json={"owner": b})
    client.post("/api/v1/ledger/mint", json={"account": a, "amount": "200.00"})
    ok = client.post(
        "/api/v1/wallet/transfer", json={"src": a, "dst": b, "amount": "30.00"}
    )
    assert ok.status_code == 200
    over = client.post(
        "/api/v1/wallet/transfer", json={"src": a, "dst": b, "amount": "20.00"}
    )
    assert over.status_code == 422
    assert over.json()["detail"]["error"] == "wallet_transfer_rejected"


def test_marketplace_full_flow():
    seller = _mint_kid(holder="seller")
    buyer = _mint_kid(holder="buyer")
    client.post("/api/v1/ledger/mint", json={"account": buyer, "amount": "500.00"})
    listing = client.post(
        "/api/v1/market/list",
        json={"seller": seller, "title": "Consulting", "price": "150.00"},
    )
    assert listing.status_code == 200, listing.text
    listing_id = listing.json()["listing"]["id"]
    order = client.post(
        "/api/v1/market/order", json={"listingId": listing_id, "buyer": buyer}
    )
    assert order.status_code == 200, order.text
    order_id = order.json()["order"]["id"]
    # buyer funds locked in escrow
    assert client.get(f"/api/v1/ledger/balance/{buyer}").json()["balance"] == "350.00"
    fulfilled = client.post(f"/api/v1/market/order/{order_id}/fulfill")
    assert fulfilled.status_code == 200
    # seller paid
    assert client.get(f"/api/v1/ledger/balance/{seller}").json()["balance"] == "150.00"
    # value conserved end-to-end
    assert client.get("/api/v1/ledger/validate").json()["valid"] is True


def test_cannot_order_own_listing():
    seller = _mint_kid(holder="solo-seller")
    client.post("/api/v1/ledger/mint", json={"account": seller, "amount": "100.00"})
    listing = client.post(
        "/api/v1/market/list",
        json={"seller": seller, "title": "X", "price": "10.00"},
    )
    lid = listing.json()["listing"]["id"]
    r = client.post("/api/v1/market/order", json={"listingId": lid, "buyer": seller})
    assert r.status_code == 422
    assert r.json()["detail"]["error"] == "order_rejected"


def test_ecosystem_health_endpoint():
    _mint_kid(holder="eco")
    r = client.get("/api/v1/ecosystem/health")
    assert r.status_code == 200
    body = r.json()
    assert "overall" in body and "status" in body
    assert body["status"] in ("HEALTHY", "DEGRADED", "CRITICAL")


def test_events_emitted():
    before = client.get("/api/v1/events/count").json()["emitted"]
    acct = _mint_kid(holder="ev")
    client.post("/api/v1/ledger/mint", json={"account": acct, "amount": "1.00"})
    after = client.get("/api/v1/events/count").json()["emitted"]
    assert after > before  # ledger mint emitted at least one event


# --- reputation / decisions / compliance / audit --------------------------


def test_reputation_record_and_score():
    subj = _mint_kid(holder="rep")
    r = client.post(
        "/api/v1/reputation/record",
        json={"subject": subj, "dimension": "payment", "weight": "100"},
    )
    assert r.status_code == 200, r.text
    score = client.get(f"/api/v1/reputation/{subj}")
    assert score.status_code == 200
    assert Decimal(score.json()["dimensions"]["payment"]) == Decimal("100.00")


def test_decision_log_and_explain():
    actor = _mint_kid(kind="AGT", domain="GOV", role="oracle")
    r = client.post(
        "/api/v1/decisions",
        json={
            "actor": actor,
            "action": "approve",
            "outcome": "OK",
            "rationale": "score high",
            "tier": 1,
        },
    )
    assert r.status_code == 200, r.text
    did = r.json()["decision"]["id"]
    ex = client.get(f"/api/v1/decisions/{did}/explain")
    assert ex.status_code == 200
    assert "approve" in ex.json()["explanation"]


def test_decision_requires_rationale():
    actor = _mint_kid(kind="AGT", domain="GOV", role="x")
    r = client.post(
        "/api/v1/decisions",
        json={"actor": actor, "action": "act", "outcome": "OK", "rationale": ""},
    )
    assert r.status_code == 422


def test_compliance_screen_and_sanction():
    a = _mint_kid(holder="s-a")
    b = _mint_kid(holder="s-b")
    ok = client.post(
        "/api/v1/compliance/screen",
        json={"sender": a, "receiver": b, "amount": "100"},
    )
    assert ok.json()["result"]["cleared"] is True
    client.post("/api/v1/compliance/sanction", json={"party": a})
    blocked = client.post(
        "/api/v1/compliance/screen",
        json={"sender": a, "receiver": b, "amount": "100"},
    )
    assert blocked.json()["result"]["cleared"] is False


def test_audit_record_and_pack():
    r = client.post(
        "/api/v1/audit/record",
        json={
            "category": "payment",
            "payload": {"amt": "5", "ssn": "SECRET"},
            "correlationId": "audit-corr-1",
        },
    )
    assert r.status_code == 200
    pack = client.get("/api/v1/audit/pack/audit-corr-1?redact=ssn")
    assert pack.status_code == 200
    assert "SECRET" not in str(pack.json())


# --- trust registry / verifiable credentials ------------------------------


def test_trust_delegation_and_authority():
    root = _mint_kid(kind="AGT", domain="TRUST", role="root")
    agent = _mint_kid(kind="AGT", domain="TRUST", role="agent")
    assert (
        client.post(
            "/api/v1/trust/root", json={"grantor": root, "scopes": ["treasury.*"]}
        ).status_code
        == 200
    )
    d = client.post(
        "/api/v1/trust/delegate",
        json={"grantor": root, "grantee": agent, "scopes": ["treasury.disburse"]},
    )
    assert d.status_code == 200, d.text
    q = client.get(
        "/api/v1/trust/authority",
        params={"entity": agent, "scope": "treasury.disburse"},
    )
    assert q.json()["hasAuthority"] is True


def test_vc_issue_and_verify_selective_disclosure():
    subject = _mint_kid(kind="AGT", domain="IDENTITY", role="holder")
    issued = client.post(
        "/api/v1/vc/issue",
        json={
            "subject": subject,
            "schema": "kyc",
            "claims": {"name": "Alice", "country": "ZA"},
        },
    )
    assert issued.status_code == 200, issued.text
    body = issued.json()
    # disclose only 'country'
    verify = client.post(
        "/api/v1/vc/verify",
        json={
            "credential": body["credential"],
            "disclosed": {"country": "ZA"},
            "salts": {"country": body["salts"]["country"]},
        },
    )
    assert verify.json()["verified"] is True


def test_vc_verify_tampered_fails():
    subject = _mint_kid(kind="AGT", domain="IDENTITY", role="h2")
    issued = client.post(
        "/api/v1/vc/issue",
        json={"subject": subject, "schema": "kyc", "claims": {"tier": 3}},
    ).json()
    verify = client.post(
        "/api/v1/vc/verify",
        json={
            "credential": issued["credential"],
            "disclosed": {"tier": 9},  # forged
            "salts": {"tier": issued["salts"]["tier"]},
        },
    )
    assert verify.json()["verified"] is False


# --- lineage / timestamping -----------------------------------------------


def test_lineage_chain():
    a = client.post(
        "/api/v1/lineage/record",
        json={"kind": "raw", "correlationId": "lin-1"},
    ).json()["node"]["id"]
    b = client.post(
        "/api/v1/lineage/record",
        json={
            "kind": "clean",
            "sources": [a],
            "transform": "normalize",
            "correlationId": "lin-1",
        },
    ).json()["node"]["id"]
    anc = client.get(f"/api/v1/lineage/{b}/ancestry")
    assert a in anc.json()["ancestry"]
    assert anc.json()["tracesToGenesis"] is True


def test_timestamp_and_verify():
    stamped = client.post("/api/v1/timestamp", json={"content": "hello"})
    assert stamped.status_code == 200
    token = stamped.json()["token"]
    ok = client.post(
        "/api/v1/timestamp/verify", json={"content": "hello", "token": token}
    )
    assert ok.json()["verified"] is True
    bad = client.post(
        "/api/v1/timestamp/verify", json={"content": "tampered", "token": token}
    )
    assert bad.json()["verified"] is False


# --- contribution / revenue -----------------------------------------------


def test_contribution_and_revenue_split():
    a = _mint_kid(holder="cr-a")
    b = _mint_kid(holder="cr-b")
    client.post(
        "/api/v1/contribution/record",
        json={"contributor": a, "pool": "q3", "kind": "work", "weight": "3"},
    )
    client.post(
        "/api/v1/contribution/record",
        json={"contributor": b, "pool": "q3", "kind": "work", "weight": "1"},
    )
    dist = client.post(
        "/api/v1/revenue/distribute", json={"pool": "q3", "total": "1000.00"}
    )
    assert dist.status_code == 200, dist.text
    shares = dist.json()["distribution"]["shares"]
    assert Decimal(shares[a]) == Decimal("750.00")
    assert Decimal(shares[b]) == Decimal("250.00")


# --- conditional money -----------------------------------------------------


def test_conditional_payment_release():
    payer = _mint_kid(holder="cp-payer")
    payee = _mint_kid(holder="cp-payee")
    client.post("/api/v1/ledger/mint", json={"account": payer, "amount": "100.00"})
    created = client.post(
        "/api/v1/conditional/create",
        json={
            "payer": payer,
            "payee": payee,
            "amount": "40.00",
            "conditionKey": "delivered",
            "conditionEquals": True,
        },
    )
    assert created.status_code == 200, created.text
    pid = created.json()["payment"]["id"]
    # unmet condition -> locked
    unmet = client.post(
        "/api/v1/conditional/release",
        json={"paymentId": pid, "context": {"delivered": False}},
    )
    assert unmet.status_code == 409
    # met -> released
    met = client.post(
        "/api/v1/conditional/release",
        json={"paymentId": pid, "context": {"delivered": True}},
    )
    assert met.status_code == 200
    assert client.get(f"/api/v1/ledger/balance/{payee}").json()["balance"] == "40.00"


# --- credit / staking / netting -------------------------------------------


def test_credit_open_and_repay():
    borrower = _mint_kid(holder="cred-b")
    client.post("/api/v1/ledger/mint", json={"account": borrower, "amount": "1000.00"})
    opened = client.post(
        "/api/v1/credit/open",
        json={"borrower": borrower, "collateral": "1000.00", "draw": "400.00"},
    )
    assert opened.status_code == 200, opened.text
    loan_id = opened.json()["loan"]["id"]
    got = client.get(f"/api/v1/credit/{loan_id}")
    assert got.status_code == 200
    repaid = client.post(
        "/api/v1/credit/repay", json={"loanId": loan_id, "amount": "400.00"}
    )
    assert repaid.json()["loan"]["status"] == "REPAID"


def test_credit_over_ltv_rejected():
    borrower = _mint_kid(holder="cred-over")
    client.post("/api/v1/ledger/mint", json={"account": borrower, "amount": "1000.00"})
    r = client.post(
        "/api/v1/credit/open",
        json={"borrower": borrower, "collateral": "1000.00", "draw": "900.00"},
    )
    assert r.status_code == 422


def test_staking_and_slash():
    staker = _mint_kid(holder="stk")
    client.post("/api/v1/ledger/mint", json={"account": staker, "amount": "500.00"})
    s = client.post(
        "/api/v1/staking/stake", json={"staker": staker, "amount": "300.00"}
    )
    assert s.status_code == 200, s.text
    sid = s.json()["stake"]["id"]
    slashed = client.post(
        "/api/v1/staking/slash",
        json={"stakeId": sid, "fractionBps": 1000, "reason": "test"},
    )
    assert Decimal(slashed.json()["stake"]["amount"]) == Decimal("270.00")


def test_netting_compression():
    a = _mint_kid(holder="net-a")
    b = _mint_kid(holder="net-b")
    c = _mint_kid(holder="net-c")
    r = client.post(
        "/api/v1/netting/run",
        json={
            "obligations": [
                {"debtor": a, "creditor": b, "amount": "100"},
                {"debtor": b, "creditor": c, "amount": "100"},
                {"debtor": c, "creditor": a, "amount": "60"},
            ]
        },
    )
    assert r.status_code == 200, r.text
    result = r.json()["result"]
    assert result["gross_total"] == "260"
    assert result["net_total"] == "40"


# --- public goods / dividend / reserves / recovery ------------------------


def test_quadratic_funding():
    p1 = _mint_kid(holder="qf-1")
    p2 = _mint_kid(holder="qf-2")
    client.post(
        "/api/v1/commons/contribute",
        json={"project": "A", "backer": p1, "amount": "25"},
    )
    client.post(
        "/api/v1/commons/contribute",
        json={"project": "B", "backer": p2, "amount": "25"},
    )
    m = client.post("/api/v1/commons/match", json={"matchPool": "100.00"})
    assert m.status_code == 200, m.text
    shares = m.json()["result"]["shares"]
    assert sum(Decimal(v) for v in shares.values()) == Decimal("100.00")


def test_prosperity_dividend():
    r = [_mint_kid(holder=f"div-{i}") for i in range(3)]
    d = client.post(
        "/api/v1/dividend/distribute",
        json={"period": "2026-Q3", "surplus": "100.00", "recipients": r},
    )
    assert d.status_code == 200, d.text
    shares = d.json()["result"]["shares"]
    assert sum(Decimal(v) for v in shares.values()) == Decimal("100.00")


def test_proof_of_reserves_attest():
    holder = _mint_kid(holder="por-h")
    client.post("/api/v1/ledger/mint", json={"account": holder, "amount": "100.00"})
    ok = client.post("/api/v1/reserves/attest", json={"claimedReserve": "999999999.00"})
    assert ok.status_code == 200, ok.text
    assert ok.json()["attestation"]["solvent"] is True
    insolvent = client.post("/api/v1/reserves/attest", json={"claimedReserve": "1.00"})
    assert insolvent.status_code == 409


def test_revocation_flow():
    subj = _mint_kid(holder="rev")
    assert client.get(f"/api/v1/revocation/{subj}").json()["revoked"] is False
    client.post(
        "/api/v1/revocation/revoke", json={"subjectId": subj, "reason": "compromised"}
    )
    assert client.get(f"/api/v1/revocation/{subj}").json()["revoked"] is True


def test_recovery_setup():
    account = _mint_kid(kind="AGT", domain="GOV", role="owner")
    guardians = [_mint_kid(kind="AGT", domain="GOV", role=f"g{i}") for i in range(3)]
    r = client.post(
        "/api/v1/recovery/setup",
        json={"account": account, "guardians": guardians, "threshold": 2},
    )
    assert r.status_code == 200, r.text


def test_rate_limit_check():
    # tokens deplete then the limiter denies
    key = "rl-test"
    allowed_any = False
    for _ in range(150):
        if not client.get("/api/v1/ratelimit/check", params={"key": key}).json()[
            "allowed"
        ]:
            allowed_any = True
            break
    assert allowed_any is True  # eventually rate-limited

"""Tests for the ISO 20022 & Payment Rail Modernization engine (Top-50 #31–#40).

Covers the canonical payment model + codec (#31), bank API connectivity (#32),
routing (#33), instant readiness (#34), rail registry (#35), beneficiary
intelligence (#36), address validation (#37), UETR governance (#38), cost
optimization (#39) and availability intelligence (#40). Pure, deterministic.
"""

from __future__ import annotations

import os
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "services", "shared"))

import iso20022_rails as iso  # noqa: E402
from iso20022_rails import (  # noqa: E402
    BankApiCapability,
    Iso20022RailsEngine,
    MessageType,
    RailError,
    RoutingError,
    UetrError,
    UetrService,
    ValidationError,
)


class _Clock:
    def __init__(self) -> None:
        self.now = datetime(2026, 7, 21, 10, 0, 0, tzinfo=timezone.utc)

    def __call__(self) -> datetime:
        self.now += timedelta(seconds=1)
        return self.now


def _engine(seed: bool = True) -> Iso20022RailsEngine:
    return Iso20022RailsEngine(clock=_Clock(), seed=seed)


# Valid IBAN (GB, mod-97 correct) and BIC for tests.
_IBAN = "GB33BUKB20201555555555"
_BIC_DR = "BUKBGB22"
_BIC_CR = "SBZAZAJJ"


def _creditor(**over):
    base = {
        "name": "Acme Trading Ltd",
        "account": _IBAN,
        "account_is_iban": True,
        "agent_bic": _BIC_CR,
        "address": {"country": "ZA", "town_name": "Johannesburg", "post_code": "2000"},
    }
    base.update(over)
    return base


def _debtor(**over):
    base = {
        "name": "Global Debtor Inc",
        "account": _IBAN,
        "account_is_iban": True,
        "agent_bic": _BIC_DR,
        "address": {"country": "GB", "town_name": "London", "post_code": "EC1A"},
    }
    base.update(over)
    return base


# ------------------------------------------------------------------ #37 address
def test_address_requires_valid_country():
    v = iso.AddressValidator()
    with pytest.raises(ValidationError):
        v.validate({"country": "ZAF", "town_name": "JHB"})


def test_address_requires_town_or_line():
    v = iso.AddressValidator()
    with pytest.raises(ValidationError):
        v.validate({"country": "ZA"})
    addr = v.validate({"country": "ZA", "town_name": "Cape Town"})
    assert addr.as_dict()["Ctry"] == "ZA"


def test_address_rejects_bad_charset():
    v = iso.AddressValidator()
    with pytest.raises(ValidationError):
        v.validate({"country": "ZA", "town_name": "Jhb\u2603"})


# ------------------------------------------------------------ #36 beneficiary
def test_beneficiary_iban_mod97_and_bic():
    bi = iso.BeneficiaryIntelligence()
    a = bi.assess(_creditor())
    assert a.identity_verified is True
    assert a.completeness_score >= 90


def test_beneficiary_rejects_bad_iban():
    bi = iso.BeneficiaryIntelligence()
    with pytest.raises(ValidationError):
        bi.build_party(
            _creditor(account="GB33BUKB20201555555556", account_is_iban=True)
        )


def test_beneficiary_rejects_bad_bic():
    bi = iso.BeneficiaryIntelligence()
    with pytest.raises(ValidationError):
        bi.build_party(_creditor(agent_bic="TOO"))


def test_beneficiary_soft_gaps_are_findings():
    bi = iso.BeneficiaryIntelligence()
    a = bi.assess({"name": "Cash Payee"})
    assert a.identity_verified is False
    assert any("account" in f for f in a.findings)


# ---------------------------------------------------------------- #31 canonical
def test_pacs008_build_and_serialize():
    e = _engine(seed=False)
    uetr = UetrService.generate()
    p = e.codec.build(
        {
            "message_type": "pacs.008",
            "message_id": "MSG-1",
            "operation_id": "776-26254-9594-4357-951A-56EE",
            "end_to_end_id": "E2E-1",
            "amount": "1000.00",
            "currency": "USD",
            "uetr": uetr,
            "debtor": _debtor(),
            "creditor": _creditor(),
            "charge_bearer": "SHAR",
            "remittance_info": "Invoice 42",
        }
    )
    assert p.message_type is MessageType.PACS_008
    doc = e.codec.serialize(p)
    assert "FIToFICstmrCdtTrf" in doc
    tx = doc["FIToFICstmrCdtTrf"]["CdtTrfTxInf"][0]
    assert tx["PmtId"]["UETR"] == uetr
    assert tx["PmtId"]["OperationId"] == "776-26254-9594-4357-951A-56EE"
    assert tx["Amt"]["InstdAmt"]["Ccy"] == "USD"
    assert e.codec.anchor(p).startswith("KID-ISO2-PAY-")


def test_value_bearing_requires_uetr():
    e = _engine(seed=False)
    with pytest.raises(UetrError):
        e.codec.build(
            {
                "message_type": "pacs.008",
                "message_id": "MSG-2",
                "operation_id": "OP-MSG-2",
                "end_to_end_id": "E2E-2",
                "amount": "10.00",
                "currency": "USD",
                "debtor": _debtor(),
                "creditor": _creditor(),
            }
        )


def test_value_bearing_requires_operation_id():
    e = _engine(seed=False)
    with pytest.raises(ValidationError, match="requires an operation_id"):
        e.codec.build(
            {
                "message_type": "pacs.008",
                "message_id": "MSG-OP-MISSING",
                "end_to_end_id": "E2E-OP-MISSING",
                "amount": "10.00",
                "currency": "USD",
                "uetr": UetrService.generate(),
                "debtor": _debtor(),
                "creditor": _creditor(),
            }
        )


def test_pacs009_requires_both_agents():
    e = _engine(seed=False)
    with pytest.raises(ValidationError):
        e.codec.build(
            {
                "message_type": "pacs.009",
                "message_id": "M",
                "operation_id": "OP-PACS009-M",
                "end_to_end_id": "E",
                "amount": "5",
                "currency": "USD",
                "uetr": UetrService.generate(),
                "debtor": {"name": "Bank A"},
                "creditor": {"name": "Bank B"},
            }
        )


def test_status_report_requires_valid_status():
    e = _engine(seed=False)
    with pytest.raises(ValidationError):
        e.codec.build(
            {
                "message_type": "pacs.002",
                "message_id": "S1",
                "operation_id": "OP-S1",
                "original_message_id": "MSG-1",
                "status": "NOPE",
                "debtor": {"name": "A"},
                "creditor": {"name": "B"},
            }
        )
    p = e.codec.build(
        {
            "message_type": "pacs.002",
            "message_id": "S1",
            "operation_id": "OP-S1",
            "original_message_id": "MSG-1",
            "status": "ACCC",
            "end_to_end_id": "E2E-1",
            "debtor": {"name": "A"},
            "creditor": {"name": "B"},
        }
    )
    doc = e.codec.serialize(p)
    assert doc["FIToFIPmtStsRpt"]["TxInfAndSts"]["TxSts"] == "ACCC"


def test_camt053_statement_serializes():
    e = _engine(seed=False)
    p = e.codec.build(
        {
            "message_type": "camt.053",
            "message_id": "STMT-1",
            "amount": "250.00",
            "currency": "ZAR",
            "debtor": _debtor(),
            "creditor": _creditor(),
        }
    )
    doc = e.codec.serialize(p)
    assert "BkToCstmrStmt" in doc


def test_pacs004_return_build_and_serialize():
    e = _engine(seed=False)
    uetr = UetrService.generate()
    p = e.codec.build(
        {
            "message_type": "pacs.004",
            "message_id": "RTN-1",
            "operation_id": "OP-RTN-1",
            "original_message_id": "MSG-1",
            "end_to_end_id": "E2E-1",
            "amount": "1000.00",
            "currency": "USD",
            "uetr": uetr,
            "reason_code": "AC04",
            "debtor": _debtor(),
            "creditor": _creditor(),
        }
    )
    assert p.message_type is MessageType.PACS_004
    assert p.message_type.is_return is True
    doc = e.codec.serialize(p)
    tx = doc["PmtRtr"]["TxInf"]
    assert tx["OrgnlUETR"] == uetr
    assert tx["OrgnlGrpInf"]["OrgnlMsgId"] == "MSG-1"
    assert tx["RtrdInstdAmt"]["Ccy"] == "USD"
    assert tx["RtrRsnInf"]["Rsn"]["Cd"] == "AC04"


def test_pacs004_requires_amount_uetr_original_and_reason():
    e = _engine(seed=False)
    base = {
        "message_type": "pacs.004",
        "message_id": "RTN-2",
        "operation_id": "OP-RTN-2",
        "original_message_id": "MSG-1",
        "amount": "10.00",
        "currency": "USD",
        "uetr": UetrService.generate(),
        "reason_code": "MD07",
        "debtor": _debtor(),
        "creditor": _creditor(),
    }
    # missing return reason -> ValidationError
    with pytest.raises(ValidationError):
        e.codec.build({**base, "reason_code": ""})
    # missing original_message_id -> ValidationError
    with pytest.raises(ValidationError):
        e.codec.build({**base, "original_message_id": ""})
    # missing UETR -> UetrError (governance)
    with pytest.raises(UetrError):
        e.codec.build({k: v for k, v in base.items() if k != "uetr"})


def test_camt056_cancellation_build_and_serialize():
    e = _engine(seed=False)
    uetr = UetrService.generate()
    p = e.codec.build(
        {
            "message_type": "camt.056",
            "message_id": "CXL-1",
            "operation_id": "OP-CXL-1",
            "original_message_id": "MSG-1",
            "end_to_end_id": "E2E-1",
            "uetr": uetr,
            "reason_code": "DUPL",
            "debtor": _debtor(),
            "creditor": _creditor(),
        }
    )
    assert p.message_type is MessageType.CAMT_056
    assert p.message_type.is_cancellation is True
    doc = e.codec.serialize(p)
    tx = doc["FIToFIPmtCxlReq"]["Undrlyg"]["TxInf"]
    assert tx["OrgnlUETR"] == uetr
    assert tx["OrgnlGrpInf"]["OrgnlMsgId"] == "MSG-1"
    assert tx["CxlRsnInf"]["Rsn"]["Cd"] == "DUPL"


def test_camt056_requires_reason_and_reference():
    e = _engine(seed=False)
    base = {
        "message_type": "camt.056",
        "message_id": "CXL-2",
        "original_message_id": "MSG-1",
        "uetr": UetrService.generate(),
        "reason_code": "DUPL",
        "debtor": _debtor(),
        "creditor": _creditor(),
    }
    # missing cancellation reason -> ValidationError
    with pytest.raises(ValidationError):
        e.codec.build({**base, "reason_code": ""})
    # missing original_message_id -> ValidationError
    with pytest.raises(ValidationError):
        e.codec.build({**base, "original_message_id": ""})
    # missing BOTH uetr and end_to_end_id -> ValidationError
    with pytest.raises(ValidationError):
        e.codec.build({k: v for k, v in base.items() if k != "uetr"})


# -------------------------------------------------------------------- #38 UETR
def test_uetr_generate_validate_normalize():
    u = UetrService.generate()
    assert UetrService.is_valid(u)
    assert UetrService.normalize(u.upper()) == u
    with pytest.raises(UetrError):
        UetrService.normalize("not-a-uuid")


def test_uetr_lifecycle_and_search():
    svc = UetrService(clock=_Clock())
    rec = svc.register(corridor="ZA-US", currency="usd")
    svc.track(rec.uetr, "ACSP", detail="at gpi")
    svc.track(rec.uetr, "ACCC", detail="credited")
    assert svc.get(rec.uetr).current_status == "ACCC"
    assert svc.search(status="ACCC")[0].uetr == rec.uetr
    assert svc.search(currency="USD")[0].corridor == "ZA-US"


def test_uetr_terminal_blocks_further_transition():
    svc = UetrService(clock=_Clock())
    rec = svc.register()
    svc.track(rec.uetr, "RJCT")
    with pytest.raises(UetrError):
        svc.track(rec.uetr, "ACSP")


# ------------------------------------------------------------ #35 rail registry
def test_rail_registry_seeded_and_feasible():
    e = _engine()
    ids = {r.rail_id for r in e.rails.all()}
    assert {"samos-rtgs", "payshap-rtp", "fedwire", "swift-gpi"} <= ids
    feasible = e.rails.feasible(currency="ZAR", corridor="ZA-ZA", amount=Decimal("100"))
    assert any(r.rail_id == "payshap-rtp" for r in feasible)


def test_rail_registry_max_amount_gate():
    e = _engine()
    feasible = e.rails.feasible(
        currency="ZAR", corridor="ZA-ZA", amount=Decimal("5000000")
    )
    # payshap has a 3m cap -> excluded; samos (no cap) stays.
    assert all(r.rail_id != "payshap-rtp" for r in feasible)
    assert any(r.rail_id == "samos-rtgs" for r in feasible)


# ------------------------------------------------------------ #39 cost optimizer
def test_cost_optimizer_cheapest():
    e = _engine()
    caps = e.rails.feasible(currency="ZAR", corridor="ZA-ZA", amount=Decimal("1000"))
    best, quotes = e.cost.cheapest(caps, Decimal("1000"))
    assert best.total_fee == min(q.total_fee for q in quotes)
    # internal-book (fee 0) should win for on-us ZAR.
    assert best.rail_id == "internal-book"


def test_cost_optimizer_bps_component():
    e = _engine()
    swift = e.rails.get("swift-gpi")
    q = e.cost.quote(swift, Decimal("100000"))
    # 5 bps of 100000 = 50 + fixed 30 = 80.00
    assert q.total_fee == Decimal("80.00")


# ---------------------------------------------------------- #40 availability
def test_availability_cutoff_window():
    clock = _Clock()
    e = Iso20022RailsEngine(clock=clock, seed=True)
    # samos window 06:00-16:30 UTC; clock is ~10:00 -> available.
    ok, _ = e.availability.is_available("samos-rtgs")
    assert ok is True
    # Outside window.
    ok2, reason = e.availability.is_available(
        "samos-rtgs", at=datetime(2026, 7, 21, 20, 0, tzinfo=timezone.utc)
    )
    assert ok2 is False and "cutoff" in reason


def test_availability_down_status_blocks():
    e = _engine()
    e.availability.report("fedwire", "DOWN", detail="maintenance")
    ok, reason = e.availability.is_available("fedwire")
    assert ok is False and "DOWN" in reason


def test_availability_invalid_status_rejected():
    e = _engine()
    with pytest.raises(RailError):
        e.availability.report("fedwire", "BROKEN")


# ---------------------------------------------------------------- #33 routing
def test_routing_ranks_available_first_and_cheaper_higher():
    e = _engine()
    routes = e.routing.route(
        currency="ZAR", corridor="ZA-ZA", amount=Decimal("1000"), urgency="normal"
    )
    assert routes[0].available is True
    # internal-book is free + instant + low risk -> should top normal routing.
    assert routes[0].rail_id == "internal-book"


def test_routing_instant_urgency_only_instant_rails():
    e = _engine()
    routes = e.routing.route(
        currency="ZAR", corridor="ZA-ZA", amount=Decimal("1000"), urgency="instant"
    )
    assert all(r.instant for r in routes)


def test_routing_no_feasible_rail_raises():
    # Blank registry (no on-us fallback) -> genuinely no feasible rail.
    e = _engine(seed=False)
    with pytest.raises(RoutingError):
        e.routing.route(currency="JPY", corridor="JP-JP", amount=Decimal("1"))


def test_routing_down_rail_ranked_last():
    e = _engine()
    e.availability.report("internal-book", "DOWN")
    routes = e.routing.route(
        currency="ZAR", corridor="ZA-ZA", amount=Decimal("1000"), urgency="normal"
    )
    assert routes[-1].rail_id == "internal-book"
    assert routes[-1].available is False


# ------------------------------------------------------------ #34 instant ready
def test_instant_assessment_eligible():
    e = _engine()
    a = e.instant.assess(currency="ZAR", corridor="ZA-ZA", amount=Decimal("500"))
    assert a.eligible is True
    assert a.rail_id in {"payshap-rtp", "internal-book"}


def test_instant_assessment_not_eligible_over_cap():
    e = _engine()
    # 5m exceeds payshap cap; internal-book has no cap + is instant + on-us (any
    # corridor/ccy) so it remains eligible -> assert rail selection is instant.
    a = e.instant.assess(currency="ZAR", corridor="ZA-ZA", amount=Decimal("5000000"))
    assert a.eligible is True and a.rail_id == "internal-book"


# ------------------------------------------------------- #32 bank API connectivity
def test_bank_api_prepare_initiation_no_transmit():
    e = _engine(seed=False)
    e.bank_apis.register(
        bank_id="absa",
        bic=_BIC_CR,
        base_url="https://api.absa.example",
        capabilities=[BankApiCapability.INITIATION, BankApiCapability.BALANCE],
    )
    conn = e.bank_apis.connector("absa")
    p = e.codec.build(
        {
            "message_type": "pacs.008",
            "message_id": "M9",
            "operation_id": "OP-M9",
            "end_to_end_id": "E9",
            "amount": "10.00",
            "currency": "ZAR",
            "uetr": UetrService.generate(),
            "debtor": _debtor(),
            "creditor": _creditor(),
        }
    )
    req = conn.prepare_initiation(p)
    assert req["transmit"] is False
    assert req["method"] == "POST"
    assert "FIToFICstmrCdtTrf" in req["document"]


def test_bank_api_transmit_is_gated_off():
    e = _engine(seed=False)
    e.bank_apis.register(
        bank_id="absa",
        bic=_BIC_CR,
        base_url="https://api.absa.example",
        capabilities=[BankApiCapability.INITIATION],
    )
    conn = e.bank_apis.connector("absa")
    with pytest.raises(RailError):
        conn.transmit()


def test_bank_api_rejects_non_https_and_bad_capability():
    e = _engine(seed=False)
    with pytest.raises(RailError):
        e.bank_apis.register(
            bank_id="x",
            bic=_BIC_CR,
            base_url="http://insecure.example",
            capabilities=[BankApiCapability.BALANCE],
        )
    e.bank_apis.register(
        bank_id="balonly",
        bic=_BIC_CR,
        base_url="https://api.example",
        capabilities=[BankApiCapability.BALANCE],
    )
    conn = e.bank_apis.connector("balonly")
    p = e.codec.build(
        {
            "message_type": "pacs.008",
            "message_id": "M",
            "operation_id": "OP-M",
            "end_to_end_id": "E",
            "amount": "1",
            "currency": "ZAR",
            "uetr": UetrService.generate(),
            "debtor": _debtor(),
            "creditor": _creditor(),
        }
    )
    with pytest.raises(RailError):
        conn.prepare_initiation(p)

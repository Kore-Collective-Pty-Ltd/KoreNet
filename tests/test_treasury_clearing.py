"""Full test suite for the Segregated Treasury Clearing Core (no stubs).

Covers: money exactness, UETR 36-alnum invariant, domain registry, policy
(purity / payroll ring-fence / domain matrix), no-bypass gate, the full clearing
pipeline (validate->clear->settle->post), funding hold, clearing zero-balance,
intraday liquidity positions, EOD sweep/ZBA, and the FastAPI router.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from korenet_infrastructure.treasury_clearing import (
    AccountDomain,
    ClearingControlOrchestrator,
    ClearingState,
    DomainAccount,
    FlowType,
    Money,
    TreasuryClearingService,
)
from korenet_infrastructure.treasury_clearing.adapters import (
    BankAdapterError,
    BankAdapterRegistry,
    LedgerReferenceAdapter,
    PaymentInstruction,
)
from korenet_infrastructure.treasury_clearing.beneficiary import (
    Beneficiary,
    BeneficiaryValidator,
    PostalAddress,
    iban_is_valid,
)
from korenet_infrastructure.treasury_clearing.calendar import (
    OperatingCalendarService,
    RailWindow,
)
from korenet_infrastructure.treasury_clearing.deadletter import (
    DeadLetterStatus,
    RetryReplayEngine,
)
from korenet_infrastructure.treasury_clearing.errors import (
    InsufficientFundingError,
    NoBypassViolation,
    PayrollRingFenceViolation,
    PurityViolation,
    TreasuryPolicyViolation,
    UetrAnchorConflict,
    UetrFormatError,
    UetrWireFormatError,
)
from korenet_infrastructure.treasury_clearing.forecasting import (
    CashFlowDirection,
    CashFlowEvent,
)
from korenet_infrastructure.treasury_clearing.iso20022 import (
    CanonicalEntry,
    CanonicalPayment,
    Iso20022Serializer,
)
from korenet_infrastructure.treasury_clearing.migration import RoutingMode
from korenet_infrastructure.treasury_clearing.money import MoneyError, parse_amount
from korenet_infrastructure.treasury_clearing.multiparty import (
    Allocation,
    MultiPartyError,
    MultiPartyState,
)
from korenet_infrastructure.treasury_clearing.payout import PayoutRequest
from korenet_infrastructure.treasury_clearing.queue import QueueError, QueueStatus
from korenet_infrastructure.treasury_clearing.routing import (
    NoEligibleRailError,
    RailDecisionEngine,
    Urgency,
)
from korenet_infrastructure.treasury_clearing.store import LedgerStore
from korenet_infrastructure.treasury_clearing.store_pg import (
    LedgerBackendUnavailable,
    build_ledger_store,
)
from korenet_infrastructure.treasury_clearing.stress import ScenarioType, StressScenario
from korenet_infrastructure.treasury_clearing.uetr import UetrService

ZAR = "ZAR"


def _fresh_service() -> TreasuryClearingService:
    svc = TreasuryClearingService()
    svc.register_topology(
        [
            DomainAccount("CORE", AccountDomain.TREASURY_CORE, ZAR, sweep_target=True),
            DomainAccount("CLR", AccountDomain.CLEARING, ZAR),
            DomainAccount("SWITCH", AccountDomain.SWITCH_INFLOW, ZAR),
            DomainAccount("SETTLE", AccountDomain.SETTLEMENT_OUT, ZAR),
            DomainAccount("PAY", AccountDomain.PAYROLL, ZAR),
            DomainAccount("OPS", AccountDomain.CORPORATE_OPS, ZAR),
        ]
    )
    return svc


# ── money ────────────────────────────────────────────────────────────────
def test_parse_amount_exact():
    assert parse_amount("100.00", ZAR) == 10000
    assert parse_amount("0.01", ZAR) == 1
    assert parse_amount(5, "JPY") == 5  # zero-exponent currency


def test_parse_amount_rejects_overprecision():
    with pytest.raises(MoneyError):
        parse_amount("1.005", ZAR)  # 3dp for a 2dp currency -> fail closed
    with pytest.raises(MoneyError):
        parse_amount("1.5", "JPY")  # fractional yen


def test_money_arithmetic_and_currency_guard():
    a = Money.of("10.00", ZAR)
    b = Money.of("2.50", ZAR)
    assert (a + b).minor == 1250
    assert (a - b).minor == 750
    with pytest.raises(MoneyError):
        _ = a + Money.of("1.00", "USD")


# ── UETR ───────────────────────────────────────────────────────────────────
def test_uetr_generate_is_36_alnum():
    u = UetrService()
    for _ in range(50):
        val = u.generate()
        assert len(val) == 36
        assert val.isalnum()
        assert "-" not in val
        assert u.is_valid(val)


def test_uetr_prefix_preserves_length():
    u = UetrService()
    val = u.generate(prefix="ZARSAM")
    assert len(val) == 36
    assert val.startswith("ZARSAM")


def test_uetr_normalize_rejects_uuid_hyphen_form():
    u = UetrService()
    # Standard hyphenated UUID -> 32 hex after hyphen removal -> not 36 -> reject.
    with pytest.raises(UetrFormatError):
        u.normalize("aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee")


def test_uetr_validate_rejects_non_canonical():
    u = UetrService()
    with pytest.raises(UetrFormatError):
        u.validate("short")
    with pytest.raises(UetrFormatError):
        u.validate("A" * 35)


def test_uetr_trace_records_hops():
    u = UetrService()
    val = u.generate()
    u.record_hop(val, "CLEARED", "clr1")
    u.record_hop(val, "SETTLED", "clr1")
    trace = u.get_trace(val)
    assert trace is not None
    assert [h["stage"] for h in trace.hops] == ["CLEARED", "SETTLED"]


# ── UETR SWIFT wire anchoring (Option A) ─────────────────────────────────
VALID_WIRE = "aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee"


def test_uetr_wire_validates_canonical_swift_uuidv4():
    u = UetrService()
    assert u.is_valid_wire(VALID_WIRE)
    assert u.validate_wire(VALID_WIRE) == VALID_WIRE


def test_uetr_wire_rejects_non_canonical_forms():
    u = UetrService()
    # uppercase, wrong version nibble, wrong variant, missing hyphens, 36-alnum.
    for bad in (
        "AAAAAAAA-BBBB-4CCC-8DDD-EEEEEEEEEEEE",  # uppercase
        "aaaaaaaa-bbbb-3ccc-8ddd-eeeeeeeeeeee",  # version 3
        "aaaaaaaa-bbbb-4ccc-7ddd-eeeeeeeeeeee",  # variant 7
        "aaaaaaaabbbb4ccc8dddeeeeeeeeeeee",  # no hyphens / 31 chars
        "A" * 36,  # internal 36-alnum is not wire
    ):
        assert not u.is_valid_wire(bad)
        with pytest.raises(UetrWireFormatError):
            u.validate_wire(bad)


def test_uetr_anchor_links_wire_without_mutating_internal():
    u = UetrService()
    internal = u.generate()
    trace = u.anchor_wire(internal, VALID_WIRE)
    # internal stays canonical 36-alnum no-hyphen
    assert len(internal) == 36 and internal.isalnum() and "-" not in internal
    assert trace.wire_uetr == VALID_WIRE
    assert u.wire_for(internal) == VALID_WIRE
    assert trace.to_dict()["wire_uetr"] == VALID_WIRE


def test_uetr_anchor_is_idempotent_for_same_wire():
    u = UetrService()
    internal = u.generate()
    u.anchor_wire(internal, VALID_WIRE)
    # anchoring the same wire again is a no-op, not a conflict
    assert u.anchor_wire(internal, VALID_WIRE).wire_uetr == VALID_WIRE


def test_uetr_anchor_conflict_is_fail_closed():
    u = UetrService()
    internal = u.generate()
    u.anchor_wire(internal, VALID_WIRE)
    other_wire = "11111111-2222-4333-9444-555555555555"
    with pytest.raises(UetrAnchorConflict):
        u.anchor_wire(internal, other_wire)


def test_uetr_anchor_rejects_bad_internal_and_bad_wire():
    u = UetrService()
    internal = u.generate()
    with pytest.raises(UetrWireFormatError):
        u.anchor_wire(internal, "not-a-uuid")
    with pytest.raises(UetrFormatError):
        u.anchor_wire("short", VALID_WIRE)


def test_uetr_wire_for_unknown_is_none():
    u = UetrService()
    assert u.wire_for(u.generate()) is None


def test_uetr_generate_wire_is_canonical_and_anchorable():
    u = UetrService()
    wire = u.generate_wire()
    # generated value is a valid SWIFT wire UETR and round-trips through validate
    assert u.is_valid_wire(wire)
    assert u.validate_wire(wire) == wire
    # and it can anchor an internal UETR without any manual formatting
    internal = u.generate()
    assert u.anchor_wire(internal, wire).wire_uetr == wire


def test_uetr_generate_wire_is_unique_and_distinct_from_internal():
    u = UetrService()
    wires = {u.generate_wire() for _ in range(200)}
    assert len(wires) == 200  # cryptographically unique, no collisions
    # a wire UETR is never accepted as an internal UETR and vice-versa
    for w in list(wires)[:5]:
        assert not u.is_valid(w)
    assert not u.is_valid_wire(u.generate())


# ── domain registry ────────────────────────────────────────────────────────
def test_domain_immutability():
    svc = _fresh_service()
    with pytest.raises(Exception):
        svc.register_account(DomainAccount("SWITCH", AccountDomain.SETTLEMENT_OUT, ZAR))


def test_duplicate_sweep_target_rejected():
    svc = _fresh_service()
    with pytest.raises(Exception):
        svc.register_account(
            DomainAccount("CORE2", AccountDomain.TREASURY_CORE, ZAR, sweep_target=True)
        )


# ── policy: purity #23 ─────────────────────────────────────────────────────
def test_purity_blocks_operational_touching_core():
    svc = _fresh_service()
    with pytest.raises(PurityViolation):
        svc.policy_engine.validate_flow(FlowType.OUTBOUND, "CORE", "EXT")
    with pytest.raises(PurityViolation):
        svc.policy_engine.validate_flow(FlowType.INBOUND, "EXT", "CORE")


def test_purity_allows_prefund_and_sweep_through_core():
    svc = _fresh_service()
    svc.policy_engine.validate_flow(FlowType.PREFUND, "CORE", "SETTLE")
    svc.policy_engine.validate_flow(FlowType.SWEEP, "SETTLE", "CORE")


# ── policy: payroll ring-fence #24 ─────────────────────────────────────────
def test_payroll_ringfence_blocks_cross_domain():
    svc = _fresh_service()
    # A non-payroll flow may not touch the payroll account.
    with pytest.raises(PayrollRingFenceViolation):
        svc.policy_engine.assert_payroll_ringfence(FlowType.OUTBOUND, "PAY", "EXT")


def test_payroll_flow_must_originate_from_payroll_domain():
    svc = _fresh_service()
    with pytest.raises(PayrollRingFenceViolation):
        svc.policy_engine.assert_payroll_ringfence(FlowType.PAYROLL, "SETTLE", "EXT")


def test_payroll_flow_valid():
    svc = _fresh_service()
    svc.policy_engine.validate_flow(FlowType.PAYROLL, "PAY", "EXT")


# ── policy: domain matrix #19 ──────────────────────────────────────────────
def test_domain_matrix_rejects_illegal_pair():
    svc = _fresh_service()
    with pytest.raises(TreasuryPolicyViolation):
        # switch -> settlement directly is not an allowed OUTBOUND pair
        svc.policy_engine.assert_domain_matrix(FlowType.OUTBOUND, "SWITCH", "SETTLE")


# ── full clearing pipeline #1 / settle-before-post ─────────────────────────
def test_full_inbound_then_outbound_pipeline():
    svc = _fresh_service()
    # Fund settlement account first (prefund core->settle).
    # Core has no balance initially, so prefund would hold; seed core via inbound+sweep
    # is indirect — instead inbound to switch, sweep to core, prefund settle.
    inbound = svc.inbound(
        external_ref="EXT", switch_id="SWITCH", amount=Money.of("1000.00", ZAR)
    )
    assert inbound.state is ClearingState.POSTED
    assert svc.ledger.balance("SWITCH", ZAR).minor == 100000
    # Clearing nets to zero after the flow.
    assert svc.clearing_reconciliation()["all_zero"] is True

    # Sweep switch -> core.
    svc.sweep.execute()
    assert svc.ledger.balance("SWITCH", ZAR).minor == 0
    assert svc.ledger.balance("CORE", ZAR).minor == 100000

    # Prefund settlement out of core, then pay out.
    svc.prefund(
        treasury_core_id="CORE", operational_id="SETTLE", amount=Money.of("400.00", ZAR)
    )
    assert svc.ledger.balance("SETTLE", ZAR).minor == 40000
    out = svc.outbound(
        settlement_id="SETTLE", external_ref="EXT", amount=Money.of("400.00", ZAR)
    )
    assert out.state is ClearingState.POSTED
    assert svc.ledger.balance("SETTLE", ZAR).minor == 0
    assert svc.clearing_reconciliation()["all_zero"] is True


def test_outbound_without_funding_holds():
    svc = _fresh_service()
    inst = svc.clearing.receive(
        flow_type=FlowType.OUTBOUND,
        source_id="SETTLE",
        dest_id="EXT",
        amount=Money.of("100.00", ZAR),
    )
    svc.clearing.validate(inst.clearing_id)
    with pytest.raises(InsufficientFundingError):
        svc.clearing.clear(inst.clearing_id)
    assert svc.clearing.get(inst.clearing_id).state is ClearingState.HELD


def test_no_bypass_gate_blocks_settle_without_clear():
    svc = _fresh_service()
    inst = svc.clearing.receive(
        flow_type=FlowType.INBOUND,
        source_id="EXT",
        dest_id="SWITCH",
        amount=Money.of("50.00", ZAR),
    )
    svc.clearing.validate(inst.clearing_id)
    # Skip clear() and attempt to settle -> no-bypass violation.
    with pytest.raises(NoBypassViolation):
        svc.clearing.settle(inst.clearing_id)


def test_policy_rejected_flow_transitions_to_rejected():
    svc = _fresh_service()
    inst = svc.clearing.receive(
        flow_type=FlowType.OUTBOUND,
        source_id="CORE",
        dest_id="EXT",
        amount=Money.of("10.00", ZAR),
    )
    with pytest.raises(PurityViolation):
        svc.clearing.validate(inst.clearing_id)
    assert svc.clearing.get(inst.clearing_id).state is ClearingState.REJECTED


# ── liquidity #4 ───────────────────────────────────────────────────────────
def test_liquidity_positions_reconcile():
    svc = _fresh_service()
    svc.inbound(external_ref="EXT", switch_id="SWITCH", amount=Money.of("1000.00", ZAR))
    snap = svc.liquidity_snapshot()
    by_domain = {p["key"]: p["balance_minor"] for p in snap["by_domain"]}
    assert by_domain[AccountDomain.SWITCH_INFLOW.value] == 100000
    assert by_domain[AccountDomain.CLEARING.value] == 0
    by_ccy = {p["key"]: p["balance_minor"] for p in snap["by_currency"]}
    assert by_ccy[ZAR] == 100000


# ── sweep / ZBA #3 ─────────────────────────────────────────────────────────
def test_eod_sweep_zeros_operational_and_concentrates_core():
    svc = _fresh_service()
    svc.inbound(external_ref="EXT", switch_id="SWITCH", amount=Money.of("300.00", ZAR))
    svc.inbound(external_ref="EXT", switch_id="SWITCH", amount=Money.of("200.00", ZAR))
    plan = svc.sweep.build_plan()
    assert plan.total_minor == 50000
    svc.sweep.execute(plan)
    assert svc.sweep.verify_zba() == {}
    assert svc.ledger.balance("CORE", ZAR).minor == 50000
    svc.clearing.assert_clearing_zero()  # must not raise


def test_validation_kpis_shape():
    svc = _fresh_service()
    svc.inbound(external_ref="EXT", switch_id="SWITCH", amount=Money.of("10.00", ZAR))
    kpis = svc.validation_kpis()
    assert kpis["clearing_zero_compliance"] is True
    assert ClearingState.POSTED.value in kpis["instructions_by_state"]
    assert ZAR in kpis["treasury_core_concentration_ratio"]


# ── FastAPI router ─────────────────────────────────────────────────────────
def test_router_endpoints():
    pytest.importorskip("fastapi")
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    # Reset the singleton so the router sees a clean default topology.
    import korenet_infrastructure.treasury_clearing.service as service_mod

    service_mod._singleton = None

    from korenet_infrastructure.api.treasury_clearing_router import (
        treasury_clearing_router,
    )

    app = FastAPI()
    app.include_router(treasury_clearing_router)
    client = TestClient(app)

    assert client.get("/api/v1/treasury-clearing/health").json()["healthy"] is True

    topo = client.get("/api/v1/treasury-clearing/topology").json()
    assert any(a["domain"] == "TREASURY_CORE" for a in topo["accounts"])

    # UETR generate + validate
    gen = client.get("/api/v1/treasury-clearing/uetr/generate").json()["uetr"]
    assert len(gen) == 36
    val = client.get(f"/api/v1/treasury-clearing/uetr/validate?value={gen}").json()
    assert val["valid"] is True

    # Inbound flow via default ZAR topology.
    resp = client.post(
        "/api/v1/treasury-clearing/flows/inbound",
        json={
            "source_id": "EXT",
            "dest_id": "SWITCH_INFLOW_ZAR",
            "amount": "1000.00",
            "currency": "ZAR",
        },
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["instruction"]["state"] == "POSTED"

    recon = client.get("/api/v1/treasury-clearing/reconciliation/clearing").json()
    assert recon["all_zero"] is True

    # Purity violation surfaces as 422 with a typed code.
    bad = client.post(
        "/api/v1/treasury-clearing/flows",
        json={
            "flow_type": "OUTBOUND",
            "source_id": "TREASURY_CORE_ZAR",
            "dest_id": "EXT",
            "amount": "1.00",
            "currency": "ZAR",
        },
    )
    assert bad.status_code == 422
    assert bad.json()["detail"]["code"] == "TREASURY_PURITY_VIOLATION"

    service_mod._singleton = None


# ── Tier 2: calendar / cutoff #22 ──────────────────────────────────────────
def _weekday_at(target_weekday: int, hour: int, minute: int = 0) -> datetime:
    d = datetime(2026, 7, 15, hour, minute, tzinfo=timezone.utc)
    while d.weekday() != target_weekday:
        d += timedelta(days=1)
    return d


def test_calendar_business_day_and_cutoff():
    cal = OperatingCalendarService()
    samos = cal.get("SAMOS_RTGS")  # cutoff 15:00 UTC, Mon-Fri
    wed_before = _weekday_at(2, 10)  # Wednesday 10:00
    wed_after = _weekday_at(2, 16)  # Wednesday 16:00 (past cutoff)
    assert samos.is_business_day(wed_before.date())
    assert samos.is_open(wed_before)
    assert samos.before_cutoff(wed_before)
    assert samos.value_date(wed_before) == wed_before.date()
    # Past cutoff -> next business day value.
    assert samos.value_date(wed_after) == wed_before.date() + timedelta(days=1)


def test_calendar_weekend_rolls_to_monday():
    cal = OperatingCalendarService()
    samos = cal.get("SAMOS_RTGS")
    sat = _weekday_at(5, 10)  # Saturday
    assert not samos.is_business_day(sat.date())
    assert not samos.is_open(sat)
    assert samos.value_date(sat) == sat.date() + timedelta(days=2)  # Monday


def test_calendar_instant_rail_always_open():
    cal = OperatingCalendarService()
    payshap = cal.get("PAYSHAP")
    sat = _weekday_at(5, 3)
    assert payshap.is_open(sat)
    assert payshap.value_date(sat) == sat.date()
    assert payshap.minutes_to_cutoff(sat) is None


def test_calendar_holiday_blocks_business_day():
    cal = OperatingCalendarService()
    wed = _weekday_at(2, 10)
    cal.register(
        RailWindow(
            "SAMOS_RTGS", holidays={wed.date().isoformat()}, cutoff_minute=15 * 60
        )
    )
    assert not cal.get("SAMOS_RTGS").is_business_day(wed.date())


# ── Tier 2: rail decisioning #17 ───────────────────────────────────────────
def test_routing_selects_instant_for_instant_urgency():
    cal = OperatingCalendarService()
    engine = RailDecisionEngine(cal)
    wed = _weekday_at(2, 10)
    decision = engine.decide(
        amount=Money.of("1000.00", ZAR), urgency=Urgency.INSTANT, now=wed
    )
    assert decision.selected == "PAYSHAP"
    # Non-instant rails rejected for INSTANT urgency.
    rejected = {r["rail"] for r in decision.rejected}
    assert "SAMOS_RTGS" in rejected


def test_routing_rejects_over_max_and_picks_eligible():
    cal = OperatingCalendarService()
    engine = RailDecisionEngine(cal)
    wed = _weekday_at(2, 10)
    big = Money.of("10000000.00", ZAR)  # exceeds PAYSHAP + EFT caps
    decision = engine.decide(amount=big, urgency=Urgency.NORMAL, now=wed)
    assert decision.selected in ("SAMOS_RTGS", "SWIFT_GPI")
    rejected = {r["rail"] for r in decision.rejected}
    assert "PAYSHAP" in rejected and "EFT" in rejected


def test_routing_no_eligible_rail_fails_closed():
    cal = OperatingCalendarService()
    engine = RailDecisionEngine(cal)
    wed = _weekday_at(2, 10)
    with pytest.raises(NoEligibleRailError):
        engine.decide(amount=Money.of("100.00", "JPY"), now=wed)


# ── Tier 2: settlement queue / release #9 ─────────────────────────────────
def test_queue_submit_and_release_ready():
    svc = _fresh_service()
    result = svc.submit_for_settlement(
        flow_type=FlowType.INBOUND,
        source_id="EXT",
        dest_id="SWITCH",
        amount=Money.of("1000.00", ZAR),
        rail="PAYSHAP",
        urgency=Urgency.INSTANT,
    )
    assert result["instruction"]["state"] == "CLEARED"
    assert result["queue_entry"]["status"] == "QUEUED"
    # PAYSHAP is instant/24-7, so it releases immediately.
    released = svc.release_ready()
    assert len(released) == 1
    cid = result["instruction"]["clearing_id"]
    assert svc.clearing.get(cid).state is ClearingState.POSTED
    assert svc.ledger.balance("SWITCH", ZAR).minor == 100000


def test_queue_holds_when_rail_closed_then_releases_when_open():
    svc = _fresh_service()
    result = svc.submit_for_settlement(
        flow_type=FlowType.INBOUND,
        source_id="EXT",
        dest_id="SWITCH",
        amount=Money.of("500.00", ZAR),
        rail="SAMOS_RTGS",
        urgency=Urgency.NORMAL,
    )
    cid = result["instruction"]["clearing_id"]
    sat = _weekday_at(5, 10)  # Saturday -> SAMOS closed
    entry = svc.settlement_queue.release(cid, now=sat)
    assert entry.status is QueueStatus.HELD
    assert svc.clearing.get(cid).state is ClearingState.CLEARED  # not settled

    wed = _weekday_at(2, 10)  # Wednesday open
    entry = svc.settlement_queue.release(cid, now=wed)
    assert entry.status is QueueStatus.RELEASED
    assert svc.clearing.get(cid).state is ClearingState.POSTED


def test_queue_priority_orders_high_before_normal():
    svc = _fresh_service()
    normal = svc.submit_for_settlement(
        flow_type=FlowType.INBOUND,
        source_id="EXT",
        dest_id="SWITCH",
        amount=Money.of("9000.00", ZAR),
        rail="PAYSHAP",
        urgency=Urgency.NORMAL,
    )
    high = svc.submit_for_settlement(
        flow_type=FlowType.INBOUND,
        source_id="EXT",
        dest_id="SWITCH",
        amount=Money.of("10.00", ZAR),
        rail="PAYSHAP",
        urgency=Urgency.INSTANT,
    )
    released = svc.release_ready()
    order = [r["clearing_id"] for r in released]
    assert order.index(high["instruction"]["clearing_id"]) < order.index(
        normal["instruction"]["clearing_id"]
    )


def test_queue_rejects_already_settled_instruction():
    svc = _fresh_service()
    inst = svc.inbound(
        external_ref="EXT", switch_id="SWITCH", amount=Money.of("10.00", ZAR)
    )
    assert inst.state is ClearingState.POSTED
    with pytest.raises(QueueError):
        svc.settlement_queue.enqueue(inst.clearing_id, rail="PAYSHAP")


# ── Tier 2 router ──────────────────────────────────────────────────────────
def test_tier2_router_endpoints():
    pytest.importorskip("fastapi")
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    import korenet_infrastructure.treasury_clearing.service as service_mod

    service_mod._singleton = None
    from korenet_infrastructure.api.treasury_clearing_router import (
        treasury_clearing_router,
    )

    app = FastAPI()
    app.include_router(treasury_clearing_router)
    client = TestClient(app)

    cal = client.get("/api/v1/treasury-clearing/calendar/status").json()
    assert "PAYSHAP" in cal["rails"]

    dec = client.post(
        "/api/v1/treasury-clearing/routing/decide",
        json={"amount": "1000.00", "currency": "ZAR", "urgency": "INSTANT"},
    ).json()
    assert dec["selected"] == "PAYSHAP"

    sub = client.post(
        "/api/v1/treasury-clearing/settlement-queue/submit",
        json={
            "flow_type": "INBOUND",
            "source_id": "EXT",
            "dest_id": "SWITCH_INFLOW_ZAR",
            "amount": "1000.00",
            "currency": "ZAR",
            "rail": "PAYSHAP",
            "urgency": "INSTANT",
        },
    )
    assert sub.status_code == 200, sub.text
    assert sub.json()["queue_entry"]["status"] == "QUEUED"

    rel = client.post("/api/v1/treasury-clearing/settlement-queue/release-ready").json()
    assert len(rel["released"]) == 1

    service_mod._singleton = None


# ── Tier 3: ISO 20022 canonical #6 ─────────────────────────────────────────
def _sample_payment() -> CanonicalPayment:
    return CanonicalPayment(
        amount=Money.of("1234.56", ZAR),
        debtor_name="KoreNet Treasury",
        debtor_account="ZA0000000001",
        debtor_agent_bic="KOREZAJJ",
        creditor_name="Beneficiary Ltd",
        creditor_account="ZA0000000999",
        creditor_agent_bic="FIRNZAJJ",
        remittance_info="Invoice 42",
    )


def test_iso_pain001_contains_uetr_and_amount():
    iso = Iso20022Serializer()
    pay = _sample_payment()
    xml = iso.to_pain001(pay)
    assert "pain.001.001.09" in xml
    assert pay.uetr in xml
    assert "1234.56" in xml
    assert 'Ccy="ZAR"' in xml


def test_iso_pacs008_and_pain002():
    iso = Iso20022Serializer()
    pay = _sample_payment()
    pacs = iso.to_pacs008(pay)
    assert "pacs.008.001.08" in pacs
    assert pay.uetr in pacs
    status = iso.to_pain002(pay, status="ACSP", reason="")
    assert "pain.002.001.10" in status
    assert "ACSP" in status


def test_iso_camt053_roundtrip():
    iso = Iso20022Serializer()
    u = UetrService()
    entries = [
        CanonicalEntry(
            Money.of("100.00", ZAR), "CRDT", uetr=u.generate(), reference="R1"
        ),
        CanonicalEntry(
            Money.of("40.00", ZAR), "DBIT", uetr=u.generate(), reference="R2"
        ),
    ]
    xml = iso.to_camt053(
        account_id="SWITCH_INFLOW_ZAR",
        currency=ZAR,
        opening=Money.of("0.00", ZAR),
        closing=Money.of("60.00", ZAR),
        entries=entries,
    )
    assert "camt.053.001.08" in xml
    parsed = iso.parse_camt053(xml)
    assert len(parsed) == 2
    assert parsed[0].amount.minor == 10000
    assert parsed[0].credit_debit == "CRDT"
    assert parsed[1].amount.minor == 4000
    assert parsed[1].credit_debit == "DBIT"
    assert parsed[0].uetr == entries[0].uetr


def test_iso_camt052_intraday_report_roundtrip():
    iso = Iso20022Serializer()
    u = UetrService()
    entries = [
        CanonicalEntry(
            Money.of("250.00", ZAR), "CRDT", uetr=u.generate(), reference="RPT1"
        ),
    ]
    xml = iso.to_camt052(
        account_id="TREASURY_CORE_ZAR",
        currency=ZAR,
        opening=Money.of("1000.00", ZAR),
        closing=Money.of("1250.00", ZAR),
        entries=entries,
    )
    assert "camt.052.001.08" in xml
    assert "BkToCstmrAcctRpt" in xml
    assert "ITBD" in xml  # interim booked balance, not closing (CLBD)
    parsed = iso.parse_camt052(xml)
    assert len(parsed) == 1
    assert parsed[0].amount.minor == 25000
    assert parsed[0].credit_debit == "CRDT"
    assert parsed[0].uetr == entries[0].uetr


def test_iso_camt054_notification_roundtrip():
    iso = Iso20022Serializer()
    u = UetrService()
    entries = [
        CanonicalEntry(
            Money.of("75.50", ZAR), "DBIT", uetr=u.generate(), reference="N1"
        ),
        CanonicalEntry(
            Money.of("12.00", ZAR), "CRDT", uetr=u.generate(), reference="N2"
        ),
    ]
    xml = iso.to_camt054(account_id="SETTLEMENT_OUT_ZAR", entries=entries)
    assert "camt.054.001.08" in xml
    assert "BkToCstmrDbtCdtNtfctn" in xml
    # Notifications carry entries but no OPBD/CLBD balance blocks.
    assert "OPBD" not in xml
    parsed = iso.parse_camt054(xml)
    assert len(parsed) == 2
    assert parsed[0].amount.minor == 7550
    assert parsed[0].credit_debit == "DBIT"
    assert parsed[1].amount.minor == 1200
    assert parsed[1].credit_debit == "CRDT"


# ── Tier 3: five-layer reconciliation #13 ──────────────────────────────────
def test_reconciliation_passes_clean_state():
    svc = _fresh_service()
    svc.inbound(external_ref="EXT", switch_id="SWITCH", amount=Money.of("500.00", ZAR))
    report = svc.run_multilayer_reconciliation()
    assert report["overall"] == "PASS"
    layers = {l["layer"]: l for l in report["layers"]}
    assert layers["SETTLEMENT_VS_LEDGER"]["status"] == "PASS"
    assert layers["LEDGER_INTEGRITY"]["status"] == "PASS"
    assert layers["INFRASTRUCTURE_AUDIT"]["status"] == "PASS"
    assert layers["BANK_VS_SETTLEMENT"]["status"] == "SKIPPED"


def test_reconciliation_bank_layer_matches_and_breaks():
    svc = _fresh_service()
    inst = svc.inbound(
        external_ref="EXT", switch_id="SWITCH", amount=Money.of("500.00", ZAR)
    )
    match_entry = CanonicalEntry(
        Money.of("500.00", ZAR), "CRDT", uetr=inst.uetr, reference="ok"
    )
    report = svc.reconciliation.reconcile(bank_entries=[match_entry])
    layers = {l["layer"]: l for l in report.to_dict()["layers"]}
    assert layers["BANK_VS_SETTLEMENT"]["status"] == "PASS"
    assert layers["BANK_VS_SETTLEMENT"]["matched"] == 1

    # Amount mismatch -> break -> FAIL.
    bad_entry = CanonicalEntry(Money.of("499.00", ZAR), "CRDT", uetr=inst.uetr)
    report2 = svc.reconciliation.reconcile(bank_entries=[bad_entry])
    layers2 = {l["layer"]: l for l in report2.to_dict()["layers"]}
    assert layers2["BANK_VS_SETTLEMENT"]["status"] == "FAIL"
    assert report2.overall == "FAIL"


def test_reconciliation_vault_layer():
    svc = _fresh_service()
    svc.inbound(external_ref="EXT", switch_id="SWITCH", amount=Money.of("500.00", ZAR))
    svc.sweep.execute()  # concentrate to CORE = 50000 minor
    good = svc.reconciliation.reconcile(
        vault_balances={"CORE": Money.of("500.00", ZAR)}
    )
    vl = {l["layer"]: l for l in good.to_dict()["layers"]}["VAULT"]
    assert vl["status"] == "PASS"
    bad = svc.reconciliation.reconcile(vault_balances={"CORE": Money.of("499.99", ZAR)})
    assert bad.overall == "FAIL"


# ── Tier 3: exception workbench #14 ────────────────────────────────────────
def test_workbench_lists_held_and_retry_recovers():
    svc = _fresh_service()
    # Outbound without funding -> HELD in clearing.
    inst = svc.clearing.receive(
        flow_type=FlowType.OUTBOUND,
        source_id="SETTLE",
        dest_id="EXT",
        amount=Money.of("100.00", ZAR),
    )
    svc.clearing.validate(inst.clearing_id)
    with pytest.raises(InsufficientFundingError):
        svc.clearing.clear(inst.clearing_id)

    open_items = svc.list_exceptions()
    ids = {i["exception_id"] for i in open_items}
    assert inst.clearing_id in ids
    assert svc.workbench.summary()["open"] >= 1

    # Fund SETTLE via prefund (needs CORE funded first: inbound+sweep).
    svc.inbound(external_ref="EXT", switch_id="SWITCH", amount=Money.of("500.00", ZAR))
    svc.sweep.execute()
    svc.prefund(
        treasury_core_id="CORE", operational_id="SETTLE", amount=Money.of("100.00", ZAR)
    )

    outcome = svc.workbench.retry(inst.clearing_id)
    assert "re-cleared" in outcome["actions"]
    assert svc.clearing.get(inst.clearing_id).state.value in ("CLEARED", "POSTED")


def test_workbench_resolve_marks_resolved():
    svc = _fresh_service()
    inst = svc.clearing.receive(
        flow_type=FlowType.OUTBOUND,
        source_id="CORE",
        dest_id="EXT",
        amount=Money.of("10.00", ZAR),
    )
    with pytest.raises(PurityViolation):
        svc.clearing.validate(inst.clearing_id)  # -> REJECTED
    assert any(i["exception_id"] == inst.clearing_id for i in svc.list_exceptions())
    svc.workbench.resolve(inst.clearing_id, "invalid instruction, cancelled by ops")
    assert not any(i["exception_id"] == inst.clearing_id for i in svc.list_exceptions())
    assert any(
        i["exception_id"] == inst.clearing_id
        for i in svc.list_exceptions(include_resolved=True)
    )


# ── Tier 3 router ──────────────────────────────────────────────────────────
def test_tier3_router_endpoints():
    pytest.importorskip("fastapi")
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    import korenet_infrastructure.treasury_clearing.service as service_mod

    service_mod._singleton = None
    from korenet_infrastructure.api.treasury_clearing_router import (
        treasury_clearing_router,
    )

    app = FastAPI()
    app.include_router(treasury_clearing_router)
    client = TestClient(app)

    iso = client.post(
        "/api/v1/treasury-clearing/iso20022/build",
        json={
            "amount": "100.00",
            "currency": "ZAR",
            "debtor_name": "A",
            "debtor_account": "ZA1",
            "debtor_agent_bic": "KOREZAJJ",
            "creditor_name": "B",
            "creditor_account": "ZA2",
            "creditor_agent_bic": "FIRNZAJJ",
            "message": "pacs.008",
        },
    ).json()
    assert "pacs.008.001.08" in iso["xml"]
    assert len(iso["uetr"]) == 36

    recon = client.post("/api/v1/treasury-clearing/reconciliation/multilayer").json()
    assert recon["overall"] in ("PASS", "FAIL")

    exc = client.get("/api/v1/treasury-clearing/exceptions").json()
    assert "summary" in exc and "items" in exc

    service_mod._singleton = None


# ── Tier 4: liquidity forecasting #15 ──────────────────────────────────────
def test_forecast_projects_scheduled_flows():
    svc = _fresh_service()
    # Seed opening balance: inbound 1000 -> SWITCH (net internal +100000 minor).
    svc.inbound(external_ref="EXT", switch_id="SWITCH", amount=Money.of("1000.00", ZAR))
    today = date(2026, 7, 13)
    svc.schedule_cash_flow(
        CashFlowEvent(
            today + timedelta(days=1),
            ZAR,
            CashFlowDirection.OUTFLOW,
            40000,
            source="payout",
        )
    )
    svc.schedule_cash_flow(
        CashFlowEvent(
            today + timedelta(days=2),
            ZAR,
            CashFlowDirection.INFLOW,
            20000,
            source="collection",
        )
    )
    fc = svc.forecast_liquidity(currency=ZAR, horizon_days=3, today=today)
    # opening 100000; day+1 -40000 -> 60000; day+2 +20000 -> 80000
    closings = {p["day"]: p["closing_minor"] for p in fc["points"]}
    assert closings[(today + timedelta(days=1)).isoformat()] == 60000
    assert closings[(today + timedelta(days=2)).isoformat()] == 80000
    assert fc["min_projected_minor"] == 60000


def test_forecast_confidence_weighting_and_shortfall():
    svc = _fresh_service()
    today = date(2026, 7, 13)
    # No opening balance; a certain outflow drives negative -> shortfall vs buffer 0.
    svc.schedule_cash_flow(CashFlowEvent(today, ZAR, CashFlowDirection.OUTFLOW, 10000))
    # Half-confidence inflow contributes only 50%.
    svc.schedule_cash_flow(
        CashFlowEvent(today, ZAR, CashFlowDirection.INFLOW, 10000, confidence=0.5)
    )
    fc = svc.forecast_liquidity(currency=ZAR, horizon_days=1, today=today)
    # inflow expected = 5000, outflow = 10000 -> closing -5000
    assert fc["points"][0]["closing_minor"] == -5000
    assert today.isoformat() in fc["shortfall_days"]


# ── Tier 4: liquidity stress #16 ───────────────────────────────────────────
def test_stress_settlement_spike_worsens_min():
    svc = _fresh_service()
    svc.inbound(external_ref="EXT", switch_id="SWITCH", amount=Money.of("1000.00", ZAR))
    today = date(2026, 7, 13)
    svc.schedule_cash_flow(
        CashFlowEvent(
            today + timedelta(days=1),
            ZAR,
            CashFlowDirection.OUTFLOW,
            50000,
            source="payout",
        )
    )
    scenario = StressScenario(scenario=ScenarioType.SETTLEMENT_SPIKE, factor=2.0)
    result = svc.run_stress(scenario, currency=ZAR, horizon_days=3, today=today)
    # base min: 100000-50000=50000 ; stressed: 100000-100000=0
    assert result["base_min_minor"] == 50000
    assert result["stressed_min_minor"] == 0
    assert result["delta_minor"] == -50000


def test_stress_payroll_concentration_injects_outflow():
    svc = _fresh_service()
    svc.inbound(external_ref="EXT", switch_id="SWITCH", amount=Money.of("1000.00", ZAR))
    today = date(2026, 7, 13)
    scenario = StressScenario(
        scenario=ScenarioType.PAYROLL_CONCENTRATION,
        inject_amount_minor=120000,
        inject_date=today + timedelta(days=1),
        inject_currency=ZAR,
    )
    result = svc.run_stress(
        scenario,
        currency=ZAR,
        horizon_days=3,
        today=today,
        buffer=Money.of("0.00", ZAR),
    )
    # 100000 - 120000 = -20000 min projected under stress
    assert result["stressed_min_minor"] == -20000
    assert result["introduces_breach"] is True


# ── Tier 4: dead-letter / retry / replay #27 ───────────────────────────────
def test_deadletter_retry_succeeds_second_time():
    svc = _fresh_service()
    calls = {"n": 0}

    def handler(payload):
        calls["n"] += 1
        if calls["n"] < 2:
            raise RuntimeError("transient")

    svc.deadletter.register_handler("settle_retry", handler)
    entry = svc.deadletter.capture(
        kind="settle_retry",
        payload={"x": 1},
        reason="transient failure",
        max_attempts=3,
    )
    r1 = svc.deadletter.retry(entry.entry_id)
    assert r1.status is DeadLetterStatus.PENDING and r1.attempts == 1
    r2 = svc.deadletter.retry(entry.entry_id)
    assert r2.status is DeadLetterStatus.RESOLVED and r2.attempts == 2


def test_deadletter_exhausts_to_dead_and_resync_plan():
    svc = _fresh_service()

    def always_fail(payload):
        raise RuntimeError("permanent")

    svc.deadletter.register_handler("bad", always_fail)
    entry = svc.deadletter.capture(
        kind="bad", payload={}, reason="boom", max_attempts=2
    )
    svc.deadletter.retry(entry.entry_id)  # attempt 1 -> PENDING
    final = svc.deadletter.retry(entry.entry_id)  # attempt 2 -> DEAD
    assert final.status is DeadLetterStatus.DEAD
    plan = svc.deadletter.resync_plan()
    assert plan["dead_count"] == 1
    assert plan["by_kind"]["bad"] == 1
    # backoff grows exponentially with attempts.
    assert entry.next_backoff_seconds() >= 2.0


def test_deadletter_replay_processes_pending():
    svc = _fresh_service()
    seen = []
    svc.deadletter.register_handler("ok", lambda p: seen.append(p["id"]))
    for i in range(3):
        svc.deadletter.capture(kind="ok", payload={"id": i}, reason="q")
    replayed = svc.deadletter.replay(kind="ok")
    assert len(replayed) == 3
    assert all(e.status is DeadLetterStatus.RESOLVED for e in replayed)
    assert sorted(seen) == [0, 1, 2]


# ── Tier 4 router ──────────────────────────────────────────────────────────
def test_tier4_router_endpoints():
    pytest.importorskip("fastapi")
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    import korenet_infrastructure.treasury_clearing.service as service_mod

    service_mod._singleton = None
    from korenet_infrastructure.api.treasury_clearing_router import (
        treasury_clearing_router,
    )

    app = FastAPI()
    app.include_router(treasury_clearing_router)
    client = TestClient(app)

    sched = client.post(
        "/api/v1/treasury-clearing/forecast/schedule",
        json={
            "value_date": "2026-07-20",
            "currency": "ZAR",
            "direction": "OUTFLOW",
            "amount": "500.00",
            "source": "payout",
        },
    )
    assert sched.status_code == 200, sched.text

    fc = client.get(
        "/api/v1/treasury-clearing/forecast?currency=ZAR&horizon_days=10"
    ).json()
    assert fc["currency"] == "ZAR"
    assert len(fc["points"]) == 11

    stress = client.post(
        "/api/v1/treasury-clearing/stress/run",
        json={
            "scenario": "SETTLEMENT_SPIKE",
            "currency": "ZAR",
            "factor": 2.0,
            "horizon_days": 10,
        },
    )
    assert stress.status_code == 200, stress.text
    assert "stressed_min_minor" in stress.json()

    dl = client.get("/api/v1/treasury-clearing/deadletter").json()
    assert "by_status" in dl

    service_mod._singleton = None


# ── Tier 5: counterparty / corridor exposure #20 ───────────────────────────
def _fund_settlement(svc, minor_amount: str = "1000.00"):
    """Helper: get CORE funded then SETTLE prefunded so outbound flows can settle."""
    svc.inbound(
        external_ref="EXT", switch_id="SWITCH", amount=Money.of(minor_amount, ZAR)
    )
    svc.sweep.execute()
    svc.prefund(
        treasury_core_id="CORE",
        operational_id="SETTLE",
        amount=Money.of(minor_amount, ZAR),
    )


def test_exposure_by_counterparty_and_corridor():
    svc = _fresh_service()
    svc.inbound(
        external_ref="ACME_CORP",
        switch_id="SWITCH",
        amount=Money.of("300.00", ZAR),
        corridor="ZA/ZA",
    )
    svc.inbound(
        external_ref="ACME_CORP",
        switch_id="SWITCH",
        amount=Money.of("200.00", ZAR),
        corridor="ZA/ZA",
    )
    _fund_settlement(svc, "400.00")
    svc.outbound(
        settlement_id="SETTLE",
        external_ref="BETA_LTD",
        amount=Money.of("400.00", ZAR),
        corridor="ZA/ZA",
    )

    snap = svc.exposure_snapshot()
    cps = {p["key"]: p for p in snap["by_counterparty"]}
    assert cps["ACME_CORP"]["gross_minor"] == 50000
    assert cps["ACME_CORP"]["net_minor"] == 50000  # both inbound (+)
    assert cps["BETA_LTD"]["net_minor"] == -40000  # outbound (-)
    corridors = {p["key"]: p for p in snap["by_corridor"]}
    assert corridors["ZA/ZA"]["count"] >= 3


def test_exposure_limits_and_drift():
    svc = _fresh_service()
    svc.inbound(
        external_ref="ACME_CORP", switch_id="SWITCH", amount=Money.of("500.00", ZAR)
    )
    breaches = svc.exposure.breaches({"ACME_CORP": 40000})  # ceiling 400.00
    assert breaches and breaches[0]["excess_minor"] == 10000

    svc.exposure.record_baseline()
    svc.inbound(
        external_ref="ACME_CORP", switch_id="SWITCH", amount=Money.of("100.00", ZAR)
    )
    drift = svc.exposure.drift()
    assert any(d["drift_minor"] == 10000 for d in drift)


# ── Tier 5: settlement cost & fee analytics #21 ────────────────────────────
def test_fee_analytics_aggregates_costs():
    svc = _fresh_service()
    svc.inbound(
        external_ref="EXT",
        switch_id="SWITCH",
        amount=Money.of("1000.00", ZAR),
        rail="PAYSHAP",
        corridor="ZA/ZA",
    )
    analytics = svc.fee_analytics()
    assert analytics["instruction_count"] == 1
    assert analytics["total_cost_minor"] > 0
    assert "PAYSHAP" in analytics["by_rail"]
    row = analytics["rows"][0]
    # PAYSHAP fee (fixed 50 + 0 bps) + bank charge 50 + liquidity drag (1bp of 100000=10)
    assert row["rail_fee_minor"] == 50
    assert row["bank_charge_minor"] == 50
    assert row["fx_friction_minor"] == 0  # same-currency corridor


def test_fee_analytics_fx_friction_on_cross_corridor():
    svc = _fresh_service()
    svc.register_topology(
        [
            DomainAccount("CLR_USD", AccountDomain.CLEARING, "USD"),
            DomainAccount("SWITCH_USD", AccountDomain.SWITCH_INFLOW, "USD"),
            DomainAccount(
                "CORE_USD", AccountDomain.TREASURY_CORE, "USD", sweep_target=True
            ),
        ]
    )
    svc.inbound(
        external_ref="EXT",
        switch_id="SWITCH_USD",
        amount=Money.of("1000.00", "USD"),
        rail="SWIFT_GPI",
        corridor="US/ZA",
    )
    analytics = svc.fee_analytics()
    row = [r for r in analytics["rows"] if r["currency"] == "USD"][0]
    assert row["fx_friction_minor"] > 0  # cross-currency corridor -> friction applied


# ── Tier 5: rollback / migration controls #28 ──────────────────────────────
def test_migration_rollback_and_route():
    svc = _fresh_service()
    assert svc.migration.mode_of(AccountDomain.SETTLEMENT_OUT) is RoutingMode.SEGMENTED
    assert (
        svc.migration.route(AccountDomain.SETTLEMENT_OUT, AccountDomain.EXTERNAL)
        == "SEGMENTED"
    )

    svc.migration.rollback(AccountDomain.SETTLEMENT_OUT, reason="recon break")
    assert svc.migration.mode_of(AccountDomain.SETTLEMENT_OUT) is RoutingMode.LEGACY
    assert (
        svc.migration.route(AccountDomain.SETTLEMENT_OUT, AccountDomain.EXTERNAL)
        == "LEGACY"
    )
    assert svc.migration_status()["any_legacy"] is True

    svc.migration.activate(AccountDomain.SETTLEMENT_OUT)
    assert svc.migration.mode_of(AccountDomain.SETTLEMENT_OUT) is RoutingMode.SEGMENTED


def test_migration_payroll_rollback_relaxes_ringfence_flag():
    svc = _fresh_service()
    assert svc.policy_engine.policy.enforce_payroll_ringfence is True
    svc.migration.rollback(AccountDomain.PAYROLL, reason="legacy payroll cutover")
    assert svc.policy_engine.policy.enforce_payroll_ringfence is False
    svc.migration.activate(AccountDomain.PAYROLL)
    assert svc.policy_engine.policy.enforce_payroll_ringfence is True


def test_migration_rollback_triggers_from_recon_fail():
    svc = _fresh_service()
    svc.inbound(external_ref="EXT", switch_id="SWITCH", amount=Money.of("100.00", ZAR))
    svc.sweep.execute()  # concentrate to core so no ZBA residual remains
    # Clean state -> no triggers.
    assert svc.evaluate_rollback()["recommendations"] == []
    # Force a reconciliation FAIL via a bank amount mismatch.
    recs = svc.migration.evaluate_rollback_triggers(
        kpis={
            "clearing_zero_compliance": True,
            "zba_residual_accounts": {},
            "orphan_or_held": 0,
        },
        reconciliation={"overall": "FAIL"},
    )
    assert any(r["trigger"] == "reconciliation_fail" for r in recs)


# ── Tier 5 router ──────────────────────────────────────────────────────────
def test_tier5_router_endpoints():
    pytest.importorskip("fastapi")
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    import korenet_infrastructure.treasury_clearing.service as service_mod

    service_mod._singleton = None
    from korenet_infrastructure.api.treasury_clearing_router import (
        treasury_clearing_router,
    )

    app = FastAPI()
    app.include_router(treasury_clearing_router)
    client = TestClient(app)

    client.post(
        "/api/v1/treasury-clearing/flows/inbound",
        json={
            "source_id": "ACME",
            "dest_id": "SWITCH_INFLOW_ZAR",
            "amount": "1000.00",
            "currency": "ZAR",
            "corridor": "ZA/ZA",
        },
    )
    exp = client.get("/api/v1/treasury-clearing/exposure").json()
    assert any(p["key"] == "ACME" for p in exp["by_counterparty"])

    fees = client.get("/api/v1/treasury-clearing/fees/analytics").json()
    assert fees["instruction_count"] >= 1

    status = client.get("/api/v1/treasury-clearing/migration/status").json()
    assert status["any_legacy"] is False

    rb = client.post(
        "/api/v1/treasury-clearing/migration/rollback",
        json={"domain": "SETTLEMENT_OUT", "reason": "test"},
    )
    assert rb.status_code == 200, rb.text
    assert rb.json()["to"] == "LEGACY"

    triggers = client.get(
        "/api/v1/treasury-clearing/migration/rollback-triggers"
    ).json()
    assert "recommendations" in triggers

    service_mod._singleton = None


# ── Tier 6: structured beneficiary validation #7 ───────────────────────────
def test_iban_mod97_validation():
    # Valid published IBAN example.
    assert iban_is_valid("GB82WEST12345698765432") is True
    assert iban_is_valid("GB82WEST12345698765431") is False  # tampered check digits


def test_beneficiary_valid_structured():
    v = BeneficiaryValidator()
    ben = Beneficiary(
        name="Beneficiary Ltd",
        account="GB82WEST12345698765432",
        agent_bic="NWBKGB2L",
        address=PostalAddress(
            country="GB",
            town_name="London",
            street_name="High St",
            building_number="10",
            post_code="EC1A1BB",
        ),
    )
    report = v.validate(ben)
    assert report.valid is True
    assert report.errors == []
    assert report.normalized["account"] == "GB82WEST12345698765432"


def test_beneficiary_hard_failures():
    v = BeneficiaryValidator()
    ben = Beneficiary(
        name="",
        account="GB00WEST12345698765432",
        agent_bic="BADBIC",
        address=PostalAddress(country="United Kingdom"),
    )
    report = v.validate(ben)
    assert report.valid is False
    joined = " ".join(report.errors)
    assert "name is required" in joined
    assert "IBAN mod-97" in joined
    assert "ISO 9362" in joined
    assert "alpha-2" in joined


def test_beneficiary_hybrid_address_warns():
    v = BeneficiaryValidator()
    ben = Beneficiary(
        name="Acme",
        account="DE89370400440532013000",
        agent_bic="",
        address=PostalAddress(
            country="DE", town_name="Berlin", address_lines=["Suite 5"]
        ),
    )
    report = v.validate(ben)
    assert report.valid is True
    assert any("hybrid address" in w for w in report.warnings)


# ── Tier 6: high-throughput payout pipeline #11 ────────────────────────────
def _fund_settle_bulk(svc, amount: str):
    svc.inbound(external_ref="EXT", switch_id="SWITCH", amount=Money.of(amount, ZAR))
    svc.sweep.execute()
    svc.prefund(
        treasury_core_id="CORE", operational_id="SETTLE", amount=Money.of(amount, ZAR)
    )


def test_payout_batch_executes_and_dedupes():
    svc = _fresh_service()
    _fund_settle_bulk(svc, "1000.00")
    reqs = [
        PayoutRequest(
            reference=f"P{i}",
            settlement_id="SETTLE",
            external_ref=f"BEN{i}",
            amount=Money.of("100.00", ZAR),
            rail="PAYSHAP",
        )
        for i in range(5)
    ]
    # Add a duplicate reference -> should be skipped.
    reqs.append(
        PayoutRequest(
            reference="P0",
            settlement_id="SETTLE",
            external_ref="BENX",
            amount=Money.of("100.00", ZAR),
            rail="PAYSHAP",
        )
    )
    result = svc.submit_payout_batch(reqs)
    assert result["total"] == 6
    assert result["succeeded"] == 5
    assert result["skipped_duplicates"] == 1
    assert svc.ledger.balance("SETTLE", ZAR).minor == 50000  # 1000.00 - 5*100.00


def test_payout_batch_isolates_failures():
    svc = _fresh_service()
    _fund_settle_bulk(svc, "100.00")  # only enough for one payout
    reqs = [
        PayoutRequest(
            reference="A",
            settlement_id="SETTLE",
            external_ref="BEN1",
            amount=Money.of("100.00", ZAR),
            rail="PAYSHAP",
        ),
        PayoutRequest(
            reference="B",
            settlement_id="SETTLE",
            external_ref="BEN2",
            amount=Money.of("100.00", ZAR),
            rail="PAYSHAP",
        ),  # under-funded -> fails
    ]
    result = svc.payout_pipeline.submit_batch(reqs)
    assert result.succeeded == 1
    assert result.failed == 1
    failed = [r for r in result.results if not r.ok][0]
    assert (
        "INSUFFICIENT_FUNDING" in failed.error or "InsufficientFunding" in failed.error
    )


# ── Tier 6: multi-party settlement workflow #12 ────────────────────────────
def test_multiparty_full_lifecycle():
    svc = _fresh_service()
    # Fund treasury core so fund() can prefund the settlement source.
    svc.inbound(external_ref="EXT", switch_id="SWITCH", amount=Money.of("1000.00", ZAR))
    svc.sweep.execute()  # CORE = 100000 minor

    s = svc.multiparty.create(
        total=Money.of("1000.00", ZAR), settlement_source_id="SETTLE"
    )
    assert s.state is MultiPartyState.DRAFT
    svc.multiparty.allocate(
        s.settlement_id,
        [
            Allocation("merchant", "MERCHANT_ACME", Money.of("700.00", ZAR)),
            Allocation("partner", "PARTNER_FEE", Money.of("250.00", ZAR)),
            Allocation("tax", "TAX_AUTH", Money.of("50.00", ZAR)),
        ],
    )
    assert svc.multiparty.get(s.settlement_id).state is MultiPartyState.ALLOCATED
    svc.multiparty.fund(s.settlement_id, treasury_core_id="CORE")
    assert svc.multiparty.get(s.settlement_id).state is MultiPartyState.FUNDED
    result = svc.multiparty.disburse(s.settlement_id)
    assert result.state is MultiPartyState.COMPLETED
    # truth-wave: legs post through the internal clearing pipeline but hold no
    # external rail evidence, so the honest per-leg status is UNCONFIRMED.
    assert all(a.status == "UNCONFIRMED" for a in result.allocations)
    assert svc.ledger.balance("SETTLE", ZAR).minor == 0  # fully disbursed


def test_multiparty_allocations_must_sum_exactly():
    svc = _fresh_service()
    s = svc.multiparty.create(
        total=Money.of("1000.00", ZAR), settlement_source_id="SETTLE"
    )
    with pytest.raises(MultiPartyError):
        svc.multiparty.allocate(
            s.settlement_id,
            [
                Allocation("m", "M", Money.of("700.00", ZAR)),
                Allocation("p", "P", Money.of("250.00", ZAR)),  # sums to 950 != 1000
            ],
        )


def test_multiparty_partial_failure_lands_failed():
    svc = _fresh_service()
    # Fund core, allocate, but only partially fund the source so one leg fails.
    svc.inbound(external_ref="EXT", switch_id="SWITCH", amount=Money.of("600.00", ZAR))
    svc.sweep.execute()
    s = svc.multiparty.create(
        total=Money.of("1000.00", ZAR), settlement_source_id="SETTLE"
    )
    svc.multiparty.allocate(
        s.settlement_id,
        [
            Allocation("m", "M", Money.of("600.00", ZAR)),
            Allocation("p", "P", Money.of("400.00", ZAR)),
        ],
    )
    # Manually prefund only 600 (not the full 1000) so the 2nd leg is under-funded.
    svc.prefund(
        treasury_core_id="CORE", operational_id="SETTLE", amount=Money.of("600.00", ZAR)
    )
    # Skip the workflow fund() (which would need full 1000 in core) and disburse from ALLOCATED.
    result = svc.multiparty.disburse(s.settlement_id)
    assert result.state is MultiPartyState.FAILED
    statuses = sorted(a.status for a in result.allocations)
    assert statuses == ["FAILED", "UNCONFIRMED"]


# ── Tier 6 router ──────────────────────────────────────────────────────────
def test_tier6_router_endpoints():
    pytest.importorskip("fastapi")
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    import korenet_infrastructure.treasury_clearing.service as service_mod

    service_mod._singleton = None
    from korenet_infrastructure.api.treasury_clearing_router import (
        treasury_clearing_router,
    )

    app = FastAPI()
    app.include_router(treasury_clearing_router)
    client = TestClient(app)

    # Beneficiary validation
    good = client.post(
        "/api/v1/treasury-clearing/beneficiary/validate",
        json={
            "name": "Acme",
            "account": "GB82WEST12345698765432",
            "agent_bic": "NWBKGB2L",
            "address": {"country": "GB", "town_name": "London"},
        },
    ).json()
    assert good["valid"] is True

    bad = client.post(
        "/api/v1/treasury-clearing/beneficiary/validate",
        json={
            "name": "",
            "account": "GB00WEST12345698765432",
            "address": {"country": "GB", "town_name": "London"},
        },
    ).json()
    assert bad["valid"] is False

    # Fund + batch payout via default ZAR topology.
    client.post(
        "/api/v1/treasury-clearing/flows/inbound",
        json={
            "source_id": "EXT",
            "dest_id": "SWITCH_INFLOW_ZAR",
            "amount": "1000.00",
            "currency": "ZAR",
        },
    )
    client.post("/api/v1/treasury-clearing/sweep/execute")
    client.post(
        "/api/v1/treasury-clearing/flows/prefund",
        json={
            "source_id": "TREASURY_CORE_ZAR",
            "dest_id": "SETTLEMENT_OUT_ZAR",
            "amount": "300.00",
            "currency": "ZAR",
        },
    )
    batch = client.post(
        "/api/v1/treasury-clearing/payouts/batch",
        json={
            "payouts": [
                {
                    "reference": "R1",
                    "settlement_id": "SETTLEMENT_OUT_ZAR",
                    "external_ref": "B1",
                    "amount": "100.00",
                    "currency": "ZAR",
                    "rail": "PAYSHAP",
                },
                {
                    "reference": "R2",
                    "settlement_id": "SETTLEMENT_OUT_ZAR",
                    "external_ref": "B2",
                    "amount": "100.00",
                    "currency": "ZAR",
                    "rail": "PAYSHAP",
                },
            ]
        },
    )
    assert batch.status_code == 200, batch.text
    assert batch.json()["succeeded"] == 2

    service_mod._singleton = None


# ── #18: instant payments readiness ────────────────────────────────────────
def test_instant_readiness_ready_when_funded_and_approved():
    svc = _fresh_service()
    _fund_settle_bulk(svc, "100.00")  # SETTLE funded 100.00
    r = svc.assess_instant_readiness(
        amount=Money.of("100.00", ZAR),
        source_id="SETTLE",
        beneficiary_instant_capable=True,
        approved=True,
    )
    assert r["ready"] is True
    assert r["selected_rail"] == "PAYSHAP"
    assert all(r["checks"].values())


def test_instant_readiness_blocks_on_missing_funding_and_approval():
    svc = _fresh_service()  # SETTLE has no balance
    r = svc.assess_instant_readiness(
        amount=Money.of("100.00", ZAR),
        source_id="SETTLE",
        beneficiary_instant_capable=True,
        approved=False,
    )
    assert r["ready"] is False
    assert r["checks"]["funding_available"] is False
    assert r["checks"]["approved"] is False


def test_instant_readiness_blocks_when_no_instant_rail():
    svc = _fresh_service()
    _fund_settle_bulk(svc, "100.00")
    # Amount above PAYSHAP cap (300000.00) and no other ZAR instant rail -> not ready.
    r = svc.assess_instant_readiness(
        amount=Money.of("5000000.00", ZAR),
        source_id="SETTLE",
        beneficiary_instant_capable=True,
        approved=True,
    )
    assert r["ready"] is False
    assert r["checks"]["instant_rail_available"] is False


def test_instant_readiness_blocks_non_instant_capable_beneficiary():
    svc = _fresh_service()
    _fund_settle_bulk(svc, "100.00")
    r = svc.assess_instant_readiness(
        amount=Money.of("100.00", ZAR),
        source_id="SETTLE",
        beneficiary_instant_capable=False,
        approved=True,
    )
    assert r["ready"] is False
    assert r["checks"]["beneficiary_instant_capable"] is False


def test_instant_readiness_router_endpoint():
    pytest.importorskip("fastapi")
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    import korenet_infrastructure.treasury_clearing.service as service_mod

    service_mod._singleton = None
    from korenet_infrastructure.api.treasury_clearing_router import (
        treasury_clearing_router,
    )

    app = FastAPI()
    app.include_router(treasury_clearing_router)
    client = TestClient(app)

    # Fund SETTLEMENT_OUT_ZAR then assess readiness.
    client.post(
        "/api/v1/treasury-clearing/flows/inbound",
        json={
            "source_id": "EXT",
            "dest_id": "SWITCH_INFLOW_ZAR",
            "amount": "500.00",
            "currency": "ZAR",
        },
    )
    client.post("/api/v1/treasury-clearing/sweep/execute")
    client.post(
        "/api/v1/treasury-clearing/flows/prefund",
        json={
            "source_id": "TREASURY_CORE_ZAR",
            "dest_id": "SETTLEMENT_OUT_ZAR",
            "amount": "200.00",
            "currency": "ZAR",
        },
    )
    resp = client.post(
        "/api/v1/treasury-clearing/instant/readiness",
        json={
            "amount": "100.00",
            "currency": "ZAR",
            "source_id": "SETTLEMENT_OUT_ZAR",
            "approved": True,
        },
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["ready"] is True
    assert body["selected_rail"] == "PAYSHAP"

    service_mod._singleton = None


# ── #5: bank connectivity adapter layer ────────────────────────────────────
def test_reference_adapter_balance_and_statement():
    svc = _fresh_service()
    svc.inbound(external_ref="EXT", switch_id="SWITCH", amount=Money.of("300.00", ZAR))
    adapter = svc.bank_adapters.get("REFERENCE")
    bal = adapter.get_balance("SWITCH", ZAR)
    assert bal.minor == 30000
    entries = adapter.fetch_statement("SWITCH", ZAR)
    assert len(entries) == 1
    assert entries[0].credit_debit == "CRDT"
    assert entries[0].amount.minor == 30000


def test_reference_adapter_initiate_payment_governed():
    svc = _fresh_service()
    _fund_settle_bulk(svc, "200.00")
    adapter = svc.bank_adapters.get("REFERENCE")
    result = adapter.initiate_payment(
        PaymentInstruction(
            source_account_ref="SETTLE",
            beneficiary_ref="BENEFICIARY",
            amount=Money.of("150.00", ZAR),
            rail="PAYSHAP",
        )
    )
    assert result.accepted is True
    assert result.status == "ACSP"
    assert len(result.uetr) == 36
    assert svc.ledger.balance("SETTLE", ZAR).minor == 5000  # 200 - 150


def test_reference_adapter_initiate_rejects_underfunded():
    svc = _fresh_service()  # SETTLE unfunded
    adapter = svc.bank_adapters.get("REFERENCE")
    result = adapter.initiate_payment(
        PaymentInstruction(
            source_account_ref="SETTLE",
            beneficiary_ref="BEN",
            amount=Money.of("100.00", ZAR),
            rail="PAYSHAP",
        )
    )
    assert result.accepted is False
    assert result.status == "RJCT"


def test_reference_adapter_not_production_safe():
    svc = _fresh_service()
    adapter = svc.bank_adapters.get("REFERENCE")
    assert adapter.is_production_safe is False
    assert adapter.capabilities()["real_time_balance"] is True


def test_registry_strict_mode_refuses_non_production_adapter():
    svc = _fresh_service()
    strict = BankAdapterRegistry(strict_production=True)
    with pytest.raises(BankAdapterError):
        strict.register(LedgerReferenceAdapter(svc, bank_id="DEVBANK"))
    with pytest.raises(BankAdapterError):
        strict.get("NOPE")


def test_bank_adapter_router_endpoints():
    pytest.importorskip("fastapi")
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    import korenet_infrastructure.treasury_clearing.service as service_mod

    service_mod._singleton = None
    from korenet_infrastructure.api.treasury_clearing_router import (
        treasury_clearing_router,
    )

    app = FastAPI()
    app.include_router(treasury_clearing_router)
    client = TestClient(app)

    adapters = client.get("/api/v1/treasury-clearing/bank-adapters").json()
    assert any(a["bank_id"] == "REFERENCE" for a in adapters["adapters"])

    client.post(
        "/api/v1/treasury-clearing/flows/inbound",
        json={
            "source_id": "EXT",
            "dest_id": "SWITCH_INFLOW_ZAR",
            "amount": "500.00",
            "currency": "ZAR",
        },
    )
    bal = client.get(
        "/api/v1/treasury-clearing/bank-adapters/REFERENCE/balance"
        "?account_ref=SWITCH_INFLOW_ZAR&currency=ZAR"
    ).json()
    assert bal["balance"]["minor"] == 50000

    stmt = client.get(
        "/api/v1/treasury-clearing/bank-adapters/REFERENCE/statement"
        "?account_ref=SWITCH_INFLOW_ZAR&currency=ZAR"
    ).json()
    assert len(stmt["entries"]) == 1

    service_mod._singleton = None


# ── 3b: Postgres-backed ledger store factory (selection logic) ─────────────
_LEDGER_ENV_KEYS = (
    "KORENET_PG_CONNECTION_STRING",
    "POSTGRES_CONNECTION_STRING",
    "AZURE_POSTGRESQL_CONNECTION_STRING",
    "DATABASE_CONNECTION_STRING",
    "KORENET_TREASURY_LEDGER_BACKEND",
    "ASPNETCORE_ENVIRONMENT",
    "ENVIRONMENT",
    "KORENET_PRODUCTION",
    "KORENET_DEV_VOLATILE",
)


def _clear_ledger_env(monkeypatch):
    for k in _LEDGER_ENV_KEYS:
        monkeypatch.delenv(k, raising=False)


def test_build_ledger_store_defaults_to_memory(monkeypatch):
    _clear_ledger_env(monkeypatch)
    store = build_ledger_store()
    assert isinstance(store, LedgerStore)


def test_build_ledger_store_memory_override(monkeypatch):
    _clear_ledger_env(monkeypatch)
    monkeypatch.setenv("KORENET_PG_CONNECTION_STRING", "postgresql://x/y")  # ignored
    monkeypatch.setenv("KORENET_TREASURY_LEDGER_BACKEND", "memory")
    store = build_ledger_store()
    assert isinstance(store, LedgerStore)


def test_build_ledger_store_production_requires_durable_backend(monkeypatch):
    _clear_ledger_env(monkeypatch)
    monkeypatch.setenv("KORENET_PRODUCTION", "1")  # production, no PG, no volatile
    with pytest.raises(LedgerBackendUnavailable):
        build_ledger_store()


def test_build_ledger_store_production_volatile_escape_hatch(monkeypatch):
    _clear_ledger_env(monkeypatch)
    monkeypatch.setenv("KORENET_PRODUCTION", "1")
    monkeypatch.setenv("KORENET_DEV_VOLATILE", "1")
    store = build_ledger_store()
    assert isinstance(store, LedgerStore)


def test_service_uses_memory_store_in_test_env(monkeypatch):
    _clear_ledger_env(monkeypatch)
    svc = TreasuryClearingService()
    assert isinstance(svc.ledger, LedgerStore)


# ── instruction persistence store (multi-replica safety foundation) ──────────
from korenet_infrastructure.treasury_clearing.clearing import (
    ClearingInstruction,
    ClearingState,
)
from korenet_infrastructure.treasury_clearing.domains import FlowType as _FlowType
from korenet_infrastructure.treasury_clearing.instruction_store import (
    InMemoryInstructionStore,
    InstructionBackendUnavailable,
    build_instruction_store,
)
from korenet_infrastructure.treasury_clearing.money import Money as _Money

_INSTRUCTION_ENV_KEYS = (
    "KORENET_PG_CONNECTION_STRING",
    "POSTGRES_CONNECTION_STRING",
    "AZURE_POSTGRESQL_CONNECTION_STRING",
    "DATABASE_CONNECTION_STRING",
    "KORENET_TREASURY_INSTRUCTION_BACKEND",
    "ASPNETCORE_ENVIRONMENT",
    "ENVIRONMENT",
    "KORENET_PRODUCTION",
    "KORENET_DEV_VOLATILE",
)


def _clear_instruction_env(monkeypatch):
    for k in _INSTRUCTION_ENV_KEYS:
        monkeypatch.delenv(k, raising=False)


def _make_instruction() -> ClearingInstruction:
    return ClearingInstruction(
        clearing_id="c-1",
        correlation_id="corr-1",
        uetr="A" * 36,
        flow_type=_FlowType.INBOUND,
        source_id="ext-src",
        dest_id="switch-in-ZAR",
        amount=_Money(10000, "ZAR"),
        clearing_account_id="clearing-ZAR",
    )


def test_clearing_instruction_dict_round_trip():
    inst = _make_instruction()
    inst.state = ClearingState.CLEARED
    inst.history.append({"state": "CLEARED", "note": "funding confirmed", "at": "t0"})
    clone = ClearingInstruction.from_dict(inst.to_dict())
    assert clone.to_dict() == inst.to_dict()
    assert clone.flow_type is _FlowType.INBOUND
    assert clone.state is ClearingState.CLEARED
    assert clone.amount.minor == 10000 and clone.amount.currency == "ZAR"
    assert clone.history == inst.history


def test_in_memory_instruction_store_crud_and_lock():
    store = InMemoryInstructionStore()
    inst = _make_instruction()
    store.add(inst)
    assert store.get(inst.clearing_id) is inst
    assert store.get("missing") is None
    with store.lock(inst.clearing_id) as locked:
        assert locked is inst
        locked.state = ClearingState.VALIDATED
    store.save(inst)
    assert store.get(inst.clearing_id).state is ClearingState.VALIDATED
    assert len(store.list()) == 1
    assert store.list(ClearingState.VALIDATED)[0].clearing_id == inst.clearing_id
    assert store.list(ClearingState.POSTED) == []


def test_build_instruction_store_defaults_to_memory(monkeypatch):
    _clear_instruction_env(monkeypatch)
    assert isinstance(build_instruction_store(), InMemoryInstructionStore)


def test_build_instruction_store_memory_override(monkeypatch):
    _clear_instruction_env(monkeypatch)
    monkeypatch.setenv("KORENET_PG_CONNECTION_STRING", "postgresql://x/y")  # ignored
    monkeypatch.setenv("KORENET_TREASURY_INSTRUCTION_BACKEND", "memory")
    assert isinstance(build_instruction_store(), InMemoryInstructionStore)


def test_build_instruction_store_production_requires_durable_backend(monkeypatch):
    _clear_instruction_env(monkeypatch)
    monkeypatch.setenv("KORENET_PRODUCTION", "1")  # production, no PG, no volatile
    with pytest.raises(InstructionBackendUnavailable):
        build_instruction_store()


def test_build_instruction_store_production_volatile_escape_hatch(monkeypatch):
    _clear_instruction_env(monkeypatch)
    monkeypatch.setenv("KORENET_PRODUCTION", "1")
    monkeypatch.setenv("KORENET_DEV_VOLATILE", "1")
    assert isinstance(build_instruction_store(), InMemoryInstructionStore)


def test_orchestrator_uses_injected_instruction_store(monkeypatch):
    _clear_instruction_env(monkeypatch)
    svc = TreasuryClearingService()
    assert isinstance(svc.clearing._store, InMemoryInstructionStore)


# ── settlement-queue persistence (multi-replica safety follow-up) ────────────
from korenet_infrastructure.treasury_clearing.queue import QueueEntry
from korenet_infrastructure.treasury_clearing.queue_store import (
    InMemoryQueueStore,
    QueueBackendUnavailable,
    build_queue_store,
)


def _make_queue_entry(seq: int = 0) -> QueueEntry:
    return QueueEntry(
        clearing_id="c-1",
        rail="RTGS",
        urgency=Urgency.NORMAL,
        amount_minor=25000,
        currency="ZAR",
        seq=seq,
    )


def test_queue_entry_dict_round_trip():
    entry = _make_queue_entry(seq=7)
    entry.status = QueueStatus.RELEASED
    entry.reason = "released ok"
    entry.released_at = "2026-07-14T00:00:00+00:00"
    clone = QueueEntry.from_dict(entry.to_dict())
    assert clone.to_dict() == entry.to_dict()
    assert clone.urgency is Urgency.NORMAL
    assert clone.status is QueueStatus.RELEASED
    assert clone.seq == 7 and clone.amount_minor == 25000


def test_in_memory_queue_store_assigns_seq_and_locks():
    store = InMemoryQueueStore()
    a = store.add(_make_queue_entry())
    assert a.seq == 1  # store assigns a monotonic seq when seq == 0
    b = QueueEntry(
        clearing_id="c-2",
        rail="RTGS",
        urgency=Urgency.HIGH,
        amount_minor=1,
        currency="ZAR",
    )
    assert store.add(b).seq == 2
    assert store.get("c-1").seq == 1
    assert store.get("missing") is None
    with store.lock("c-1") as locked:
        assert locked is a
        locked.status = QueueStatus.RELEASED
    assert store.get("c-1").status is QueueStatus.RELEASED
    assert {e.clearing_id for e in store.list()} == {"c-1", "c-2"}


def test_build_queue_store_defaults_to_memory(monkeypatch):
    _clear_queue_env(monkeypatch)
    assert isinstance(build_queue_store(), InMemoryQueueStore)


def test_build_queue_store_memory_override(monkeypatch):
    _clear_queue_env(monkeypatch)
    monkeypatch.setenv("KORENET_PG_CONNECTION_STRING", "postgresql://x/y")  # ignored
    monkeypatch.setenv("KORENET_TREASURY_QUEUE_BACKEND", "memory")
    assert isinstance(build_queue_store(), InMemoryQueueStore)


def test_build_queue_store_production_requires_durable_backend(monkeypatch):
    _clear_queue_env(monkeypatch)
    monkeypatch.setenv("KORENET_PRODUCTION", "1")  # production, no PG, no volatile
    with pytest.raises(QueueBackendUnavailable):
        build_queue_store()


def test_build_queue_store_production_volatile_escape_hatch(monkeypatch):
    _clear_queue_env(monkeypatch)
    monkeypatch.setenv("KORENET_PRODUCTION", "1")
    monkeypatch.setenv("KORENET_DEV_VOLATILE", "1")
    assert isinstance(build_queue_store(), InMemoryQueueStore)


def test_queue_engine_uses_injected_store(monkeypatch):
    _clear_queue_env(monkeypatch)
    svc = TreasuryClearingService()
    assert isinstance(svc.settlement_queue._store, InMemoryQueueStore)


_QUEUE_ENV_KEYS = (
    "KORENET_PG_CONNECTION_STRING",
    "POSTGRES_CONNECTION_STRING",
    "AZURE_POSTGRESQL_CONNECTION_STRING",
    "DATABASE_CONNECTION_STRING",
    "KORENET_TREASURY_QUEUE_BACKEND",
    "ASPNETCORE_ENVIRONMENT",
    "ENVIRONMENT",
    "KORENET_PRODUCTION",
    "KORENET_DEV_VOLATILE",
)


def _clear_queue_env(monkeypatch):
    for k in _QUEUE_ENV_KEYS:
        monkeypatch.delenv(k, raising=False)

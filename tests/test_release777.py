"""Tests for the KoreNet 7.7.7 multi-site install engine (korenet_infrastructure.release777)."""

from __future__ import annotations

import copy
import hashlib
import json
import uuid
from datetime import datetime, timedelta, timezone

import pytest
import yaml

from korenet_infrastructure.release777 import (
    DEFAULT_MANIFEST_PATH,
    ControllerError,
    EvidenceController,
    ReceiptConflictError,
    ReceiptError,
    ReceiptIntegrityError,
    ReceiptLineageError,
    ReceiptStore,
    build_receipt,
    compute_manifest_digest,
    load_manifest,
    validate_manifest,
)
from korenet_infrastructure.release777.__main__ import _probe_url
from korenet_infrastructure.release777.approvals import (
    ApprovalPolicyError,
    load_policy,
    parse_policy,
    required_approval,
    verify_approvals,
)
from korenet_infrastructure.release777.domain import (
    check_mirror_no_double_count,
    evaluate_card_issuance,
    evaluate_financial_finality,
    evaluate_settlement,
    mask_pan,
    processor_outcome_disposition,
    scan_prohibited,
)
from korenet_infrastructure.release777.gonogo import POST_DECISION_EVIDENCE
from korenet_infrastructure.release777.plan import ROLLBACK_RUNBOOK_ID
from korenet_infrastructure.release777.receipts import validate_receipt
from korenet_infrastructure.release777.stages import STAGE_SPECS, expand
from korenet_infrastructure.release777.workflows import advance, validate_workflow

NOW = datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc)
ISSUED = (NOW - timedelta(hours=1)).isoformat()
CID = str(uuid.UUID(int=777))
MANIFEST = load_manifest()
RELEASE_DIR = DEFAULT_MANIFEST_PATH.parent


def _digest(text: str) -> str:
    return "sha256:" + hashlib.sha256(text.encode()).hexdigest()


def _evidence(kind: str, scope: str) -> dict:
    if kind == "runtime-health":
        return {"ready": True, "url": f"https://{scope}.example/health"}
    if kind == "drift-reports":
        return {"sourceRuntimeDrift": 0, "runtimeDigest": _digest(scope)}
    if kind == "artifact-digests":
        return {"artifactDigest": _digest(scope)}
    if kind == "treasury-zero-double-count-check":
        return {
            "positions": [
                {
                    "positionId": "P1",
                    "economicValueId": "EV1",
                    "kind": "PRIMARY",
                    "amount": "100.00",
                    "currency": "USD",
                },
                {
                    "positionId": "M1",
                    "economicValueId": "EV1",
                    "kind": "MIRROR",
                    "amount": "100.00",
                    "currency": "USD",
                    "mirrorOf": "P1",
                },
            ]
        }
    if kind == "payroll-readiness-readback":
        return {"controls": {c: True for c in MANIFEST["kcm"]["kcm1Controls"]}}
    if kind == "treasury-workflow-readback":
        return {"artifactId": MANIFEST["treasuryWorkflowArtifact"]["artifactId"]}
    if kind == "cross-system-sync":
        return {"sites": list(MANIFEST["targets"])}
    return {"reference": f"{kind}:{scope}"}


def _add(
    store,
    *,
    kind,
    scope,
    stage,
    evidence,
    status="PASS",
    key=None,
    issued=ISSUED,
    reason=None,
):
    chain = (
        ("external-evidence", scope, "*", evidence.get("item", ""))
        if kind == "external-evidence"
        else (kind, scope, stage, "")
    )
    head = store.head(chain)
    receipt = build_receipt(
        kind=kind,
        scope=scope,
        stage=stage,
        status=status,
        evidence=evidence,
        correlation_id=CID,
        idempotency_key=key
        or f"{stage}:{kind}:{scope}:{status}:{json.dumps(evidence, sort_keys=True)}",
        source="test",
        issued_at_utc=issued,
        predecessor_receipt_id=head.receiptId if head else None,
        reason=reason,
    )
    return store.add(receipt)[0]


def _seed(store, skip_stages=(), skip_items=()):
    for stage in MANIFEST["installSequence"]:
        if stage in skip_stages:
            continue
        for req in expand(STAGE_SPECS[stage].requirements, MANIFEST):
            _add(
                store,
                kind=req.kind,
                scope=req.scope,
                stage=stage,
                evidence=_evidence(req.kind, req.scope),
            )
    for item in MANIFEST["pendingLiveEvidence"]:
        if item in skip_items:
            continue
        _add(
            store,
            kind="external-evidence",
            scope="BUNDLE",
            stage="VALIDATE_PACKAGE",
            evidence={"item": item},
        )


class _Sink:
    def __init__(self):
        self.events = []

    def __call__(self, topic, event):
        self.events.append((topic, event))
        return True


def _controller(tmp_path, sink=None):
    return EvidenceController(
        MANIFEST, ReceiptStore(tmp_path), findings=[], publisher=sink, clock=lambda: NOW
    )


def _report(tmp_path):
    return _controller(tmp_path).report(CID)


# ----------------------------------------------------------------- manifest
def test_shipped_manifest_digest_and_artifacts_validate():
    assert compute_manifest_digest(MANIFEST) == MANIFEST["manifestDigest"]
    assert validate_manifest(MANIFEST, RELEASE_DIR) == []


@pytest.mark.parametrize("mode", ["enabled", "missing", "legacy_enabled"])
def test_direct_database_mutation_contract_fails_closed(mode):
    claim = copy.deepcopy(MANIFEST)
    if mode == "enabled":
        claim["architecture"]["directDatabaseMutation"] = True
    elif mode == "missing":
        del claim["architecture"]["directDatabaseMutation"]
    else:
        claim["architecture"]["direct" + "PostgresMutation"] = True
    claim["manifestDigest"] = compute_manifest_digest(claim)
    assert "DIRECT_DB_MUTATION" in {
        f.code for f in validate_manifest(claim, RELEASE_DIR)
    }


def test_tampered_manifest_fails_digest():
    tampered = copy.deepcopy(MANIFEST)
    tampered["cards"]["cvvStorageAllowed"] = True
    codes = {f.code for f in validate_manifest(tampered, RELEASE_DIR)}
    assert {"DIGEST_MISMATCH", "CARD_CVV"} <= codes


def test_resealed_false_completion_claim_is_rejected():
    claim = copy.deepcopy(MANIFEST)
    claim["package"]["deploymentExecuted"] = True
    claim["manifestDigest"] = compute_manifest_digest(claim)
    codes = [f.code for f in validate_manifest(claim, RELEASE_DIR)]
    assert codes == ["FALSE_COMPLETION_CLAIM"]


def test_missing_workflow_artifact_is_an_error(tmp_path):
    (tmp_path / "artifacts").mkdir()
    codes = {f.code for f in validate_manifest(MANIFEST, tmp_path)}
    assert codes == {"ARTIFACT_MISSING"}


# ----------------------------------------------------------------- decisions
def test_empty_store_holds_and_claims_nothing(tmp_path):
    report = _report(tmp_path)
    gng, plan = report["goNoGo"], report["plan"]
    assert gng["bundleDecision"] == "HOLD"
    assert not gng["deploymentExecuted"] and not gng["productionVerified"]
    assert plan["nextStage"] == "LIVE_AZURE_MAPPING_VALIDATION_AFTER_APPROVAL"
    assert [p["confirmationPhrase"] for p in plan["proposals"]] == [
        "CONFIRM RUNBOOK EXECUTION: RB-K777-LIVE-AZURE-MAPPING-VALIDATION-AFTER-APPROVAL"
    ]


def test_full_evidence_is_go_then_live(tmp_path):
    store = ReceiptStore(tmp_path)
    _seed(store, skip_stages={"PUBLISH_MULTI_SITE_GO_LIVE_RECEIPT"})
    report = _report(tmp_path)
    assert report["goNoGo"]["bundleDecision"] == "GO"
    assert (
        report["goNoGo"]["deploymentExecuted"]
        and report["goNoGo"]["productionVerified"]
    )
    assert [p["stage"] for p in report["plan"]["proposals"]] == [
        "PUBLISH_MULTI_SITE_GO_LIVE_RECEIPT"
    ]

    _add(
        store,
        kind="go-live-receipts",
        scope="BUNDLE",
        stage="PUBLISH_MULTI_SITE_GO_LIVE_RECEIPT",
        evidence={"reference": "signed"},
    )
    final = _report(tmp_path)
    assert final["goNoGo"]["currentDecision"] == "LIVE_GO_LIVE_RECEIPT_PUBLISHED"
    assert final["plan"]["completedStages"] == final["plan"]["totalStages"]


def test_without_traffic_receipts_sites_are_conditional_go(tmp_path):
    _seed(
        ReceiptStore(tmp_path),
        skip_stages={
            "ENABLE_ONLY_VERIFIED_TRAFFIC",
            "PUBLISH_MULTI_SITE_GO_LIVE_RECEIPT",
        },
        # Outputs of the traffic and publish stages must not gate the decision.
        skip_items=POST_DECISION_EVIDENCE,
    )
    report = _report(tmp_path)
    assert {s["decision"] for s in report["goNoGo"]["sites"].values()} == {
        "CONDITIONAL_GO"
    }
    (proposal,) = report["plan"]["proposals"]
    assert proposal["stage"] == "ENABLE_ONLY_VERIFIED_TRAFFIC"
    assert proposal["scopes"] == sorted(MANIFEST["targets"])


def test_shared_contract_failure_rolls_back_whole_bundle(tmp_path):
    store = ReceiptStore(tmp_path)
    _seed(store, skip_stages={"PUBLISH_MULTI_SITE_GO_LIVE_RECEIPT"})
    _add(
        store,
        kind="rollout-receipts",
        scope="SHARED",
        stage="DEPLOY_FOUNDATION_SHARED_CONTRACTS",
        evidence={"reference": "rollout timed out"},
        status="FAIL",
        reason="rollout timed out",
    )
    report = _report(tmp_path)
    assert report["goNoGo"]["bundleDecision"] == "ROLLBACK"
    assert {s["decision"] for s in report["goNoGo"]["sites"].values()} == {"ROLLBACK"}
    assert report["plan"]["rollback"]["wholeBundle"] is True
    assert report["plan"]["rollback"]["proposal"]["runbookId"] == "RB-K777-ROLLBACK"


def test_stale_readback_evidence_holds(tmp_path):
    _seed(ReceiptStore(tmp_path), skip_stages={"PUBLISH_MULTI_SITE_GO_LIVE_RECEIPT"})
    controller = EvidenceController(
        MANIFEST,
        ReceiptStore(tmp_path),
        findings=[],
        clock=lambda: NOW + timedelta(days=2),
    )
    report = controller.report(CID)
    assert report["goNoGo"]["bundleDecision"] == "HOLD"
    assert (
        report["goNoGo"]["sites"]["NCD"]["criteria"]["authoritativeSourcesCurrent"][
            "state"
        ]
        == "MISSING"
    )


def test_double_counted_treasury_evidence_fails_acceptance(tmp_path):
    store = ReceiptStore(tmp_path)
    _seed(store, skip_stages={"PUBLISH_MULTI_SITE_GO_LIVE_RECEIPT"})
    bad = _evidence("treasury-zero-double-count-check", "TREASURY")
    bad["positions"][1]["kind"] = "PRIMARY"
    _add(
        store,
        kind="treasury-zero-double-count-check",
        scope="TREASURY",
        stage="RUN_PER_SITE_ACCEPTANCE",
        evidence=bad,
    )
    report = _report(tmp_path)
    assert report["goNoGo"]["units"]["TREASURY"]["state"] == "FAIL"
    assert report["goNoGo"]["sites"]["CRM"]["decision"] == "NO_GO"
    assert report["goNoGo"]["sites"]["NCD"]["decision"] != "NO_GO"


# ----------------------------------------------------------------- controller
def test_drift_on_live_site_reopens_gate_and_rolls_back(tmp_path):
    sink = _Sink()
    _seed(ReceiptStore(tmp_path), skip_stages={"PUBLISH_MULTI_SITE_GO_LIVE_RECEIPT"})
    controller = _controller(tmp_path, sink)
    baseline = controller.handle("startup_reconcile", correlation_id=CID)
    assert baseline["report"]["goNoGo"]["bundleDecision"] == "GO"

    store = ReceiptStore(tmp_path)
    head = store.head(("drift-reports", "NCD", "READBACK_EACH_SITE", ""))
    drift = build_receipt(
        kind="drift-reports",
        scope="NCD",
        stage="READBACK_EACH_SITE",
        status="PASS",
        evidence={"sourceRuntimeDrift": 1, "runtimeDigest": _digest("NCD")},
        correlation_id=CID,
        idempotency_key="drift-ncd-2",
        source="test",
        issued_at_utc=ISSUED,
        predecessor_receipt_id=head.receiptId,
    )
    result = controller.handle("incident_detected", correlation_id=CID, receipt=drift)

    assert result["report"]["goNoGo"]["sites"]["NCD"]["decision"] == "ROLLBACK"
    assert result["report"]["plan"]["rollback"]["units"] == ["NCD"]
    assert "site:NCD:sourceRuntimeDriftEquals0" in result["gatesReopened"]
    assert [s["step"] for s in result["trace"]] == MANIFEST["evidenceController"][
        "flow"
    ]
    reopened = [
        (t, e) for t, e in sink.events if e["eventType"] == "release777.gate.reopened"
    ]
    assert reopened and all(t.startswith("korenet-") for t, _ in reopened)


def test_controller_rejects_card_data_and_publishes_error(tmp_path):
    sink = _Sink()
    receipt = build_receipt(
        kind="test-runs",
        scope="CARD",
        stage="SHADOW_VALIDATE",
        status="PASS",
        evidence={"note": "card 4111 1111 1111 1111 approved"},
        correlation_id=CID,
        idempotency_key="leak",
        source="test",
        issued_at_utc=ISSUED,
    )
    with pytest.raises(ControllerError, match="RECEIPT_INVALID"):
        _controller(tmp_path, sink).handle(
            "EVIDENCE_ADDED", correlation_id=CID, receipt=receipt
        )
    assert ReceiptStore(tmp_path).all() == []
    assert sink.events[-1][0] == "korenet-infrastructure-errors"


def test_controller_rejects_unknown_trigger(tmp_path):
    with pytest.raises(ControllerError, match="UNKNOWN_TRIGGER"):
        _controller(tmp_path, _Sink()).handle("JUST_DO_IT", correlation_id=CID)


# ----------------------------------------------------------------- receipts
def test_receipt_store_idempotency_lineage_and_integrity(tmp_path):
    store = ReceiptStore(tmp_path)
    first = _add(
        store,
        kind="SBOMs",
        scope="NCD",
        stage="GENERATE_SBOM_AND_DIGESTS",
        evidence={"a": 1},
        key="k1",
    )
    assert store.add(first) == (first, False)

    conflicting = build_receipt(
        kind="SBOMs",
        scope="NCD",
        stage="GENERATE_SBOM_AND_DIGESTS",
        status="PASS",
        evidence={"a": 2},
        correlation_id=CID,
        idempotency_key="k1",
        source="test",
        predecessor_receipt_id=first.receiptId,
    )
    with pytest.raises(ReceiptConflictError):
        store.add(conflicting)

    fork = build_receipt(
        kind="SBOMs",
        scope="NCD",
        stage="GENERATE_SBOM_AND_DIGESTS",
        status="PASS",
        evidence={"a": 3},
        correlation_id=CID,
        idempotency_key="k2",
        source="test",
    )
    with pytest.raises(ReceiptLineageError):
        store.add(fork)

    path = tmp_path / "receipts" / f"{first.receiptId}.json"
    data = json.loads(path.read_text())
    data["evidence"]["a"] = 99
    path.write_text(json.dumps(data))
    with pytest.raises(ReceiptIntegrityError):
        store.all()


def test_revocation_clears_external_evidence_gate(tmp_path):
    store = ReceiptStore(tmp_path)
    item = MANIFEST["pendingLiveEvidence"][0]
    receipt = _add(
        store,
        kind="external-evidence",
        scope="BUNDLE",
        stage="VALIDATE_PACKAGE",
        evidence={"item": item},
    )
    assert _report(tmp_path)["goNoGo"]["externalEvidence"][item]["state"] == "PASS"
    store.add(
        store.build_revocation(
            receipt.receiptId,
            reason="secret rotated",
            correlation_id=CID,
            source="test",
        )
    )
    assert _report(tmp_path)["goNoGo"]["externalEvidence"][item]["state"] == "MISSING"


# ----------------------------------------------------------------- domain
def test_prohibited_data_scanning_and_masking():
    assert scan_prohibited({"cvv": "123"}) == ["$.cvv (CVV)"]
    assert scan_prohibited({"buildId": "1764417600000", "digest": _digest("x")}) == []
    assert mask_pan("4111 1111 1111 1111") == "411111******1111"


def test_mirror_rule_counts_one_economic_value_once():
    positions = _evidence("treasury-zero-double-count-check", "TREASURY")["positions"]
    ok = check_mirror_no_double_count(positions)
    assert ok.passed and ok.totals == {"USD": "100.00"}

    mismatched = copy.deepcopy(positions)
    mismatched[1]["amount"] = "100.01"
    assert check_mirror_no_double_count(mismatched).violations == ["MIRROR_MISMATCH:M1"]
    float_amount = copy.deepcopy(positions)
    float_amount[0]["amount"] = 100.0
    assert not check_mirror_no_double_count(float_amount).passed


@pytest.mark.parametrize(
    ("evidence", "final"),
    [
        (
            {
                "externalFinalityVerified": True,
                "ledgerPostingVerified": True,
                "reconciliationVariance": "0.00",
            },
            True,
        ),
        (
            {
                "externalFinalityVerified": True,
                "ledgerPostingVerified": True,
                "reconciliationVariance": "0.01",
            },
            False,
        ),
        (
            {
                "externalFinalityVerified": True,
                "ledgerPostingVerified": True,
                "reconciliationVariance": 0.0,
            },
            False,
        ),
        (
            {
                "externalFinalityVerified": True,
                "ledgerPostingVerified": True,
                "reconciliationVariance": "0.00",
                "finalitySource": "USETTLE_INTERNAL",
            },
            False,
        ),
    ],
)
def test_financial_finality(evidence, final):
    assert evaluate_financial_finality(evidence).final is final


def test_iso_sent_is_never_final():
    evidence = {"MsgId": "m", "EndToEndId": "e", "UETR": "u", "isoStatus": "SENT"}
    result = evaluate_settlement("ISO20022", evidence, MANIFEST)
    assert not result.final and "ISO_SENT_IS_NOT_FINAL" in result.reasons


def test_card_controls():
    request = {
        "network": "VISA",
        "cardType": "VIRTUAL",
        "programAuthorityEvidence": "pa",
        "binSponsorshipEvidence": "bin",
        "networkCertificationEvidence": "cert",
    }
    assert evaluate_card_issuance(request, MANIFEST) == [
        "EVIDENCE_MISSING:issuerProcessorEvidence"
    ]
    assert (
        processor_outcome_disposition("TIMEOUT", MANIFEST)
        == "RECONCILING_NO_BLIND_RETRY"
    )


# ----------------------------------------------------------------- workflows
def test_treasury_workflow_gates_reservation_and_enforces_zero_variance():
    doc = json.loads(
        (RELEASE_DIR / MANIFEST["treasuryWorkflowArtifact"]["file"]).read_text()
    )
    reserve = advance(
        doc,
        "MAPPED",
        "RESERVED",
        {"reservationAmountApproved": True, "mirrorZeroDoubleCount": True},
        CID,
    )
    assert reserve["allowed"] is False and reserve["state"] == "MAPPED"
    assert (
        reserve["proposal"]["confirmationPhrase"]
        == "CONFIRM RUNBOOK EXECUTION: RB-K777-TREASURY-RESERVE"
    )
    unbooked = advance(
        doc,
        "RESERVED",
        "INSTRUCTED",
        {"approvedRail": True, "beneficiaryVerified": True, "complianceCleared": True},
        CID,
    )
    assert unbooked["missing"] == ["sourceVaultReservationBooked"]
    assert unbooked["proposal"] is None

    assert (
        advance(doc, "LEDGER_POSTED", "FINAL", {"reconciliationVariance": "0.00"}, CID)[
            "state"
        ]
        == "FINAL"
    )
    blocked = advance(
        doc, "LEDGER_POSTED", "FINAL", {"reconciliationVariance": "1.00"}, CID
    )
    assert blocked["allowed"] is False and blocked["missing"]


# ----------------------------------------------------------------- approval bands
POLICY = load_policy()
OWNER = POLICY.owner_id


@pytest.mark.parametrize(
    ("amount", "tier", "approvers", "owner"),
    [
        ("5000000.00", "STANDARD", 0, False),
        ("5000000.01", "APPROVER", 1, False),
        ("500000000.00", "APPROVER", 1, False),
        ("500000000.01", "OWNER", 1, True),
        ("5000000000.00", "OWNER", 1, True),
        ("5000000000.01", "QUORUM", 2, True),
        (None, "QUORUM", 2, True),
        (6000000.0, "QUORUM", 2, True),
        ("-1.00", "QUORUM", 2, True),
    ],
)
def test_amount_bands(amount, tier, approvers, owner):
    requirement = required_approval(POLICY, amount, moves_money=True)
    assert (requirement["tier"], requirement["approversRequired"]) == (tier, approvers)
    assert requirement["ownerRequired"] is owner


def test_non_money_runbooks_need_no_named_approver():
    assert required_approval(POLICY, None, moves_money=False)["approversRequired"] == 0


def test_agents_never_count_and_owner_is_enforced():
    owner_band = required_approval(POLICY, "600000000.00", moves_money=True)
    assert verify_approvals(owner_band, [{"approverId": "guy", "automated": False}])
    assert verify_approvals(owner_band, [{"approverId": OWNER, "automated": True}])
    assert (
        verify_approvals(owner_band, [{"approverId": OWNER, "automated": False}]) == []
    )

    quorum = required_approval(POLICY, "6000000000.00", moves_money=True)
    one_human = [
        {"approverId": OWNER, "automated": False},
        {"approverId": "benjii-prime", "automated": True},
    ]
    assert verify_approvals(quorum, one_human)
    two_humans = [
        {"approverId": OWNER, "automated": False},
        {"approverId": "guy", "automated": False},
    ]
    assert verify_approvals(quorum, two_humans) == []


def test_money_transition_proposal_carries_amount_band():
    doc = json.loads(
        (RELEASE_DIR / MANIFEST["payrollWorkflowArtifact"]["file"]).read_text()
    )
    evidence = {
        "authoritativePayrollFunding": True,
        "reservationAmountApproved": True,
        "amount": "750000000.00",
        "currency": "ZAR",
    }
    result = advance(
        doc, "INSTRUMENT_VERIFIED", "FUNDING_RESERVED", evidence, CID, POLICY
    )
    approval = result["proposal"]["approval"]
    assert (approval["tier"], approval["ownerId"]) == ("OWNER", OWNER)


def test_policy_that_relaxes_a_higher_band_is_rejected():
    doc = json.loads((RELEASE_DIR / "approval-policy.json").read_text())
    doc["bands"][3]["ownerRequired"] = False
    with pytest.raises(ApprovalPolicyError, match="may not relax"):
        parse_policy(doc)


# ----------------------------------------------------------------- review regressions
def test_editing_a_stored_receipt_is_detected(tmp_path):
    store = ReceiptStore(tmp_path)
    failed = _add(
        store,
        kind="runtime-health",
        scope="NCD",
        stage="READBACK_EACH_SITE",
        evidence={"ready": False},
        status="FAIL",
        reason="HTTP 503",
    )
    path = tmp_path / "receipts" / f"{failed.receiptId}.json"
    data = json.loads(path.read_text())
    data.update(status="PASS", reason=None)
    path.write_text(json.dumps(data))
    with pytest.raises(ReceiptIntegrityError):
        store.all()


def test_go_requires_every_pre_traffic_requirement_for_the_site(tmp_path):
    store = ReceiptStore(tmp_path)
    _seed(
        store,
        skip_stages={
            "ENABLE_ONLY_VERIFIED_TRAFFIC",
            "PUBLISH_MULTI_SITE_GO_LIVE_RECEIPT",
        },
    )
    rollback = store.head(("rollback-verification", "NCD", "VERIFY_ROLLBACK", ""))
    store.add(
        store.build_revocation(
            rollback.receiptId,
            reason="rollback rehearsal invalidated",
            correlation_id=CID,
            source="test",
        )
    )
    report = _report(tmp_path)
    sites = report["goNoGo"]["sites"]
    assert sites["NCD"]["decision"] == "HOLD"
    assert sites["NCD"]["criteria"]["allApplicableChecksPass"]["state"] == "MISSING"
    (proposal,) = report["plan"]["proposals"]
    assert proposal["stage"] == "ENABLE_ONLY_VERIFIED_TRAFFIC"
    assert proposal["scopes"] == sorted(s for s in MANIFEST["targets"] if s != "NCD")


def test_store_is_bound_to_one_manifest(tmp_path):
    _controller(tmp_path)
    resealed = copy.deepcopy(MANIFEST)
    resealed["targets"]["NCD"]["host"] = "ncd2.korenet.cloud"
    resealed["manifestDigest"] = compute_manifest_digest(resealed)
    with pytest.raises(ControllerError, match="bound to manifest"):
        EvidenceController(
            resealed, ReceiptStore(tmp_path), findings=[], clock=lambda: NOW
        )


def test_concurrent_writer_is_locked_out(tmp_path):
    store = ReceiptStore(tmp_path)
    with store._locked():
        with pytest.raises(ReceiptError, match="locked"):
            with store._locked(timeout_s=0.1):
                pass


@pytest.mark.parametrize(
    "payload",
    [
        {"note": "4111 1111 1111 1111 123"},
        {"note": "4111111111111111 123"},
        {"ref": 4111111111111111},
        {"cvvCode": "123"},
        {"signingPrivateKeyPem": "x"},
        {"blob": "-----BEGIN " + "PRIVATE KEY-----"},
    ],
)
def test_scanner_catches_reviewed_card_and_key_forms(payload):
    assert scan_prohibited(payload)


def test_scanner_allows_large_amounts_and_scans_receipt_free_text():
    assert scan_prohibited({"amount": "4111111111111111.00"}) == []
    receipt = build_receipt(
        kind="runtime-health",
        scope="NCD",
        stage="READBACK_EACH_SITE",
        status="FAIL",
        evidence={"ready": False},
        correlation_id=CID,
        idempotency_key="k",
        source="test",
        issued_at_utc=ISSUED,
        reason="card 4111111111111111 declined",
    )
    assert any("reason" in e for e in validate_receipt(receipt, MANIFEST))


def test_policy_rejects_quoted_booleans_and_counts_people_once():
    doc = json.loads((RELEASE_DIR / "approval-policy.json").read_text())
    doc["bands"][2]["ownerRequired"] = "true"
    with pytest.raises(ApprovalPolicyError, match="boolean"):
        parse_policy(doc)
    quorum = required_approval(POLICY, "6000000000.00", moves_money=True)
    one_person = [
        {"approverId": OWNER, "automated": False},
        {"approverId": f" {OWNER.upper()} ", "automated": False},
        {"approverId": "   ", "automated": False},
    ]
    assert verify_approvals(quorum, one_person)


def test_amount_with_trailing_newline_is_undetermined():
    assert (
        required_approval(POLICY, "5000000.00\n", moves_money=True)["tier"] == "QUORUM"
    )


def test_reservation_that_requires_its_own_booking_is_rejected():
    ref = MANIFEST["treasuryWorkflowArtifact"]
    doc = json.loads((RELEASE_DIR / ref["file"]).read_text())
    for transition in doc["stateMachine"]["transitions"]:
        if "reservationAmountApproved" in transition["requires"]:
            transition["requires"].append("sourceVaultReservationBooked")
    codes = {f.code for f in validate_workflow(doc, MANIFEST, ref, "treasury")}
    assert "TREASURY_RESERVE_FIRST" in codes


@pytest.mark.parametrize("path", ["@evil.example/health", "//evil.example/", "health"])
def test_probe_path_cannot_leave_the_site_host(path):
    with pytest.raises(ValueError):
        _probe_url("card.korenet.cloud", path)


def test_reingesting_the_same_request_is_idempotent(tmp_path):
    controller = _controller(tmp_path, _Sink())

    def request(issued):
        return build_receipt(
            kind="SBOMs",
            scope="NCD",
            stage="GENERATE_SBOM_AND_DIGESTS",
            status="PASS",
            evidence={"sbom": "ncd.spdx.json"},
            correlation_id=CID,
            idempotency_key="ci-77-ncd-sbom",
            source="ci",
            issued_at_utc=issued,
            predecessor_receipt_id=ReceiptStore(tmp_path).head(
                ("SBOMs", "NCD", "GENERATE_SBOM_AND_DIGESTS", "")
            )
            and ReceiptStore(tmp_path)
            .head(("SBOMs", "NCD", "GENERATE_SBOM_AND_DIGESTS", ""))
            .receiptId,
        )

    first = controller.handle(
        "EVIDENCE_ADDED", correlation_id=CID, receipt=request(ISSUED)
    )
    retry = controller.handle(
        "EVIDENCE_ADDED", correlation_id=CID, receipt=request(NOW.isoformat())
    )
    assert first["created"] is True and retry["created"] is False
    assert retry["receiptId"] == first["receiptId"]
    assert len(ReceiptStore(tmp_path).all()) == 1


def test_stale_lock_from_a_crashed_writer_is_recovered(tmp_path):
    import os
    import time

    store = ReceiptStore(tmp_path)
    lock = tmp_path / ".store.lock"
    lock.write_text("dead-writer\n")
    old = time.time() - 3600
    os.utime(lock, (old, old))
    with store._locked(timeout_s=1):
        pass
    assert not lock.exists()


@pytest.mark.parametrize(
    "payload",
    [
        {"note": "4111.1111.1111.1111"},
        {"ref": 4111111111111111.0},
        {"amount": "4111111111111111"},
    ],
)
def test_scanner_catches_dotted_float_and_bare_amount_pans(payload):
    assert scan_prohibited(payload)


# ----------------------------------------------------------------- runbook specs
def _proposable_runbooks() -> dict:
    """Every runbook id the engine can propose, mapped to whether it moves money."""
    ids = {
        spec.runbook_id: False
        for spec in STAGE_SPECS.values()
        if spec.gated and spec.name in MANIFEST["installSequence"]
    }
    ids[ROLLBACK_RUNBOOK_ID] = False
    for key in ("treasuryWorkflowArtifact", "payrollWorkflowArtifact"):
        doc = json.loads((RELEASE_DIR / MANIFEST[key]["file"]).read_text())
        for transition in doc["stateMachine"]["transitions"]:
            if transition.get("gated"):
                ids[transition["runbookId"]] = True
    return ids


def test_every_proposable_runbook_has_an_active_spec_bound_to_the_approval_policy():
    repo = DEFAULT_MANIFEST_PATH.parents[2]
    policy_bands = [
        {
            "tier": b.tier,
            "above": f"{b.above:.2f}",
            "namedApprovers": b.approvers,
            "ownerRequired": b.owner_required,
        }
        for b in POLICY.bands
    ]
    for runbook_id, moves_money in _proposable_runbooks().items():
        spec_path = repo / "config" / "runbooks" / f"{runbook_id}.yaml"
        spec = yaml.safe_load(spec_path.read_text(encoding="utf-8"))
        assert spec["runbookId"] == runbook_id
        assert spec["confirmationPhrase"] == f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"
        assert (spec["status"], spec["executable"], spec["disabledForExecution"]) == (
            "ACTIVE",
            True,
            False,
        )
        assert (
            spec["implementation"]["handler"]
            == "Tools/runbook-executor/src/k777Runbooks.ts"
        )
        assert spec["enablementPending"], "remaining live prerequisites must be listed"
        assert spec["release"]["manifestDigest"] == MANIFEST["manifestDigest"]
        assert spec["contract"]["movesMoney"] is moves_money
        assert spec["contract"]["pnrPreflightRequired"] is True
        assert spec["contract"]["approvalEnvelopeRequired"] is True
        assert spec["contract"]["executionIntentRequired"] is True
        assert spec["contract"]["dualApprovalRequired"] is False
        approval = spec["approvalPolicy"]
        if moves_money:
            assert approval["bands"] == policy_bands
            assert approval["undeterminedAmountTier"] == POLICY.undetermined_tier
        elif runbook_id == "RB-K777-PUBLISH-MULTI-SITE-GO-LIVE-RECEIPT":
            assert (approval["tier"], approval["ownerRequired"]) == (
                "OWNER_SIGNED",
                True,
            )
        else:
            assert approval["tier"] == POLICY.non_money_tier

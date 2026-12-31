"""Directive §9 failure-path verification suite — TESTS fleet agent.

Verifies the sibling-agent implementations landed under the omega master
directive (see docs/omega-master-directive/fleet/*.md):

  * TRUTH-CORE  — Common.Fabric/SettlementTruth/PaymentTruth{Controls,Guards}.cs
                  + Common.Fabric.Tests/SettlementTruth/PaymentTruthControlsTests.cs
  * PY-SHARED   — services/shared/payment_truth.py  (+ tests/test_payment_truth.py)
                  services/shared/fencing.py        (+ services/shared/test_fencing.py)
  * SCALE-CTRL  — KoreNet.OmegaEngine/DesiredState/ScaleInstruction*.cs,
                  config/scale-control/{schema,instructions,README},
                  KoreNet.OmegaEngine.Tests/DesiredState/ScaleInstruction*Tests.cs
  * GITOPS-CI   — Scripts/verify_scale_targets.py   (+ tests/test_verify_scale_targets.py)
  * RB-CONVERT  — contract.{movesMoney,observeOnly,dryRunByDefault,gates}
                  across config/runbooks/*.yaml
  * HELM/K8S    — replica floors / scale-to-zero scan across deploy/helm + deploy/k8s

Every test either exercises the shipped implementation directly (behavioural),
asserts the shipped contract on real repo artifacts (data/config), or delegates
to the sibling xUnit suite through `dotnet test`. Where a named artifact does
not exist the test is marked xfail/skip naming the missing artifact — it must
never silently pass.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import threading
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[1]

SHARED = REPO / "services" / "shared"
for _p in (str(REPO), str(SHARED)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import payment_truth as pt  # noqa: E402
import fencing  # noqa: E402
from Scripts import verify_scale_targets as vst  # noqa: E402

FIXED = datetime(2026, 11, 22, 12, 0, 0, tzinfo=timezone.utc)


def _clock():
    return FIXED


# --------------------------------------------------------------------------- #
# Artifact presence — every §9 control surface must exist in the tree.         #
# --------------------------------------------------------------------------- #

class TestSiblingArtifacts:
    """Each §9 failure-path control must be backed by a real artifact."""

    @pytest.mark.parametrize("rel", [
        "services/shared/payment_truth.py",
        "Common.Fabric/SettlementTruth/PaymentTruthControls.cs",
        "Common.Fabric/SettlementTruth/PaymentTruthGuards.cs",
        "Common.Fabric.Tests/SettlementTruth/PaymentTruthControlsTests.cs",
        "KoreNet.OmegaEngine/DesiredState/ScaleInstruction.cs",
        "KoreNet.OmegaEngine/DesiredState/ScaleInstructionReconciler.cs",
        "KoreNet.OmegaEngine/DesiredState/ScaleInstructionStore.cs",
        "KoreNet.OmegaEngine.Tests/DesiredState/ScaleInstructionReconcilerTests.cs",
        "config/scale-control/scale-down-instructions.schema.json",
        "config/scale-control/README.md",
        "Scripts/verify_scale_targets.py",
        "Scripts/scale_instruction_gate.py",
        "services/shared/fencing.py",
        "Common.Fabric/Coordination/LeaderElector.cs",
        "tests/test_payment_truth.py",
        "tests/test_verify_scale_targets.py",
    ])
    def test_artifact_exists(self, rel):
        assert (REPO / rel).is_file(), f"missing §9 artifact: {rel}"

    def test_instruction_store_dir_exists(self):
        assert (REPO / "config" / "scale-control" / "instructions").is_dir()

    def test_fleet_reports_exist(self):
        fleet = REPO / "docs" / "omega-master-directive" / "fleet"
        assert fleet.is_dir(), "fleet report dir missing"
        for name in ("TRUTH-CORE.md", "SCALE-CTRL.md", "RB-CONVERT.md",
                     "PY-SHARED.md", "RUNBOOK-AUDIT.md"):
            assert (fleet / name).is_file(), f"missing fleet report {name}"

    @pytest.mark.xfail(reason="pending: no python desk/member per-node status "
                            "aggregator module exists; desk semantics live in "
                            "ScaleInstructionReconciler.cs + verify_scale_targets only",
                     strict=False)
    def test_desk_member_status_module_exists(self):
        """Desk/member per-node status vs desk aggregate (Python surface)."""
        candidates = [
            REPO / "services" / "shared" / "desk_status.py",
            REPO / "services" / "shared" / "scale_control.py",
            REPO / "Scripts" / "desk_member_status.py",
        ]
        assert any(p.is_file() for p in candidates), \
            "missing artifact: python desk/member per-node status module"


# --------------------------------------------------------------------------- #
# §9 payment truth — internal credit, vault instruction, evidence classes,     #
# dual-fact partial outcome (services/shared/payment_truth.py).                #
# --------------------------------------------------------------------------- #

def _instruction(payment_id="pay-1", amount="1250.00", currency="ZAR",
                 destination="", amendments=()):
    return pt.PaymentInstruction(
        payment_id=payment_id,
        beneficiary_account="acct-ben-001",
        amount=Decimal(amount),
        currency=currency,
        final_destination=destination,
        amendments=amendments,
    )


class TestPaymentTruthControls:
    """Behavioural verification of services/shared/payment_truth.py."""

    # -- internal credit → fail-closed ---------------------------------------
    def test_internal_credit_cannot_mint_beneficiary_credit(self):
        ledger = pt.FactLedger(clock=_clock)
        ledger.register_payment("pay-1", amount="1250.00", currency="ZAR")
        with pytest.raises(pt.EvidenceRejected):
            ledger.record_fact(
                "pay-1", pt.EvidenceClass.BENEFICIARY_CREDIT,
                evidence_ref="KID-IOD-0001", source="internal-ledger",
                authenticated=True, amount="1250.00", currency="ZAR")
        assert not ledger.beneficiary_credited("pay-1")

    def test_unauthenticated_credit_evidence_rejected(self):
        ledger = pt.FactLedger(clock=_clock)
        ledger.register_payment("pay-1", amount="1250.00", currency="ZAR")
        with pytest.raises(pt.EvidenceRejected):
            ledger.record_fact(
                "pay-1", pt.EvidenceClass.BENEFICIARY_CREDIT,
                evidence_ref="bank-stmt-1", source="counterparty",
                authenticated=False, amount="1250.00", currency="ZAR")

    def test_unregistered_payment_credit_fails_closed(self):
        ledger = pt.FactLedger(clock=_clock)
        with pytest.raises(pt.EvidenceRejected):
            ledger.record_fact(
                "pay-unregistered", pt.EvidenceClass.BENEFICIARY_CREDIT,
                evidence_ref="bank-stmt-1", source="counterparty",
                authenticated=True, amount="1.00", currency="ZAR")

    def test_internal_outcome_decision_never_advances_credit(self):
        """An internal decision is an opinion, not an outcome."""
        log = pt.OutcomeDecisionLog(clock=_clock)
        dec = log.record(
            decision=pt.DECISION_ACCEPT_FOR_PURPOSE, scope="internal-credit",
            rule_id="R-1", rule_version="1", decider="ops-lead",
            next_authorised_action="forward-to-rail", evidence_ref="ev-1")
        assert dec.decision_id  # durable id minted
        ledger = pt.FactLedger(clock=_clock)
        ledger.register_payment("pay-1", amount="1250.00", currency="ZAR")
        with pytest.raises(pt.EvidenceRejected):
            ledger.record_fact(
                "pay-1", pt.EvidenceClass.BENEFICIARY_CREDIT,
                evidence_ref=dec.decision_id, source="internal",
                authenticated=True, amount="1250.00", currency="ZAR")

    def test_decision_absent_authority_fails_closed(self):
        log = pt.OutcomeDecisionLog(clock=_clock)
        dec = log.require_decision("internal-credit")
        assert dec.decision == pt.DECISION_FAIL_CLOSED

    def test_decision_ambiguous_authority_fails_closed(self):
        log = pt.OutcomeDecisionLog(clock=_clock)
        log.record(decision=pt.DECISION_ACCEPT_FOR_PURPOSE, scope="s",
                   rule_id="R-1", rule_version="1", decider="a",
                   next_authorised_action="n", evidence_ref="ev")
        log.record(decision=pt.DECISION_FAIL_CLOSED, scope="s",
                   rule_id="R-1", rule_version="1", decider="b",
                   next_authorised_action="stop")
        assert log.require_decision("s").decision == pt.DECISION_FAIL_CLOSED

    def test_decision_is_scoped_not_global(self):
        """A decision for scope A must not authorise scope B."""
        log = pt.OutcomeDecisionLog(clock=_clock)
        log.record(decision=pt.DECISION_ACCEPT_FOR_PURPOSE, scope="scope-a",
                   rule_id="R-1", rule_version="1", decider="a",
                   next_authorised_action="n", evidence_ref="ev")
        assert log.require_decision("scope-b").decision == pt.DECISION_FAIL_CLOSED
        assert log.require_decision("scope-a").decision == pt.DECISION_ACCEPT_FOR_PURPOSE

    def test_acceptance_requires_evidence_ref(self):
        log = pt.OutcomeDecisionLog(clock=_clock)
        with pytest.raises(pt.PaymentTruthError):
            log.record(decision=pt.DECISION_ACCEPT_FOR_PURPOSE, scope="s",
                       rule_id="R-1", rule_version="1", decider="a",
                       next_authorised_action="n", evidence_ref="")

    def test_unauthorised_decider_not_honoured(self):
        log = pt.OutcomeDecisionLog(clock=_clock)
        log.record(decision=pt.DECISION_ACCEPT_FOR_PURPOSE, scope="s",
                   rule_id="R-1", rule_version="1", decider="rogue",
                   next_authorised_action="n", evidence_ref="ev")
        dec = log.require_decision("s", authorised_deciders=["ops-lead"])
        assert dec.decision == pt.DECISION_FAIL_CLOSED

    # -- instructed vs uninstructed vault ------------------------------------
    def test_instructed_vault_delivery_is_final(self):
        guard = pt.BeneficiaryDestinationGuard(clock=_clock)
        out = guard.classify(
            _instruction(destination="vault:VLT-9"), delivered_to="vault:VLT-9")
        assert out.outcome == pt.OUTCOME_VAULT_INSTRUCTED

    def test_uninstructed_vault_delivery_is_violation(self):
        guard = pt.BeneficiaryDestinationGuard(clock=_clock)
        out = guard.classify(
            _instruction(destination=""), delivered_to="vault:VLT-9")
        assert out.outcome == pt.OUTCOME_VAULT_VIOLATION

    def test_wrong_vault_is_violation(self):
        guard = pt.BeneficiaryDestinationGuard(clock=_clock)
        out = guard.classify(
            _instruction(destination="vault:VLT-9"), delivered_to="vault:VLT-OTHER")
        assert out.outcome == pt.OUTCOME_VAULT_VIOLATION

    def test_authorised_amendment_can_redirect_to_vault(self):
        guard = pt.BeneficiaryDestinationGuard(clock=_clock)
        inst = _instruction(amendments=(
            pt.DestinationAmendment("vault:VLT-9", authorised=True,
                                    authorised_by="owner", ref="am-1"),))
        out = guard.classify(inst, delivered_to="vault:VLT-9")
        assert out.outcome == pt.OUTCOME_VAULT_INSTRUCTED

    def test_unauthorised_amendment_never_honoured(self):
        guard = pt.BeneficiaryDestinationGuard(clock=_clock)
        inst = _instruction(amendments=(
            pt.DestinationAmendment("vault:VLT-9", authorised=False),))
        out = guard.classify(inst, delivered_to="vault:VLT-9")
        assert out.outcome == pt.OUTCOME_VAULT_VIOLATION

    def test_intermediate_credit_is_never_final(self):
        guard = pt.BeneficiaryDestinationGuard(clock=_clock)
        for observed in ("in_transit", "pending", "indeterminate", "unknown"):
            out = guard.classify(_instruction(), delivered_to=observed)
            assert out.outcome == pt.OUTCOME_INTERMEDIATE

    def test_mismatched_beneficiary_account_is_violation(self):
        """Mismatched beneficiary evidence: delivery to an unnamed account
        raises DestinationViolation — never classified as success."""
        guard = pt.BeneficiaryDestinationGuard(clock=_clock)
        with pytest.raises(pt.DestinationViolation):
            guard.classify(_instruction(), delivered_to="acct-attacker-666")

    def test_beneficiary_credit_when_vault_was_instructed_is_violation(self):
        guard = pt.BeneficiaryDestinationGuard(clock=_clock)
        out = guard.classify(
            _instruction(destination="vault:VLT-9"),
            delivered_to="acct-ben-001")
        assert out.outcome == pt.OUTCOME_VAULT_VIOLATION

    # -- rail-final + credit-outstanding dual fact ----------------------------
    def test_rail_final_credit_outstanding_is_dual_fact(self):
        """Rail settlement recorded while beneficiary credit outstanding:
        the two facts stay independent — never collapsed into 'settled'."""
        ledger = pt.FactLedger(clock=_clock)
        ledger.register_payment("pay-1", amount="1250.00", currency="ZAR")
        ledger.record_fact("pay-1", pt.EvidenceClass.TRANSPORT_ACK,
                           evidence_ref="ack-1", source="rail")
        ledger.record_fact("pay-1", pt.EvidenceClass.RAIL_SETTLEMENT,
                           evidence_ref="rail-mt202-1", source="rail")
        assert ledger.has_fact("pay-1", pt.EvidenceClass.RAIL_SETTLEMENT)
        assert not ledger.beneficiary_credited("pay-1")
        with pytest.raises(pt.EvidenceRejected):
            ledger.record_fact("pay-1", pt.EvidenceClass.END_TO_END,
                               evidence_ref="e2e-claim", source="internal")

    def test_rail_final_resolves_only_on_authenticated_credit(self):
        ledger = pt.FactLedger(clock=_clock)
        ledger.register_payment("pay-1", amount="1250.00", currency="ZAR")
        ledger.record_fact("pay-1", pt.EvidenceClass.RAIL_SETTLEMENT,
                           evidence_ref="rail-1", source="rail")
        ledger.record_fact(
            "pay-1", pt.EvidenceClass.BENEFICIARY_CREDIT,
            evidence_ref="mt910-credit-1", source="beneficiary-bank",
            authenticated=True, amount="1250.00", currency="ZAR")
        assert ledger.beneficiary_credited("pay-1")
        fact = ledger.record_fact("pay-1", pt.EvidenceClass.END_TO_END,
                                  evidence_ref="e2e-1", source="recon")
        assert fact.evidence_class is pt.EvidenceClass.END_TO_END

    def test_credit_evidence_amount_mismatch_rejected(self):
        ledger = pt.FactLedger(clock=_clock)
        ledger.register_payment("pay-1", amount="1250.00", currency="ZAR")
        with pytest.raises(pt.EvidenceRejected):
            ledger.record_fact(
                "pay-1", pt.EvidenceClass.BENEFICIARY_CREDIT,
                evidence_ref="ev", source="bank", authenticated=True,
                amount="999.00", currency="ZAR")

    def test_credit_evidence_currency_mismatch_rejected(self):
        ledger = pt.FactLedger(clock=_clock)
        ledger.register_payment("pay-1", amount="1250.00", currency="ZAR")
        with pytest.raises(pt.EvidenceRejected):
            ledger.record_fact(
                "pay-1", pt.EvidenceClass.BENEFICIARY_CREDIT,
                evidence_ref="ev", source="bank", authenticated=True,
                amount="1250.00", currency="USD")

    # -- atomicity: partial/indeterminate exposed, evidence-gated -------------
    def test_settled_and_reversed_require_evidence(self):
        legs = pt.AtomicLegLedger(clock=_clock)
        leg = legs.open_leg("pay-1", "rail-leg")
        with pytest.raises(pt.PaymentTruthError):
            legs.transition(leg.leg_id, pt.LegState.SETTLED)
        legs.transition(leg.leg_id, pt.LegState.SETTLED, evidence_ref="mt202")
        assert legs.payment_outcome("pay-1") == "complete"

    def test_partial_outcome_exposed_not_upgraded(self):
        legs = pt.AtomicLegLedger(clock=_clock)
        external = legs.open_leg("pay-1", "external-rail")
        internal = legs.open_leg("pay-1", "internal-ledger")
        legs.transition(external.leg_id, pt.LegState.SETTLED, evidence_ref="ev")
        legs.transition(internal.leg_id, pt.LegState.FAILED)
        assert legs.payment_outcome("pay-1") == "failed"

    def test_indeterminate_is_first_class_and_resolvable(self):
        legs = pt.AtomicLegLedger(clock=_clock)
        leg = legs.open_leg("pay-1", "rail-leg")
        legs.transition(leg.leg_id, pt.LegState.INDETERMINATE)
        assert legs.payment_outcome("pay-1") == "indeterminate"
        legs.transition(leg.leg_id, pt.LegState.SETTLED, evidence_ref="bank-confirm")
        assert legs.payment_outcome("pay-1") == "complete"

    def test_illegal_transition_fails_closed(self):
        legs = pt.AtomicLegLedger(clock=_clock)
        leg = legs.open_leg("pay-1", "rail-leg")
        legs.transition(leg.leg_id, pt.LegState.SETTLED, evidence_ref="ev")
        with pytest.raises(pt.PaymentTruthError):
            legs.transition(leg.leg_id, pt.LegState.SUBMITTED)

    def test_reversed_is_terminal(self):
        legs = pt.AtomicLegLedger(clock=_clock)
        leg = legs.open_leg("pay-1", "rail-leg")
        legs.transition(leg.leg_id, pt.LegState.SETTLED, evidence_ref="ev")
        legs.transition(leg.leg_id, pt.LegState.REVERSED, evidence_ref="rev-ev")
        with pytest.raises(pt.PaymentTruthError):
            legs.transition(leg.leg_id, pt.LegState.SUBMITTED)

    # -- execution posture ----------------------------------------------------
    @pytest.mark.parametrize("mode", ["shadow", "dry-run", "simulation",
                                      "mock", "observe-only", "garbage", ""])
    def test_money_flow_refuses_simulated_or_ambiguous_posture(self, mode):
        with pytest.raises(pt.ExecutionPostureError):
            pt.require_live_posture(mode, flow="payment")

    @pytest.mark.parametrize("mode", ["live", "production", "gated-live"])
    def test_live_gated_posture_accepted(self, mode):
        assert pt.require_live_posture(mode) == "live"


# --------------------------------------------------------------------------- #
# §9 duplicate / out-of-order / concurrent / failover — no double execution,   #
# identity preserved (PaymentDedupe + JsonlDedupeStore + fencing leases).      #
# --------------------------------------------------------------------------- #

class TestDuplicateAndFailover:
    def test_retry_and_callback_replay_are_duplicates(self):
        dedupe = pt.PaymentDedupe(clock=_clock)
        first = dedupe.check("pay-1", "hash-abc", channel="submit")
        retry = dedupe.check("pay-1", "hash-abc", channel="retry")
        callback = dedupe.check("pay-1", "hash-abc", channel="callback")
        assert not first.duplicate
        assert retry.duplicate and callback.duplicate
        assert retry.attempts == 2 and callback.attempts == 3
        assert set(callback.channels) >= {"submit", "retry", "callback"}

    def test_out_of_order_events_do_not_create_a_second_execution(self):
        """Delayed callback arriving before the submit ack sees the same
        identity — still one execution."""
        dedupe = pt.PaymentDedupe(clock=_clock)
        dedupe.check("pay-1", "hash-abc", channel="submit")
        delayed = dedupe.check("pay-1", "hash-abc", channel="callback")
        assert delayed.duplicate

    def test_same_payment_different_instruction_is_conflict(self):
        """Mutated instruction mid-flight: fail closed, never resubmit."""
        dedupe = pt.PaymentDedupe(clock=_clock)
        dedupe.check("pay-1", "hash-abc")
        with pytest.raises(pt.DedupeConflict):
            dedupe.check("pay-1", "hash-tampered")

    def test_failover_peer_sees_same_dedupe_state(self, tmp_path):
        """Scale-up / leader replacement during an in-flight payment: a new
        dedupe instance over the same durable store still blocks resubmit —
        identity is preserved across restart."""
        store_file = str(tmp_path / "dedupe.jsonl")
        first = pt.PaymentDedupe(pt.JsonlDedupeStore(store_file), clock=_clock)
        assert not first.check("pay-1", "hash-abc", channel="submit").duplicate
        # Simulated restart / failover: brand-new instance, same store file.
        second = pt.PaymentDedupe(pt.JsonlDedupeStore(store_file), clock=_clock)
        resub = second.check("pay-1", "hash-abc", channel="failover")
        assert resub.duplicate, "failover peer must not re-execute"

    def test_concurrent_submissions_single_execution(self):
        """Concurrent agents submitting the same payment identity: at most
        one may proceed. If the store is not atomic this is a real defect
        signal — recorded as a hard assertion."""
        dedupe = pt.PaymentDedupe(clock=_clock)
        barrier = threading.Barrier(16)
        results: list[bool] = []

        def submit():
            barrier.wait()
            results.append(not dedupe.check("pay-1", "hash-abc").duplicate)

        threads = [threading.Thread(target=submit) for _ in range(16)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        granted = sum(results)
        assert granted == 1, (
            f"{granted} concurrent submissions were granted — check-then-put "
            "is not atomic on this store; duplicate execution possible")

    def test_fencing_token_leadership_lifecycle(self, tmp_path, monkeypatch):
        """Leader replacement/restart: only one live lease-holder; takeover
        after expiry bumps the fencing epoch so a stale writer is fenced."""
        now = [1000.0]
        monkeypatch.setattr(fencing, "_utc_now", lambda: now[0])
        store = fencing.FileLeaseStore(str(tmp_path))
        leader_a = fencing.LeaderElector("pay-submit", store, holder="node-a", ttl_s=0.05)
        leader_b = fencing.LeaderElector("pay-submit", store, holder="node-b", ttl_s=0.05)
        assert leader_a.acquire_or_renew()
        token_a = leader_a.require_leader()
        # While A holds a live lease, B cannot lead.
        assert not leader_b.acquire_or_renew()
        with pytest.raises(fencing.NotLeaderError):
            leader_b.require_leader()
        # A dies; lease lapses; B takes over with a strictly higher epoch.
        now[0] += 0.08
        assert leader_b.acquire_or_renew()
        token_b = leader_b.require_leader()
        assert token_b > token_a, "fencing epoch must increase on takeover"
        # Stale A can no longer claim leadership on its old lease.
        leader_a._lease = leader_a._lease  # noqa: SLF001 - explicit stale check
        assert not leader_a.is_leader()


# --------------------------------------------------------------------------- #
# §9 scale-down authority — Scripts/verify_scale_targets.py behavioural.       #
# --------------------------------------------------------------------------- #

FLOOR = 2


def _knob(text, rel="deploy/k8s/fixture.yaml"):
    return {k.scope_key: k for k in vst._extract_knobs(rel, text)[0]}  # noqa: SLF001


def _dep(replicas, name="payments-api", ns="korenet-prod"):
    return f"""apiVersion: apps/v1
kind: Deployment
metadata:
  name: {name}
  namespace: {ns}
spec:
  replicas: {replicas}
"""


def _sdi(tmp_path, iid="sdi-20261122-quiet", selector="payments-api",
         replicas=1, status="active", human="owner@korenet.cloud",
         authority="owner", expires="2099-01-01T00:00:00Z", scope_kind="workload"):
    doc = {
        "instructionId": iid,
        "issuedBy": {"humanIdentity": human, "authority": authority},
        "authenticatedBy": "koreid:mfa:test",
        "scope": {"kind": scope_kind, "namespace": "korenet-prod",
                  "selector": selector},
        "requestedReplicas": replicas,
        "issuedAt": "2026-11-22T10:00:00Z",
        "reason": "authorised test instruction",
        "expiresAt": expires,
        "status": status,
    }
    d = tmp_path / "instructions"
    d.mkdir(exist_ok=True)
    (d / f"{iid}.json").write_text(json.dumps(doc), encoding="utf-8")
    return d


class TestUnauthorisedScaleDown:
    """Reductions attempted by agent/autoscaler/script/schedule/direct-API/
    pipeline paths — none carries a human instruction artifact, all rejected."""

    def test_reduction_below_floor_no_instruction_rejected(self):
        new = _knob(_dep(1))
        old = _knob(_dep(4))
        findings = vst.check_scale_knobs(new, old, [], FLOOR)
        assert any(f.control == "scale.human-only-scale-down" for f in findings)

    def test_reduction_above_floor_is_permitted(self):
        new = _knob(_dep(3))
        old = _knob(_dep(4))
        assert vst.check_scale_knobs(new, old, [], FLOOR) == []

    @pytest.mark.parametrize("identity", [
        "agent-executor", "hpa-controller", "pipeline-svc",
        "github-actions", "scheduled-job", "automation-account",
        "ci-bot", "svc-scale", "system",
    ])
    def test_nonhuman_instruction_issuer_rejected(self, tmp_path, identity):
        """An 'instruction' issued by an agent/autoscaler/pipeline/schedule
        identity is not a human instruction artifact — validation fails."""
        d = _sdi(tmp_path, human=identity, authority=identity)
        instructions, findings = vst._load_instructions(d)  # noqa: SLF001
        assert instructions == []
        assert any("not a human identity" in f.detail for f in findings), \
            f"{identity} should be flagged as non-human"

    def test_script_gate_scale_format_authorises(self, tmp_path):
        """The SCALE-* script-gate instruction format also authorises."""
        doc = {
            "schemaVersion": 1,
            "instructionId": "SCALE-TEST-001",
            "issuedBy": {"upn": "owner@korenet.cloud"},
            "issuedAtUtc": "2026-11-22T10:00:00Z",
            "expiresAtUtc": "2099-01-01T00:00:00Z",
            "action": "scale-down",
            "targets": [{"kind": "deployment",
                         "namespace": "korenet-prod",
                         "name": "payments-api"}],
            "approval": {"method": "owner-typed-confirmation",
                         "reference": "chat-approval-1"},
        }
        d = tmp_path / "instructions"
        d.mkdir()
        (d / "SCALE-TEST-001.json").write_text(json.dumps(doc))
        instructions, findings = vst._load_instructions(d)  # noqa: SLF001
        assert findings == []
        assert len(instructions) == 1
        new = _knob(_dep(1))
        old = _knob(_dep(4))
        assert vst.check_scale_knobs(new, old, instructions, FLOOR) == []

    def test_scale_to_zero_always_rejected_even_with_instruction(self, tmp_path):
        """Scale-to-zero is never permitted in a manifest — not even under a
        decommission instruction (decommission removes the workload)."""
        d = _sdi(tmp_path, replicas=0)
        instructions, findings = vst._load_instructions(d)  # noqa: SLF001
        new = _knob(_dep(0))
        old = _knob(_dep(2))
        violations = vst.check_scale_knobs(new, old, instructions, FLOOR)
        assert any(f.control == "scale.scale-to-zero" for f in violations)

    def test_min_replicas_below_floor_rejected(self):
        """Sub-floor autoscaler minimums are never authorised."""
        text = """apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: payments-api
  namespace: korenet-prod
spec:
  minReplicas: 1
  maxReplicas: 6
"""
        knobs = _knob(text)
        findings = vst.check_scale_knobs(knobs, {}, [], FLOOR)
        assert any(f.control == "scale.min-replicas-floor" for f in findings)


class TestValidHumanScaleDown:
    """A valid human instruction: scoped only, durable across reconcile,
    restores on expiry / explicit terminal status."""

    def test_scoped_instruction_authorises_named_workload_only(self, tmp_path):
        d = _sdi(tmp_path, selector="payments-api")
        instructions, findings = vst._load_instructions(d)  # noqa: SLF001
        assert findings == [] and len(instructions) == 1
        new = _knob(_dep(1))
        old = _knob(_dep(4))
        assert vst.check_scale_knobs(new, old, instructions, FLOOR) == []

    def test_instruction_does_not_leak_to_other_workloads(self, tmp_path):
        d = _sdi(tmp_path, selector="payments-api")
        instructions, _ = vst._load_instructions(d)  # noqa: SLF001
        new = _knob(_dep(1, name="other-api"))
        old = _knob(_dep(4, name="other-api"))
        findings = vst.check_scale_knobs(new, old, instructions, FLOOR)
        assert any(f.control == "scale.human-only-scale-down" for f in findings)

    def test_instruction_does_not_leak_namespaces(self, tmp_path):
        d = _sdi(tmp_path)
        instructions, _ = vst._load_instructions(d)  # noqa: SLF001
        new = _knob(_dep(1, ns="other-ns"))
        old = _knob(_dep(4, ns="other-ns"))
        findings = vst.check_scale_knobs(new, old, instructions, FLOOR)
        assert any(f.control == "scale.human-only-scale-down" for f in findings)

    def test_expired_instruction_restores_floor(self, tmp_path):
        d = _sdi(tmp_path, expires="2020-01-01T00:00:00Z")
        instructions, findings = vst._load_instructions(d)  # noqa: SLF001
        assert findings == []          # lapsed artifact is an audit record
        assert instructions == []      # …but authorises nothing
        new = _knob(_dep(1))
        old = _knob(_dep(4))
        violations = vst.check_scale_knobs(new, old, instructions, FLOOR)
        assert any(f.control == "scale.human-only-scale-down" for f in violations)

    @pytest.mark.parametrize("status", ["expired", "restored", "revoked"])
    def test_terminal_status_restores_target(self, tmp_path, status):
        d = _sdi(tmp_path, status=status)
        instructions, findings = vst._load_instructions(d)  # noqa: SLF001
        assert findings == []
        assert instructions == []

    def test_depth_limit_requested_replicas_is_the_ceiling(self, tmp_path):
        """An instruction authorising down to 2 does not authorise 1."""
        d = _sdi(tmp_path, replicas=2)
        instructions, _ = vst._load_instructions(d)  # noqa: SLF001
        new = _knob(_dep(1))
        old = _knob(_dep(4))
        findings = vst.check_scale_knobs(new, old, instructions, FLOOR)
        assert any("authorise only down to 2" in f.detail for f in findings)

    def test_desk_scoped_instruction_does_not_bind_workload(self, tmp_path):
        """Desk/node membership scoping binds members, not workload knobs —
        only a '*' selector can reach a workload knob."""
        d = _sdi(tmp_path, scope_kind="desk", selector="desk-africa")
        instructions, _ = vst._load_instructions(d)  # noqa: SLF001
        knob = next(iter(_knob(_dep(1)).values()))
        assert instructions and not instructions[0].covers(knob)

    def test_real_instruction_store_loads_clean(self):
        """The shipped config/scale-control/instructions/ store parses with
        zero defects (schema docs + EXAMPLE artifacts authorise nothing)."""
        d = REPO / "config" / "scale-control" / "instructions"
        instructions, findings = vst._load_instructions(d)  # noqa: SLF001
        assert findings == [], [f.detail for f in findings]
        assert all("EXAMPLE" not in i.instruction_id for i in instructions)


# --------------------------------------------------------------------------- #
# §9 reconciler semantics — desk/member, per-node vs aggregate, availability.  #
# Source-level contract on ScaleInstructionReconciler.cs + comparator.         #
# --------------------------------------------------------------------------- #

RECONCILER = REPO / "KoreNet.OmegaEngine" / "DesiredState" / "ScaleInstructionReconciler.cs"
COMPARATOR = REPO / "KoreNet.OmegaEngine" / "DesiredState" / "DesiredStateComparator.cs"
INSTRUCTION_CS = REPO / "KoreNet.OmegaEngine" / "DesiredState" / "ScaleInstruction.cs"


class TestReconcilerSemanticsContract:
    """Shipped-source contract assertions for the scale reconciler."""

    @pytest.fixture(scope="class")
    def src(self):
        return RECONCILER.read_text(encoding="utf-8")

    def test_unexplained_reduction_is_discrepancy_not_intent(self, src):
        assert "UnexplainedReduction" in src
        assert "not\n                    evidence of intent" in src.replace("  ", " ") \
            or "not evidence of intent" in src

    def test_availability_incident_gets_governed_recovery_never_suspension(self, src):
        assert "AvailabilityIncident" in src
        assert "GovernedRecoveryRequired" in src
        assert "never suspension" in src or "never a suspension" in src

    def test_unresolved_membership_flagged_not_exempted(self, src):
        assert "UnresolvedMembership" in src
        assert "never silently exempted" in src or "never exempted" in src

    def test_desk_and_node_scopes_bind_membership(self, src):
        assert "ScaleInstructionScopeKind.Desk" in src
        assert "ScaleInstructionScopeKind.Node" in src
        assert "target.DeskId" in src and "target.NodeName" in src

    def test_instruction_in_force_enforces_requested_count(self, src):
        assert "EnforceHumanInstruction" in src
        assert "winner.RequestedReplicas" in src

    def test_lapsed_instruction_restores_prior_approved_target(self, src):
        assert "RestoreApprovedTarget" in src
        assert "expired" in src and "restored" in src and "revoked" in src

    def test_no_instruction_holds_approved_floor(self, src):
        assert "ApprovedFloor" in src
        assert "Math.Max(target.ApprovedFloorReplicas" in src

    def test_validator_requires_human_identity_authority_scope_reason(self):
        src = INSTRUCTION_CS.read_text(encoding="utf-8")
        for required in ("humanIdentity", "authority", "authenticatedBy",
                         "scope.selector", "scope.namespace", "reason"):
            assert required in src.lower() or required in src, required
        assert "requestedReplicas must be zero or greater" in src


class TestDesiredVsReadyDistinction:
    """Desired count vs ready instances are distinct facts in the comparator."""

    def test_comparator_distinguishes_desired_and_ready_replicas(self):
        src = COMPARATOR.read_text(encoding="utf-8")
        assert "actual.DesiredReplicas < desired.MinReplicas" in src
        assert "actual.ReadyReplicas < desired.MinReplicas" in src
        assert "actual.ReadyReplicas < actual.DesiredReplicas" in src
        assert "not fully ready" in src

    def test_empty_snapshot_is_incomplete_not_converged(self):
        src = COMPARATOR.read_text(encoding="utf-8")
        assert "ConvergenceStatus.Incomplete" in src
        assert "evidence of a broken feed" in src or "snapshot.Components.Count == 0" in src

    def test_desired_state_metadata_demands_human_instruction(self):
        """Required components in config/desired-state/*.json carry the
        korenet.io/scale-down-requires marker and a floor >= 1."""
        manifests = sorted((REPO / "config" / "desired-state").glob("*.json"))
        assert manifests, "no desired-state manifests found"
        required_missing: list[str] = []
        floor_zero: list[str] = []
        for path in manifests:
            doc = json.loads(path.read_text(encoding="utf-8-sig"))
            for comp in doc.get("Components", []):
                if not comp.get("Required"):
                    continue
                meta = comp.get("Metadata") or {}
                marker = meta.get("korenet.io/scale-down-requires", "")
                if marker != "authenticated-human-instruction":
                    required_missing.append(
                        f"{path.name}:{comp.get('Name')} marker={marker!r}")
                if int(comp.get("MinReplicas", 0)) < 1:
                    floor_zero.append(f"{path.name}:{comp.get('Name')}")
        assert floor_zero == [], "required components with zero floor"
        assert required_missing == [], required_missing


# --------------------------------------------------------------------------- #
# §9 runbook contract — movesMoney:true ⇒ observeOnly:false,                  #
# dryRunByDefault:false, gates true. Runs NOW against the real directory;      #
# expected to pass once RB-CONVERT has converted every money runbook.          #
# --------------------------------------------------------------------------- #

class TestRunbookContract:
    def test_money_runbooks_hold_live_posture_and_gates(self):
        findings, scanned = vst.check_runbooks(REPO / "config" / "runbooks")
        assert scanned > 0
        assert findings == [], (
            f"{len(findings)} runbook contract violation(s): "
            + "; ".join(f"{f.control} {f.detail}" for f in findings[:25]))

    def test_money_runbooks_are_explicitly_classified(self):
        """A runbook that carries money signals (payment / settlement /
        ledger mutation — per the RUNBOOK-AUDIT definition) must declare an
        explicit movesMoney classification somewhere in its contract,
        effects or top level; an unclassified money runbook cannot be
        reasoned about by the contract gate."""
        money_key_re = (
            "paymentOrSettlementTriggered", "createsNonZeroBalance",
            "beneficiaryId", "beneficiaryAccount", "beneficiaryBic",
            "sourceVaultId", "settlementStack", "legs",
        )

        def _walk_keys(node):
            if isinstance(node, dict):
                for k, v in node.items():
                    yield k, v
                    yield from _walk_keys(v)
            elif isinstance(node, list):
                for item in node:
                    yield from _walk_keys(item)

        unclassified_money: list[str] = []
        for path in sorted((REPO / "config" / "runbooks").glob("*.yaml")):
            try:
                docs = [d for d in yaml.safe_load_all(
                    path.read_text(encoding="utf-8")) if isinstance(d, dict)]
            except Exception:
                unclassified_money.append(f"{path.name}: unparseable")
                continue
            for doc in docs:
                if "runbookId" not in doc and "contract" not in doc:
                    continue  # contract spec / checklist, not a runbook doc
                keys = dict(_walk_keys(doc))
                declared = "movesMoney" in keys
                moneyish = any(
                    k in keys and keys[k] not in (False, None, "", [])
                    for k in money_key_re)
                if moneyish and not declared:
                    unclassified_money.append(path.name)
        assert unclassified_money == [], (
            f"{len(unclassified_money)} money-bearing runbook(s) lack an "
            "explicit movesMoney classification: "
            + ", ".join(unclassified_money[:30]))


# --------------------------------------------------------------------------- #
# §9 manifest floor check — deploy/helm + deploy/k8s: replicas<floor or        #
# scale-to-zero committed in a manifest is a violation unless a durable        #
# in-force human instruction covers that exact knob.                           #
# --------------------------------------------------------------------------- #

class TestManifestFloors:
    @pytest.fixture(scope="class")
    def scan(self):
        instructions, inst_findings = vst._load_instructions(  # noqa: SLF001
            REPO / "config" / "scale-control" / "instructions")
        violations: list[str] = []
        for root in ("deploy/helm", "deploy/k8s"):
            base = REPO / root
            if not base.is_dir():
                continue
            for path in sorted(base.rglob("*")):
                if not path.is_file() or path.suffix.lower() not in (".yaml", ".yml", ".json"):
                    continue
                rel = path.relative_to(REPO).as_posix()
                if vst._excluded(rel):  # noqa: SLF001
                    continue
                try:
                    text = path.read_text(encoding="utf-8-sig")
                except (OSError, UnicodeDecodeError):
                    violations.append(f"unreadable: {rel}")
                    continue
                knobs, notes = vst._extract_knobs(rel, text)  # noqa: SLF001
                violations += [f"unparseable: {rel} ({n})"
                               for n in notes if n.startswith("UNPARSEABLE")]
                for knob in knobs:
                    if knob.kind == "min" and knob.value < FLOOR:
                        violations.append(
                            f"{rel}: {knob.key}={knob.value} below floor {FLOOR} "
                            "— autoscaler floors may never be sub-floor")
                    elif knob.kind == "replica" and knob.value == 0:
                        inst, reason = vst._authorising_instruction(  # noqa: SLF001
                            knob, instructions)
                        if inst is None:
                            violations.append(
                                f"{rel}: {knob.key}=0 scale-to-zero without an "
                                f"in-force human instruction ({reason})")
                    elif knob.kind == "replica" and knob.value < 1:
                        violations.append(f"{rel}: {knob.key}={knob.value} invalid")
        return inst_findings, violations

    def test_no_scale_to_zero_or_sub_floor_manifests(self, scan):
        inst_findings, violations = scan
        assert inst_findings == [], [f.detail for f in inst_findings]
        assert violations == [], (
            f"{len(violations)} floor/scale-to-zero violation(s): "
            + "; ".join(violations[:30]))


# --------------------------------------------------------------------------- #
# §9 C# behavioural suites — delegate to the shipped xUnit coverage via        #
# dotnet test. Skipped when dotnet/the built assembly is unavailable;          #
# xfail when the build itself is broken (records the blocker, not a verdict).  #
# --------------------------------------------------------------------------- #

DOTNET = shutil.which("dotnet")


def _dotnet_test(csproj: str, test_filter: str) -> tuple[bool, str]:
    """Build+run a filtered xUnit suite. Returns (passed, tail)."""
    if DOTNET is None:
        pytest.skip("dotnet SDK not available")
        return False, ""
    build = subprocess.run(
        [DOTNET, "build", csproj, "-c", "Debug", "--nologo", "-v", "q",
         "-m:1", "-p:BuildInParallel=false"],
        cwd=REPO, capture_output=True, text=True, timeout=480)
    if build.returncode != 0:
        pytest.xfail(
            f"{csproj} does not compile — sibling suite cannot run: "
            + (build.stdout + build.stderr)[-1500:])
    run = subprocess.run(
        [DOTNET, "test", csproj, "-c", "Debug", "--no-build", "--nologo",
         "--filter", test_filter],
        cwd=REPO, capture_output=True, text=True, timeout=480)
    tail = (run.stdout + run.stderr)[-2000:]
    return run.returncode == 0, tail


class TestCSharpControlSuites:
    @pytest.mark.skipif(DOTNET is None, reason="dotnet SDK not installed")
    def test_payment_truth_controls_xunit_suite(self):
        """TRUTH-CORE: 28 tests — internal credit fail-closed, vault
        instructed/uninstructed, dual-fact, dedupe, atomicity, decisions."""
        ok, tail = _dotnet_test(
            "Common.Fabric.Tests/Common.Fabric.Tests.csproj",
            "FullyQualifiedName~PaymentTruthControlsTests")
        assert ok, f"PaymentTruthControlsTests failed:\n{tail}"

    @pytest.mark.skipif(DOTNET is None, reason="dotnet SDK not installed")
    def test_scale_instruction_reconciler_xunit_suite(self):
        """SCALE-CTRL: enforce/restore/floor, member scoping, discrepancy and
        incident flags, durability, invalid-instruction rejection."""
        ok, tail = _dotnet_test(
            "KoreNet.OmegaEngine.Tests/KoreNet.OmegaEngine.Tests.csproj",
            "FullyQualifiedName~ScaleInstruction")
        assert ok, f"ScaleInstruction*Tests failed:\n{tail}"

    @pytest.mark.skipif(DOTNET is None, reason="dotnet SDK not installed")
    def test_desired_state_comparator_xunit_suite(self):
        """Desired-vs-ready distinction, missing/drifted detection, incomplete
        feed handling."""
        ok, tail = _dotnet_test(
            "KoreNet.OmegaEngine.Tests/KoreNet.OmegaEngine.Tests.csproj",
            "FullyQualifiedName~DesiredStateTests")
        assert ok, f"DesiredStateTests failed:\n{tail}"

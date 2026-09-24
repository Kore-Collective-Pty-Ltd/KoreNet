import json
import threading
import time
from dataclasses import replace
from decimal import Decimal

from Scripts.emergency_payroll_run import (
    FULL_SOVEREIGN_AUTH_TIERS,
    FULL_SOVEREIGN_LICK_VARIANTS,
    FULL_SOVEREIGN_UV_MODES,
    ApprovalAuthorityRefs,
    DocumentBundle,
    EmergencyExecutionEnvelope,
    EmergencyPayrollCoordinator,
    EnvelopeConstraints,
    EnvelopeIntegrity,
    EscrowContract,
    EscrowOperationResult,
    EscrowStatus,
    EscrowWriteContext,
    HumanGate,
    InMemoryEvidenceStore,
    PreparedMessage,
    RailSubmissionResult,
    SchedulePayment,
    StaticEmergencyPayrollPolicy,
    calculate_input_hash,
)

# Taken from the module default so the fixture cannot drift from the authority
# the envelope actually validates against.
PROCESS_ACK_AUTHORITY = ApprovalAuthorityRefs.full_default().process_ack_authority_refs[
    0
]


class FakeVault:
    def resolve(self, beneficiary_bank_ref):
        if beneficiary_bank_ref == "missing-bank-ref":
            return None
        return {"bankToken": beneficiary_bank_ref, "templateRef": "approved-template"}


class FakeGateway:
    def __init__(self, outcomes=None, delay=0.0):
        self.outcomes = outcomes or {}
        self.delay = delay
        self.submitted = []
        self.prepared = []
        self.inflight = 0
        self.max_inflight = 0
        self.lock = threading.Lock()

    def prepare_swift_mx(self, payment, beneficiary, idempotency_key):
        return self._prepare("SWIFT_MX", payment, idempotency_key)

    def prepare_pasa_199(self, payment, beneficiary, idempotency_key):
        return self._prepare("PASA_199", payment, idempotency_key)

    def submit_swift_mx(self, prepared, idempotency_key):
        return self._submit(prepared, idempotency_key)

    def submit_pasa_199(self, prepared, idempotency_key):
        return self._submit(prepared, idempotency_key)

    def _prepare(self, rail, payment, idempotency_key):
        message_ref = f"MSG-{payment.payment_id or payment.employee_id}-{rail}"
        prepared = PreparedMessage(
            rail=rail,
            message_reference=message_ref,
            sanitized_instruction={
                "messageReference": message_ref,
                "employeeRef": f"hash-only-{payment.payment_id or payment.employee_id}",
                "rail": rail,
                "purposeCode": payment.purpose_code,
                "idempotencyKey": idempotency_key,
            },
        )
        self.prepared.append(prepared)
        return prepared

    def _submit(self, prepared, idempotency_key):
        with self.lock:
            self.inflight += 1
            self.max_inflight = max(self.max_inflight, self.inflight)
        try:
            if self.delay:
                time.sleep(self.delay)
            self.submitted.append((prepared.message_reference, idempotency_key))
            outcome = self.outcomes.get(prepared.message_reference)
            if outcome:
                return outcome
            return RailSubmissionResult(
                accepted=True,
                bank_reference=f"BANK-{prepared.message_reference}",
                ack_payload={"status": "ACK", "reference": prepared.message_reference},
            )
        finally:
            with self.lock:
                self.inflight -= 1


class FakeEscrow:
    def __init__(self, bad_payment_ids=None, missing_layers=None):
        self.bad_payment_ids = set(bad_payment_ids or [])
        self.missing_layers = set(missing_layers or [])
        self.progress_calls = []
        self.rollback_calls = []
        self.initialize_calls = []

    def get_contracts(self, transaction_id):
        if any(payment_id in transaction_id for payment_id in self.bad_payment_ids):
            return [EscrowContract("UNREGISTERED", "registry-bad", "anchor-bad")]
        return [
            EscrowContract("ESCROW-PAYROLL-APPROVED", "registry-approved", "anchor-ok")
        ]

    def initialize(self, transaction_id, metadata, context):
        self.initialize_calls.append((transaction_id, metadata, context))
        return EscrowOperationResult("EVT-INIT", "TX-INIT", "LOCKED")

    def status(self, transaction_id):
        confirmed = {
            layer: f"EVT-L{layer}"
            for layer in range(6)
            if layer not in self.missing_layers
        }
        return EscrowStatus(
            state="LOCKED",
            confirmed_layers=confirmed,
            master_signature_ref="MEC-SIG-REF",
            signed_by_master=True,
            commit_event_id="EVT-COMMIT",
        )

    def progress(self, transaction_id, target_layer, context):
        self.progress_calls.append((transaction_id, target_layer, context))
        return EscrowOperationResult(
            f"EVT-PROGRESS-{target_layer}", f"TX-{target_layer}", str(target_layer)
        )

    def rollback(self, transaction_id, reason_code, context):
        self.rollback_calls.append((transaction_id, reason_code, context))
        return EscrowOperationResult("EVT-ROLLBACK", "TX-ROLLBACK", "ROLLED_BACK")


class FakeDocuments:
    def __init__(self):
        self.calls = []

    def retrieve_documents(self, payment, bank_reference):
        self.calls.append((payment.payment_id, bank_reference))
        return DocumentBundle(
            {
                "proofOfPayment": f"bank-doc://pop/{payment.payment_id}",
                "confirmation": f"bank-doc://confirmation/{payment.payment_id}",
                "payslipRef": payment.payslip_ref,
            }
        )


def gate(
    name="Zaheer Sheikh CFO",
    role="CFO",
    signature_ref="sig-ref",
    approval_statement="APPROVED FOR EMERGENCY PAYROLL RELEASE",
):
    return HumanGate(
        name,
        "2026-05-18T14:00:00Z",
        "MFA",
        signature_ref,
        role,
        approval_statement,
    )


def payment(
    payment_id="PAY-1", employee_id="EMP-1", rail="SAMOS_RTGS", bank_ref="vault-ref-1"
):
    beneficiary_type = "SA" if rail in {"SAMOS_RTGS", "PASA_199"} else "INTERNATIONAL"
    return SchedulePayment(
        employee_id=employee_id,
        beneficiary_type=beneficiary_type,
        beneficiary_bank_ref=bank_ref,
        amount=Decimal("100.00"),
        currency="ZAR" if rail in {"SAMOS_RTGS", "PASA_199"} else "USD",
        payroll_period_ref="2026-05",
        payslip_ref=f"payslip://{payment_id}",
        narrative="Salary payment – emergency run – immediate credit T+0",
        purpose_code="SALARY",
        rail_hint=rail,
        payment_id=payment_id,
    )


def envelope_for(schedule, final_release=True, concurrency=25, whitelist=()):
    envelope = EmergencyExecutionEnvelope(
        envelope_id="11111111-1111-4111-8111-111111111111",
        reason_code="EMERGENCY_PAYROLL_RUN",
        created_at_utc="2026-05-18T14:00:00Z",
        requested_value_date="T+0",
        run_mode="ISOLATED",
        allowed_rails=("SWIFT_MX", "SAMOS_RTGS"),
        payroll_funding_account_ref="treasury-ref-only",
        whitelisted_non_payroll_payments=tuple(whitelist),
        init_approval=gate("Zaheer Sheikh CFO", "CFO", "sig-ref-cfo"),
        final_release=(
            gate("Bryan Maiden CEO", "CEO", "sig-ref-ceo") if final_release else None
        ),
        integrity=EnvelopeIntegrity(
            input_hash="",
            code_version="test-code",
            policy_version="emergency-payroll-v7.7.7",
            signing_key_ref="keyvault://signing-key",
        ),
        process_ack=gate("The Operator Ops", "OPS", "sig-ref-ops"),
        approval_authorities=ApprovalAuthorityRefs(
            ("Zaheer Sheikh CFO", "Bryan Maiden CEO"), ("The Operator Ops",)
        ),
        constraints=EnvelopeConstraints(
            bounded_concurrency=concurrency,
            max_retry_attempts_per_payment=2,
            no_silent_retry_on_nack=True,
            per_payment_idempotency_required=True,
        ),
    )
    return envelope.with_input_hash(calculate_input_hash(envelope, schedule))


def coordinator(
    gateway=None, escrow=None, evidence=None, policy=None, documents=None, context=None
):
    return EmergencyPayrollCoordinator(
        policy=policy
        or StaticEmergencyPayrollPolicy(
            ["ESCROW-PAYROLL-APPROVED"], reveal_amounts=False
        ),
        vault=FakeVault(),
        gateway=gateway or FakeGateway(),
        escrow=escrow or FakeEscrow(),
        documents=documents or FakeDocuments(),
        evidence_store=evidence or InMemoryEvidenceStore(encrypted=True),
        escrow_write_context=context
        or EscrowWriteContext(
            "jwt-ref", "lick-envelope-hash-ref", "sovereign-envelope-hash-ref"
        ),
    )


def test_unlisted_process_ack_authority_blocks_before_submission(tmp_path):
    schedule = [payment()]
    envelope = replace(
        envelope_for(schedule),
        process_ack=gate("Unlisted Test Operator", "OPS", "sig-ref-unlisted"),
    )
    envelope = envelope.with_input_hash(calculate_input_hash(envelope, schedule))
    gateway = FakeGateway()
    escrow = FakeEscrow()

    result = coordinator(gateway=gateway, escrow=escrow).run(
        envelope, schedule, tmp_path
    )

    assert result.run_status == "BLOCKED"
    summary = json.loads((tmp_path / "RunSummary.json").read_text(encoding="utf-8"))
    assert summary["failureCode"] == "PROCESS_ACK_AUTHORITY_MISMATCH"
    assert result.payment_records == ()
    assert gateway.prepared == []
    assert gateway.submitted == []
    assert escrow.initialize_calls == []


def test_idempotency_skips_duplicate_without_submission(tmp_path):
    first = payment("PAY-1", "EMP-1")
    duplicate = replace(first, payment_id="PAY-2")
    schedule = [first, duplicate]
    gateway = FakeGateway()

    result = coordinator(gateway=gateway).run(
        envelope_for(schedule), schedule, tmp_path
    )

    assert result.run_status == "COMPLETED"
    assert len(gateway.submitted) == 1
    assert sorted(record.status for record in result.payment_records) == [
        "DONE",
        "DUPLICATE_SKIPPED",
    ]


def test_bounded_concurrency_limits_parallel_submissions(tmp_path):
    schedule = [payment(f"PAY-{idx}", f"EMP-{idx}") for idx in range(8)]
    gateway = FakeGateway(delay=0.05)

    result = coordinator(gateway=gateway).run(
        envelope_for(schedule, concurrency=2), schedule, tmp_path
    )

    assert result.run_status == "COMPLETED"
    assert len(gateway.submitted) == 8
    assert gateway.max_inflight <= 2
    assert gateway.max_inflight > 1


def test_partial_failure_tolerance_allows_other_workers_to_finish(tmp_path):
    schedule = [
        payment("PAY-GOOD-1", "EMP-1"),
        payment("PAY-FAIL", "EMP-2"),
        payment("PAY-GOOD-2", "EMP-3"),
    ]
    failing_ref = "MSG-PAY-FAIL-PASA_199"
    gateway = FakeGateway(
        outcomes={
            failing_ref: RailSubmissionResult(
                accepted=False,
                bank_reference="",
                retriable=False,
                error_code="BANK_REJECTED",
                error_message="Rejected by approved rail",
            )
        }
    )
    escrow = FakeEscrow()

    result = coordinator(gateway=gateway, escrow=escrow).run(
        envelope_for(schedule), schedule, tmp_path
    )

    assert result.run_status == "COMPLETED_WITH_EXCEPTIONS"
    assert sum(record.status == "DONE" for record in result.payment_records) == 2
    failed = [
        record
        for record in result.payment_records
        if record.status.startswith("FAILED")
    ]
    assert len(failed) == 1
    assert failed[0].failure_code == "BANK_REJECTED"
    assert len(escrow.rollback_calls) == 1


def test_nack_is_not_retried_and_evidence_is_captured(tmp_path):
    schedule = [payment("PAY-NACK", "EMP-NACK")]
    gateway = FakeGateway(
        outcomes={
            "MSG-PAY-NACK-PASA_199": RailSubmissionResult(
                accepted=False,
                bank_reference="",
                nack_payload={"status": "NACK", "reason": "policy-decline"},
                retriable=True,
                error_code="BANK_NACK",
                error_message="NACK received",
            )
        }
    )
    evidence = InMemoryEvidenceStore(encrypted=True)

    result = coordinator(gateway=gateway, evidence=evidence).run(
        envelope_for(schedule), schedule, tmp_path
    )

    record = result.payment_records[0]
    assert result.run_status == "COMPLETED_WITH_EXCEPTIONS"
    assert record.failure_code == "BANK_NACK"
    assert len(record.attempts) == 1
    assert "nack" in record.evidence_pointers
    assert any(
        "NACK_RECEIVED" == transition["state"]
        for transition in record.state_transitions
    )


def test_evidence_capture_documents_and_paypack_manifest(tmp_path):
    schedule = [payment("PAY-EVIDENCE", "EMP-EVIDENCE", rail="SWIFT_MX")]
    evidence = InMemoryEvidenceStore(encrypted=True)
    documents = FakeDocuments()

    result = coordinator(evidence=evidence, documents=documents).run(
        envelope_for(schedule), schedule, tmp_path
    )

    record = result.payment_records[0]
    assert record.status == "DONE"
    assert "submissionRequestFingerprint" in record.evidence_pointers
    assert "ack" in record.evidence_pointers
    assert "documents" in record.evidence_pointers
    manifest_path = record.evidence_pointers["payPackManifest"]
    with open(manifest_path, "r", encoding="utf-8") as handle:
        manifest = json.load(handle)
    assert manifest["version"] == "7.7.7"
    assert manifest["files"]["paymentRecord.json"]
    assert manifest["files"]["sovereignStackEvidenceRef.json"]
    assert documents.calls == [("PAY-EVIDENCE", "BANK-MSG-PAY-EVIDENCE-SWIFT_MX")]


def test_full_sovereign_stack_refs_are_carried_to_record_summary_and_manifest(tmp_path):
    schedule = [payment("PAY-SOVEREIGN", "EMP-SOVEREIGN")]

    result = coordinator().run(envelope_for(schedule), schedule, tmp_path)

    record = result.payment_records[0]
    assert record.status == "DONE"
    assert record.sovereign_stack_refs["lickVariants"] == list(
        FULL_SOVEREIGN_LICK_VARIANTS
    )
    assert record.sovereign_stack_refs["uvModes"] == list(FULL_SOVEREIGN_UV_MODES)
    assert record.sovereign_stack_refs["authenticationTiers"] == list(
        FULL_SOVEREIGN_AUTH_TIERS
    )
    assert record.sovereign_stack_refs["kipResyncMode"] == "omnifinal-mx"
    with open(result.summary_path, "r", encoding="utf-8") as handle:
        summary = json.load(handle)
    assert summary["sovereignStack"]["required"] is True
    manifest_path = record.evidence_pointers["payPackManifest"]
    with open(manifest_path, "r", encoding="utf-8") as handle:
        manifest = json.load(handle)
    assert manifest["sovereignStackRefs"]["payPackVersion"] == "7.7.7"


def test_sovereign_stack_missing_coverage_blocks_run_before_submission(tmp_path):
    schedule = [payment("PAY-SOV-BLOCK", "EMP-SOV-BLOCK")]
    envelope = envelope_for(schedule)
    envelope = replace(
        envelope,
        sovereign_stack=replace(envelope.sovereign_stack, lick_variants=("any",)),
    )
    envelope = envelope.with_input_hash(calculate_input_hash(envelope, schedule))
    gateway = FakeGateway()

    result = coordinator(gateway=gateway).run(envelope, schedule, tmp_path)

    assert result.run_status == "BLOCKED"
    assert result.payment_records == ()
    assert gateway.submitted == []
    with open(result.summary_path, "r", encoding="utf-8") as handle:
        summary = json.load(handle)
    assert summary["failureCode"] == "SOVEREIGN_LICK_COVERAGE_REQUIRED"


def test_approval_authority_and_process_ack_are_enforced(tmp_path):
    schedule = [payment("PAY-AUTH", "EMP-AUTH")]
    wrong_approval = replace(
        envelope_for(schedule), init_approval=gate("Wrong Approver", "CFO")
    )
    wrong_approval = wrong_approval.with_input_hash(
        calculate_input_hash(wrong_approval, schedule)
    )
    missing_written_approval = replace(
        envelope_for(schedule),
        final_release=gate("Bryan Maiden CEO", "CEO", approval_statement="APPROVED"),
    )
    missing_written_approval = missing_written_approval.with_input_hash(
        calculate_input_hash(missing_written_approval, schedule)
    )
    missing_ack = replace(envelope_for(schedule), process_ack=None)
    missing_ack = missing_ack.with_input_hash(
        calculate_input_hash(missing_ack, schedule)
    )
    wrong_ack = replace(
        envelope_for(schedule), process_ack=gate("Unlisted Ops", "OPS", "sig-ref-ops")
    )
    wrong_ack = wrong_ack.with_input_hash(calculate_input_hash(wrong_ack, schedule))

    wrong_result = coordinator().run(wrong_approval, schedule, tmp_path / "wrong")
    missing_written_result = coordinator().run(
        missing_written_approval, schedule, tmp_path / "written"
    )
    missing_ack_result = coordinator().run(missing_ack, schedule, tmp_path / "ack")
    wrong_ack_result = coordinator().run(wrong_ack, schedule, tmp_path / "ackauth")

    assert wrong_result.run_status == "BLOCKED"
    assert missing_written_result.run_status == "BLOCKED"
    assert missing_ack_result.run_status == "BLOCKED"
    assert wrong_ack_result.run_status == "BLOCKED"
    with open(wrong_result.summary_path, "r", encoding="utf-8") as handle:
        wrong_summary = json.load(handle)
    with open(missing_written_result.summary_path, "r", encoding="utf-8") as handle:
        written_summary = json.load(handle)
    with open(missing_ack_result.summary_path, "r", encoding="utf-8") as handle:
        ack_summary = json.load(handle)
    with open(wrong_ack_result.summary_path, "r", encoding="utf-8") as handle:
        ack_authority_summary = json.load(handle)
    assert wrong_summary["failureCode"] == "APPROVAL_AUTHORITY_MISMATCH"
    assert written_summary["failureCode"] == "WRITTEN_APPROVAL_REQUIRED"
    assert ack_summary["failureCode"] == "PROCESS_ACK_REQUIRED"
    assert ack_authority_summary["failureCode"] == "PROCESS_ACK_AUTHORITY_MISMATCH"


def test_kip_resync_handoff_requires_policy_approval(tmp_path):
    schedule = [payment("PAY-KIP", "EMP-KIP")]
    policy = StaticEmergencyPayrollPolicy(
        ["ESCROW-PAYROLL-APPROVED"], approve_kip_resync_handoff=False
    )

    result = coordinator(policy=policy).run(envelope_for(schedule), schedule, tmp_path)

    assert result.run_status == "BLOCKED"
    with open(result.summary_path, "r", encoding="utf-8") as handle:
        summary = json.load(handle)
    assert summary["failureCode"] == "KIP_RESYNC_NOT_APPROVED"


def test_escrow_registry_failure_is_per_payment_only(tmp_path):
    schedule = [payment("PAY-GOOD", "EMP-GOOD"), payment("PAY-BAD", "EMP-BAD")]
    escrow = FakeEscrow(bad_payment_ids={"PAY-BAD"})

    result = coordinator(escrow=escrow).run(envelope_for(schedule), schedule, tmp_path)

    assert result.run_status == "COMPLETED_WITH_EXCEPTIONS"
    by_payment = {record.payment_id: record for record in result.payment_records}
    assert by_payment["PAY-GOOD"].status == "DONE"
    assert by_payment["PAY-BAD"].status == "FAILED_ESCROW_REGISTRY"
    assert by_payment["PAY-BAD"].failure_code == "FAILED_ESCROW_REGISTRY"


def test_escrow_gate_failure_rolls_back_failed_payment(tmp_path):
    schedule = [payment("PAY-GATE", "EMP-GATE")]
    escrow = FakeEscrow(missing_layers={2})

    result = coordinator(escrow=escrow).run(envelope_for(schedule), schedule, tmp_path)

    record = result.payment_records[0]
    assert result.run_status == "COMPLETED_WITH_EXCEPTIONS"
    assert record.status == "FAILED_ESCROW_GATE"
    assert record.final_outcome == "ROLLED_BACK"
    assert escrow.rollback_calls[0][1] == "FAILED_ESCROW_GATE"


def test_missing_lick_context_fails_before_submission(tmp_path):
    schedule = [payment("PAY-LICK", "EMP-LICK")]
    gateway = FakeGateway()

    result = coordinator(
        gateway=gateway,
        context=EscrowWriteContext("", "", "sovereign-envelope-hash-ref"),
    ).run(envelope_for(schedule), schedule, tmp_path)

    record = result.payment_records[0]
    assert record.status == "FAILED_ESCROW_GATE"
    assert record.failure_code == "LICK_REQUIRED"
    assert gateway.submitted == []


def test_dry_validate_prepares_messages_without_submission_or_final_release(tmp_path):
    schedule = [payment("PAY-DRY", "EMP-DRY", rail="SWIFT_MX")]
    gateway = FakeGateway()
    escrow = FakeEscrow()

    result = coordinator(gateway=gateway, escrow=escrow).run(
        envelope_for(schedule, final_release=False),
        schedule,
        tmp_path,
        dry_validate=True,
    )

    record = result.payment_records[0]
    assert result.run_status == "COMPLETED"
    assert record.final_outcome == "DRY_VALIDATED"
    assert len(gateway.prepared) == 1
    assert gateway.submitted == []
    assert escrow.initialize_calls == []


def test_out_of_policy_non_payroll_outputs_block_artifact(tmp_path):
    special = replace(payment("PAY-SPECIAL", "EMP-SPECIAL"), is_non_payroll=True)
    schedule = [special]

    result = coordinator().run(envelope_for(schedule), schedule, tmp_path)

    record = result.payment_records[0]
    assert result.run_status == "COMPLETED_WITH_EXCEPTIONS"
    assert record.failure_code == "BLOCKED: OUT OF POLICY"
    artifact_path = record.evidence_pointers["outOfPolicyArtifact"]
    with open(artifact_path, "r", encoding="utf-8") as handle:
        artifact = json.load(handle)
    assert artifact["status"] == "BLOCKED: OUT OF POLICY"

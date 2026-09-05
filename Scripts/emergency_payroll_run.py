from __future__ import annotations

import csv
import hashlib
import json
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Iterable, Mapping, Optional, Protocol, Sequence

from korenet_infrastructure.engines.lick_engine import ALL_LICK_VARIANTS
from korenet_infrastructure.engines.uv_engine import ALL_UV_MODES

PAYPACK_VERSION = "7.7.7"
SALARY_NARRATIVE = "Salary payment – emergency run – immediate credit T+0"
APPROVED_RAILS = frozenset({"SWIFT_MX", "SAMOS_RTGS", "PASA_199"})
ESCROW_LAYERS = (0, 1, 2, 3, 4, 5)
FULL_SOVEREIGN_LICK_VARIANTS = tuple(variant.value for variant in ALL_LICK_VARIANTS)
FULL_SOVEREIGN_UV_MODES = tuple(mode.value for mode in ALL_UV_MODES)
FULL_SOVEREIGN_AUTH_TIERS = ("OmniVision", "Genesis", "Apex", "Sovereign")
SOVEREIGN_KIP_RESYNC_MODE = "omnifinal-mx"


class EmergencyPayrollError(Exception):
    def __init__(self, code: str, stage: str, message: str, retriable: bool = False):
        super().__init__(message)
        self.code = code
        self.stage = stage
        self.retriable = retriable


@dataclass(frozen=True)
class HumanGate:
    approver_user_id: str
    approval_time_utc: str
    method: str
    signature_ref: str
    role: str = ""
    approval_statement: str = ""

    @classmethod
    def from_dict(cls, data: Mapping[str, object]) -> "HumanGate":
        return cls(
            approver_user_id=str(data.get("approverUserId") or ""),
            approval_time_utc=str(data.get("approvalTimeUtc") or ""),
            method=str(data.get("method") or ""),
            signature_ref=str(data.get("signatureRef") or ""),
            role=str(data.get("role") or ""),
            approval_statement=str(data.get("approvalStatement") or ""),
        )

    def verified(self) -> bool:
        return all(
            [
                self.approver_user_id.strip(),
                self.approval_time_utc.strip(),
                self.method.strip() in {"MFA", "SSO"},
                self.signature_ref.strip(),
            ]
        )


@dataclass(frozen=True)
class EnvelopeIntegrity:
    input_hash: str
    code_version: str
    policy_version: str
    signing_key_ref: str

    @classmethod
    def from_dict(cls, data: Mapping[str, object]) -> "EnvelopeIntegrity":
        return cls(
            input_hash=str(data.get("inputHash") or ""),
            code_version=str(data.get("codeVersion") or ""),
            policy_version=str(data.get("policyVersion") or ""),
            signing_key_ref=str(data.get("signingKeyRef") or ""),
        )


@dataclass(frozen=True)
class EnvelopeConstraints:
    bounded_concurrency: int = 25
    max_retry_attempts_per_payment: int = 2
    no_silent_retry_on_nack: bool = True
    per_payment_idempotency_required: bool = True

    @classmethod
    def from_dict(cls, data: Mapping[str, object]) -> "EnvelopeConstraints":
        return cls(
            bounded_concurrency=max(1, int(data.get("boundedConcurrency") or 25)),
            max_retry_attempts_per_payment=max(
                0, int(data.get("maxRetryAttemptsPerPayment") or 2)
            ),
            no_silent_retry_on_nack=bool(data.get("noSilentRetryOnNack", True)),
            per_payment_idempotency_required=bool(
                data.get("perPaymentIdempotencyRequired", True)
            ),
        )


@dataclass(frozen=True)
class ApprovalAuthorityRefs:
    dual_approval_authority_refs: tuple[str, ...]
    process_ack_authority_refs: tuple[str, ...]

    @classmethod
    def full_default(cls) -> "ApprovalAuthorityRefs":
        return cls(
            ("Zaheer Sheikh CFO", "Bryan Maiden CEO"),
            ("The Operator Ops",),
        )

    @classmethod
    def from_dict(cls, data: Mapping[str, object]) -> "ApprovalAuthorityRefs":
        defaults = cls.full_default()
        dual = (
            data.get("dualApprovalAuthorityRefs")
            or defaults.dual_approval_authority_refs
        )
        ack = data.get("processAckAuthorityRefs") or defaults.process_ack_authority_refs
        return cls(tuple(str(item) for item in dual), tuple(str(item) for item in ack))


@dataclass(frozen=True)
class SovereignStackRequirements:
    carry_full_sovereign_stack: bool
    lick_variants: tuple[str, ...]
    uv_modes: tuple[str, ...]
    authentication_tiers: tuple[str, ...]
    kip_resync_mode: str
    paypack_version: str
    ull_anchor_required: bool
    evidence_chain_required: bool
    sovereign_envelope_ref: str
    sentinel_policy_ref: str
    kip_resync_policy_ref: str
    ull_anchor_policy_ref: str

    @classmethod
    def full_default(cls) -> "SovereignStackRequirements":
        return cls(
            True,
            FULL_SOVEREIGN_LICK_VARIANTS,
            FULL_SOVEREIGN_UV_MODES,
            FULL_SOVEREIGN_AUTH_TIERS,
            SOVEREIGN_KIP_RESYNC_MODE,
            PAYPACK_VERSION,
            True,
            True,
            "SovereignEnvelopeModel",
            "SENTINEL_FAIL_CLOSED",
            "KIP_Master_Workflow:omnifinal-mx",
            "ULL:BROADCAST_VERIFY:ALL",
        )

    @classmethod
    def from_dict(cls, data: Mapping[str, object]) -> "SovereignStackRequirements":
        defaults = cls.full_default()
        lick_variants = data.get("lickVariants") or defaults.lick_variants
        uv_modes = data.get("uvModes") or defaults.uv_modes
        auth_tiers = data.get("authenticationTiers") or defaults.authentication_tiers
        return cls(
            bool(
                data.get("carryFullSovereignStack", defaults.carry_full_sovereign_stack)
            ),
            tuple(str(item) for item in lick_variants),
            tuple(str(item) for item in uv_modes),
            tuple(str(item) for item in auth_tiers),
            str(data.get("kipResyncMode") or defaults.kip_resync_mode),
            str(data.get("payPackVersion") or defaults.paypack_version),
            bool(data.get("ullAnchorRequired", defaults.ull_anchor_required)),
            bool(data.get("evidenceChainRequired", defaults.evidence_chain_required)),
            str(data.get("sovereignEnvelopeRef") or defaults.sovereign_envelope_ref),
            str(data.get("sentinelPolicyRef") or defaults.sentinel_policy_ref),
            str(data.get("kipResyncPolicyRef") or defaults.kip_resync_policy_ref),
            str(data.get("ullAnchorPolicyRef") or defaults.ull_anchor_policy_ref),
        )


@dataclass(frozen=True)
class EmergencyExecutionEnvelope:
    envelope_id: str
    reason_code: str
    created_at_utc: str
    requested_value_date: str
    run_mode: str
    allowed_rails: tuple[str, ...]
    payroll_funding_account_ref: str
    whitelisted_non_payroll_payments: tuple[str, ...]
    init_approval: Optional[HumanGate]
    final_release: Optional[HumanGate]
    integrity: EnvelopeIntegrity
    process_ack: Optional[HumanGate] = None
    approval_authorities: ApprovalAuthorityRefs = field(
        default_factory=ApprovalAuthorityRefs.full_default
    )
    sovereign_stack: SovereignStackRequirements = field(
        default_factory=SovereignStackRequirements.full_default
    )
    constraints: EnvelopeConstraints = field(default_factory=EnvelopeConstraints)

    @classmethod
    def from_dict(cls, data: Mapping[str, object]) -> "EmergencyExecutionEnvelope":
        gates = data.get("humanGates")
        gate_map = gates if isinstance(gates, Mapping) else {}
        init_data = gate_map.get("INIT_APPROVAL")
        final_data = gate_map.get("FINAL_RELEASE")
        process_ack_data = gate_map.get("PROCESS_ACK")
        integrity_data = data.get("integrity")
        constraints_data = data.get("constraints")
        authority_data = data.get("approvalAuthorities")
        sovereign_data = data.get("sovereignStack")
        whitelist = data.get("whitelistedNonPayrollPayments") or []
        rails = data.get("allowedRails") or []
        return cls(
            envelope_id=str(data.get("envelopeId") or ""),
            reason_code=str(data.get("reasonCode") or ""),
            created_at_utc=str(data.get("createdAtUtc") or ""),
            requested_value_date=str(data.get("requestedValueDate") or ""),
            run_mode=str(data.get("runMode") or ""),
            allowed_rails=tuple(str(rail) for rail in rails),
            payroll_funding_account_ref=str(data.get("payrollFundingAccountRef") or ""),
            whitelisted_non_payroll_payments=tuple(str(item) for item in whitelist),
            init_approval=(
                HumanGate.from_dict(init_data)
                if isinstance(init_data, Mapping)
                else None
            ),
            final_release=(
                HumanGate.from_dict(final_data)
                if isinstance(final_data, Mapping)
                else None
            ),
            integrity=EnvelopeIntegrity.from_dict(
                integrity_data if isinstance(integrity_data, Mapping) else {}
            ),
            process_ack=(
                HumanGate.from_dict(process_ack_data)
                if isinstance(process_ack_data, Mapping)
                else None
            ),
            approval_authorities=ApprovalAuthorityRefs.from_dict(
                authority_data if isinstance(authority_data, Mapping) else {}
            ),
            sovereign_stack=SovereignStackRequirements.from_dict(
                sovereign_data if isinstance(sovereign_data, Mapping) else {}
            ),
            constraints=EnvelopeConstraints.from_dict(
                constraints_data if isinstance(constraints_data, Mapping) else {}
            ),
        )

    @classmethod
    def from_file(cls, path: str | Path) -> "EmergencyExecutionEnvelope":
        with Path(path).open("r", encoding="utf-8") as handle:
            data = json.load(handle)
        return cls.from_dict(data)

    def with_input_hash(self, input_hash: str) -> "EmergencyExecutionEnvelope":
        return replace(self, integrity=replace(self.integrity, input_hash=input_hash))


@dataclass(frozen=True)
class SchedulePayment:
    employee_id: str
    beneficiary_type: str
    beneficiary_bank_ref: str
    amount: Decimal
    currency: str
    payroll_period_ref: str
    payslip_ref: str
    narrative: str
    purpose_code: str
    rail_hint: str
    payment_id: str = ""
    is_non_payroll: bool = False

    @classmethod
    def from_dict(cls, data: Mapping[str, object]) -> "SchedulePayment":
        raw_amount = data.get("amount")
        return cls(
            employee_id=str(data.get("employeeId") or ""),
            beneficiary_type=str(data.get("beneficiaryType") or ""),
            beneficiary_bank_ref=str(data.get("beneficiaryBankRef") or ""),
            amount=Decimal(str(raw_amount if raw_amount is not None else "0")),
            currency=str(data.get("currency") or ""),
            payroll_period_ref=str(data.get("payrollPeriodRef") or ""),
            payslip_ref=str(data.get("payslipRef") or ""),
            narrative=str(data.get("narrative") or ""),
            purpose_code=str(data.get("purposeCode") or ""),
            rail_hint=str(data.get("railHint") or ""),
            payment_id=str(data.get("paymentId") or ""),
            is_non_payroll=bool(data.get("isNonPayroll", False)),
        )


def load_schedule(path: str | Path) -> list[SchedulePayment]:
    schedule_path = Path(path)
    if schedule_path.suffix.lower() == ".json":
        with schedule_path.open("r", encoding="utf-8") as handle:
            raw = json.load(handle)
        rows = raw.get("payments") if isinstance(raw, Mapping) else raw
        if not isinstance(rows, list):
            raise EmergencyPayrollError(
                "INVALID_SCHEDULE", "VALIDATED", "Schedule JSON invalid"
            )
        return [
            SchedulePayment.from_dict(row) for row in rows if isinstance(row, Mapping)
        ]
    if schedule_path.suffix.lower() == ".csv":
        with schedule_path.open("r", encoding="utf-8", newline="") as handle:
            return [SchedulePayment.from_dict(row) for row in csv.DictReader(handle)]
    raise EmergencyPayrollError(
        "INVALID_SCHEDULE_FORMAT", "VALIDATED", "Schedule must be CSV or JSON"
    )


@dataclass(frozen=True)
class PreparedMessage:
    rail: str
    message_reference: str
    sanitized_instruction: Mapping[str, object]


@dataclass(frozen=True)
class RailSubmissionResult:
    accepted: bool
    bank_reference: str
    ack_payload: Mapping[str, object] = field(default_factory=dict)
    nack_payload: Mapping[str, object] = field(default_factory=dict)
    retriable: bool = False
    error_code: str = ""
    error_message: str = ""


@dataclass(frozen=True)
class DocumentBundle:
    references: Mapping[str, str]


@dataclass(frozen=True)
class EscrowContract:
    contract_id: str
    registry_ref: str
    anchor_ref: str


@dataclass(frozen=True)
class EscrowOperationResult:
    event_id: str
    tx_hash: str
    state: str


@dataclass(frozen=True)
class EscrowStatus:
    state: str
    confirmed_layers: Mapping[int, str]
    master_signature_ref: str
    signed_by_master: bool
    commit_event_id: str = ""


@dataclass(frozen=True)
class EscrowWriteContext:
    jwt_token_ref: str
    lick_envelope_hash_ref: str
    sovereign_envelope_hash_ref: str = ""

    def valid(self) -> bool:
        return bool(self.jwt_token_ref.strip() and self.lick_envelope_hash_ref.strip())

    def sovereign_valid(self) -> bool:
        return bool(self.sovereign_envelope_hash_ref.strip())


class EmergencyPayrollPolicy(Protocol):
    def allowed_rails(self) -> set[str]: ...

    def purpose_code_for_salary(self) -> str: ...

    def policy_version(self) -> str: ...

    def amounts_allowed_in_summary(self) -> bool: ...

    def approved_escrow_contract_ids(self) -> set[str]: ...

    def requires_separate_policy_workflow(self, payment: SchedulePayment) -> bool: ...

    def non_payroll_payment_approved(self, payment: SchedulePayment) -> bool: ...

    def ack_only_finality_permitted(self) -> bool: ...

    def funding_account_reachable(self, payroll_funding_account_ref: str) -> bool: ...

    def sovereign_stack_required(self) -> bool: ...

    def kip_resync_handoff_approved(self) -> bool: ...


class BeneficiaryBankVault(Protocol):
    def resolve(self, beneficiary_bank_ref: str) -> Optional[Mapping[str, str]]: ...


class ApprovedMessageGateway(Protocol):
    def prepare_swift_mx(
        self,
        payment: SchedulePayment,
        beneficiary: Mapping[str, str],
        idempotency_key: str,
    ) -> PreparedMessage: ...

    def prepare_pasa_199(
        self,
        payment: SchedulePayment,
        beneficiary: Mapping[str, str],
        idempotency_key: str,
    ) -> PreparedMessage: ...

    def submit_swift_mx(
        self, prepared: PreparedMessage, idempotency_key: str
    ) -> RailSubmissionResult: ...

    def submit_pasa_199(
        self, prepared: PreparedMessage, idempotency_key: str
    ) -> RailSubmissionResult: ...


class KoreChainEscrowClient(Protocol):
    def get_contracts(self, transaction_id: str) -> Sequence[EscrowContract]: ...

    def initialize(
        self,
        transaction_id: str,
        metadata: Mapping[str, object],
        context: EscrowWriteContext,
    ) -> EscrowOperationResult: ...

    def status(self, transaction_id: str) -> EscrowStatus: ...

    def progress(
        self,
        transaction_id: str,
        target_layer: int | str,
        context: EscrowWriteContext,
    ) -> EscrowOperationResult: ...

    def rollback(
        self,
        transaction_id: str,
        reason_code: str,
        context: EscrowWriteContext,
    ) -> EscrowOperationResult: ...


class BankDocumentClient(Protocol):
    def retrieve_documents(
        self, payment: SchedulePayment, bank_reference: str
    ) -> DocumentBundle: ...


class EvidenceStore(Protocol):
    def encrypted_at_rest(self) -> bool: ...

    def put(
        self, envelope_id: str, payment_id: str, kind: str, payload: object
    ) -> str: ...


class InMemoryEvidenceStore:
    def __init__(self, encrypted: bool = True):
        self._encrypted = encrypted
        self.items: dict[str, object] = {}
        self._lock = threading.Lock()

    def encrypted_at_rest(self) -> bool:
        return self._encrypted

    def put(self, envelope_id: str, payment_id: str, kind: str, payload: object) -> str:
        digest = sha256_hex(canonical_json(payload))
        ref = f"evidence://{envelope_id}/{payment_id}/{kind}/{digest}"
        with self._lock:
            self.items[ref] = payload
        return ref


@dataclass
class PaymentRecord:
    payment_id: str
    employee_ref: str
    rail_type: str
    idempotency_key: str
    status: str = "NEW"
    final_outcome: str = ""
    state_transitions: list[Mapping[str, str]] = field(default_factory=list)
    attempts: list[Mapping[str, object]] = field(default_factory=list)
    evidence_pointers: dict[str, object] = field(default_factory=dict)
    escrow_contract_refs: list[Mapping[str, str]] = field(default_factory=list)
    sovereign_stack_refs: dict[str, object] = field(default_factory=dict)
    failure_code: str = ""
    failure_stage: str = ""
    failure_retriable: bool = False
    last_known_bank_reference: str = ""

    def transition(self, state: str) -> None:
        self.status = state
        self.state_transitions.append(
            {"state": state, "atUtc": datetime.now(timezone.utc).isoformat()}
        )


class FilePayPackManifestWriter:
    def write(
        self,
        output_dir: Path,
        envelope: EmergencyExecutionEnvelope,
        payment: SchedulePayment,
        record: PaymentRecord,
        prepared: PreparedMessage,
        documents: DocumentBundle,
    ) -> str:
        payment_dir = output_dir / "paypacks" / safe_ref(record.payment_id)
        payment_dir.mkdir(parents=True, exist_ok=True)
        payment_record_path = payment_dir / "paymentRecord.json"
        ack_path = payment_dir / "ackEvidenceRef.json"
        pop_path = payment_dir / "popDocumentRef.json"
        sovereign_path = payment_dir / "sovereignStackEvidenceRef.json"
        integrity_path = payment_dir / "integrity.json"

        payment_record = payment_record_dict(record)
        write_json(payment_record_path, payment_record)
        write_json(ack_path, {"ackEvidenceRef": record.evidence_pointers.get("ack")})
        write_json(pop_path, {"documentReferences": dict(documents.references)})
        write_json(
            sovereign_path,
            {
                "sovereignStackEvidenceRef": record.evidence_pointers.get(
                    "sovereignStack"
                ),
                "sovereignStackRefs": record.sovereign_stack_refs,
            },
        )
        integrity = {
            "paymentRecordSha256": file_sha256(payment_record_path),
            "ackEvidenceSha256": file_sha256(ack_path),
            "popDocumentSha256": file_sha256(pop_path),
            "sovereignStackEvidenceSha256": file_sha256(sovereign_path),
            "inputHash": envelope.integrity.input_hash,
        }
        write_json(integrity_path, integrity)
        manifest = {
            "version": PAYPACK_VERSION,
            "envelopeId": envelope.envelope_id,
            "paymentId": record.payment_id,
            "employeeRefHash": sha256_hex(payment.employee_id),
            "railType": record.rail_type,
            "purposeCode": payment.purpose_code,
            "requestedValueDate": envelope.requested_value_date,
            "files": {
                "paymentRecord.json": file_sha256(payment_record_path),
                "ackEvidenceRef.json": file_sha256(ack_path),
                "popDocumentRef.json": file_sha256(pop_path),
                "sovereignStackEvidenceRef.json": file_sha256(sovereign_path),
                "integrity.json": file_sha256(integrity_path),
            },
            "folderStructureSpec": [
                "paymentRecord.json",
                "ackEvidenceRef.json",
                "popDocumentRef.json or retrieved bank file pointer",
                "sovereignStackEvidenceRef.json",
                "payslip.pdf or payslipRef retrieval instruction",
                "integrity.json",
            ],
            "sovereignStackRefs": record.sovereign_stack_refs,
            "renderPayload": {
                "payslipRef": payment.payslip_ref,
                "sanitizedPaymentInstruction": dict(prepared.sanitized_instruction),
            },
        }
        manifest_path = payment_dir / "manifest.json"
        write_json(manifest_path, manifest)
        return str(manifest_path)


@dataclass(frozen=True)
class RunResult:
    run_status: str
    output_dir: str
    payment_records: tuple[PaymentRecord, ...]
    summary_path: str
    ledger_path: str
    exception_report_path: str


class EmergencyPayrollCoordinator:
    def __init__(
        self,
        policy: EmergencyPayrollPolicy,
        vault: BeneficiaryBankVault,
        gateway: ApprovedMessageGateway,
        escrow: KoreChainEscrowClient,
        documents: BankDocumentClient,
        evidence_store: EvidenceStore,
        escrow_write_context: EscrowWriteContext,
        manifest_writer: Optional[FilePayPackManifestWriter] = None,
    ):
        self.policy = policy
        self.vault = vault
        self.gateway = gateway
        self.escrow = escrow
        self.documents = documents
        self.evidence_store = evidence_store
        self.escrow_write_context = escrow_write_context
        self.manifest_writer = manifest_writer or FilePayPackManifestWriter()

    def run(
        self,
        envelope: EmergencyExecutionEnvelope,
        schedule: Sequence[SchedulePayment],
        output_dir: str | Path,
        dry_validate: bool = False,
    ) -> RunResult:
        out = Path(output_dir)
        out.mkdir(parents=True, exist_ok=True)
        records: list[PaymentRecord] = []
        records_lock = threading.Lock()
        ledger_path = out / "RunLedger.jsonl"
        exception_path = out / "ExceptionReport.json"
        summary_path = out / "RunSummary.json"

        try:
            self._validate_global_prerequisites(envelope, schedule, dry_validate)
        except EmergencyPayrollError as err:
            blocked = self._blocked_result(
                out, ledger_path, summary_path, exception_path, err
            )
            return blocked

        seen_idempotency: set[str] = set()
        work_items: list[tuple[SchedulePayment, str, str]] = []
        for payment in schedule:
            rail = payment.rail_hint.strip().upper()
            key = derive_idempotency_key(envelope, payment, rail)
            payment_id = payment.payment_id or f"PAY-{key[:16]}"
            if key in seen_idempotency:
                duplicate = PaymentRecord(
                    payment_id, hash_ref(payment.employee_id), rail, key
                )
                duplicate.transition("DUPLICATE_SKIPPED")
                duplicate.final_outcome = "DUPLICATE_SKIPPED"
                duplicate.evidence_pointers["duplicate"] = self.evidence_store.put(
                    envelope.envelope_id,
                    payment_id,
                    "duplicate",
                    {"idempotencyKey": key},
                )
                records.append(duplicate)
                continue
            seen_idempotency.add(key)
            work_items.append((payment, rail, key))

        def collect(record: PaymentRecord) -> None:
            with records_lock:
                records.append(record)

        with ThreadPoolExecutor(
            max_workers=envelope.constraints.bounded_concurrency
        ) as executor:
            futures = [
                executor.submit(
                    self._run_payment_worker,
                    envelope,
                    payment,
                    rail,
                    key,
                    out,
                    dry_validate,
                )
                for payment, rail, key in work_items
            ]
            for future in as_completed(futures):
                collect(future.result())

        ordered = sorted(records, key=lambda item: item.payment_id)
        self._write_ledger(ledger_path, ordered)
        run_status = (
            "COMPLETED_WITH_EXCEPTIONS"
            if any(item.status.startswith("FAILED") for item in ordered)
            else "COMPLETED"
        )
        write_json(exception_path, build_exception_report(ordered))
        write_json(summary_path, self._summary(envelope, schedule, ordered, run_status))
        write_text(out / "RunSummary.txt", human_summary(envelope, ordered, run_status))
        return RunResult(
            run_status=run_status,
            output_dir=str(out),
            payment_records=tuple(ordered),
            summary_path=str(summary_path),
            ledger_path=str(ledger_path),
            exception_report_path=str(exception_path),
        )

    def _validate_global_prerequisites(
        self,
        envelope: EmergencyExecutionEnvelope,
        schedule: Sequence[SchedulePayment],
        dry_validate: bool,
    ) -> None:
        if envelope.reason_code != "EMERGENCY_PAYROLL_RUN":
            raise EmergencyPayrollError(
                "INVALID_ENVELOPE", "PREREQUISITE", "Invalid reasonCode"
            )
        if envelope.run_mode != "ISOLATED":
            raise EmergencyPayrollError(
                "INVALID_ENVELOPE", "PREREQUISITE", "runMode must be ISOLATED"
            )
        if envelope.requested_value_date != "T+0":
            raise EmergencyPayrollError(
                "INVALID_VALUE_DATE", "PREREQUISITE", "Value date must be T+0"
            )
        if not envelope.init_approval or not envelope.init_approval.verified():
            raise EmergencyPayrollError(
                "INIT_APPROVAL_REQUIRED", "PREREQUISITE", "INIT_APPROVAL missing"
            )
        if not dry_validate and (
            not envelope.final_release or not envelope.final_release.verified()
        ):
            raise EmergencyPayrollError(
                "FINAL_RELEASE_REQUIRED", "PREREQUISITE", "FINAL_RELEASE missing"
            )
        if not envelope.process_ack or not envelope.process_ack.verified():
            raise EmergencyPayrollError(
                "PROCESS_ACK_REQUIRED", "PREREQUISITE", "PROCESS_ACK missing"
            )
        self._validate_written_approvals(envelope, dry_validate)
        self._validate_approval_authorities(envelope, dry_validate)
        if self.policy.sovereign_stack_required():
            self._validate_sovereign_stack(envelope.sovereign_stack)
            if not self.policy.kip_resync_handoff_approved():
                raise EmergencyPayrollError(
                    "KIP_RESYNC_NOT_APPROVED",
                    "PREREQUISITE",
                    "KIP resync handoff is not policy-approved",
                )
            if not dry_validate and not self.escrow_write_context.sovereign_valid():
                raise EmergencyPayrollError(
                    "SOVEREIGN_CONTEXT_REQUIRED",
                    "PREREQUISITE",
                    "Sovereign envelope hash reference missing",
                )
        configured_rails = self.policy.allowed_rails()
        if (
            set(envelope.allowed_rails) - configured_rails
            or set(envelope.allowed_rails) - APPROVED_RAILS
        ):
            raise EmergencyPayrollError(
                "RAIL_NOT_APPROVED", "PREREQUISITE", "Envelope rail not approved"
            )
        if not envelope.payroll_funding_account_ref.strip():
            raise EmergencyPayrollError(
                "FUNDING_REF_REQUIRED", "PREREQUISITE", "Funding account ref missing"
            )
        if not self.policy.funding_account_reachable(
            envelope.payroll_funding_account_ref
        ):
            raise EmergencyPayrollError(
                "FUNDING_ACCOUNT_UNREACHABLE",
                "PREREQUISITE",
                "Funding account unreachable",
            )
        expected_hash = calculate_input_hash(envelope, schedule)
        if not envelope.integrity.input_hash:
            raise EmergencyPayrollError(
                "INPUT_HASH_REQUIRED", "PREREQUISITE", "Input hash missing"
            )
        if envelope.integrity.input_hash != expected_hash:
            raise EmergencyPayrollError(
                "INPUT_HASH_MISMATCH", "PREREQUISITE", "Input hash mismatch"
            )
        if not envelope.integrity.policy_version:
            raise EmergencyPayrollError(
                "POLICY_VERSION_REQUIRED", "PREREQUISITE", "Policy version missing"
            )
        if (
            not envelope.integrity.code_version
            or not envelope.integrity.signing_key_ref
        ):
            raise EmergencyPayrollError(
                "INTEGRITY_METADATA_REQUIRED",
                "PREREQUISITE",
                "Code version and signing key ref required",
            )
        if not envelope.constraints.per_payment_idempotency_required:
            raise EmergencyPayrollError(
                "IDEMPOTENCY_REQUIRED",
                "PREREQUISITE",
                "Per-payment idempotency must be enabled",
            )
        if not schedule:
            raise EmergencyPayrollError(
                "EMPTY_SCHEDULE", "PREREQUISITE", "Schedule empty"
            )
        if not dry_validate and not self.evidence_store.encrypted_at_rest():
            raise EmergencyPayrollError(
                "ENCRYPTED_EVIDENCE_REQUIRED",
                "PREREQUISITE",
                "Evidence store must be encrypted",
            )

    def _run_payment_worker(
        self,
        envelope: EmergencyExecutionEnvelope,
        payment: SchedulePayment,
        rail: str,
        idempotency_key: str,
        output_dir: Path,
        dry_validate: bool,
    ) -> PaymentRecord:
        payment_id = payment.payment_id or f"PAY-{idempotency_key[:16]}"
        record = PaymentRecord(
            payment_id, hash_ref(payment.employee_id), rail, idempotency_key
        )
        transaction_id = f"{envelope.envelope_id}:{payment_id}"
        escrow_initialized = False
        prepared = PreparedMessage(rail, "", {})
        documents = DocumentBundle({})
        try:
            record.transition("VALIDATED")
            beneficiary = self._validate_payment(envelope, payment, rail)
            if self.policy.requires_separate_policy_workflow(payment):
                if (
                    payment.payment_id not in envelope.whitelisted_non_payroll_payments
                    or not self.policy.non_payroll_payment_approved(payment)
                ):
                    self._write_out_of_policy_artifact(
                        output_dir, envelope, payment, record
                    )
                    raise EmergencyPayrollError(
                        "BLOCKED: OUT OF POLICY",
                        "POLICY",
                        "Separate treasury policy workflow required",
                    )

            if self.policy.sovereign_stack_required():
                self._record_sovereign_stack(envelope, payment, record, transaction_id)
                record.transition("SOVEREIGN_STACK_CARRIED")

            if not dry_validate:
                self._require_escrow_write_context()
                contracts = self.escrow.get_contracts(transaction_id)
                self._validate_contract_registry(contracts)
                record.escrow_contract_refs = [
                    {
                        "contractId": contract.contract_id,
                        "registryRef": contract.registry_ref,
                        "anchorRef": contract.anchor_ref,
                    }
                    for contract in contracts
                ]
                self._record_lick_write(record, "initialize")
                init = self.escrow.initialize(
                    transaction_id,
                    {
                        "envelopeId": envelope.envelope_id,
                        "paymentId": payment_id,
                        "railType": rail,
                        "purposeCode": payment.purpose_code,
                        "valueDate": "T+0",
                        "sovereignStackEvidenceRef": record.evidence_pointers.get(
                            "sovereignStack"
                        ),
                        "processAckSignatureRef": (
                            envelope.process_ack.signature_ref
                            if envelope.process_ack
                            else ""
                        ),
                    },
                    self.escrow_write_context,
                )
                self._require_op_anchored(init, "ESCROW_GATE")
                escrow_initialized = True
                record.evidence_pointers["escrowInitialize"] = op_ref(init)
                record.transition("KORECHAIN_ESCROW_INITIALIZED")
                self._advance_pre_execution_gates(transaction_id, record)

            prepared = self._prepare_message(
                payment, beneficiary, rail, idempotency_key
            )
            record.evidence_pointers["submissionRequestFingerprint"] = sha256_hex(
                canonical_json(prepared.sanitized_instruction)
            )
            record.transition("MESSAGE_PREPARED")

            if dry_validate:
                record.final_outcome = "DRY_VALIDATED"
                record.transition("DONE")
                documents = DocumentBundle({"dryValidate": "NO_SUBMISSION"})
                record.evidence_pointers["payPackManifest"] = (
                    self.manifest_writer.write(
                        output_dir, envelope, payment, record, prepared, documents
                    )
                )
                return record

            record.transition("KORECHAIN_ESCROW_GATED_PROGRESS")
            submission = self._submit_with_retries(
                envelope, prepared, idempotency_key, record
            )
            if not submission.accepted:
                raise EmergencyPayrollError(
                    submission.error_code or "SUBMISSION_FAILED",
                    "SUBMITTED",
                    submission.error_message or "Payment submission failed",
                    submission.retriable,
                )
            record.last_known_bank_reference = mask_reference(submission.bank_reference)
            record.evidence_pointers["ack"] = self.evidence_store.put(
                envelope.envelope_id,
                payment_id,
                "ack",
                submission.ack_payload,
            )
            record.transition("ACK_RECEIVED")
            record.transition("RAIL_DISPATCHED")

            self._require_layer_confirmed(transaction_id, 4, record)
            l5 = self.escrow.progress(transaction_id, 5, self.escrow_write_context)
            record.evidence_pointers["escrowLayer5Progress"] = op_ref(l5)
            record.transition("SETTLEMENT_CONFIRMED")

            documents = self.documents.retrieve_documents(
                payment, submission.bank_reference
            )
            record.evidence_pointers["documents"] = dict(documents.references)
            record.transition("DOCUMENTS_RETRIEVED")
            record.evidence_pointers["payPackManifest"] = self.manifest_writer.write(
                output_dir, envelope, payment, record, prepared, documents
            )
            record.transition("PAYPACK_MANIFEST_WRITTEN")

            self._require_layer_confirmed(transaction_id, 5, record)
            self._record_lick_write(record, "commit")
            commit = self.escrow.progress(
                transaction_id, "COMMIT", self.escrow_write_context
            )
            self._require_op_anchored(commit, "ESCROW_GATE")
            record.evidence_pointers["escrowCommit"] = op_ref(commit)
            record.transition("KORECHAIN_ESCROW_FINALIZED_OR_ROLLED_BACK")
            record.final_outcome = "COMMITTED"
            record.transition("DONE")
            return record
        except EmergencyPayrollError as err:
            if (
                not dry_validate
                and escrow_initialized
                and err.stage not in {"ROLLBACK"}
            ):
                self._rollback(transaction_id, record, err.code)
            record.failure_code = err.code
            record.failure_stage = err.stage
            record.failure_retriable = err.retriable
            record.final_outcome = "ROLLED_BACK" if escrow_initialized else "FAILED"
            record.transition(f"FAILED_{err.stage}")
            if prepared.message_reference:
                record.evidence_pointers.setdefault(
                    "payPackManifest",
                    self.manifest_writer.write(
                        output_dir, envelope, payment, record, prepared, documents
                    ),
                )
            return record
        except Exception:
            if not dry_validate and escrow_initialized:
                self._rollback(transaction_id, record, "UNEXPECTED_WORKER_ERROR")
            record.failure_code = "UNEXPECTED_WORKER_ERROR"
            record.failure_stage = "WORKER"
            record.failure_retriable = False
            record.final_outcome = "ROLLED_BACK" if escrow_initialized else "FAILED"
            record.transition("FAILED_WORKER")
            return record

    def _validate_payment(
        self,
        envelope: EmergencyExecutionEnvelope,
        payment: SchedulePayment,
        rail: str,
    ) -> Mapping[str, str]:
        mandatory = [
            payment.employee_id,
            payment.beneficiary_type,
            payment.beneficiary_bank_ref,
            payment.currency,
            payment.payroll_period_ref,
            payment.payslip_ref,
            payment.narrative,
            payment.purpose_code,
            payment.rail_hint,
        ]
        if not all(item.strip() for item in mandatory):
            raise EmergencyPayrollError(
                "MANDATORY_FIELD_MISSING", "VALIDATED", "Mandatory field missing"
            )
        if payment.amount <= 0:
            raise EmergencyPayrollError(
                "INVALID_AMOUNT", "VALIDATED", "Amount must be positive"
            )
        if SALARY_NARRATIVE not in payment.narrative:
            raise EmergencyPayrollError(
                "INVALID_NARRATIVE", "VALIDATED", "Salary narrative missing"
            )
        if payment.purpose_code != self.policy.purpose_code_for_salary():
            raise EmergencyPayrollError(
                "INVALID_PURPOSE_CODE", "VALIDATED", "Purpose code not policy mapped"
            )
        if (
            rail not in envelope.allowed_rails
            or rail not in self.policy.allowed_rails()
        ):
            raise EmergencyPayrollError(
                "RAIL_NOT_ALLOWED", "VALIDATED", "Rail not allowed"
            )
        expected_rail = (
            "SAMOS_RTGS" if payment.beneficiary_type.upper() == "SA" else "SWIFT_MX"
        )
        if rail != expected_rail:
            raise EmergencyPayrollError(
                "RAIL_MISMATCH", "VALIDATED", "Rail hint mismatch"
            )
        beneficiary = self.vault.resolve(payment.beneficiary_bank_ref)
        if not beneficiary:
            raise EmergencyPayrollError(
                "BANK_REF_UNRESOLVED", "VALIDATED", "Beneficiary bank ref unresolved"
            )
        return beneficiary

    def _prepare_message(
        self,
        payment: SchedulePayment,
        beneficiary: Mapping[str, str],
        rail: str,
        idempotency_key: str,
    ) -> PreparedMessage:
        if rail == "SWIFT_MX":
            return self.gateway.prepare_swift_mx(payment, beneficiary, idempotency_key)
        if rail in {"SAMOS_RTGS", "PASA_199"}:
            return self.gateway.prepare_pasa_199(payment, beneficiary, idempotency_key)
        raise EmergencyPayrollError(
            "UNSUPPORTED_RAIL", "MESSAGE_PREPARED", "Unsupported rail"
        )

    def _submit_with_retries(
        self,
        envelope: EmergencyExecutionEnvelope,
        prepared: PreparedMessage,
        idempotency_key: str,
        record: PaymentRecord,
    ) -> RailSubmissionResult:
        max_attempts = envelope.constraints.max_retry_attempts_per_payment + 1
        for attempt in range(1, max_attempts + 1):
            result = (
                self.gateway.submit_swift_mx(prepared, idempotency_key)
                if prepared.rail == "SWIFT_MX"
                else self.gateway.submit_pasa_199(prepared, idempotency_key)
            )
            record.attempts.append(
                {
                    "attempt": attempt,
                    "accepted": result.accepted,
                    "retriable": result.retriable,
                    "errorCode": result.error_code,
                }
            )
            if result.accepted:
                record.transition("SUBMITTED")
                return result
            if result.nack_payload:
                record.evidence_pointers["nack"] = self.evidence_store.put(
                    envelope.envelope_id, record.payment_id, "nack", result.nack_payload
                )
                record.transition("NACK_RECEIVED")
                return result
            if not result.retriable or attempt == max_attempts:
                return result
        return RailSubmissionResult(False, "", error_code="MAX_RETRIES_EXCEEDED")

    def _require_escrow_write_context(self) -> None:
        if not self.escrow_write_context.valid():
            raise EmergencyPayrollError(
                "LICK_REQUIRED", "ESCROW_GATE", "JWT and LICK envelope required"
            )

    def _validate_written_approvals(
        self, envelope: EmergencyExecutionEnvelope, dry_validate: bool
    ) -> None:
        required_statement = "APPROVED FOR EMERGENCY PAYROLL RELEASE"
        gates = [envelope.init_approval]
        if not dry_validate:
            gates.append(envelope.final_release)
        for gate in gates:
            if gate is None:
                continue
            if required_statement not in gate.approval_statement.upper():
                raise EmergencyPayrollError(
                    "WRITTEN_APPROVAL_REQUIRED",
                    "PREREQUISITE",
                    "Written approval statement required for Bryan Maiden and Zaheer Sheikh",
                )

    def _validate_approval_authorities(
        self, envelope: EmergencyExecutionEnvelope, dry_validate: bool
    ) -> None:
        approved_dual = {
            normalize_authority(item)
            for item in envelope.approval_authorities.dual_approval_authority_refs
        }
        if not dry_validate and envelope.final_release is None:
            raise EmergencyPayrollError(
                "FINAL_RELEASE_REQUIRED", "PREREQUISITE", "FINAL_RELEASE missing"
            )
        gates = [envelope.init_approval]
        if not dry_validate:
            gates.append(envelope.final_release)
        gate_authorities = {
            normalize_authority(gate.approver_user_id)
            for gate in gates
            if gate is not None
        }
        if not gate_authorities.issubset(approved_dual) or not gate_authorities:
            raise EmergencyPayrollError(
                "APPROVAL_AUTHORITY_MISMATCH",
                "PREREQUISITE",
                "Dual approval authority mismatch",
            )
        if not dry_validate and gate_authorities != approved_dual:
            raise EmergencyPayrollError(
                "DUAL_APPROVAL_AUTHORITIES_REQUIRED",
                "PREREQUISITE",
                "CFO and CEO approval authorities required",
            )
        process_ack_refs = {
            normalize_authority(item)
            for item in envelope.approval_authorities.process_ack_authority_refs
        }
        process_ack = normalize_authority(
            envelope.process_ack.approver_user_id if envelope.process_ack else ""
        )
        if process_ack not in process_ack_refs:
            raise EmergencyPayrollError(
                "PROCESS_ACK_AUTHORITY_MISMATCH",
                "PREREQUISITE",
                "Process acknowledgement authority mismatch",
            )

    def _validate_sovereign_stack(self, stack: SovereignStackRequirements) -> None:
        if not stack.carry_full_sovereign_stack:
            raise EmergencyPayrollError(
                "SOVEREIGN_STACK_REQUIRED",
                "PREREQUISITE",
                "Full sovereign stack carry-through required",
            )
        if not set(FULL_SOVEREIGN_LICK_VARIANTS).issubset(set(stack.lick_variants)):
            raise EmergencyPayrollError(
                "SOVEREIGN_LICK_COVERAGE_REQUIRED",
                "PREREQUISITE",
                "All LICK variants required",
            )
        if not set(FULL_SOVEREIGN_UV_MODES).issubset(set(stack.uv_modes)):
            raise EmergencyPayrollError(
                "SOVEREIGN_UV_COVERAGE_REQUIRED",
                "PREREQUISITE",
                "All UV modes required",
            )
        if not set(FULL_SOVEREIGN_AUTH_TIERS).issubset(set(stack.authentication_tiers)):
            raise EmergencyPayrollError(
                "SOVEREIGN_AUTH_TIER_REQUIRED",
                "PREREQUISITE",
                "Full sovereign authentication tiers required",
            )
        if stack.kip_resync_mode.lower() != SOVEREIGN_KIP_RESYNC_MODE:
            raise EmergencyPayrollError(
                "KIP_OMNIFINAL_REQUIRED",
                "PREREQUISITE",
                "KIP resync mode must be omnifinal-mx",
            )
        if stack.paypack_version != PAYPACK_VERSION:
            raise EmergencyPayrollError(
                "PAYPACK_VERSION_REQUIRED",
                "PREREQUISITE",
                "PayPack v7.7.7 required",
            )
        required_refs = [
            stack.sovereign_envelope_ref,
            stack.sentinel_policy_ref,
            stack.kip_resync_policy_ref,
            stack.ull_anchor_policy_ref,
        ]
        if (
            not stack.ull_anchor_required
            or not stack.evidence_chain_required
            or not all(item.strip() for item in required_refs)
        ):
            raise EmergencyPayrollError(
                "SOVEREIGN_STACK_REF_REQUIRED",
                "PREREQUISITE",
                "Sovereign stack references required",
            )

    def _validate_contract_registry(self, contracts: Sequence[EscrowContract]) -> None:
        approved = self.policy.approved_escrow_contract_ids()
        if not contracts:
            raise EmergencyPayrollError(
                "FAILED_ESCROW_REGISTRY", "ESCROW_REGISTRY", "No escrow contracts"
            )
        for contract in contracts:
            if contract.contract_id not in approved:
                raise EmergencyPayrollError(
                    "FAILED_ESCROW_REGISTRY",
                    "ESCROW_REGISTRY",
                    "Escrow contract not registered",
                )

    def _advance_pre_execution_gates(
        self, transaction_id: str, record: PaymentRecord
    ) -> None:
        status = self.escrow.status(transaction_id)
        if status.state not in {"LOCKED", "RESERVED"}:
            raise EmergencyPayrollError(
                "FAILED_ESCROW_GATE", "ESCROW_GATE", "Escrow not locked"
            )
        for layer in (0, 1, 2, 3):
            self._require_layer_confirmed(transaction_id, layer, record)
            self._record_lick_write(record, f"progressLayer{layer + 1}")
            progress = self.escrow.progress(
                transaction_id, layer + 1, self.escrow_write_context
            )
            self._require_op_anchored(progress, "ESCROW_GATE")
            record.evidence_pointers[f"escrowLayer{layer + 1}Progress"] = op_ref(
                progress
            )

    def _require_layer_confirmed(
        self, transaction_id: str, layer: int, record: PaymentRecord
    ) -> None:
        status = self.escrow.status(transaction_id)
        event_id = status.confirmed_layers.get(layer, "")
        if (
            not event_id
            or not status.signed_by_master
            or not status.master_signature_ref
        ):
            raise EmergencyPayrollError(
                "FAILED_ESCROW_GATE",
                "ESCROW_GATE",
                f"Escrow layer {layer} confirmCompletion missing",
            )
        record.evidence_pointers[f"escrowLayer{layer}Confirm"] = {
            "eventId": event_id,
            "masterSignatureRef": status.master_signature_ref,
        }

    def _rollback(
        self, transaction_id: str, record: PaymentRecord, reason_code: str
    ) -> None:
        if not self.escrow_write_context.valid():
            record.evidence_pointers["rollbackSkipped"] = "LICK_REQUIRED"
            return
        self._record_lick_write(record, "rollback")
        rollback = self.escrow.rollback(
            transaction_id, reason_code, self.escrow_write_context
        )
        record.evidence_pointers["escrowRollback"] = op_ref(rollback)
        record.transition("KORECHAIN_ESCROW_FINALIZED_OR_ROLLED_BACK")

    def _record_lick_write(self, record: PaymentRecord, operation: str) -> None:
        writes = record.evidence_pointers.setdefault("lickWriteRefs", [])
        if isinstance(writes, list):
            write_ref = {
                "operation": operation,
                "lickEnvelopeHashRef": self.escrow_write_context.lick_envelope_hash_ref,
                "jwtTokenRef": self.escrow_write_context.jwt_token_ref,
            }
            if self.escrow_write_context.sovereign_envelope_hash_ref:
                write_ref["sovereignEnvelopeHashRef"] = (
                    self.escrow_write_context.sovereign_envelope_hash_ref
                )
            writes.append(write_ref)

    def _record_sovereign_stack(
        self,
        envelope: EmergencyExecutionEnvelope,
        payment: SchedulePayment,
        record: PaymentRecord,
        transaction_id: str,
    ) -> None:
        stack = envelope.sovereign_stack
        refs: dict[str, object] = {
            "sovereignEnvelopeRef": stack.sovereign_envelope_ref,
            "sentinelPolicyRef": stack.sentinel_policy_ref,
            "kipResyncMode": stack.kip_resync_mode,
            "kipResyncPolicyRef": stack.kip_resync_policy_ref,
            "ullAnchorPolicyRef": stack.ull_anchor_policy_ref,
            "payPackVersion": stack.paypack_version,
            "lickVariants": list(stack.lick_variants),
            "uvModes": list(stack.uv_modes),
            "authenticationTiers": list(stack.authentication_tiers),
            "processAckRef": (
                envelope.process_ack.signature_ref if envelope.process_ack else ""
            ),
            "transactionRef": hash_ref(transaction_id),
            "paymentRef": hash_ref(payment.payment_id or record.payment_id),
        }
        record.sovereign_stack_refs = refs
        record.evidence_pointers["sovereignStack"] = self.evidence_store.put(
            envelope.envelope_id, record.payment_id, "sovereign-stack", refs
        )

    def _require_op_anchored(self, result: EscrowOperationResult, stage: str) -> None:
        if not result.event_id or not result.tx_hash:
            raise EmergencyPayrollError(
                "FAILED_ESCROW_GATE", stage, "KoreChain operation anchor missing"
            )

    def _write_out_of_policy_artifact(
        self,
        output_dir: Path,
        envelope: EmergencyExecutionEnvelope,
        payment: SchedulePayment,
        record: PaymentRecord,
    ) -> None:
        artifact_dir = output_dir / "policy_blocks"
        artifact_dir.mkdir(parents=True, exist_ok=True)
        artifact = {
            "status": "BLOCKED: OUT OF POLICY",
            "envelopeId": envelope.envelope_id,
            "paymentId": record.payment_id,
            "employeeRefHash": sha256_hex(payment.employee_id),
            "instructions": "Route through normal treasury controls with explicit envelope whitelist and dual approval.",
        }
        path = artifact_dir / f"{safe_ref(record.payment_id)}.json"
        write_json(path, artifact)
        record.evidence_pointers["outOfPolicyArtifact"] = str(path)

    def _write_ledger(
        self, ledger_path: Path, records: Sequence[PaymentRecord]
    ) -> None:
        with ledger_path.open("w", encoding="utf-8") as handle:
            for record in records:
                handle.write(canonical_json(payment_record_dict(record)) + "\n")

    def _summary(
        self,
        envelope: EmergencyExecutionEnvelope,
        schedule: Sequence[SchedulePayment],
        records: Sequence[PaymentRecord],
        run_status: str,
    ) -> Mapping[str, object]:
        counts: dict[str, int] = {}
        for record in records:
            counts[record.status] = counts.get(record.status, 0) + 1
        summary: dict[str, object] = {
            "envelopeId": envelope.envelope_id,
            "runStatus": run_status,
            "countsByStatus": counts,
            "failedPayments": [
                {
                    "paymentId": record.payment_id,
                    "failureCode": record.failure_code,
                    "failureStage": record.failure_stage,
                }
                for record in records
                if record.status.startswith("FAILED")
            ],
            "payPackManifestPointers": [
                record.evidence_pointers.get("payPackManifest")
                for record in records
                if record.evidence_pointers.get("payPackManifest")
            ],
            "sovereignStack": {
                "required": self.policy.sovereign_stack_required(),
                "kipResyncMode": envelope.sovereign_stack.kip_resync_mode,
                "payPackVersion": envelope.sovereign_stack.paypack_version,
                "kipResyncHandoffApproved": self.policy.kip_resync_handoff_approved(),
                "processAckAuthorityRefs": list(
                    envelope.approval_authorities.process_ack_authority_refs
                ),
            },
        }
        if self.policy.amounts_allowed_in_summary():
            totals: dict[str, str] = {}
            for payment in schedule:
                totals[payment.currency] = str(
                    Decimal(totals.get(payment.currency, "0")) + payment.amount
                )
            summary["amountsByCurrency"] = totals
        else:
            summary["amountsByCurrency"] = "REDACTED_BY_POLICY"
        return summary

    def _blocked_result(
        self,
        out: Path,
        ledger_path: Path,
        summary_path: Path,
        exception_path: Path,
        err: EmergencyPayrollError,
    ) -> RunResult:
        write_text(ledger_path, "")
        blocked = {
            "runStatus": "BLOCKED",
            "failureCode": err.code,
            "failureStage": err.stage,
        }
        write_json(summary_path, blocked)
        write_json(exception_path, {"exceptions": [blocked]})
        write_text(out / "RunSummary.txt", f"Run BLOCKED: {err.code}\n")
        return RunResult(
            "BLOCKED",
            str(out),
            tuple(),
            str(summary_path),
            str(ledger_path),
            str(exception_path),
        )


class StaticEmergencyPayrollPolicy:
    def __init__(
        self,
        approved_contract_ids: Iterable[str],
        reveal_amounts: bool = False,
        separate_workflow_payment_ids: Iterable[str] = (),
        approved_non_payroll_ids: Iterable[str] = (),
        salary_purpose_code: str = "SALARY",
        policy_version_value: str = "emergency-payroll-v7.7.7",
        require_sovereign_stack: bool = True,
        approve_kip_resync_handoff: bool = True,
    ):
        self._approved_contract_ids = set(approved_contract_ids)
        self._reveal_amounts = reveal_amounts
        self._separate = set(separate_workflow_payment_ids)
        self._approved_non_payroll = set(approved_non_payroll_ids)
        self._salary_purpose_code = salary_purpose_code
        self._policy_version = policy_version_value
        self._require_sovereign_stack = require_sovereign_stack
        self._approve_kip_resync_handoff = approve_kip_resync_handoff

    def allowed_rails(self) -> set[str]:
        return set(APPROVED_RAILS)

    def purpose_code_for_salary(self) -> str:
        return self._salary_purpose_code

    def policy_version(self) -> str:
        return self._policy_version

    def amounts_allowed_in_summary(self) -> bool:
        return self._reveal_amounts

    def approved_escrow_contract_ids(self) -> set[str]:
        return set(self._approved_contract_ids)

    def requires_separate_policy_workflow(self, payment: SchedulePayment) -> bool:
        return payment.is_non_payroll or payment.payment_id in self._separate

    def non_payroll_payment_approved(self, payment: SchedulePayment) -> bool:
        return payment.payment_id in self._approved_non_payroll

    def ack_only_finality_permitted(self) -> bool:
        return False

    def funding_account_reachable(self, payroll_funding_account_ref: str) -> bool:
        return bool(payroll_funding_account_ref.strip())

    def sovereign_stack_required(self) -> bool:
        return self._require_sovereign_stack

    def kip_resync_handoff_approved(self) -> bool:
        return self._approve_kip_resync_handoff


def derive_idempotency_key(
    envelope: EmergencyExecutionEnvelope, payment: SchedulePayment, rail_type: str
) -> str:
    seed = "|".join(
        [
            envelope.envelope_id,
            payment.employee_id,
            payment.payroll_period_ref,
            str(payment.amount),
            payment.currency,
            rail_type,
            "T+0",
        ]
    )
    return sha256_hex(seed)


def calculate_input_hash(
    envelope: EmergencyExecutionEnvelope, schedule: Sequence[SchedulePayment]
) -> str:
    integrity = replace(envelope.integrity, input_hash="")
    normalized_envelope = envelope_to_dict(replace(envelope, integrity=integrity))
    normalized_schedule = [payment_to_dict(payment) for payment in schedule]
    return sha256_hex(
        canonical_json(
            {"envelope": normalized_envelope, "schedule": normalized_schedule}
        )
    )


def canonical_json(value: object) -> str:
    return json.dumps(
        json_safe(value), sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )


def sha256_hex(value: str | bytes) -> str:
    payload = value if isinstance(value, bytes) else value.encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def hash_ref(value: str) -> str:
    return f"sha256:{sha256_hex(value)}"


def normalize_authority(value: str) -> str:
    return " ".join(value.casefold().replace("-", " ").split())


def mask_reference(value: str) -> str:
    if not value:
        return ""
    if len(value) <= 8:
        return "***"
    return f"{value[:4]}…{value[-4:]}"


def safe_ref(value: str) -> str:
    allowed = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_"
    return "".join(char if char in allowed else "-" for char in value)[:96]


def op_ref(result: EscrowOperationResult) -> Mapping[str, str]:
    return {"eventId": result.event_id, "txHash": result.tx_hash, "state": result.state}


def file_sha256(path: Path) -> str:
    return sha256_hex(path.read_bytes())


def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        json.dump(
            json_safe(value), handle, indent=2, sort_keys=True, ensure_ascii=False
        )
        handle.write("\n")


def write_text(path: Path, value: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value, encoding="utf-8")


def payment_to_dict(payment: SchedulePayment) -> Mapping[str, object]:
    return {
        "employeeId": payment.employee_id,
        "beneficiaryType": payment.beneficiary_type,
        "beneficiaryBankRef": payment.beneficiary_bank_ref,
        "amount": str(payment.amount),
        "currency": payment.currency,
        "payrollPeriodRef": payment.payroll_period_ref,
        "payslipRef": payment.payslip_ref,
        "narrative": payment.narrative,
        "purposeCode": payment.purpose_code,
        "railHint": payment.rail_hint,
        "paymentId": payment.payment_id,
        "isNonPayroll": payment.is_non_payroll,
    }


def envelope_to_dict(envelope: EmergencyExecutionEnvelope) -> Mapping[str, object]:
    return {
        "envelopeId": envelope.envelope_id,
        "reasonCode": envelope.reason_code,
        "createdAtUtc": envelope.created_at_utc,
        "requestedValueDate": envelope.requested_value_date,
        "runMode": envelope.run_mode,
        "allowedRails": list(envelope.allowed_rails),
        "payrollFundingAccountRef": envelope.payroll_funding_account_ref,
        "whitelistedNonPayrollPayments": list(
            envelope.whitelisted_non_payroll_payments
        ),
        "humanGates": {
            "INIT_APPROVAL": gate_to_dict(envelope.init_approval),
            "FINAL_RELEASE": gate_to_dict(envelope.final_release),
            "PROCESS_ACK": gate_to_dict(envelope.process_ack),
        },
        "approvalAuthorities": approval_authorities_to_dict(
            envelope.approval_authorities
        ),
        "sovereignStack": sovereign_stack_to_dict(envelope.sovereign_stack),
        "integrity": {
            "inputHash": envelope.integrity.input_hash,
            "codeVersion": envelope.integrity.code_version,
            "policyVersion": envelope.integrity.policy_version,
            "signingKeyRef": envelope.integrity.signing_key_ref,
        },
        "constraints": {
            "boundedConcurrency": envelope.constraints.bounded_concurrency,
            "maxRetryAttemptsPerPayment": envelope.constraints.max_retry_attempts_per_payment,
            "noSilentRetryOnNack": envelope.constraints.no_silent_retry_on_nack,
            "perPaymentIdempotencyRequired": envelope.constraints.per_payment_idempotency_required,
        },
    }


def gate_to_dict(gate: Optional[HumanGate]) -> Mapping[str, str] | None:
    if gate is None:
        return None
    return {
        "approverUserId": gate.approver_user_id,
        "approvalTimeUtc": gate.approval_time_utc,
        "method": gate.method,
        "signatureRef": gate.signature_ref,
        "role": gate.role,
        "approvalStatement": gate.approval_statement,
    }


def approval_authorities_to_dict(
    authorities: ApprovalAuthorityRefs,
) -> Mapping[str, object]:
    return {
        "dualApprovalAuthorityRefs": list(authorities.dual_approval_authority_refs),
        "processAckAuthorityRefs": list(authorities.process_ack_authority_refs),
    }


def sovereign_stack_to_dict(stack: SovereignStackRequirements) -> Mapping[str, object]:
    return {
        "carryFullSovereignStack": stack.carry_full_sovereign_stack,
        "lickVariants": list(stack.lick_variants),
        "uvModes": list(stack.uv_modes),
        "authenticationTiers": list(stack.authentication_tiers),
        "kipResyncMode": stack.kip_resync_mode,
        "payPackVersion": stack.paypack_version,
        "ullAnchorRequired": stack.ull_anchor_required,
        "evidenceChainRequired": stack.evidence_chain_required,
        "sovereignEnvelopeRef": stack.sovereign_envelope_ref,
        "sentinelPolicyRef": stack.sentinel_policy_ref,
        "kipResyncPolicyRef": stack.kip_resync_policy_ref,
        "ullAnchorPolicyRef": stack.ull_anchor_policy_ref,
    }


def payment_record_dict(record: PaymentRecord) -> Mapping[str, object]:
    return {
        "paymentId": record.payment_id,
        "employeeRef": record.employee_ref,
        "railType": record.rail_type,
        "idempotencyKey": record.idempotency_key,
        "status": record.status,
        "finalOutcome": record.final_outcome,
        "stateTransitions": record.state_transitions,
        "attempts": record.attempts,
        "evidencePointers": record.evidence_pointers,
        "escrowContractRefs": record.escrow_contract_refs,
        "sovereignStackRefs": record.sovereign_stack_refs,
        "failureCode": record.failure_code,
        "failureStage": record.failure_stage,
        "failureRetriable": record.failure_retriable,
        "lastKnownBankReference": record.last_known_bank_reference,
    }


def build_exception_report(records: Sequence[PaymentRecord]) -> Mapping[str, object]:
    return {
        "exceptions": [
            {
                "paymentId": record.payment_id,
                "failureCode": record.failure_code,
                "failureStage": record.failure_stage,
                "retriable": record.failure_retriable,
                "remediation": remediation_for(
                    record.failure_stage, record.failure_code
                ),
            }
            for record in records
            if record.status.startswith("FAILED")
        ]
    }


def remediation_for(stage: str, code: str) -> str:
    if code == "BLOCKED: OUT OF POLICY":
        return "Route through normal treasury controls, then whitelist in the run envelope."
    if stage == "ESCROW_REGISTRY":
        return "Validate KoreChain registry allowlist and contract binding for this payment."
    if stage == "ESCROW_GATE":
        return (
            "Confirm KoreChain layer completion and Master Escrow Controller signature."
        )
    if stage == "VALIDATED":
        return (
            "Correct schedule/vault/policy mapping and rerun only the failed payment."
        )
    return "Review evidence pointers and retry only if classified transient by policy."


def human_summary(
    envelope: EmergencyExecutionEnvelope, records: Sequence[PaymentRecord], status: str
) -> str:
    failed = sum(1 for record in records if record.status.startswith("FAILED"))
    done = sum(1 for record in records if record.status == "DONE")
    duplicates = sum(1 for record in records if record.status == "DUPLICATE_SKIPPED")
    return (
        f"Emergency Payroll Run {envelope.envelope_id}\n"
        f"Status: {status}\n"
        f"Done: {done}\n"
        f"Duplicates skipped: {duplicates}\n"
        f"Failed: {failed}\n"
    )


def json_safe(value: object) -> object:
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, Mapping):
        return {str(key): json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [json_safe(item) for item in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    if isinstance(value, PaymentRecord):
        return payment_record_dict(value)
    if isinstance(value, SchedulePayment):
        return payment_to_dict(value)
    if isinstance(value, EmergencyExecutionEnvelope):
        return envelope_to_dict(value)
    if isinstance(value, ApprovalAuthorityRefs):
        return approval_authorities_to_dict(value)
    if isinstance(value, SovereignStackRequirements):
        return sovereign_stack_to_dict(value)
    return str(value)


def new_envelope_template(
    policy_version: str, code_version: str
) -> Mapping[str, object]:
    now = datetime.now(timezone.utc).isoformat()
    return {
        "envelopeId": str(uuid.uuid4()),
        "reasonCode": "EMERGENCY_PAYROLL_RUN",
        "createdAtUtc": now,
        "requestedValueDate": "T+0",
        "runMode": "ISOLATED",
        "allowedRails": ["SWIFT_MX", "SAMOS_RTGS"],
        "payrollFundingAccountRef": "REPLACE_WITH_NON_SENSITIVE_REF",
        "whitelistedNonPayrollPayments": [],
        "humanGates": {
            "INIT_APPROVAL": {
                "approverUserId": "Zaheer Sheikh CFO",
                "approvalTimeUtc": "",
                "method": "MFA",
                "signatureRef": "",
                "role": "CFO",
                "approvalStatement": "APPROVED FOR EMERGENCY PAYROLL RELEASE",
            },
            "FINAL_RELEASE": {
                "approverUserId": "Bryan Maiden CEO",
                "approvalTimeUtc": "",
                "method": "MFA",
                "signatureRef": "",
                "role": "CEO",
                "approvalStatement": "APPROVED FOR EMERGENCY PAYROLL RELEASE",
            },
            "PROCESS_ACK": {
                "approverUserId": "The Operator Ops",
                "approvalTimeUtc": "",
                "method": "MFA",
                "signatureRef": "",
                "role": "OPS",
            },
        },
        "approvalAuthorities": approval_authorities_to_dict(
            ApprovalAuthorityRefs.full_default()
        ),
        "sovereignStack": sovereign_stack_to_dict(
            SovereignStackRequirements.full_default()
        ),
        "integrity": {
            "inputHash": "",
            "codeVersion": code_version,
            "policyVersion": policy_version,
            "signingKeyRef": "KMS_OR_KEYVAULT_REF_ONLY",
        },
        "constraints": {
            "boundedConcurrency": 25,
            "maxRetryAttemptsPerPayment": 2,
            "noSilentRetryOnNack": True,
            "perPaymentIdempotencyRequired": True,
        },
    }

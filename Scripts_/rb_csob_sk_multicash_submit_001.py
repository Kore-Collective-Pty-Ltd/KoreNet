#!/usr/bin/env python3
"""RB-CSOB-SK-MULTICASH-SUBMIT-001 — ČSOB SK (CEKOSKBX) MultiCash pain.001 submit.

Spec: config/runbooks/RB-CSOB-SK-MULTICASH-SUBMIT-001.yaml
Confirmation: CONFIRM RUNBOOK EXECUTION: RB-CSOB-SK-MULTICASH-SUBMIT-001

What this script does, and only this:

  1. Re-checks every spec precondition fail-closed (route authority, transmission
     enable, defined confirmation path, statement-evidenced funds, debtor
     mandate, independently-verified beneficiary, UETR uniqueness).
  2. Builds the deterministic pain.001.001.09 file via
     korenet_infrastructure.banking_rails.csob_sk_connector and verifies the
     instruction fingerprint and file SHA-256 against the approval-bound
     parameters — a mismatch means the approval covers a different instruction.
  3. On explicit execute, uploads the file to the intermediated MultiCash SFTP
     outbound directory over a host-key-pinned session (paramiko via
     csob_sk_collector.open_pinned_sftp) and records a transport receipt.

What this script NEVER does:

  - It never claims bank acceptance. A transport receipt proves a file reached
    the route operator's outbound directory; acceptance exists only when a
    bank-issued pain.002 (or a warranted confirmation from the route operator,
    per the recorded confirmation path) says so.
  - It never re-sends. A UETR already present in the submission register is
    refused; an ambiguous upload outcome is recorded UNKNOWN and is terminal
    (zeroAutomaticRetries / unknownOutcomeIsTerminal per spec).
  - It never fabricates evidence. Every precondition artifact must exist as a
    real file or recorded reference; absence is a gate failure, not a warning.

Parameters arrive via KORENET_RUNBOOK_PARAMETERS (JSON) — the runbook-executor
sets it for env-dispatched scripts; --params-json / --params-file are accepted
for direct invocation. Required per spec:
  uetr, koreId, amount, currency(EUR), creditorIban, creditorName, debtorIban,
  instructionFingerprint, statementEvidenceSha256, beneficiaryVerificationRef,
  executionIntentObject. Optional: remittanceInformation, execute.

Evidence/precondition env (Key Vault / CSI injected, never inline):
  CSOB_SK_H2H_ENABLED=1                      transmission gate (execute only)
  CSOB_SK_SFTP_{HOST,PORT,USERNAME,HOST_KEY_SHA256,OUTBOUND_DIR,INBOUND_DIR,
    PRIVATE_KEY|PASSWORD, ORIGINATOR_IBAN, ORIGINATOR_NAME}   connector config
  CSOB_SK_SUBMISSION_ROUTE_MANDATE_PATH      file: intermediated-route mandate
                                             / agency appointment evidence
  CSOB_SK_CONFIRMATION_PATH_REF              recorded pain.002/camt.053 or
                                             operator-warrant confirmation path
  CSOB_SK_STATEMENT_EVIDENCE_PATH            file: collected camt.053/statement
                                             export whose SHA-256 must equal
                                             parameters.statementEvidenceSha256
  CSOB_SK_DEBTOR_MANDATE_REF                 recorded debtor debit mandate ref
  CSOB_SK_DEBTOR_MANDATE_PATH                optional file backing that ref
  CSOB_SK_BENEFICIARY_VERIFICATION_PATH      file: independent beneficiary
                                             verification (NOT the instruction
                                             channel)
  RUNBOOK_DISABLE_CSOB_SK_MULTICASH_SUBMIT   kill switch (truthy = refuse)

Exit codes: 0 = gates passed (dry-run prepared, or file delivered to route),
2 = gate refused / configuration incomplete (nothing transmitted),
3 = upload attempted but outcome UNKNOWN — do NOT retry, reconcile via the
recorded confirmation path.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import types
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

RUNBOOK_ID = "RB-CSOB-SK-MULTICASH-SUBMIT-001"
CONFIRMATION_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
DISABLE_ENV = "RUNBOOK_DISABLE_CSOB_SK_MULTICASH_SUBMIT"

EVIDENCE_DIR = (
    REPO_ROOT / "deployments" / "sovereign_evidence" / "csob_sk_multicash_submit"
)
SUBMISSION_REGISTER = EVIDENCE_DIR / "submissions.jsonl"

REQUIRED_PARAMS = [
    "uetr",
    "koreId",
    "amount",
    "currency",
    "creditorIban",
    "creditorName",
    "debtorIban",
    "instructionFingerprint",
    "statementEvidenceSha256",
    "beneficiaryVerificationRef",
    "executionIntentObject",
]
TRUTHY = {"1", "true", "yes", "on", "enabled"}
_HEX64 = set("0123456789abcdefABCDEF")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def fail(msg: str) -> None:
    print(f"FAIL-GATE: {msg}", file=sys.stderr)
    sys.exit(2)


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _is_hex64(value: Any) -> bool:
    return isinstance(value, str) and len(value) == 64 and set(value) <= _HEX64


def _env_file(env_name: str, label: str) -> Dict[str, Any]:
    """Require a real evidence artifact file. Missing = fail closed."""
    raw = os.environ.get(env_name, "").strip()
    if not raw:
        fail(f"{label} evidence required — set {env_name} to the artifact path")
    path = Path(raw)
    if not path.is_file():
        fail(f"{label} evidence path does not exist: {raw}")
    digest = _sha256_file(path)
    return {"path": str(path), "sha256": digest, "present": True}


# --- connector import -------------------------------------------------------
# The banking_rails package __init__ eagerly imports every connector (some need
# deps absent from the executor image — same reason rb_gab_cyrus_zar_4000000_001
# path-loads its client). Stub parent packages with __path__ so the submodule
# files load directly without executing the package __init__.
def _load_rails() -> None:
    infra = types.ModuleType("korenet_infrastructure")
    infra.__path__ = [str(REPO_ROOT / "korenet_infrastructure")]
    rails = types.ModuleType("korenet_infrastructure.banking_rails")
    rails.__path__ = [str(REPO_ROOT / "korenet_infrastructure" / "banking_rails")]
    sys.modules.setdefault("korenet_infrastructure", infra)
    sys.modules["korenet_infrastructure.banking_rails"] = rails


_load_rails()

from korenet_infrastructure.banking_rails.base import (  # noqa: E402
    BankingRailType,
    PaymentRequest,
)
from korenet_infrastructure.banking_rails.csob_sk_connector import (  # noqa: E402
    CsobSkConnector,
    CsobSkConfigurationError,
    CsobSkUetrReuseError,
)


def _params(args: argparse.Namespace) -> Dict[str, Any]:
    raw = os.environ.get("KORENET_RUNBOOK_PARAMETERS", "").strip()
    if args.params_json:
        raw = args.params_json
    elif args.params_file:
        raw = Path(args.params_file).read_text(encoding="utf-8")
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        fail(f"parameters not JSON: {exc}")
    if not isinstance(parsed, dict):
        fail("parameters must be a JSON object")
    return parsed


def _correlation_id(args: argparse.Namespace, params: Dict[str, Any]) -> str:
    return (
        args.correlation_id
        or os.environ.get("KORENET_CORRELATION_ID", "").strip()
        or str(params.get("correlationId") or "").strip()
        or f"CSOB-{uuid.uuid4().hex[:12].upper()}"
    )


def _register_lookup(uetr: str) -> Optional[Dict[str, Any]]:
    """UETR uniqueness register. Any prior record — success OR unknown — is
    terminal: a repeated UETR is refused rather than re-sent."""
    if not SUBMISSION_REGISTER.is_file():
        return None
    for line in SUBMISSION_REGISTER.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        if record.get("uetr") == uetr:
            return record
    return None


def _register_append(record: Dict[str, Any]) -> None:
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    with SUBMISSION_REGISTER.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, sort_keys=True) + "\n")


def _write_evidence(name: str, payload: Dict[str, Any]) -> Path:
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    path = EVIDENCE_DIR / f"{name}_{stamp}.json"
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
    return path


def _check_gates(params: Dict[str, Any]) -> Dict[str, Any]:
    """Evaluate every spec precondition. Any failure is terminal."""
    evidence: Dict[str, Any] = {"gates": {}, "timestampUtc": _now()}

    # Gate: kill switch + phrase + execution intent.
    if os.environ.get(DISABLE_ENV, "").strip().lower() in TRUTHY:
        fail(f"{DISABLE_ENV} is set — submission refused (kill switch)")
    evidence["gates"]["killSwitch"] = "CLEAR"

    intent = params.get("executionIntentObject")
    if not isinstance(intent, dict):
        fail("executionIntentObject required — no submission without a gate-issued intent")
    evidence["gates"]["executionIntent"] = {
        "requestedAction": intent.get("requestedAction"),
        "approvedBy": intent.get("approvedBy"),
    }

    missing = [k for k in REQUIRED_PARAMS if params.get(k) in (None, "")]
    if missing:
        fail(f"Missing required parameters: {', '.join(missing)}")

    if str(params["currency"]).strip().upper() != "EUR":
        fail("guards.currency is EUR — refusing non-EUR instruction")

    amount_raw = params["amount"]
    try:
        from decimal import Decimal, InvalidOperation

        amount = Decimal(str(amount_raw))
    except (InvalidOperation, ValueError):
        fail(f"amount {amount_raw!r} is not a number")
    if amount <= 0:
        fail("amount must be greater than zero")
    evidence["gates"]["amount"] = f"{amount:.2f} EUR"

    if not _is_hex64(params["instructionFingerprint"]):
        fail("instructionFingerprint must be a 64-char hex SHA-256")
    if not _is_hex64(params["statementEvidenceSha256"]):
        fail("statementEvidenceSha256 must be a 64-char hex SHA-256")

    # SUBMISSION_ROUTE_AUTHORISED — intermediated route must be evidenced by a
    # mandate/agency appointment artifact, not asserted in a parameter.
    route = _env_file(
        "CSOB_SK_SUBMISSION_ROUTE_MANDATE_PATH",
        "intermediated submission-route mandate",
    )
    evidence["gates"]["SUBMISSION_ROUTE_AUTHORISED"] = route

    # CONFIRMATION_PATH_DEFINED — we must know how we would learn the outcome.
    confirmation_ref = os.environ.get("CSOB_SK_CONFIRMATION_PATH_REF", "").strip()
    if not confirmation_ref:
        fail(
            "CONFIRMATION_PATH_DEFINED: set CSOB_SK_CONFIRMATION_PATH_REF to the "
            "agreed pain.002/camt.053 or operator-warrant confirmation path"
        )
    evidence["gates"]["CONFIRMATION_PATH_DEFINED"] = {"ref": confirmation_ref}

    # FUNDS_EVIDENCED_BY_STATEMENT — a collected statement artifact whose hash
    # the approval bound. A vault balance is never acceptable evidence.
    statement_path = os.environ.get("CSOB_SK_STATEMENT_EVIDENCE_PATH", "").strip()
    if not statement_path:
        fail(
            "FUNDS_EVIDENCED_BY_STATEMENT: set CSOB_SK_STATEMENT_EVIDENCE_PATH "
            "to the collected statement export (settlement.inward_statements)"
        )
    sp = Path(statement_path)
    if not sp.is_file():
        fail(f"statement evidence path does not exist: {statement_path}")
    statement_sha = _sha256_file(sp)
    if statement_sha.lower() != str(params["statementEvidenceSha256"]).lower():
        fail(
            "statement evidence SHA-256 does not match the approval-bound "
            f"statementEvidenceSha256 (got {statement_sha[:16]}…)"
        )
    evidence["gates"]["FUNDS_EVIDENCED_BY_STATEMENT"] = {
        "path": str(sp),
        "sha256": statement_sha,
    }

    # DEBTOR_MANDATE_ON_FILE — holding the SFTP credential is not debit authority.
    debtor_ref = os.environ.get("CSOB_SK_DEBTOR_MANDATE_REF", "").strip()
    if not debtor_ref:
        fail(
            "DEBTOR_MANDATE_ON_FILE: set CSOB_SK_DEBTOR_MANDATE_REF to the "
            "recorded debit mandate for the debtor account"
        )
    debtor = {"ref": debtor_ref}
    debtor_path = os.environ.get("CSOB_SK_DEBTOR_MANDATE_PATH", "").strip()
    if debtor_path:
        dp = Path(debtor_path)
        if not dp.is_file():
            fail(f"debtor mandate path does not exist: {debtor_path}")
        debtor["evidence"] = {"path": str(dp), "sha256": _sha256_file(dp)}
    evidence["gates"]["DEBTOR_MANDATE_ON_FILE"] = debtor

    # BENEFICIARY_INDEPENDENTLY_VERIFIED — never the channel that supplied the
    # instruction.
    beneficiary_ref = str(params["beneficiaryVerificationRef"]).strip()
    if not beneficiary_ref:
        fail("beneficiaryVerificationRef required")
    bene = _env_file(
        "CSOB_SK_BENEFICIARY_VERIFICATION_PATH",
        "independent beneficiary verification",
    )
    bene["ref"] = beneficiary_ref
    evidence["gates"]["BENEFICIARY_INDEPENDENTLY_VERIFIED"] = bene

    # UETR_NOT_PREVIOUSLY_SUBMITTED.
    prior = _register_lookup(str(params["uetr"]))
    if prior is not None:
        fail(
            f"UETR {params['uetr']} already appears in the submission register "
            f"(status={prior.get('status')}) — refused rather than re-sent"
        )
    evidence["gates"]["UETR_NOT_PREVIOUSLY_SUBMITTED"] = "CLEAR"

    return evidence


def main() -> int:
    parser = argparse.ArgumentParser(description=RUNBOOK_ID)
    parser.add_argument("--correlation-id", default=None)
    parser.add_argument("--confirmation-phrase", default=None)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--params-json", default=None)
    parser.add_argument("--params-file", default=None)
    args = parser.parse_args()

    params = _params(args)
    correlation_id = _correlation_id(args, params)
    phrase = (
        args.confirmation_phrase
        or os.environ.get("KORENET_CONFIRMATION_PHRASE", "")
        or str(params.get("confirmationPhrase") or "")
    ).strip()

    print("=" * 70)
    print(f" RUNBOOK: {RUNBOOK_ID}")
    print(f" correlationId={correlation_id}")
    print(f" spec=config/runbooks/RB-CSOB-SK-MULTICASH-SUBMIT-001.yaml")
    print("=" * 70)

    if phrase != CONFIRMATION_PHRASE:
        fail(f"Confirmation phrase required: {CONFIRMATION_PHRASE}")
    print("  OK confirmation phrase")

    evidence = _check_gates(params)
    print("  OK all spec preconditions evidenced (fail-closed gates passed)")

    # Build the deterministic pain.001 file. The connector validates config,
    # beneficiary IBAN/BIC and amount precision; fingerprint binds the approval.
    rail_type = BankingRailType.SEPA_SCT
    connector = CsobSkConnector(rail_type=rail_type)
    request = PaymentRequest(
        kore_id=str(params["koreId"]),
        uetr=str(params["uetr"]),
        sender_name=os.environ.get("CSOB_SK_ORIGINATOR_NAME", ""),
        beneficiary_name=str(params["creditorName"]),
        beneficiary_account=str(params["creditorIban"]).replace(" ", "").upper(),
        beneficiary_bic="",
        amount=float(params["amount"]),
        currency="EUR",
        payment_reference=str(params.get("remittanceInformation") or params["koreId"])[:35],
        remittance_info=str(params.get("remittanceInformation") or "")[:140],
        rail_type=rail_type,
    )
    try:
        prepared = connector.build_payment_file(request)
    except (CsobSkConfigurationError, CsobSkUetrReuseError) as exc:
        fail(f"payment file build refused: {exc}")

    if prepared.instruction_fingerprint.lower() != str(
        params["instructionFingerprint"]
    ).lower():
        fail(
            "computed instruction fingerprint does not match the "
            "approval-bound instructionFingerprint — the approval covers a "
            "different instruction; refusing"
        )

    prepared_info = prepared.to_dict()
    evidence["preparedFile"] = prepared_info
    print(f"  OK pain.001 prepared: {prepared.file_name} sha256={prepared.content_sha256[:16]}…")

    # Owner directive live posture: execute only on explicit execute=true /
    # --execute, and never when --dry-run is passed.
    execute = (params.get("execute") is True or args.execute) and not args.dry_run
    dry_run = not execute

    base_result = {
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "uetr": prepared.uetr,
        "preparedFileSha256": prepared.content_sha256,
        "instructionFingerprint": prepared.instruction_fingerprint,
        "remotePath": prepared.remote_path,
        "channel": prepared.channel,
        "bic": "CEKOSKBX",
    }

    if dry_run:
        verdict = {
            **base_result,
            "executionStatus": "NOT_EXECUTED",
            "instructionStatus": "PREPARED_ONLY",
            "transmittedToRoute": False,
            "bankInstructionSent": False,
            "bankAcceptance": "NOT_EVIDENCED — requires pain.002 via recorded confirmation path",
            "dryRun": True,
            "timestampUtc": _now(),
        }
        path = _write_evidence("csob_multicash_dry_run", {**evidence, **verdict})
        print("  [DRY] file prepared, NOT transmitted (execute not requested)")
        print(f"  evidence: {path}")
        print(json.dumps(verdict, indent=2, sort_keys=True))
        return 0

    # --- execute: transmission gates ---------------------------------------
    if os.environ.get("CSOB_SK_H2H_ENABLED", "").strip().lower() not in TRUTHY:
        fail("TRANSMISSION_ENABLED: CSOB_SK_H2H_ENABLED must be explicitly set")
    try:
        connector.config.validate()
    except CsobSkConfigurationError as exc:
        fail(f"CSOB SK MultiCash configuration incomplete: {exc}")
    if not connector.transmission_enabled:
        fail("TRANSMISSION_ENABLED: config reports transmission disabled")

    from korenet_infrastructure.banking_rails.csob_sk_collector import (  # noqa: E402
        open_pinned_sftp,
    )

    # W7-SCRIPTS-SWEEP: durable idempotency on the MultiCash pain.001
    # transmission. Claim on the stable UETR + deterministic file hash
    # BEFORE the SFTP upload; fail closed on indeterminate, skip on
    # duplicate. The remote no-overwrite check remains as second layer.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    try:
        from payment_idempotency import PaymentGuard, record_script_decision
    except ImportError:  # pragma: no cover - shared module absent
        PaymentGuard = None
        record_script_decision = None
        _csob_guard = None
    else:
        _csob_guard = PaymentGuard()

    _csob_pid = (
        f"CSOB-MULTICASH:{prepared.uetr}:{prepared.content_sha256[:16]}")
    _csob_instruction = {
        "remotePath": prepared.remote_path,
        "contentSha256": prepared.content_sha256,
        "uetr": prepared.uetr,
    }
    if _csob_guard is not None:
        try:
            _csob_claim = _csob_guard.claim(
                _csob_pid, _csob_instruction, channel="csob-multicash-sftp")
        except Exception as exc:
            fail(f"IDEMPOTENCY_GUARD {type(exc).__name__}: {exc}")
        if _csob_claim.status == "duplicate":
            dedupe_verdict = {
                **base_result,
                "executionStatus": "NOT_EXECUTED",
                "instructionStatus": "ALREADY_TRANSMITTED",
                "transmittedToRoute": False,
                "bankInstructionSent": False,
                "bankAcceptance": "NOT_EVIDENCED",
                "dedupe": "already_acknowledged",
                "canonicalEvidenceClass": None,
                "truthNote": "identical pain.001 already transmitted on a "
                             "prior run — not resubmitted",
                "timestampUtc": _now(),
            }
            path = _write_evidence("csob_multicash_dedupe",
                                   {**evidence, **dedupe_verdict})
            print("  [DEDUPE] identical pain.001 already transmitted — skipped")
            print(f"  evidence: {path}")
            return 0
        if _csob_claim.status == "indeterminate":
            fail("IDEMPOTENCY_GUARD IndeterminateSubmission: prior upload "
                 "outcome unknown — reconcile, never auto-resubmit")

    transport_receipt: Dict[str, Any] = {}
    try:
        sftp, transport = open_pinned_sftp(connector.config)
        try:
            remote_dir = str(prepared.remote_path).rsplit("/", 1)[0]
            # Never overwrite: a name collision means a prior submission exists.
            try:
                existing = sftp.listdir(remote_dir)
            except Exception:
                existing = []
            if prepared.file_name in existing:
                raise RuntimeError(
                    f"remote file {prepared.file_name} already exists in "
                    f"{remote_dir} — refusing overwrite (zeroAutomaticRetries)"
                )
            with sftp.open(prepared.remote_path, "wb") as handle:
                handle.write(prepared.content.encode("utf-8"))
            stat = sftp.stat(prepared.remote_path)
            if int(getattr(stat, "st_size", 0) or 0) != len(prepared.content.encode("utf-8")):
                raise RuntimeError(
                    f"remote size mismatch after upload: expected "
                    f"{len(prepared.content)} bytes"
                )
            transport_receipt = {
                "remotePath": prepared.remote_path,
                "bytesWritten": len(prepared.content.encode("utf-8")),
                "verifiedRemoteSize": int(getattr(stat, "st_size", 0)),
                "transportReceiptId": (
                    "SFTP-" + hashlib.sha256(
                        f"{prepared.remote_path}:{prepared.content_sha256}:{_now()}".encode()
                    ).hexdigest()[:24]
                ),
                "uploadedAtUtc": _now(),
            }
        finally:
            try:
                sftp.close()
            finally:
                transport.close()
    except Exception as exc:  # noqa: BLE001 — upload ambiguity is UNKNOWN, never retried
        if _csob_guard is not None:
            try:
                _csob_guard.finish(_csob_pid, _csob_instruction,
                                   "indeterminate",
                                   detail=f"{type(exc).__name__}:{exc}")
            except Exception:
                pass
        unknown = {
            **base_result,
            "executionStatus": "UNKNOWN",
            "instructionStatus": "UNKNOWN",
            "transmittedToRoute": "UNKNOWN",
            "bankInstructionSent": False,
            "bankAcceptance": "NOT_EVIDENCED",
            "error": f"{type(exc).__name__}: {exc}",
            "failureHandling": "REPORT_UNKNOWN_DO_NOT_RESEND",
            "timestampUtc": _now(),
        }
        _register_append({**base_result, "status": "UNKNOWN", "at": _now(),
                          "error": str(exc)[:300]})
        path = _write_evidence("csob_multicash_upload_unknown", {**evidence, **unknown})
        print(f"  ! upload outcome UNKNOWN — recorded, DO NOT RESEND: {exc}", file=sys.stderr)
        print(f"  evidence: {path}")
        return 3

    verdict = {
        **base_result,
        **transport_receipt,
        "executionStatus": "SUBMITTED_TO_ROUTE",
        "instructionStatus": "DELIVERED_TO_INTERMEDIARY",
        "transmittedToRoute": True,
        "bankInstructionSent": False,
        "bankAcceptance": (
            "NOT_EVIDENCED — transport receipt proves delivery to the route "
            "operator's outbound directory only; acceptance requires a "
            "bank-issued pain.002 via the recorded confirmation path"
        ),
        "confirmationPathRef": os.environ.get("CSOB_SK_CONFIRMATION_PATH_REF", ""),
        "timestampUtc": _now(),
    }
    if _csob_guard is not None:
        try:
            _csob_guard.finish(
                _csob_pid, _csob_instruction, "acknowledged",
                detail=f"sftp:{transport_receipt.get('remotePath')}")
        except Exception:
            pass
        if record_script_decision is not None:
            record_script_decision(
                scope=f"{RUNBOOK}:{prepared.uetr}",
                decision="accept_for_purpose",
                rule_id="MULTICASH_TRANSMISSION",
                evidence_ref=(
                    f"sftp-receipt:{transport_receipt.get('transportReceiptId')}"),
                next_authorised_action=(
                    "await bank-issued pain.002/camt.053 via the recorded "
                    "confirmation path — SFTP delivery to the intermediary "
                    "is transport evidence only, not bank acceptance"),
                service=RUNBOOK,
            )
    _register_append({**base_result, **transport_receipt,
                      "status": "DELIVERED_TO_ROUTE", "at": _now()})
    path = _write_evidence("csob_multicash_submit", {**evidence, **verdict})
    print("  OK pain.001 delivered to intermediated MultiCash outbound directory")
    print("  NOTE: delivery is not bank acceptance — pending pain.002/camt.053")
    print(f"  evidence: {path}")
    print(json.dumps(verdict, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except CsobSkConfigurationError as exc:
        print(f"FAIL-GATE: CSOB SK configuration: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc

"""SAS RAW-file and SFTP submission runbook core.

Backs four runbooks:

- ``RB-SAS-RAW-FILE-PRODUCE-001``   build a deterministic fixed-width RAW file
- ``RB-SAS-SFTP-SUBMIT-001``        deliver that file to the SAS outbound dir
- ``RB-SAS-PROCESSING-RECEIPT-001`` read-only remote + acknowledgement check
- ``RB-SAS-SFTP-RECONCILE-001``     read-only register vs. remote reconciliation

Money-moving controls are deliberately not parameterisable: the confirmation
phrase, PNR preflight, kill switch, approval-bound fingerprint, durable
idempotency, host-key pin and no-overwrite rule all fail closed. An ambiguous
upload is recorded INDETERMINATE and never re-sent automatically.
"""

from __future__ import annotations

import base64
import fnmatch
import hashlib
import hmac
import json
import os
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_LAYOUT_PATH = REPO_ROOT / "config" / "sas" / "raw-file-layout.v1.json"

RUNBOOK_PRODUCE = "RB-SAS-RAW-FILE-PRODUCE-001"
RUNBOOK_SUBMIT = "RB-SAS-SFTP-SUBMIT-001"
RUNBOOK_RECEIPT = "RB-SAS-PROCESSING-RECEIPT-001"
RUNBOOK_RECONCILE = "RB-SAS-SFTP-RECONCILE-001"
SUBMIT_CONFIRMATION_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_SUBMIT}"
SUBMIT_KILL_SWITCH_ENV = "RUNBOOK_DISABLE_SAS_SFTP_SUBMIT"
IDEMPOTENCY_CHANNEL = "SAS_SFTP"

MAX_REMOTE_FILE_BYTES = 32 * 1024 * 1024
TRUTHY = {"1", "true", "yes", "on", "enabled"}
_SAFE_FILE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,200}$")
_PRINTABLE_ASCII = re.compile(r"^[\x20-\x7E]*$")
_HEX64 = re.compile(r"^[0-9a-fA-F]{64}$")

DETAIL_REQUIRED = (
    "txid",
    "debtorAccount",
    "beneficiaryAccount",
    "beneficiaryBranchCode",
    "beneficiaryName",
    "amount",
    "reference",
)
HEADER_REQUIRED = ("senderId", "batchReference", "valueDate")


class SasRunbookError(RuntimeError):
    """Base error for SAS runbook failures."""


class SasLayoutError(SasRunbookError):
    """The RAW layout is malformed or not provider-confirmed for live use."""


class SasInstructionError(SasRunbookError):
    """An instruction cannot be rendered exactly; nothing is rounded or cut."""


class SasConfigurationError(SasRunbookError):
    """Transport configuration is incomplete; fail closed."""


class SasHostKeyMismatch(SasRunbookError):
    """The SFTP server presented a key that is not the pinned one."""


class SasTransportError(SasRunbookError):
    """Transport failed before any byte was written to the remote."""


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_json(value: Any) -> str:
    """Same canonicalisation as the receipt dependency evaluator."""
    encoded = json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def is_sha256(value: Any) -> bool:
    return isinstance(value, str) and bool(_HEX64.match(value))


def mask_account(value: Any) -> str:
    text = str(value or "")
    if len(text) <= 4:
        return "*" * len(text)
    return "*" * (len(text) - 4) + text[-4:]


# --------------------------------------------------------------------------- #
# Layout
# --------------------------------------------------------------------------- #


def validate_layout(layout: Mapping[str, Any]) -> None:
    for key in ("layoutId", "version", "status", "encoding", "recordLength", "records"):
        if key not in layout:
            raise SasLayoutError(f"layout missing '{key}'")
    if layout["encoding"] != "ascii":
        raise SasLayoutError("only ascii encoding is supported")
    terminator = layout.get("lineTerminator")
    if terminator not in ("\r\n", "\n"):
        raise SasLayoutError("lineTerminator must be CRLF or LF")
    currency = layout.get("currency") or {}
    if not isinstance(currency.get("code"), str) or len(currency["code"]) != 3:
        raise SasLayoutError("currency.code must be an ISO 4217 code")
    exponent = currency.get("minorUnitExponent")
    if not isinstance(exponent, int) or not 0 <= exponent <= 4:
        raise SasLayoutError("currency.minorUnitExponent must be an int 0..4")
    record_length = layout["recordLength"]
    if not isinstance(record_length, int) or record_length <= 0:
        raise SasLayoutError("recordLength must be a positive int")
    for record_name in ("header", "detail", "trailer"):
        fields = (layout["records"] or {}).get(record_name)
        if not isinstance(fields, list) or not fields:
            raise SasLayoutError(f"records.{record_name} must be a non-empty list")
        total = 0
        for spec in fields:
            length = spec.get("length")
            if not isinstance(length, int) or length <= 0:
                raise SasLayoutError(f"{record_name}.{spec.get('name')}: bad length")
            if spec.get("type") not in ("A", "N"):
                raise SasLayoutError(f"{record_name}.{spec.get('name')}: type must be A or N")
            if ("value" in spec) == ("key" in spec):
                raise SasLayoutError(
                    f"{record_name}.{spec.get('name')}: exactly one of value/key required"
                )
            total += length
        if total != record_length:
            raise SasLayoutError(
                f"records.{record_name} widths sum to {total}, recordLength is {record_length}"
            )
    if "{batchReference}" not in str(layout.get("fileNamePattern", "")):
        raise SasLayoutError("fileNamePattern must include {batchReference}")


def load_layout(path: Path | str | None = None) -> Dict[str, Any]:
    layout_path = Path(path) if path else DEFAULT_LAYOUT_PATH
    try:
        layout = json.loads(layout_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SasLayoutError(f"cannot load layout {layout_path}: {exc}") from exc
    validate_layout(layout)
    return layout


def layout_is_confirmed(layout: Mapping[str, Any]) -> bool:
    return (
        layout.get("status") == "CONFIRMED"
        and layout.get("providerConfirmed") is True
        and isinstance(layout.get("providerConfirmationRef"), str)
        and bool(layout["providerConfirmationRef"].strip())
    )


# --------------------------------------------------------------------------- #
# RAW production
# --------------------------------------------------------------------------- #


def to_minor_units(amount: Any, exponent: int) -> int:
    """Exact conversion to minor units. Floats and excess precision are refused."""
    if isinstance(amount, (float, bool)):
        raise SasInstructionError("amount must be a decimal string, not a float")
    try:
        value = Decimal(str(amount).strip())
    except (InvalidOperation, ValueError) as exc:
        raise SasInstructionError(f"amount {amount!r} is not a decimal") from exc
    if not value.is_finite() or value <= 0:
        raise SasInstructionError("amount must be a finite value greater than zero")
    scaled = value.scaleb(exponent)
    if scaled != scaled.to_integral_value():
        raise SasInstructionError(
            f"amount {amount!r} has more than {exponent} decimal places; refusing to round"
        )
    return int(scaled)


def _normalise_value_date(value: Any) -> str:
    text = str(value or "").strip()
    for fmt in ("%Y-%m-%d", "%Y%m%d"):
        try:
            return datetime.strptime(text, fmt).date().strftime("%Y%m%d")
        except ValueError:
            continue
    raise SasInstructionError(f"valueDate {value!r} is not a valid date")


def _render_field(value: Any, spec: Mapping[str, Any], where: str) -> str:
    length = spec["length"]
    text = "" if value is None else str(value)
    if spec["type"] == "N":
        if not text.isdigit():
            raise SasInstructionError(f"{where}: numeric field got {text!r}")
        if len(text) > length:
            raise SasInstructionError(f"{where}: {len(text)} digits exceed width {length}")
        return text.rjust(length, "0")
    if not _PRINTABLE_ASCII.match(text):
        raise SasInstructionError(
            f"{where}: contains characters outside printable ASCII; not transliterated"
        )
    if len(text) > length:
        raise SasInstructionError(f"{where}: {len(text)} chars exceed width {length}; not truncated")
    return text.ljust(length, " ")


def _render_record(
    fields: Sequence[Mapping[str, Any]], context: Mapping[str, Any], record: str
) -> str:
    parts: List[str] = []
    for spec in fields:
        where = f"{record}.{spec['name']}"
        if "value" in spec:
            value = spec["value"]
        else:
            if spec["key"] not in context or context[spec["key"]] in (None, ""):
                raise SasInstructionError(f"{where}: missing value for '{spec['key']}'")
            value = context[spec["key"]]
        parts.append(_render_field(value, spec, where))
    return "".join(parts)


@dataclass(frozen=True)
class RawFile:
    file_name: str
    content: bytes
    sha256: str
    size: int
    manifest: Dict[str, Any]


def produce_raw_file(
    *,
    header: Mapping[str, Any],
    instructions: Sequence[Mapping[str, Any]],
    layout: Mapping[str, Any],
    correlation_id: str,
    live: bool,
) -> RawFile:
    """Render a byte-deterministic RAW file plus its evidence manifest."""
    validate_layout(layout)
    confirmed = layout_is_confirmed(layout)
    if live and not confirmed:
        raise SasLayoutError(
            "LAYOUT_NOT_PROVIDER_CONFIRMED: live RAW output requires a provider-confirmed "
            "layout (status=CONFIRMED, providerConfirmed=true, providerConfirmationRef)"
        )
    missing = [key for key in HEADER_REQUIRED if header.get(key) in (None, "")]
    if missing:
        raise SasInstructionError(f"header missing: {', '.join(missing)}")
    if not instructions:
        raise SasInstructionError("at least one instruction is required")

    currency = layout["currency"]["code"]
    exponent = layout["currency"]["minorUnitExponent"]
    if header.get("currency") not in (None, "", currency):
        raise SasInstructionError(f"header currency must be {currency}")
    value_date = _normalise_value_date(header["valueDate"])
    header_ctx = {
        "senderId": str(header["senderId"]).strip(),
        "batchReference": str(header["batchReference"]).strip(),
        "valueDate": value_date,
        "currency": currency,
    }

    seen: set[str] = set()
    details: List[Dict[str, Any]] = []
    for index, instruction in enumerate(instructions, start=1):
        absent = [key for key in DETAIL_REQUIRED if instruction.get(key) in (None, "")]
        if absent:
            raise SasInstructionError(f"instruction {index} missing: {', '.join(absent)}")
        if instruction.get("currency") not in (None, "", currency):
            raise SasInstructionError(f"instruction {index} currency must be {currency}")
        txid = str(instruction["txid"]).strip()
        if txid in seen:
            raise SasInstructionError(f"duplicate txid {txid!r} in batch")
        seen.add(txid)
        details.append(
            {
                "sequence": str(index),
                "txid": txid,
                "debtorAccount": str(instruction["debtorAccount"]).strip(),
                "beneficiaryAccount": str(instruction["beneficiaryAccount"]).strip(),
                "beneficiaryBranchCode": str(instruction["beneficiaryBranchCode"]).strip(),
                "beneficiaryName": str(instruction["beneficiaryName"]).strip(),
                "amountMinor": str(to_minor_units(instruction["amount"], exponent)),
                "reference": str(instruction["reference"]).strip(),
            }
        )

    control_sum = sum(int(d["amountMinor"]) for d in details)
    trailer_ctx = {"recordCount": str(len(details)), "controlSumMinor": str(control_sum)}
    records = layout["records"]
    lines = [_render_record(records["header"], header_ctx, "header")]
    lines += [_render_record(records["detail"], d, f"detail[{d['sequence']}]") for d in details]
    lines.append(_render_record(records["trailer"], trailer_ctx, "trailer"))
    for line in lines:
        if len(line) != layout["recordLength"]:
            raise SasInstructionError("rendered record length mismatch")
    terminator = layout["lineTerminator"]
    content = (terminator.join(lines) + terminator).encode("ascii")

    file_name = str(layout["fileNamePattern"]).format(**header_ctx)
    if not _SAFE_FILE_NAME.match(file_name):
        raise SasInstructionError(f"file name {file_name!r} contains unsafe characters")

    digest = sha256_bytes(content)
    fingerprint = sha256_json(
        {
            "layoutId": layout["layoutId"],
            "layoutVersion": layout["version"],
            "header": header_ctx,
            "details": details,
        }
    )
    manifest = {
        "runbookId": RUNBOOK_PRODUCE,
        "correlationId": correlation_id,
        "producedAtUtc": utc_now(),
        "layoutId": layout["layoutId"],
        "layoutVersion": layout["version"],
        "layoutStatus": layout.get("status"),
        "providerConfirmationRef": layout.get("providerConfirmationRef"),
        "synthetic": not (live and confirmed),
        "fileName": file_name,
        "sha256": digest,
        "size": len(content),
        "currency": currency,
        "valueDate": value_date,
        "batchReference": header_ctx["batchReference"],
        "recordCount": len(details),
        "controlSumMinor": control_sum,
        "instructionFingerprint": fingerprint,
        "transactions": [
            {
                "sequence": int(d["sequence"]),
                "txid": d["txid"],
                "amountMinor": int(d["amountMinor"]),
                "debtorAccountMasked": mask_account(d["debtorAccount"]),
                "beneficiaryAccountMasked": mask_account(d["beneficiaryAccount"]),
            }
            for d in details
        ],
        "txidFileCorrelation": {d["txid"]: digest for d in details},
    }
    return RawFile(file_name, content, digest, len(content), manifest)


# --------------------------------------------------------------------------- #
# Transport configuration and pinned SFTP
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class SasSftpConfig:
    host: str
    port: int
    username: str
    host_key_sha256: str
    outbound_dir: str
    inbound_dir: str
    ack_dir: str
    private_key_present: bool
    password_present: bool

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "SasSftpConfig":
        source = os.environ if env is None else env
        raw_port = (source.get("SAS_SFTP_PORT") or "22").strip()
        try:
            port = int(raw_port)
        except ValueError as exc:
            raise SasConfigurationError(f"SAS_SFTP_PORT {raw_port!r} is not an int") from exc
        inbound = (source.get("SAS_SFTP_INBOUND_DIR") or "").strip()
        return cls(
            host=(source.get("SAS_SFTP_HOST") or "").strip(),
            port=port,
            username=(source.get("SAS_SFTP_USERNAME") or "").strip(),
            host_key_sha256=(source.get("SAS_SFTP_HOST_KEY_SHA256") or "").strip(),
            outbound_dir=(source.get("SAS_SFTP_OUTBOUND_DIR") or "").strip(),
            inbound_dir=inbound,
            ack_dir=(source.get("SAS_SFTP_ACK_DIR") or inbound).strip(),
            private_key_present=bool((source.get("SAS_SFTP_PRIVATE_KEY") or "").strip()),
            password_present=bool((source.get("SAS_SFTP_PASSWORD") or "").strip()),
        )

    def missing(self, *, need_outbound: bool = True) -> List[str]:
        gaps = []
        if not self.host:
            gaps.append("SAS_SFTP_HOST")
        if not self.username:
            gaps.append("SAS_SFTP_USERNAME")
        if not normalise_pin(self.host_key_sha256):
            gaps.append("SAS_SFTP_HOST_KEY_SHA256")
        if need_outbound and not self.outbound_dir:
            gaps.append("SAS_SFTP_OUTBOUND_DIR")
        if not (self.private_key_present or self.password_present):
            gaps.append("SAS_SFTP_PRIVATE_KEY|SAS_SFTP_PASSWORD")
        if not 0 < self.port < 65536:
            gaps.append("SAS_SFTP_PORT")
        return gaps

    def validate(self, *, need_outbound: bool = True) -> None:
        gaps = self.missing(need_outbound=need_outbound)
        if gaps:
            raise SasConfigurationError(f"SAS SFTP configuration incomplete: {', '.join(gaps)}")

    def remote_path(self, directory: str, file_name: str) -> str:
        if not _SAFE_FILE_NAME.match(file_name):
            raise SasConfigurationError(f"unsafe remote file name {file_name!r}")
        return f"{directory.rstrip('/')}/{file_name}"


def normalise_pin(fingerprint: str) -> str:
    return re.sub(r"^SHA256:", "", (fingerprint or "").strip()).rstrip("=")


def host_key_fingerprint(key_bytes: bytes) -> str:
    return base64.b64encode(hashlib.sha256(key_bytes).digest()).decode().rstrip("=")


def verify_host_key(expected: str, presented_key_bytes: bytes) -> str:
    pin = normalise_pin(expected)
    if not pin:
        raise SasConfigurationError("SAS_SFTP_HOST_KEY_SHA256 is required; unpinned SSH refused")
    presented = host_key_fingerprint(presented_key_bytes)
    if not hmac.compare_digest(pin, presented):
        raise SasHostKeyMismatch(
            f"host key mismatch: pinned SHA256:{pin}, presented SHA256:{presented}"
        )
    return presented


def _load_private_key(paramiko: Any, text: str, passphrase: Optional[str]) -> Any:
    import io

    for key_class in (paramiko.Ed25519Key, paramiko.ECDSAKey, paramiko.RSAKey):
        try:
            return key_class.from_private_key(io.StringIO(text), passphrase)
        except paramiko.SSHException:
            continue
    raise SasConfigurationError("SAS_SFTP_PRIVATE_KEY is not a supported key type")


def open_pinned_sftp(config: SasSftpConfig, *, need_outbound: bool, timeout: int = 30):
    """Open a host-key-pinned, authenticated SFTP session. Never anonymous."""
    try:
        import paramiko
    except ImportError as exc:
        raise SasConfigurationError("paramiko is required for SAS SFTP") from exc
    config.validate(need_outbound=need_outbound)
    transport = paramiko.Transport((config.host, config.port))
    try:
        transport.start_client(timeout=timeout)
        verify_host_key(config.host_key_sha256, transport.get_remote_server_key().asbytes())
        private_key = os.environ.get("SAS_SFTP_PRIVATE_KEY", "")
        if private_key:
            key = _load_private_key(
                paramiko, private_key, os.environ.get("SAS_SFTP_PRIVATE_KEY_PASSPHRASE") or None
            )
            transport.auth_publickey(config.username, key)
        else:
            transport.auth_password(config.username, os.environ.get("SAS_SFTP_PASSWORD", ""))
        if not transport.is_authenticated():
            raise SasTransportError("SFTP authentication failed")
        return paramiko.SFTPClient.from_transport(transport), transport
    except Exception:
        transport.close()
        raise


# --------------------------------------------------------------------------- #
# Submit gates
# --------------------------------------------------------------------------- #


@dataclass
class GateReport:
    checks: Dict[str, Any] = field(default_factory=dict)
    failures: List[Dict[str, str]] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return not self.failures

    def ok(self, gate: str, detail: Any = "PASS") -> None:
        self.checks[gate] = detail

    def fail(self, gate: str, reason: str) -> None:
        self.checks[gate] = "FAIL"
        self.failures.append({"gate": gate, "reason": reason})

    def to_dict(self) -> Dict[str, Any]:
        return {"passed": self.passed, "checks": self.checks, "failures": self.failures}


def _evidence_file(env: Mapping[str, str], name: str) -> Optional[Dict[str, Any]]:
    raw = (env.get(name) or "").strip()
    if not raw:
        return None
    path = Path(raw)
    if not path.is_file():
        return None
    return {"path": str(path), "sha256": sha256_bytes(path.read_bytes())}


def evaluate_submit_gates(
    *,
    params: Mapping[str, Any],
    raw_content: bytes,
    manifest: Mapping[str, Any],
    layout: Mapping[str, Any],
    confirmation_phrase: str,
    pnr_result: Mapping[str, Any],
    env: Mapping[str, str] | None = None,
) -> GateReport:
    """Evaluate every submit precondition. All failures are collected and terminal."""
    source = os.environ if env is None else env
    report = GateReport()

    if (source.get(SUBMIT_KILL_SWITCH_ENV) or "").strip().lower() in TRUTHY:
        report.fail("KILL_SWITCH", f"{SUBMIT_KILL_SWITCH_ENV} is set")
    else:
        report.ok("KILL_SWITCH", "CLEAR")

    if confirmation_phrase != SUBMIT_CONFIRMATION_PHRASE:
        report.fail("CONFIRMATION_PHRASE", "exact confirmation phrase not supplied")
    else:
        report.ok("CONFIRMATION_PHRASE")

    if pnr_result.get("ok") is not True:
        report.fail("PNR_PREFLIGHT", str(pnr_result.get("reason") or "PNR not armed"))
    elif pnr_result.get("reason") == "preflight-explicitly-disabled":
        report.fail("PNR_PREFLIGHT", "PNR preflight disabled; refused for a money-moving runbook")
    else:
        report.ok("PNR_PREFLIGHT", {"state": pnr_result.get("state")})

    if (source.get("SAS_TRANSMISSION_ENABLED") or "").strip().lower() not in TRUTHY:
        report.fail("TRANSMISSION_ENABLED", "SAS_TRANSMISSION_ENABLED is not set")
    else:
        report.ok("TRANSMISSION_ENABLED")

    if not layout_is_confirmed(layout):
        report.fail("RAW_LAYOUT_PROVIDER_CONFIRMED", "layout is not provider-confirmed")
    else:
        report.ok("RAW_LAYOUT_PROVIDER_CONFIRMED", layout.get("providerConfirmationRef"))

    if manifest.get("synthetic") is not False:
        report.fail("MANIFEST_NOT_SYNTHETIC", "RAW manifest is synthetic/draft output")
    else:
        report.ok("MANIFEST_NOT_SYNTHETIC")

    actual_sha = sha256_bytes(raw_content)
    bound_sha = str(params.get("rawFileSha256") or "").lower()
    if not (actual_sha == str(manifest.get("sha256") or "").lower() == bound_sha):
        report.fail("ARTIFACT_INTEGRITY", "RAW file SHA-256 differs from manifest/approval")
    else:
        report.ok("ARTIFACT_INTEGRITY", actual_sha)

    fingerprint = manifest.get("instructionFingerprint")
    if not is_sha256(fingerprint) or params.get("instructionFingerprint") != fingerprint:
        report.fail("INSTRUCTION_FINGERPRINT", "approval fingerprint does not match manifest")
    else:
        report.ok("INSTRUCTION_FINGERPRINT", fingerprint)

    intent = params.get("executionIntentObject")
    if not isinstance(intent, Mapping):
        report.fail("APPROVAL_ENVELOPE", "executionIntentObject required")
    elif (
        intent.get("runbookId") != RUNBOOK_SUBMIT
        or intent.get("instructionFingerprint") != fingerprint
        or not str(intent.get("approvedBy") or "").strip()
    ):
        report.fail(
            "APPROVAL_ENVELOPE",
            "executionIntentObject must bind runbookId, instructionFingerprint and approvedBy",
        )
    else:
        report.ok("APPROVAL_ENVELOPE", {"approvedBy": intent.get("approvedBy")})

    statement = _evidence_file(source, "SAS_STATEMENT_EVIDENCE_PATH")
    bound_statement = str(params.get("statementEvidenceSha256") or "").lower()
    if statement is None:
        report.fail("FUNDS_EVIDENCED_BY_STATEMENT", "SAS_STATEMENT_EVIDENCE_PATH file required")
    elif statement["sha256"] != bound_statement:
        report.fail("FUNDS_EVIDENCED_BY_STATEMENT", "statement SHA-256 differs from approval")
    else:
        report.ok("FUNDS_EVIDENCED_BY_STATEMENT", statement)

    beneficiary = _evidence_file(source, "SAS_BENEFICIARY_VERIFICATION_PATH")
    if beneficiary is None or not str(params.get("beneficiaryVerificationRef") or "").strip():
        report.fail(
            "BENEFICIARY_INDEPENDENTLY_VERIFIED",
            "SAS_BENEFICIARY_VERIFICATION_PATH file and beneficiaryVerificationRef required",
        )
    else:
        report.ok("BENEFICIARY_INDEPENDENTLY_VERIFIED", beneficiary)

    mandate = _evidence_file(source, "SAS_PROVIDER_MANDATE_PATH")
    if mandate is None:
        report.fail("SAS_PROVIDER_MANDATE", "SAS_PROVIDER_MANDATE_PATH file required")
    else:
        report.ok("SAS_PROVIDER_MANDATE", mandate)

    if not (source.get("SAS_PUBKEY_REGISTRATION_REF") or "").strip():
        report.fail("SAS_PUBKEY_REGISTERED", "SAS_PUBKEY_REGISTRATION_REF required")
    else:
        report.ok("SAS_PUBKEY_REGISTERED", source.get("SAS_PUBKEY_REGISTRATION_REF"))

    try:
        config = SasSftpConfig.from_env(source)
        gaps = config.missing(need_outbound=True)
    except SasConfigurationError as exc:
        gaps = [str(exc)]
    if gaps:
        report.fail("SAS_ENDPOINT_CONFIGURED", f"missing: {', '.join(gaps)}")
    else:
        report.ok("SAS_ENDPOINT_CONFIGURED", {"hostKeyPinned": True})

    return report


# --------------------------------------------------------------------------- #
# Submission
# --------------------------------------------------------------------------- #


@dataclass
class SubmitResult:
    status: str
    remote_path: str
    detail: str = ""
    remote_size: Optional[int] = None
    remote_sha256: Optional[str] = None

    @property
    def terminal_unknown(self) -> bool:
        return self.status in ("UNKNOWN", "REMOTE_EXISTS")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "status": self.status,
            "remotePath": self.remote_path,
            "detail": self.detail,
            "remoteSize": self.remote_size,
            "remoteSha256": self.remote_sha256,
        }


def _is_missing_error(exc: BaseException) -> bool:
    return isinstance(exc, FileNotFoundError) or getattr(exc, "errno", None) == 2


def _read_remote(sftp: Any, remote_path: str) -> bytes:
    size = int(getattr(sftp.stat(remote_path), "st_size", 0) or 0)
    if size > MAX_REMOTE_FILE_BYTES:
        raise SasTransportError(f"{remote_path} exceeds {MAX_REMOTE_FILE_BYTES} bytes")
    with sftp.open(remote_path, "rb") as handle:
        content = handle.read()
    if size and len(content) != size:
        raise SasTransportError(f"{remote_path} short read")
    return content


def submit_raw_file(
    *,
    sftp: Any,
    config: SasSftpConfig,
    file_name: str,
    content: bytes,
    expected_sha256: str,
    guard: Any,
    payment_id: str,
    instruction: Mapping[str, Any],
) -> SubmitResult:
    """Upload once, never overwrite, never re-send on an ambiguous outcome."""
    if getattr(guard, "degraded", True):
        raise SasTransportError("durable idempotency store unavailable; submission refused")
    if sha256_bytes(content) != expected_sha256.lower():
        raise SasTransportError("RAW content does not match the approved SHA-256")
    remote_path = config.remote_path(config.outbound_dir, file_name)

    claim = guard.claim(payment_id, instruction, channel=IDEMPOTENCY_CHANNEL)
    if claim.status == "duplicate":
        return SubmitResult("DUPLICATE", remote_path, claim.detail or "already delivered")
    if claim.status == "indeterminate":
        return SubmitResult("UNKNOWN", remote_path, claim.detail or "prior outcome unknown")

    try:
        sftp.stat(remote_path)
    except Exception as exc:  # noqa: BLE001 - classified below
        if not _is_missing_error(exc):
            guard.finish(payment_id, instruction, "rejected", detail=f"pre-upload stat: {exc}")
            raise SasTransportError(f"cannot stat {remote_path}: {type(exc).__name__}") from exc
    else:
        guard.finish(
            payment_id,
            instruction,
            "indeterminate",
            detail="remote file already exists; reconcile before any action",
        )
        return SubmitResult(
            "REMOTE_EXISTS", remote_path, "remote file already present; overwrite refused"
        )

    try:
        with sftp.open(remote_path, "xb") as handle:
            handle.write(content)
    except Exception as exc:  # noqa: BLE001 - any failure here is ambiguous
        guard.finish(payment_id, instruction, "indeterminate", detail=f"upload: {exc}")
        return SubmitResult(
            "UNKNOWN", remote_path, f"upload outcome unknown ({type(exc).__name__}); do not resend"
        )

    guard.finish(payment_id, instruction, "acknowledged", detail="written to SAS outbound")
    try:
        remote = _read_remote(sftp, remote_path)
    except Exception as exc:  # noqa: BLE001 - verification only; delivery already recorded
        return SubmitResult(
            "DELIVERED_UNVERIFIED",
            remote_path,
            f"written; remote read-back unavailable ({type(exc).__name__})",
        )
    remote_sha = sha256_bytes(remote)
    if remote_sha != expected_sha256.lower() or len(remote) != len(content):
        return SubmitResult(
            "UNKNOWN",
            remote_path,
            "remote size/SHA-256 differs from the approved file; do not resend",
            len(remote),
            remote_sha,
        )
    return SubmitResult("DELIVERED", remote_path, "size and SHA-256 verified", len(remote), remote_sha)


# --------------------------------------------------------------------------- #
# Read-only verification and reconciliation
# --------------------------------------------------------------------------- #


def _ack_files(
    sftp: Any, config: SasSftpConfig, stem: str, patterns: Sequence[str]
) -> List[Dict[str, Any]]:
    if not config.ack_dir:
        return []
    found = []
    for name in sorted(sftp.listdir(config.ack_dir)):
        lowered = name.lower()
        if stem.lower() not in lowered:
            continue
        if not any(fnmatch.fnmatch(lowered, p.lower()) for p in patterns):
            continue
        path = config.remote_path(config.ack_dir, name)
        content = _read_remote(sftp, path)
        found.append({"name": name, "remotePath": path, "sha256": sha256_bytes(content), "size": len(content)})
    return found


def verify_processing(
    *,
    sftp: Any,
    config: SasSftpConfig,
    file_name: str,
    expected_sha256: str,
    layout: Mapping[str, Any],
) -> Dict[str, Any]:
    """Read-only. Remote presence/integrity plus acknowledgement evidence."""
    remote_path = config.remote_path(config.outbound_dir, file_name)
    outbound: Dict[str, Any] = {"remotePath": remote_path}
    try:
        content = _read_remote(sftp, remote_path)
        outbound.update(
            status="PRESENT",
            size=len(content),
            sha256=sha256_bytes(content),
            integrity="MATCH" if sha256_bytes(content) == expected_sha256.lower() else "MISMATCH",
        )
    except Exception as exc:  # noqa: BLE001 - absence is a reportable state
        outbound["status"] = "ABSENT" if _is_missing_error(exc) else "UNREADABLE"
        outbound["detail"] = type(exc).__name__

    ack = layout.get("acknowledgement") or {}
    stem = file_name.rsplit(".", 1)[0]
    acks = _ack_files(sftp, config, stem, ack.get("inboundPatterns") or [])
    stages: Dict[str, Optional[bool]] = {
        "SAS_RECEIVED": None,
        "SAS_VALIDATED": None,
        "SAS_PROCESSED": None,
    }
    status_map = ack.get("statusMap") or {}
    interpreted = ack.get("status") == "CONFIRMED" and bool(status_map)
    if interpreted:
        for stage in stages:
            stages[stage] = False
        for item in acks:
            for pattern, granted in status_map.items():
                if fnmatch.fnmatch(item["name"].lower(), str(pattern).lower()):
                    for stage in granted:
                        if stage in stages:
                            stages[stage] = True
    return {
        "runbookId": RUNBOOK_RECEIPT,
        "observedAtUtc": utc_now(),
        "fileName": file_name,
        "expectedSha256": expected_sha256.lower(),
        "outbound": outbound,
        "acknowledgements": acks,
        "acknowledgementInterpretation": "CONFIRMED_MAP" if interpreted else "UNINTERPRETED",
        "stages": stages,
    }


def reconcile_submissions(
    *,
    sftp: Any,
    config: SasSftpConfig,
    records: Sequence[Mapping[str, Any]],
    layout: Mapping[str, Any],
) -> Dict[str, Any]:
    """Read-only comparison of the local submission register with the remote."""
    rows = []
    for record in records:
        file_name = str(record.get("fileName") or "")
        sha = str(record.get("rawFileSha256") or "")
        if not file_name or not is_sha256(sha):
            rows.append({"record": record.get("batchReference"), "status": "MALFORMED_REGISTER_ENTRY"})
            continue
        result = verify_processing(
            sftp=sftp, config=config, file_name=file_name, expected_sha256=sha, layout=layout
        )
        local = record.get("status")
        if local in ("UNKNOWN", "REMOTE_EXISTS"):
            verdict = "NEEDS_MANUAL_RECONCILIATION"
        elif result["outbound"].get("integrity") == "MISMATCH":
            verdict = "REMOTE_MISMATCH"
        elif result["outbound"]["status"] == "PRESENT" or result["acknowledgements"]:
            verdict = "CONSISTENT"
        else:
            verdict = "NO_REMOTE_EVIDENCE"
        rows.append(
            {
                "batchReference": record.get("batchReference"),
                "fileName": file_name,
                "localStatus": local,
                "remote": result["outbound"],
                "acknowledgementCount": len(result["acknowledgements"]),
                "stages": result["stages"],
                "verdict": verdict,
            }
        )
    return {
        "runbookId": RUNBOOK_RECONCILE,
        "observedAtUtc": utc_now(),
        "entries": rows,
        "summary": {
            verdict: sum(1 for r in rows if r.get("verdict", r.get("status")) == verdict)
            for verdict in {r.get("verdict", r.get("status")) for r in rows}
        },
    }


def receipt_candidate(
    receipt_type: str,
    *,
    passed: bool,
    evidence: Mapping[str, Any],
    correlation_id: str,
    issuer: str,
    synthetic: bool,
) -> Dict[str, Any]:
    """Unsigned receipt candidate in the evaluator's shape. A signer must sign it."""
    body = dict(evidence)
    return {
        "receiptId": f"SAS-{receipt_type}-{sha256_json(body)[:16]}",
        "receiptType": receipt_type,
        "releaseClass": "777",
        "status": "PASS" if passed else "HOLD",
        "correlationId": correlation_id,
        "evidence": body,
        "evidenceDigest": sha256_json(body),
        "observedAt": utc_now(),
        "issuer": issuer,
        "synthetic": synthetic,
        "revoked": False,
        "runtimeMatch": False,
        "conflictFree": True,
        "signature": None,
    }


def default_pnr_preflight() -> Dict[str, Any]:
    from core.governance.armed_gate import pnr_preflight

    return pnr_preflight()


PnrPreflight = Callable[[], Mapping[str, Any]]


# --------------------------------------------------------------------------- #
# Shared CLI plumbing for the runbook scripts
# --------------------------------------------------------------------------- #

EXIT_OK = 0
EXIT_GATE_REFUSED = 2
EXIT_UNKNOWN = 3
EVIDENCE_ROOT = REPO_ROOT / "deployments" / "sovereign_evidence"
ERROR_TOPICS = {
    "payment": "korenet-payment-errors",
    "settlement": "korenet-settlement-errors",
    "infrastructure": "korenet-infrastructure-errors",
    "vault": "korenet-vault-errors",
}


def load_params(params_json: Optional[str], params_file: Optional[str]) -> Dict[str, Any]:
    """Executor env first, then --params-json, then --params-file."""
    raw = os.environ.get("KORENET_RUNBOOK_PARAMETERS") or params_json
    if not raw and params_file:
        raw = Path(params_file).read_text(encoding="utf-8")
    if not raw:
        return {}
    value = json.loads(raw)
    if not isinstance(value, dict):
        raise SasRunbookError("runbook parameters must be a JSON object")
    return value


def resolve_correlation_id(arg: Optional[str], params: Mapping[str, Any]) -> str:
    value = arg or os.environ.get("KORENET_CORRELATION_ID") or params.get("correlationId")
    text = str(value or "").strip()
    if not text:
        raise SasRunbookError("correlationId is required")
    return text


def emit_event(
    runbook_id: str,
    correlation_id: str,
    event_type: str,
    *,
    severity: str = "INFO",
    topic: Optional[str] = None,
    error_code: Optional[str] = None,
    payload: Optional[Mapping[str, Any]] = None,
    causation_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Structured JSON event on stdout; the runbook executor forwards it to the bus."""
    event: Dict[str, Any] = {
        "eventType": event_type,
        "runbookId": runbook_id,
        "source": f"runbook-{runbook_id.lower()}",
        "correlationId": correlation_id,
        "causationId": causation_id or correlation_id,
        "timestampUtc": utc_now(),
        "severity": severity,
        "payload": dict(payload or {}),
    }
    if topic:
        event["topic"] = topic
    if error_code:
        category = topic.split("-")[1] if topic and topic.count("-") >= 2 else "infrastructure"
        event["error"] = {"code": error_code, "category": category}
    print(json.dumps(event, sort_keys=True, default=str), flush=True)
    return event


def write_evidence(directory: Path, name: str, value: Any) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / name
    if isinstance(value, bytes):
        path.write_bytes(value)
    else:
        path.write_text(json.dumps(value, indent=2, sort_keys=True, default=str), encoding="utf-8")
    return path


def append_register(path: Path, record: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(dict(record), sort_keys=True, default=str) + "\n")


def read_register(path: Path) -> List[Dict[str, Any]]:
    if not path.is_file():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows

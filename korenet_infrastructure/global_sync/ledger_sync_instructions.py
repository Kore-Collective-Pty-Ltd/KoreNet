"""GlobalPI ledger-sync instruction wiring.

Registers owner-directed outbound payment flows as *pending* ledger-sync
instructions on the banking-rail event surface — the same surface
``bank_ledger_ingestion`` uses for bank-observed statements — so the
UETR-keyed ``GlobalLedgerSyncOrchestrator`` and downstream reconciliation
can track each instruction until real bank evidence confirms settlement.

Doctrine (non-negotiable):

    * Instructions are INSTRUCTIONS, never bank observations. Events are
      emitted as ``LedgerSyncInstructionRegistered`` with
      ``settlementState: PENDING`` — never ``BankCreditObserved`` /
      ``BankDebitObserved`` and never ``SETTLED``. The ledger learns that a
      payment was instructed; rails / UV / statement evidence decides when
      (or whether) it settles. An instruction that never settles stays
      PENDING and surfaces as reconciliation divergence.
    * Fail-closed manifest validation. A malformed manifest raises
      ``InstructionSyncError``; a malformed instruction is emitted as
      ``LedgerSyncInstructionBlocked`` (severity HIGH), never registered.
    * Idempotent. UETRs are uuid5-derived from the instruction id, so a
      re-run of the same manifest re-issues identical identities.
    * Account numbers are masked (last-4) in every emitted event and log —
      the canonical record points at the beneficiary file, not raw PII.
    * This module NEVER dispatches a payment and never mutates settlement
      state. Execution remains a separate gated-runbook concern.

Environment:
    Optional ``BANK_AGENT_INTAKE_URLS`` (shared with
    ``bank_ledger_ingestion``): when the *sender* BIC is mapped, each
    registered instruction is also forwarded to that intake with
    ``bankState: PDNG`` — pending, not BOOK — so the agent-side shadow
    ledger can pre-position reconciliation expectations without claiming
    a booking.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import re
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import yaml

from korenet_infrastructure.banking_rails.bank_ledger_ingestion import (
    BANKING_RAIL_EVENTS_TOPIC,
    BANK_AGENT_INTAKE_URLS,
    PublishFn,
    _forward_to_bank_agent,
    _resolve_bank_id,
)
from korenet_infrastructure.global_sync.global_ledger_sync_orchestrator import (
    STATUS_PENDING,
)

logger = logging.getLogger("korenet.global_sync.ledger_sync_instructions")

SCHEMA = "korenet.globalpi-ledger-sync-instructions/v1"
MANIFEST_ENV = "GLOBALPI_LEDGER_SYNC_MANIFEST"
DEFAULT_MANIFEST_PATH = (
    Path(__file__).resolve().parents[2]
    / "config"
    / "treasury"
    / "globalpi-ledger-sync-instructions.yaml"
)
# Both beneficiary stores are scanned: config/beneficiaries holds the
# onboarding/evidence records; config/accounts/beneficiaries holds the
# approved linked-account records (e.g. the EIB Khadija payout account).
BENEFICIARY_DIRS: Tuple[Path, ...] = (
    Path(__file__).resolve().parents[2] / "config" / "beneficiaries",
    Path(__file__).resolve().parents[2] / "config" / "accounts" / "beneficiaries",
)
# Kept for test/fixture compatibility — primary directory.
BENEFICIARY_DIR = BENEFICIARY_DIRS[0]

_EVENT_SOURCE = "globalpi-ledger-sync"
_EVENT_TYPE_REGISTERED = "LedgerSyncInstructionRegistered"
_EVENT_TYPE_BLOCKED = "LedgerSyncInstructionBlocked"

_INSTRUCTION_ID_RE = re.compile(r"^[A-Z0-9][A-Z0-9\-]{2,63}$")
_BIC_RE = re.compile(r"^[A-Z0-9]{8}([A-Z0-9]{3})?$")
_CURRENCY_RE = re.compile(r"^[A-Z]{3}$")
_CENTS = Decimal("0.01")


class InstructionSyncError(RuntimeError):
    """Fatal manifest/configuration error. Fail-closed."""


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _money(value: Any) -> Decimal:
    """Exact 2dp money, same contract as bank_ledger_ingestion._money."""
    if isinstance(value, float):
        raise InstructionSyncError(
            "monetary values must not be float; use a YAML string"
        )
    try:
        dec = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise InstructionSyncError(
            f"invalid monetary value: {value!r}"
        ) from exc
    quantised = dec.quantize(_CENTS, rounding=ROUND_HALF_UP)
    if quantised != dec:
        raise InstructionSyncError(
            f"monetary value {value!r} exceeds 2dp precision; refusing to truncate"
        )
    return quantised


def mask_account(account: str) -> str:
    """Last-4 masking — raw account numbers never cross the event boundary."""
    digits = "".join(ch for ch in str(account) if ch.isalnum())
    if not digits:
        return ""
    return f"****{digits[-4:]}"


def _instruction_uetr(instruction_id: str) -> str:
    """Deterministic per-instruction UETR — re-runs are idempotent."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"globalpi|{instruction_id}"))


@dataclass(frozen=True, slots=True)
class BeneficiaryRecord:
    """Normalised view over config/beneficiaries/*.yaml (both schemas)."""

    beneficiary_id: str
    legal_name: str
    path: Path
    trust_status: str
    screening_status: str
    risk_flags: Tuple[str, ...]
    accounts: Tuple[Mapping[str, Any], ...]

    def account_for(self, currency: str, key: Optional[str] = None) -> Optional[Mapping[str, Any]]:
        for account in self.accounts:
            if key and str(account.get("key")) != key:
                continue
            acct_ccy = str(account.get("currency") or "USD").upper()
            if acct_ccy == currency.upper() and account.get("accountNumber"):
                return account
        return None


def _normalise_beneficiary(payload: Mapping[str, Any], path: Path) -> Optional[BeneficiaryRecord]:
    """Normalise the three beneficiary-file schemas into one record.

    Schema A (config/beneficiaries onboarding files): ``beneficiary:`` block
        with beneficiaryId/legalName/trustStatus/screeningStatus + top-level
        ``accounts:`` list.
    Schema B (flat onboarding files, e.g. mlg-iolta): top-level
        ``beneficiaryId``/``legalName`` + ``accounts:`` list.
    Schema C (config/accounts/beneficiaries linked-account files): top-level
        ``beneficiaryId`` + singular ``account:`` object + ``accountHolder``
        and ``trustProfile`` blocks.
    """
    nested = payload.get("beneficiary")
    nested = nested if isinstance(nested, Mapping) else {}
    beneficiary_id = payload.get("beneficiaryId") or nested.get("beneficiaryId")
    if not beneficiary_id:
        return None

    accounts: List[Mapping[str, Any]] = []
    raw_accounts = payload.get("accounts")
    if isinstance(raw_accounts, list):
        accounts.extend(a for a in raw_accounts if isinstance(a, Mapping))
    singular = payload.get("account")
    if isinstance(singular, Mapping) and singular.get("accountNumber"):
        accounts.append(singular)

    holder = payload.get("accountHolder")
    holder = holder if isinstance(holder, Mapping) else {}
    trust_profile = payload.get("trustProfile")
    trust_profile = trust_profile if isinstance(trust_profile, Mapping) else {}

    risk_flags = payload.get("riskFlags")
    # Schema C carries a legal-name caveat on the holder record — surface it
    # as an open flag rather than dropping it.
    flags = tuple(
        str(f.get("id")) for f in risk_flags if isinstance(f, Mapping)
    ) if isinstance(risk_flags, list) else ()
    if holder.get("nameNote"):
        flags = flags + ("NAME_CONFIRMATION_NOTE",)

    trust_status = (
        nested.get("trustStatus")
        or payload.get("trustStatus")
        or ("TRUSTED" if trust_profile.get("trusted") else None)
        or "UNSPECIFIED"
    )
    screening_status = (
        nested.get("screeningStatus")
        or payload.get("screeningStatus")
        or holder.get("sanctionsScreening")
        or "UNSPECIFIED"
    )
    legal_name = (
        nested.get("legalName")
        or payload.get("legalName")
        or holder.get("fullName")
        or ""
    )
    return BeneficiaryRecord(
        beneficiary_id=str(beneficiary_id),
        legal_name=str(legal_name),
        path=path,
        trust_status=str(trust_status),
        screening_status=str(screening_status),
        risk_flags=flags,
        accounts=tuple(accounts),
    )


def _load_beneficiaries(
    directories: Tuple[Path, ...] = BENEFICIARY_DIRS,
) -> Dict[str, BeneficiaryRecord]:
    records: Dict[str, BeneficiaryRecord] = {}
    for directory in directories:
        if not directory.is_dir():
            continue
        for path in sorted(directory.glob("*.yaml")):
            try:
                payload = yaml.safe_load(path.read_text(encoding="utf-8"))
            except (OSError, yaml.YAMLError) as exc:
                logger.warning(
                    "beneficiary file unreadable, skipped | %s: %s", path.name, exc
                )
                continue
            if not isinstance(payload, Mapping):
                continue
            record = _normalise_beneficiary(payload, path)
            if record is not None:
                records[record.beneficiary_id] = record
    return records


@dataclass(frozen=True, slots=True)
class LedgerSyncInstruction:
    """One validated outbound instruction from the manifest."""

    instruction_id: str
    uetr: str
    beneficiary_ref: Optional[str]
    beneficiary_name: str
    beneficiary_bank: str
    beneficiary_bic: str
    amount: Decimal
    currency: str
    rail: str
    corridor: str
    purpose: str
    account_key: Optional[str]
    hold_reasons: Tuple[str, ...]
    beneficiary: Optional[BeneficiaryRecord]
    account: Optional[Mapping[str, Any]]

    @property
    def blocked(self) -> bool:
        return bool(self.blocked_reasons())

    def blocked_reasons(self) -> List[str]:
        reasons = list(self.hold_reasons)
        if self.beneficiary is None:
            if "BENEFICIARY_NOT_ONBOARDED" not in " ".join(reasons):
                reasons.append(
                    "BENEFICIARY_NOT_ONBOARDED — beneficiaryRef does not resolve "
                    "to config/beneficiaries"
                )
        elif self.account is None:
            reasons.append(
                "NO_BENEFICIARY_ACCOUNT — beneficiary record has no "
                f"{self.currency} account"
                + (f" for key {self.account_key!r}" if self.account_key else "")
            )
        return reasons


def _parse_instruction(raw: Any, index: int) -> LedgerSyncInstruction:
    """Structural validation — raises InstructionSyncError on bad shape."""
    if not isinstance(raw, Mapping):
        raise InstructionSyncError(f"instructions[{index}] must be an object")
    instruction_id = str(raw.get("instructionId") or "")
    if not _INSTRUCTION_ID_RE.match(instruction_id):
        raise InstructionSyncError(
            f"instructions[{index}].instructionId invalid: {instruction_id!r}"
        )
    currency = str(raw.get("currency") or "").upper()
    if not _CURRENCY_RE.match(currency):
        raise InstructionSyncError(
            f"{instruction_id}: currency must be ISO-4217 alpha-3"
        )
    amount = _money(raw.get("amount"))
    if amount <= Decimal("0"):
        raise InstructionSyncError(f"{instruction_id}: amount must be positive")
    bic = str(raw.get("beneficiaryBic") or "").upper()
    if bic and not _BIC_RE.match(bic):
        raise InstructionSyncError(f"{instruction_id}: invalid BIC {bic!r}")
    hold = raw.get("holdReasons") or []
    if not isinstance(hold, list):
        raise InstructionSyncError(f"{instruction_id}: holdReasons must be a list")
    return LedgerSyncInstruction(
        instruction_id=instruction_id,
        uetr=_instruction_uetr(instruction_id),
        beneficiary_ref=(
            str(raw["beneficiaryRef"]) if raw.get("beneficiaryRef") else None
        ),
        beneficiary_name=str(raw.get("beneficiaryName") or ""),
        beneficiary_bank=str(raw.get("beneficiaryBank") or ""),
        beneficiary_bic=bic,
        amount=amount,
        currency=currency,
        rail=str(raw.get("rail") or ""),
        corridor=str(raw.get("corridor") or ""),
        purpose=str(raw.get("purpose") or ""),
        account_key=(
            str(raw["beneficiaryAccountKey"])
            if raw.get("beneficiaryAccountKey")
            else None
        ),
        hold_reasons=tuple(str(r) for r in hold),
        beneficiary=None,
        account=None,
    )


@dataclass(frozen=True, slots=True)
class InstructionManifest:
    manifest_id: str
    source: str
    sender: Mapping[str, Any]
    instructions: Tuple[LedgerSyncInstruction, ...]


def load_manifest(
    path: Path,
    *,
    beneficiary_dirs: Tuple[Path, ...] = BENEFICIARY_DIRS,
) -> InstructionManifest:
    """Load + validate the instruction manifest. Fail-closed."""
    try:
        payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise InstructionSyncError(f"manifest unavailable: {exc}") from exc
    if not isinstance(payload, Mapping):
        raise InstructionSyncError("manifest must be a YAML object")
    if payload.get("schema") != SCHEMA:
        raise InstructionSyncError(
            f"manifest schema must be {SCHEMA!r}, got {payload.get('schema')!r}"
        )
    sender = payload.get("sender")
    if not isinstance(sender, Mapping) or not sender.get("treasuryId") or not sender.get("bic"):
        raise InstructionSyncError("manifest sender requires treasuryId and bic")
    raw_instructions = payload.get("instructions")
    if not isinstance(raw_instructions, list) or not raw_instructions:
        raise InstructionSyncError("manifest requires a non-empty instructions list")

    beneficiaries = _load_beneficiaries(beneficiary_dirs)
    instructions: List[LedgerSyncInstruction] = []
    seen: set[str] = set()
    for i, raw in enumerate(raw_instructions):
        instruction = _parse_instruction(raw, i)
        if instruction.instruction_id in seen:
            raise InstructionSyncError(
                f"duplicate instructionId: {instruction.instruction_id}"
            )
        seen.add(instruction.instruction_id)
        record = (
            beneficiaries.get(instruction.beneficiary_ref)
            if instruction.beneficiary_ref
            else None
        )
        account = (
            record.account_for(instruction.currency, instruction.account_key)
            if record is not None
            else None
        )
        instructions.append(
            LedgerSyncInstruction(
                instruction_id=instruction.instruction_id,
                uetr=instruction.uetr,
                beneficiary_ref=instruction.beneficiary_ref,
                beneficiary_name=instruction.beneficiary_name,
                beneficiary_bank=instruction.beneficiary_bank,
                beneficiary_bic=instruction.beneficiary_bic,
                amount=instruction.amount,
                currency=instruction.currency,
                rail=instruction.rail,
                corridor=instruction.corridor,
                purpose=instruction.purpose,
                account_key=instruction.account_key,
                hold_reasons=instruction.hold_reasons,
                beneficiary=record,
                account=account,
            )
        )
    return InstructionManifest(
        manifest_id=str(payload.get("manifestId") or ""),
        source=str(payload.get("source") or ""),
        sender=dict(sender),
        instructions=tuple(instructions),
    )


def _registered_event(
    manifest: InstructionManifest,
    instruction: LedgerSyncInstruction,
    correlation_id: str,
) -> Dict[str, Any]:
    beneficiary = instruction.beneficiary
    assert beneficiary is not None and instruction.account is not None
    return {
        "eventType": _EVENT_TYPE_REGISTERED,
        "correlationId": correlation_id,
        "causationId": correlation_id,
        "timestampUtc": _utcnow_iso(),
        "source": _EVENT_SOURCE,
        "severity": "LOW",
        "manifestId": manifest.manifest_id,
        "instructionId": instruction.instruction_id,
        "uetr": instruction.uetr,
        "instructionSource": manifest.source,
        # Tracking semantics: the ledger records INTENT. Settlement is only
        # ever claimed by rails / UV / bank-statement evidence downstream.
        "settlementState": STATUS_PENDING,
        "bankObserved": False,
        "movesMoney": False,
        "direction": "OUTBOUND",
        "amount": str(instruction.amount),
        "currency": instruction.currency,
        "rail": instruction.rail,
        "corridor": instruction.corridor,
        "purpose": instruction.purpose,
        "sender": {
            "treasuryId": manifest.sender.get("treasuryId"),
            "bank": manifest.sender.get("custodianBank"),
            "bic": manifest.sender.get("bic"),
            "accountRef": manifest.sender.get("accountRef"),
            "accountResolution": manifest.sender.get("accountResolution"),
        },
        "beneficiary": {
            "beneficiaryId": beneficiary.beneficiary_id,
            "legalName": beneficiary.legal_name,
            "bank": instruction.beneficiary_bank,
            "bic": instruction.beneficiary_bic,
            "accountMasked": mask_account(instruction.account.get("accountNumber")),
            "recordPath": str(beneficiary.path.name),
            "trustStatus": beneficiary.trust_status,
            "screeningStatus": beneficiary.screening_status,
            "riskFlagsOpen": list(beneficiary.risk_flags),
        },
    }


def _blocked_event(
    manifest: InstructionManifest,
    instruction: LedgerSyncInstruction,
    correlation_id: str,
) -> Dict[str, Any]:
    return {
        "eventType": _EVENT_TYPE_BLOCKED,
        "correlationId": correlation_id,
        "causationId": correlation_id,
        "timestampUtc": _utcnow_iso(),
        "source": _EVENT_SOURCE,
        "severity": "HIGH",
        "manifestId": manifest.manifest_id,
        "instructionId": instruction.instruction_id,
        "uetr": instruction.uetr,
        "amount": str(instruction.amount),
        "currency": instruction.currency,
        "beneficiaryName": instruction.beneficiary_name,
        "beneficiaryBank": instruction.beneficiary_bank,
        "beneficiaryBic": instruction.beneficiary_bic,
        "blockedReasons": instruction.blocked_reasons(),
    }


def _forward_instruction(
    manifest: InstructionManifest,
    instruction: LedgerSyncInstruction,
    correlation_id: str,
) -> bool:
    """Best-effort forward to the *sender* bank's agent intake as PDNG.

    Optional: only fires when BANK_AGENT_INTAKE_URLS maps the sender BIC.
    ``bankState: PDNG`` marks the entry pending — it pre-positions the
    agent-side shadow ledger for reconciliation without claiming a booking.
    Returns True when there was nothing to forward (unmapped) or the POST
    was accepted; False only on an actual refused/failed forward.
    """
    sender_bic = str(manifest.sender.get("bic") or "").upper()
    url = BANK_AGENT_INTAKE_URLS.get(sender_bic)
    if not url:
        return True
    assert instruction.account is not None and instruction.beneficiary is not None
    return _forward_to_bank_agent(
        url,
        {
            "direction": "DEBIT",
            "accountId": str(manifest.sender.get("accountRef") or ""),
            "amount": str(instruction.amount),
            "currency": instruction.currency,
            "bankTransactionId": instruction.instruction_id,
            "endToEndId": instruction.uetr,
            "uetr": instruction.uetr,
            "externalReference": manifest.manifest_id,
            "bankState": "PDNG",
            "bankBic": sender_bic,
            "bankId": _resolve_bank_id(sender_bic),
            "counterpartyBic": instruction.beneficiary_bic,
            "counterpartyRef": instruction.beneficiary.beneficiary_id,
            "instructionChannel": "GLOBALPI_LEDGER_SYNC",
            "eventTimestamp": _utcnow_iso(),
            "correlationId": str(
                uuid.uuid5(
                    uuid.NAMESPACE_URL,
                    f"globalpi|{instruction.instruction_id}|instruction",
                )
            ),
            "runCorrelationId": str(uuid.uuid5(uuid.NAMESPACE_URL, correlation_id)),
        },
        correlation_id,
    )


@dataclass(slots=True)
class SyncSummary:
    manifest_id: str
    correlation_id: str
    registered: int = 0
    blocked: int = 0
    published: int = 0
    publish_failed: int = 0
    forwarded: int = 0
    forward_failed: int = 0
    events: List[Dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "manifestId": self.manifest_id,
            "correlationId": self.correlation_id,
            "registered": self.registered,
            "blocked": self.blocked,
            "published": self.published,
            "publishFailed": self.publish_failed,
            "forwarded": self.forwarded,
            "forwardFailed": self.forward_failed,
        }


def sync_instructions(
    manifest_path: Path = DEFAULT_MANIFEST_PATH,
    *,
    publish: Optional[PublishFn] = None,
    beneficiary_dirs: Tuple[Path, ...] = BENEFICIARY_DIRS,
    correlation_id: Optional[str] = None,
    emit: bool = False,
) -> SyncSummary:
    """Register every resolvable instruction; emit events per EVENT LAW.

    ``emit=False`` (default) renders the events without publishing — the
    visible, auditable dry-run. ``emit=True`` publishes to
    ``banking-rail-events`` via the EventBus singleton (or the injected
    ``publish`` callable) and forwards to the sender's bank-agent intake
    when one is mapped. Publish failures are surfaced per instruction in
    the summary — never silently swallowed.
    """
    from korenet_infrastructure.banking_rails.bank_ledger_ingestion import (
        _default_publish,
    )

    manifest = load_manifest(manifest_path, beneficiary_dirs=beneficiary_dirs)
    correlation_id = correlation_id or str(uuid.uuid4())
    publish_fn = publish or _default_publish
    summary = SyncSummary(
        manifest_id=manifest.manifest_id, correlation_id=correlation_id
    )

    for instruction in manifest.instructions:
        blocked_reasons = instruction.blocked_reasons()
        event = (
            _blocked_event(manifest, instruction, correlation_id)
            if blocked_reasons
            else _registered_event(manifest, instruction, correlation_id)
        )
        summary.events.append(event)
        if blocked_reasons:
            summary.blocked += 1
            logger.warning(
                "ledger-sync instruction blocked | %s -> %s | %s",
                instruction.instruction_id,
                instruction.beneficiary_bank,
                "; ".join(blocked_reasons),
            )
        else:
            summary.registered += 1
            logger.info(
                "ledger-sync instruction registered | %s %s %s -> %s (%s) uetr=%s",
                instruction.instruction_id,
                instruction.amount,
                instruction.currency,
                instruction.beneficiary_name,
                instruction.beneficiary_bic,
                instruction.uetr,
            )
        if not emit:
            continue
        try:
            publish_fn(BANKING_RAIL_EVENTS_TOPIC, event)
            summary.published += 1
        except Exception as exc:  # noqa: BLE001 - fail-gated, surfaced in summary
            summary.publish_failed += 1
            logger.error(
                "ledger-sync event publish failed | %s: %s",
                instruction.instruction_id,
                exc,
            )
            continue
        if not blocked_reasons:
            if _forward_instruction(manifest, instruction, correlation_id):
                summary.forwarded += 1
            else:
                summary.forward_failed += 1
    return summary


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Register GlobalPI ledger-sync instructions (PENDING only, never settles)"
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=Path(
            # Env override wins over the repo default.
            os.environ.get(MANIFEST_ENV, str(DEFAULT_MANIFEST_PATH))
        ),
    )
    parser.add_argument(
        "--emit",
        action="store_true",
        help="publish events to banking-rail-events (default: dry-run print)",
    )
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
    summary = sync_instructions(args.manifest, emit=args.emit)
    print(json.dumps({
        **summary.to_dict(),
        "mode": "EMIT" if args.emit else "DRY_RUN",
        "events": summary.events,
    }, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

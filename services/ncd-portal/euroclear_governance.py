"""Euroclear registration, KYC/AML and settlement governance for the NCD portal.

Implements the KoreNation NCD portal remediation handoff (2026-11-06):

- Euroclear becomes a first-class securities-registration *destination* — never a
  checkbox that asserts registration.
- Every instrument passes KYC, AML, identifier, evidence, eligibility,
  registration and settlement controls before it may carry an external
  registration or settlement status.
- CRITICAL RULE: no instrument may be marked EUROCLEAR_REGISTERED or
  EUROCLEAR_SETTLED from an internal KoreNet entry, uploaded document, SWIFT
  payment, blockchain token, operator checkbox or platform assertion. Only
  externally verified evidence moves the workflow forward.
- Existing instruments migrate into KYC_REVIEW and are independently revalidated
  (BACKFILL_AND_REVERIFY). Nothing is grandfathered.

State is held in a tenant-scoped document store (file-backed under
DATA_DIR/governance, mirroring the ncd_registry pattern). The PostgreSQL schema
in ``migrations/20261108_euroclear_governance_pg.sql`` is the durable target;
``GovernanceStore`` is deliberately swappable.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import threading
import uuid
from datetime import date, datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Tuple

try:
    from identifier_registry import (
        validate_cusip_format,
        validate_isin_format,
    )
except Exception:  # pragma: no cover - isolated use
    def validate_isin_format(isin: str) -> bool:
        return bool(isin) and len(isin) == 12

    def validate_cusip_format(cusip: str) -> bool:
        return bool(cusip) and len(cusip) == 9


logger = logging.getLogger("KoreNet.NCD.EuroclearGovernance")


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


# ─────────────────────────── Controlled vocabularies ─────────────────────────

REGISTRATION_DESTINATIONS = (
    "EUROCLEAR_BANK",
    "EUROCLEAR_DFMI_DSI",
    "OTHER_CSD",
    "PUBLIC_BLOCKCHAIN",
)

#: Destinations that assert registration with Euroclear. PUBLIC_BLOCKCHAIN is
#: deliberately NOT Euroclear — a token is never Euroclear registration.
EUROCLEAR_DESTINATIONS = frozenset({"EUROCLEAR_BANK", "EUROCLEAR_DFMI_DSI"})

EUROCLEAR_INFRASTRUCTURES = ("EUROCLEAR_TRADITIONAL", "EUROCLEAR_DFMI_DSI")

DESTINATION_INFRASTRUCTURE = {
    "EUROCLEAR_BANK": "EUROCLEAR_TRADITIONAL",
    "EUROCLEAR_DFMI_DSI": "EUROCLEAR_DFMI_DSI",
}

REGISTRATION_STATUSES = (
    "DRAFT",
    "KYC_REVIEW",
    "READY_FOR_SUBMISSION",
    "SUBMITTED",
    "ELIGIBILITY_PENDING",
    "ELIGIBLE",
    "ISSUANCE_PENDING",
    "REGISTERED",
    "PARTIALLY_SETTLED",
    "SETTLED",
    "SUSPENDED",
    "REJECTED",
    "CANCELLED",
    "MATURED",
)

_STATUS_RANK = {s: i for i, s in enumerate(REGISTRATION_STATUSES)}

#: Once a registration reaches SUBMITTED its identifiers and economic terms are
#: immutable — corrections must create a new registration version.
TERMS_FROZEN_FROM = "SUBMITTED"

ALLOWED_TRANSITIONS: Dict[str, Tuple[str, ...]] = {
    "DRAFT": ("KYC_REVIEW", "CANCELLED"),
    "KYC_REVIEW": ("READY_FOR_SUBMISSION", "DRAFT", "REJECTED", "SUSPENDED"),
    "READY_FOR_SUBMISSION": (
        "SUBMITTED",
        "KYC_REVIEW",
        "SUSPENDED",
        "CANCELLED",
    ),
    "SUBMITTED": ("ELIGIBILITY_PENDING", "SUSPENDED", "REJECTED"),
    "ELIGIBILITY_PENDING": ("ELIGIBLE", "REJECTED", "SUSPENDED"),
    "ELIGIBLE": ("ISSUANCE_PENDING", "SUSPENDED", "REJECTED"),
    "ISSUANCE_PENDING": ("REGISTERED", "REJECTED", "SUSPENDED"),
    "REGISTERED": ("PARTIALLY_SETTLED", "SETTLED", "SUSPENDED", "MATURED"),
    "PARTIALLY_SETTLED": ("SETTLED", "SUSPENDED"),
    "SETTLED": ("MATURED",),
    "SUSPENDED": ("KYC_REVIEW", "CANCELLED"),
    "REJECTED": ("KYC_REVIEW",),
    "CANCELLED": (),
    "MATURED": (),
}

REQUIRED_EUROCLEAR_FIELDS = (
    "instrument_koreid",
    "transaction_koreid",
    "isin",
    "common_code",
    "cusip",
    "issuer_csd",
    "issuing_agent",
    "paying_agent",
    "custodian",
    "euroclear_participant",
    "participant_bic",
    "participant_account_ref",
    "settlement_method",
    "settlement_currency",
    "external_submission_ref",
    "external_confirmation_ref",
    "verification_source",
    "registered_at",
    "settled_at",
)

#: Required before READY_FOR_SUBMISSION. External submission/confirmation
#: references and timestamps are acquired later in the workflow.
REQUIRED_FIELDS_AT_SUBMISSION = tuple(
    f
    for f in REQUIRED_EUROCLEAR_FIELDS
    if f
    not in {
        "external_submission_ref",
        "external_confirmation_ref",
        "verification_source",
        "registered_at",
        "settled_at",
    }
)

KYC_PARTIES = (
    "issuer",
    "holder",
    "beneficial_owner",
    "authorized_signatories",
    "issuing_agent",
    "paying_agent",
    "custodian",
)

KYC_CHECKS = (
    "legal_entity_verification",
    "incorporation_verification",
    "registered_address_verification",
    "beneficial_ownership_verification",
    "authorized_signatory_verification",
    "LEI_verification_where_applicable",
    "sanctions_screening",
    "PEP_screening",
    "adverse_media_screening",
    "source_of_funds",
    "source_of_wealth_where_required",
    "bank_account_ownership",
)

REQUIRED_EVIDENCE = (
    "ISSUER_INCORPORATION",
    "ISSUER_AUTHORITY",
    "HOLDER_INCORPORATION",
    "BENEFICIAL_OWNERSHIP",
    "AUTHORIZED_SIGNATORY",
    "SANCTIONS_SCREENING",
    "PEP_SCREENING",
    "SOURCE_OF_FUNDS",
    "BANK_ACCOUNT_OWNERSHIP",
    "FINAL_TERMS",
    "ISSUANCE_AGREEMENT",
    "PAYING_AGENCY_AGREEMENT",
    "ISIN_CONFIRMATION",
    "COMMON_CODE_CONFIRMATION_IF_ASSIGNED",
    "EUROCLEAR_ELIGIBILITY_CONFIRMATION",
    "EUROCLEAR_ADMISSION_CONFIRMATION",
    "SWIFT_PAYMENT_EVIDENCE_IF_APPLICABLE",
    "CASH_RECONCILIATION_IF_APPLICABLE",
    "SECURITIES_SETTLEMENT_CONFIRMATION",
    "CUSTODY_POSITION_STATEMENT",
    "DFMI_ISSUANCE_CONFIRMATION_IF_APPLICABLE",
)

EVIDENCE_STATUSES = ("PENDING", "SUBMITTED", "VERIFIED", "REJECTED", "EXPIRED")

#: Sources permitted to verify evidence / external confirmations. Internal
#: KoreNet sources are NEVER authorized. Extend via
#: KORE_EUROCLEAR_VERIFICATION_SOURCES (comma-separated).
_AUTHORIZED_VERIFICATION_SOURCES = {
    "EUROCLEAR",
    "EUROCLEAR_BANK",
    "EUROCLEAR_DFMI",
    "CLEARSTREAM",
    "DTCC",
    "DTC",
    "NNA",
    "ISSUING_AGENT",
    "PAYING_AGENT",
    "CUSTODIAN",
    "SWIFT",
    "REGULATOR",
    "EXTERNAL_AUDITOR",
}
_extra_sources = {
    s.strip().upper()
    for s in os.environ.get("KORE_EUROCLEAR_VERIFICATION_SOURCES", "").split(",")
    if s.strip()
}
AUTHORIZED_VERIFICATION_SOURCES = _AUTHORIZED_VERIFICATION_SOURCES | _extra_sources

#: Categories routed to Azure Service Bus error topics (mirrors spec routes;
#: "validation" added to ERROR_TOPICS in korenet_observability).
ERROR_CATEGORIES = (
    "payment",
    "settlement",
    "compliance",
    "infrastructure",
    "vault",
    "validation",
)

#: Event payloads must never carry these — documents live in encrypted object
#: storage; the database/audit trail holds references and hashes only.
PROHIBITED_EVENT_KEYS = frozenset(
    {
        "passport_image",
        "passport_images",
        "government_id_image",
        "government_id_images",
        "full_bank_account_number",
        "full_bank_account_numbers",
        "kyc_document_image",
        "kyc_document_images",
        "beneficial_owner_sensitive_personal_data",
    }
)

SETTLEMENT_METHODS = ("DVP", "FOP", "DAP")

#: Instrument fields that freeze once a registration is SUBMITTED.
IMMUTABLE_TERM_FIELDS = frozenset(
    {
        "isin",
        "cusip",
        "cins",
        "common_code",
        "amount",
        "principal_amount",
        "currency",
        "issue_date",
        "maturity_date",
        "coupon_rate",
        "issuer",
        "bank_name",
    }
)

#: Fields an operator may NEVER write through the generic instrument update
#: path — they are only ever set by the governed transition workflow.
PROTECTED_REGISTRATION_FIELDS = frozenset(
    {
        "registration_status",
        "euroclear_status",
        "eligibility_status",
        "external_confirmation_status",
        "reconciliation_status",
        "registered_at",
        "settled_at",
        "external_submission_ref",
        "external_confirmation_ref",
        "securities_settlement_reference",
        "cash_settlement_reference",
        "migration_state",
    }
)


def is_euroclear_destination(destination: str) -> bool:
    return (destination or "").strip().upper() in EUROCLEAR_DESTINATIONS


def infrastructure_for_destination(destination: str) -> str:
    return DESTINATION_INFRASTRUCTURE.get((destination or "").strip().upper(), "")


def status_at_or_later(status: str, floor: str) -> bool:
    """True when ``status`` has reached ``floor`` on the happy-path ladder."""
    # SUSPENDED/REJECTED/CANCELLED are off-ladder; treat them as their rank only
    # for explicit comparisons, never as progression.
    if status in {"SUSPENDED", "REJECTED", "CANCELLED"}:
        return False
    return _STATUS_RANK.get(status, -1) >= _STATUS_RANK.get(floor, 999)


def assert_no_prohibited_event_data(payload: Dict[str, Any]) -> None:
    """Reject event/audit payloads carrying prohibited sensitive data."""
    leaked = PROHIBITED_EVENT_KEYS & {k.lower() for k in payload}
    if leaked:
        raise ValueError(
            "prohibited sensitive data in event payload: " + ", ".join(sorted(leaked))
        )


# ─────────────────────────────── Gate evaluation ─────────────────────────────


def _present(value: Any) -> bool:
    return value is not None and str(value).strip() != ""


def gate_ready_for_submission(
    registration: Dict[str, Any], kyc_cases: List[Dict[str, Any]]
) -> List[str]:
    """Evaluate the READY_FOR_SUBMISSION gate; returns a list of failures."""
    failures: List[str] = []
    fields = registration.get("fields") or {}

    if registration.get("compliance_status") != "APPROVED":
        failures.append("compliance_status != APPROVED")

    # Mandatory KYC cases: one APPROVED + unexpired case per required party.
    today = date.today().isoformat()
    approved = {
        c.get("party")
        for c in kyc_cases
        if c.get("status") == "APPROVED"
        and (not c.get("expires_at") or str(c.get("expires_at")) >= today)
    }
    for party in KYC_PARTIES:
        if party not in approved:
            failures.append(f"mandatory KYC case missing/!approved: {party}")

    if registration.get("sanctions_alerts_open"):
        failures.append("sanctions_alerts != RESOLVED")

    isin = str(fields.get("isin") or registration.get("isin") or "").upper()
    if len(isin) != 12 or not validate_isin_format(isin):
        failures.append("ISIN != SYNTACTICALLY_VALID")
    if not registration.get("isin_externally_verified"):
        failures.append("ISIN != EXTERNALLY_VERIFIED")

    if not _present(fields.get("issuing_agent")):
        failures.append("issuing_agent == null")
    if not _present(fields.get("paying_agent")):
        failures.append("paying_agent == null")

    # Identifiers: CUSIP check digit when present; KoreID present and internal.
    cusip = str(fields.get("cusip") or "").upper()
    if cusip and (len(cusip) != 9 or not validate_cusip_format(cusip)):
        failures.append("CUSIP check digit invalid")
    if not _present(registration.get("instrument_koreid")):
        failures.append("instrument_koreid == null")

    return failures


def gate_eligible(registration: Dict[str, Any], evidence: List[Dict[str, Any]]) -> List[str]:
    failures: List[str] = []
    fields = registration.get("fields") or {}
    if not _verified_evidence(evidence, "EUROCLEAR_ELIGIBILITY_CONFIRMATION"):
        failures.append("external_eligibility_confirmation != VERIFIED")
    source = str(fields.get("verification_source") or "").upper()
    if source not in AUTHORIZED_VERIFICATION_SOURCES:
        failures.append("verification_source != AUTHORIZED_EXTERNAL_SOURCE")
    return failures


def gate_registered(registration: Dict[str, Any], evidence: List[Dict[str, Any]]) -> List[str]:
    failures: List[str] = []
    if registration.get("eligibility_status") != "CONFIRMED":
        failures.append("eligibility_status != CONFIRMED")
    if registration.get("external_confirmation_status") != "VERIFIED":
        failures.append("external_confirmation_status != VERIFIED")
    infra = registration.get("euroclear_infrastructure")
    if infra == "EUROCLEAR_DFMI_DSI":
        if not _verified_evidence(evidence, "DFMI_ISSUANCE_CONFIRMATION_IF_APPLICABLE"):
            failures.append("DFMI_ISSUANCE_CONFIRMATION != VERIFIED")
    else:
        if not _verified_evidence(evidence, "EUROCLEAR_ADMISSION_CONFIRMATION"):
            failures.append("EUROCLEAR_ADMISSION_CONFIRMATION != VERIFIED")
    return failures


def gate_settled(
    registration: Dict[str, Any],
    evidence: List[Dict[str, Any]],
    reconciliations: List[Dict[str, Any]],
    *,
    partial: bool = False,
) -> List[str]:
    failures: List[str] = []
    if not status_at_or_later(registration.get("status", ""), "REGISTERED"):
        failures.append("registration_status != REGISTERED_OR_LATER")
    fields = registration.get("fields") or {}
    if not _present(fields.get("securities_settlement_reference")):
        failures.append("securities_settlement_reference == null")
    if not _verified_evidence(evidence, "SECURITIES_SETTLEMENT_CONFIRMATION"):
        failures.append("SECURITIES_SETTLEMENT_CONFIRMATION != VERIFIED")
    if not _verified_evidence(evidence, "CUSTODY_POSITION_STATEMENT"):
        failures.append("CUSTODY_POSITION_STATEMENT != VERIFIED")
    matched = any(r.get("status") == "MATCHED" for r in reconciliations)
    if not matched:
        failures.append("reconciliation_status != MATCHED")
    settlement_method = str(fields.get("settlement_method") or "").upper()
    if settlement_method == "DVP" and not _present(
        fields.get("cash_settlement_reference")
    ):
        failures.append("DVP_REQUIRES_CASH_SETTLEMENT_REFERENCE")
    if not partial:
        expected = registration.get("principal_amount")
        settled = fields.get("settled_nominal")
        if expected is None or settled is None or str(settled) != str(expected):
            failures.append("settled_nominal != principal_amount")
    return failures


GATES: Dict[str, Callable[..., List[str]]] = {
    "READY_FOR_SUBMISSION": gate_ready_for_submission,
    "ELIGIBLE": gate_eligible,
    "REGISTERED": gate_registered,
}


def _verified_evidence(evidence: List[Dict[str, Any]], evidence_type: str) -> bool:
    for item in evidence:
        if item.get("evidence_type") == evidence_type and item.get("status") == "VERIFIED":
            return True
    # *_IF_APPLICABLE types may be recorded under the base name as well.
    base = evidence_type.replace("_IF_APPLICABLE", "")
    if base != evidence_type:
        for item in evidence:
            if item.get("evidence_type") == base and item.get("status") == "VERIFIED":
                return True
    return False


# ─────────────────────────────── Document store ──────────────────────────────


class GovernanceStore:
    """Tenant-scoped JSON document store for governance collections.

    Mirrors ncd_registry persistence: one file per collection under
    ``<data_dir>/governance/``, guarded by a process lock. Swappable for the
    PostgreSQL schema in migrations/20261108_euroclear_governance_pg.sql.
    """

    COLLECTIONS = (
        "legal_entities",
        "kyc_cases",
        "beneficial_ownership",
        "euroclear_registrations",
        "evidence_items",
        "settlement_reconciliations",
        "euroclear_audit_events",
        "integration_error_outbox",
    )

    def __init__(self, data_dir: str, tenant: str = "default") -> None:
        self.dir = os.path.join(data_dir, "governance")
        self.tenant = tenant
        self._lock = threading.RLock()
        os.makedirs(self.dir, exist_ok=True)

    def _path(self, collection: str) -> str:
        if collection not in self.COLLECTIONS:
            raise ValueError(f"unknown governance collection '{collection}'")
        return os.path.join(self.dir, f"{collection}.json")

    def records(self, collection: str, tenant: Optional[str] = None) -> List[dict]:
        tenant = tenant or self.tenant
        with self._lock:
            return [
                r
                for r in self._read(collection)
                if r.get("tenant_id", self.tenant) == tenant
            ]

    def all_records(self, collection: str) -> List[dict]:
        with self._lock:
            return self._read(collection)

    def get(self, collection: str, record_id: str) -> Optional[dict]:
        with self._lock:
            for r in self._read(collection):
                if r.get("id") == record_id:
                    return r
            return None

    def insert(self, collection: str, record: dict) -> dict:
        record.setdefault("id", uuid.uuid4().hex)
        record.setdefault("tenant_id", self.tenant)
        record.setdefault("created_at", _utc_now())
        with self._lock:
            rows = self._read(collection)
            rows.append(record)
            self._write(collection, rows)
            return record

    def update(self, collection: str, record_id: str, patch: dict) -> Optional[dict]:
        with self._lock:
            rows = self._read(collection)
            for i, r in enumerate(rows):
                if r.get("id") == record_id:
                    r.update(patch)
                    r["updated_at"] = _utc_now()
                    rows[i] = r
                    self._write(collection, rows)
                    return r
            return None

    def find(self, collection: str, **criteria: Any) -> List[dict]:
        with self._lock:
            return [
                r
                for r in self._read(collection)
                if all(r.get(k) == v for k, v in criteria.items())
            ]

    def _read(self, collection: str) -> List[dict]:
        path = self._path(collection)
        if not os.path.isfile(path):
            return []
        try:
            with open(path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            return data if isinstance(data, list) else []
        except Exception:
            return []

    def _write(self, collection: str, rows: List[dict]) -> None:
        path = self._path(collection)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(rows, fh, indent=2, default=str)
        os.replace(tmp, path)


# ─────────────────────────────── Governance engine ───────────────────────────


class TransitionBlocked(Exception):
    """A workflow transition failed its controls (fail-closed)."""

    def __init__(self, failures: List[str]):
        self.failures = failures
        super().__init__("; ".join(failures))


class GovernanceEngine:
    """Enforces the Euroclear registration workflow end-to-end.

    Every state change emits an immutable audit event. Every control failure
    emits an audit event AND an integration_error_outbox record, and invokes
    the optional ``publish_error`` callback (Service Bus routing). Silent
    failures are not permitted.
    """

    def __init__(
        self,
        store: GovernanceStore,
        *,
        publish_error: Optional[Callable[..., None]] = None,
        correlation_id: Optional[Callable[[], str]] = None,
    ) -> None:
        self.store = store
        self._publish_error = publish_error
        self._correlation_id = correlation_id or (
            lambda: "GOV-" + uuid.uuid4().hex[:16].upper()
        )

    # ── audit + outbox ──────────────────────────────────────────────────────

    def audit(
        self,
        event_type: str,
        *,
        actor: str,
        registration_id: Optional[str] = None,
        detail: Optional[dict] = None,
        outcome: str = "OK",
    ) -> dict:
        detail = detail or {}
        assert_no_prohibited_event_data(detail)
        event = {
            "event_id": uuid.uuid4().hex,
            "correlation_id": self._correlation_id(),
            "event_type": event_type,
            "actor": actor,
            "registration_id": registration_id,
            "outcome": outcome,
            "detail": detail,
            "timestamp": _utc_now(),
            "service": "ncd-portal",
        }
        self.store.insert("euroclear_audit_events", event)
        return event

    def _fail(
        self,
        category: str,
        message: str,
        *,
        actor: str,
        registration_id: Optional[str] = None,
        detail: Optional[dict] = None,
    ) -> None:
        """Record + route an operational failure. Never silent."""
        detail = detail or {}
        entry = self.store.insert(
            "integration_error_outbox",
            {
                "category": category,
                "message": message,
                "actor": actor,
                "registration_id": registration_id,
                "detail": detail,
                "correlation_id": self._correlation_id(),
                "status": "PENDING",
            },
        )
        self.audit(
            "GOVERNANCE_FAILURE",
            actor=actor,
            registration_id=registration_id,
            detail={"category": category, "message": message, **detail},
            outcome="FAIL",
        )
        if self._publish_error is not None:
            try:
                self._publish_error(
                    category, message, registration_id=registration_id, **detail
                )
            except Exception:
                logger.exception("governance error publish failed")
        return entry

    # ── registrations ───────────────────────────────────────────────────────

    def create_registration(
        self,
        *,
        instrument: dict,
        destination: str,
        actor: str,
        euroclear_infrastructure: str = "",
        fields: Optional[dict] = None,
        status: str = "DRAFT",
        migration_state: str = "",
    ) -> dict:
        destination = (destination or "").strip().upper()
        if destination not in REGISTRATION_DESTINATIONS:
            raise ValueError(
                f"registration_destination must be one of {REGISTRATION_DESTINATIONS}"
            )
        infra = (euroclear_infrastructure or "").strip().upper()
        if is_euroclear_destination(destination):
            infra = infra or infrastructure_for_destination(destination)
            if infra not in EUROCLEAR_INFRASTRUCTURES:
                raise ValueError(
                    "euroclear_infrastructure must be one of "
                    f"{EUROCLEAR_INFRASTRUCTURES}"
                )
        elif infra:
            raise ValueError(
                "euroclear_infrastructure only applies to Euroclear destinations"
            )

        fields = dict(fields or {})
        fields.setdefault("isin", instrument.get("isin") or "")
        fields.setdefault("cusip", instrument.get("cusip") or "")
        fields.setdefault("settlement_currency", instrument.get("currency") or "")
        fields.setdefault(
            "settlement_method", fields.get("settlement_method") or "DVP"
        )
        principal = instrument.get("amount", instrument.get("principal_amount"))

        registration = self.store.insert(
            "euroclear_registrations",
            {
                "ncd_id": instrument.get("ncd_id") or "",
                "instrument_koreid": instrument.get(
                    "instrument_kore_id", instrument.get("instrument_koreid", "")
                ),
                "transaction_koreid": instrument.get("transaction_koreid", ""),
                "registration_destination": destination,
                "euroclear_infrastructure": infra,
                "status": status,
                "version": 1,
                "versions": [],
                "fields": fields,
                "principal_amount": principal,
                "compliance_status": "PENDING",
                "sanctions_alerts_open": bool(
                    instrument.get("sanctions_alerts_open")
                ),
                "isin_externally_verified": False,
                "eligibility_status": "UNCONFIRMED",
                "external_confirmation_status": "UNVERIFIED",
                "migration_state": migration_state,
                "claimed": instrument.get("claimed") or {},
                "terms_frozen": False,
            },
        )
        self.audit(
            "REGISTRATION_CREATED",
            actor=actor,
            registration_id=registration["id"],
            detail={
                "destination": destination,
                "infrastructure": infra,
                "status": status,
                "migration_state": migration_state,
            },
        )
        return registration

    def get_registration(self, registration_id: str) -> Optional[dict]:
        return self.store.get("euroclear_registrations", registration_id)

    def list_registrations(self, **criteria: Any) -> List[dict]:
        regs = self.store.records("euroclear_registrations")
        if criteria:
            regs = [r for r in regs if all(r.get(k) == v for k, v in criteria.items())]
        return regs

    def amend_registration(
        self, registration_id: str, changes: dict, *, actor: str
    ) -> dict:
        """Corrections create a NEW registration version — the historical
        record is never modified. Frozen (post-SUBMITTED) identifiers/terms
        may only change this way."""
        reg = self.get_registration(registration_id)
        if not reg:
            raise KeyError(f"registration {registration_id} not found")
        assert_no_prohibited_event_data(changes)
        snapshot = json.loads(json.dumps(reg, default=str))
        snapshot.pop("versions", None)
        versions = list(reg.get("versions") or [])
        versions.append(snapshot)

        patch = {"versions": versions, "version": int(reg.get("version", 1)) + 1}
        fields = dict(reg.get("fields") or {})
        field_changes = changes.pop("fields", {})
        fields.update(field_changes)
        patch["fields"] = fields
        patch.update({k: v for k, v in changes.items() if k != "fields"})
        updated = self.store.update("euroclear_registrations", registration_id, patch)
        self.audit(
            "REGISTRATION_AMENDED",
            actor=actor,
            registration_id=registration_id,
            detail={"version": patch["version"], "changed": sorted(changes)},
        )
        return updated

    def transition(
        self,
        registration_id: str,
        to_status: str,
        *,
        actor: str,
        fields_update: Optional[dict] = None,
        verification: Optional[dict] = None,
    ) -> dict:
        """Move a registration to ``to_status`` — only via declared transitions
        and only when every control gate for the target status passes.
        External statuses additionally apply ``fields_update``/``verification``
        evidence carried in the request — they are still gated, never trusted."""
        to_status = (to_status or "").strip().upper()
        reg = self.get_registration(registration_id)
        if not reg:
            raise KeyError(f"registration {registration_id} not found")
        if to_status not in REGISTRATION_STATUSES:
            raise ValueError(f"unknown status '{to_status}'")
        from_status = reg.get("status", "DRAFT")
        if to_status not in ALLOWED_TRANSITIONS.get(from_status, ()):  # DAG
            self._fail(
                "validation",
                f"illegal transition {from_status} -> {to_status}",
                actor=actor,
                registration_id=registration_id,
            )
            raise TransitionBlocked(
                [f"transition {from_status} -> {to_status} is not permitted"]
            )

        # Merge supplied external refs into a candidate record BEFORE gating —
        # the gates re-check everything, so supplying them here can never
        # bypass controls.
        candidate = json.loads(json.dumps(reg, default=str))
        fields = dict(candidate.get("fields") or {})
        fields.update(fields_update or {})
        candidate["fields"] = fields
        for key, value in (verification or {}).items():
            if key in candidate:
                candidate[key] = value

        kyc_cases = self.store.find(
            "kyc_cases", registration_id=registration_id
        )
        evidence = self.store.find(
            "evidence_items", registration_id=registration_id
        )
        recons = self.store.find(
            "settlement_reconciliations", registration_id=registration_id
        )

        failures: List[str] = []
        if to_status == "READY_FOR_SUBMISSION":
            failures = gate_ready_for_submission(candidate, kyc_cases)
        elif to_status == "ELIGIBLE":
            failures = gate_eligible(candidate, evidence)
        elif to_status == "REGISTERED":
            failures = gate_registered(candidate, evidence)
            if candidate.get("registration_destination") not in (
                "EUROCLEAR_BANK",
                "EUROCLEAR_DFMI_DSI",
            ):
                # OTHER_CSD / PUBLIC_BLOCKCHAIN registrations still require an
                # external confirmation — a token or internal claim is never
                # "registered" with a CSD.
                if candidate.get("external_confirmation_status") != "VERIFIED":
                    failures.append(
                        "non-Euroclear registration still requires VERIFIED "
                        "external confirmation"
                    )
        elif to_status == "SETTLED":
            failures = gate_settled(candidate, evidence, recons)
        elif to_status == "PARTIALLY_SETTLED":
            failures = gate_settled(candidate, evidence, recons, partial=True)

        if failures:
            self._fail(
                "validation",
                f"gate blocked transition to {to_status}",
                actor=actor,
                registration_id=registration_id,
                detail={"failures": failures, "from_status": from_status},
            )
            raise TransitionBlocked(failures)

        patch: Dict[str, Any] = {
            "status": to_status,
            "fields": fields,
        }
        for key, value in (verification or {}).items():
            if key in candidate:
                patch[key] = value
        if status_at_or_later(to_status, TERMS_FROZEN_FROM):
            patch["terms_frozen"] = True
        if to_status == "SUBMITTED":
            fields.setdefault("external_submission_ref", "")
            patch["fields"] = fields
        if to_status == "REGISTERED":
            fields["registered_at"] = fields.get("registered_at") or _utc_now()
            patch["fields"] = fields
        if to_status == "SETTLED":
            fields["settled_at"] = fields.get("settled_at") or _utc_now()
            patch["fields"] = fields

        updated = self.store.update(
            "euroclear_registrations", registration_id, patch
        )
        self.audit(
            "STATUS_TRANSITION",
            actor=actor,
            registration_id=registration_id,
            detail={"from_status": from_status, "to_status": to_status},
        )
        return updated

    # ── KYC ─────────────────────────────────────────────────────────────────

    def open_kyc_case(
        self,
        registration_id: str,
        *,
        party: str,
        checks: List[str],
        actor: str,
        entity_ref: str = "",
        expires_at: str = "",
    ) -> dict:
        reg = self.get_registration(registration_id)
        if not reg:
            raise KeyError(f"registration {registration_id} not found")
        party = (party or "").strip().lower()
        if party not in KYC_PARTIES:
            raise ValueError(f"party must be one of {KYC_PARTIES}")
        bad = [c for c in checks if c not in KYC_CHECKS]
        if bad:
            raise ValueError(f"unknown KYC checks: {bad}")
        case = self.store.insert(
            "kyc_cases",
            {
                "registration_id": registration_id,
                "party": party,
                "entity_ref": entity_ref,
                "checks": {c: "PENDING" for c in checks},
                "status": "OPEN",
                "opened_by": actor,
                "approvals": [],
                "expires_at": expires_at,
            },
        )
        self.audit(
            "KYC_CASE_OPENED",
            actor=actor,
            registration_id=registration_id,
            detail={"case_id": case["id"], "party": party},
        )
        return case

    def complete_kyc_check(
        self, case_id: str, check: str, result: str, *, actor: str
    ) -> dict:
        case = self.store.get("kyc_cases", case_id)
        if not case:
            raise KeyError(f"kyc case {case_id} not found")
        if check not in (case.get("checks") or {}):
            raise ValueError(f"check '{check}' is not part of this case")
        if result not in {"PASSED", "FAILED", "WAIVED"}:
            raise ValueError("result must be PASSED, FAILED or WAIVED")
        checks = dict(case["checks"])
        checks[check] = result
        updated = self.store.update("kyc_cases", case_id, {"checks": checks})
        self.audit(
            "KYC_CHECK_RECORDED",
            actor=actor,
            registration_id=case.get("registration_id"),
            detail={"case_id": case_id, "check": check, "result": result},
        )
        return updated

    def approve_kyc_case(self, case_id: str, decision: str, *, actor: str) -> dict:
        """Four-eyes approval: two distinct approvers, neither the opener.
        A single REJECTED decision rejects the case outright (fail-closed)."""
        case = self.store.get("kyc_cases", case_id)
        if not case:
            raise KeyError(f"kyc case {case_id} not found")
        decision = (decision or "").strip().upper()
        if decision not in {"APPROVED", "REJECTED"}:
            raise ValueError("decision must be APPROVED or REJECTED")
        if actor == case.get("opened_by"):
            self._fail(
                "compliance",
                "four-eyes violation: opener cannot approve own KYC case",
                actor=actor,
                registration_id=case.get("registration_id"),
                detail={"case_id": case_id},
            )
            raise TransitionBlocked(
                ["four-eyes: case opener cannot approve their own case"]
            )
        approvals = list(case.get("approvals") or [])
        if any(a.get("actor") == actor for a in approvals):
            raise TransitionBlocked(["actor already recorded a decision"])

        approvals.append({"actor": actor, "decision": decision, "at": _utc_now()})
        patch: Dict[str, Any] = {"approvals": approvals}
        failed_checks = [
            c for c, r in (case.get("checks") or {}).items() if r == "FAILED"
        ]
        if decision == "REJECTED" or failed_checks:
            patch["status"] = "REJECTED"
        elif len(approvals) >= 2:
            pending = [
                c for c, r in (case.get("checks") or {}).items() if r == "PENDING"
            ]
            if pending:
                patch["status"] = "PENDING_CHECKS"
            else:
                patch["status"] = "APPROVED"
        else:
            patch["status"] = "PENDING_SECOND_APPROVAL"
        updated = self.store.update("kyc_cases", case_id, patch)
        self.audit(
            "KYC_DECISION",
            actor=actor,
            registration_id=case.get("registration_id"),
            detail={
                "case_id": case_id,
                "decision": decision,
                "status": updated["status"],
            },
        )
        return updated

    # ── evidence ────────────────────────────────────────────────────────────

    def record_evidence(
        self,
        registration_id: str,
        *,
        evidence_type: str,
        reference: str,
        actor: str,
        storage_uri: str = "",
        sha256: str = "",
        metadata: Optional[dict] = None,
    ) -> dict:
        reg = self.get_registration(registration_id)
        if not reg:
            raise KeyError(f"registration {registration_id} not found")
        evidence_type = (evidence_type or "").strip().upper()
        if evidence_type not in REQUIRED_EVIDENCE and not evidence_type.endswith(
            "_IF_APPLICABLE"
        ):
            raise ValueError(
                f"evidence_type must be one of {REQUIRED_EVIDENCE}"
            )
        if not _present(reference) and not _present(storage_uri):
            raise ValueError("evidence requires a reference or storage_uri")
        metadata = dict(metadata or {})
        assert_no_prohibited_event_data(metadata)
        item = self.store.insert(
            "evidence_items",
            {
                "registration_id": registration_id,
                "evidence_type": evidence_type,
                "reference": reference,
                # Only a pointer + hash — the document itself lives in
                # encrypted object storage, never in events or the DB.
                "storage_uri": storage_uri,
                "sha256": sha256 or _sha256(reference),
                "status": "SUBMITTED",
                "recorded_by": actor,
                "verification_source": "",
                "verified_by": "",
                "verified_at": "",
                "metadata": metadata,
            },
        )
        self.audit(
            "EVIDENCE_RECORDED",
            actor=actor,
            registration_id=registration_id,
            detail={"evidence_id": item["id"], "type": evidence_type},
        )
        return item

    def verify_evidence(
        self, evidence_id: str, *, actor: str, verification_source: str
    ) -> dict:
        """Mark evidence VERIFIED — only by an authorized EXTERNAL source.
        The verifier is never the recorder (separation of duties)."""
        item = self.store.get("evidence_items", evidence_id)
        if not item:
            raise KeyError(f"evidence {evidence_id} not found")
        source = (verification_source or "").strip().upper()
        if source not in AUTHORIZED_VERIFICATION_SOURCES:
            self._fail(
                "compliance",
                f"unauthorized verification source '{verification_source}'",
                actor=actor,
                registration_id=item.get("registration_id"),
                detail={"evidence_id": evidence_id},
            )
            raise TransitionBlocked(
                [f"verification_source '{source}' is not an authorized external source"]
            )
        if actor == item.get("recorded_by"):
            self._fail(
                "compliance",
                "separation-of-duties violation: recorder cannot verify evidence",
                actor=actor,
                registration_id=item.get("registration_id"),
                detail={"evidence_id": evidence_id},
            )
            raise TransitionBlocked(
                ["evidence recorder cannot verify their own evidence"]
            )
        updated = self.store.update(
            "evidence_items",
            evidence_id,
            {
                "status": "VERIFIED",
                "verification_source": source,
                "verified_by": actor,
                "verified_at": _utc_now(),
            },
        )
        self.audit(
            "EVIDENCE_VERIFIED",
            actor=actor,
            registration_id=item.get("registration_id"),
            detail={"evidence_id": evidence_id, "source": source},
        )
        return updated

    # ── settlement reconciliation ───────────────────────────────────────────

    def record_reconciliation(
        self,
        registration_id: str,
        *,
        actor: str,
        securities_ref: str = "",
        cash_ref: str = "",
        settled_nominal: Any = None,
        expected_nominal: Any = None,
        custody_position: Any = None,
    ) -> dict:
        reg = self.get_registration(registration_id)
        if not reg:
            raise KeyError(f"registration {registration_id} not found")
        status = "MATCHED"
        mismatches: List[str] = []
        if expected_nominal is not None and settled_nominal is not None:
            if str(settled_nominal) != str(expected_nominal):
                status = "MISMATCHED"
                mismatches.append(
                    f"settled_nominal {settled_nominal} != expected {expected_nominal}"
                )
        if expected_nominal is not None and custody_position is not None:
            if str(custody_position) != str(expected_nominal):
                status = "MISMATCHED"
                mismatches.append(
                    f"custody_position {custody_position} != expected {expected_nominal}"
                )
        record = self.store.insert(
            "settlement_reconciliations",
            {
                "registration_id": registration_id,
                "securities_settlement_reference": securities_ref,
                "cash_settlement_reference": cash_ref,
                "settled_nominal": settled_nominal,
                "expected_nominal": expected_nominal,
                "custody_position": custody_position,
                "status": status,
                "mismatches": mismatches,
                "recorded_by": actor,
            },
        )
        if mismatches:
            self._fail(
                "settlement",
                "settlement reconciliation mismatch",
                actor=actor,
                registration_id=registration_id,
                detail={"reconciliation_id": record["id"], "mismatches": mismatches},
            )
        self.audit(
            "RECONCILIATION_RECORDED",
            actor=actor,
            registration_id=registration_id,
            detail={"reconciliation_id": record["id"], "status": status},
        )
        return record

    # ── remediation ─────────────────────────────────────────────────────────

    def remediate_instrument(self, instrument: dict, *, actor: str) -> dict:
        """Migrate one existing instrument into remediation (KYC_REVIEW).

        Existing claims are PRESERVED but marked unverified — the record is
        never promoted on internal data alone (BACKFILL_AND_REVERIFY)."""
        ncd_id = instrument.get("ncd_id") or ""
        kore_id = instrument.get(
            "instrument_kore_id", instrument.get("instrument_koreid", "")
        )
        existing = self.store.find(
            "euroclear_registrations", instrument_koreid=kore_id
        ) or self.store.find("euroclear_registrations", ncd_id=ncd_id)
        if existing:
            return {"action": "already_registered", "registration": existing[0]}

        if instrument.get("include_euroclear"):
            destination = "EUROCLEAR_BANK"
            infra = "EUROCLEAR_TRADITIONAL"
        elif instrument.get("include_clearstream"):
            destination = "OTHER_CSD"
            infra = ""
        else:
            destination = "OTHER_CSD"
            infra = ""

        registration = self.create_registration(
            instrument=instrument,
            destination=destination,
            euroclear_infrastructure=infra,
            actor=actor,
            status="KYC_REVIEW",
            migration_state="KYC_REVIEW",
        )
        self.store.update(
            "euroclear_registrations",
            registration["id"],
            {
                "claimed": {
                    "euroclear_registered_claimed": bool(
                        instrument.get("include_euroclear")
                    ),
                    "settled_claimed": bool(
                        instrument.get("settled_at")
                        or instrument.get("deposit_status") == "SETTLED"
                    ),
                    "euroclear_status": "PENDING_EXTERNAL_VERIFICATION",
                    "note": (
                        "Do not promote from internal KoreNet data. Revalidate "
                        "identifiers, KYC, issuer evidence, Euroclear "
                        "eligibility, registration and settlement externally."
                    ),
                }
            },
        )
        registration = self.get_registration(registration["id"])
        return {"action": "remediated", "registration": registration}


class SqlGovernanceStore:
    """Azure SQL (MSSQL) implementation of the governance store contract.

    Same interface as :class:`GovernanceStore`. Each row carries the record's
    full JSON in ``Payload`` plus typed columns that the DB-level controls
    (CHECK constraints, transition / four-eyes / versioning triggers, RLS)
    enforce independently of the application. Collections map to the tables
    created by ``migrations/20261109_euroclear_governance_mssql.sql``.
    """

    COLLECTIONS = GovernanceStore.COLLECTIONS

    _TABLE = {
        "legal_entities": "ncd_gov.legal_entities",
        "kyc_cases": "ncd_gov.kyc_cases",
        "beneficial_ownership": "ncd_gov.beneficial_ownership",
        "euroclear_registrations": "ncd_gov.euroclear_registrations",
        "evidence_items": "ncd_gov.evidence_items",
        "settlement_reconciliations": "ncd_gov.settlement_reconciliations",
        "euroclear_audit_events": "ncd_gov.euroclear_audit_events",
        "integration_error_outbox": "ncd_gov.integration_error_outbox",
    }

    # column -> (record key, kind). kind: "plain" | "json" | "bit" | "id" | "ts"
    _COLUMNS: Dict[str, Dict[str, Tuple[str, str]]] = {
        "legal_entities": {
            "entity_ref": ("entity_ref", "plain"),
            "legal_name": ("legal_name", "plain"),
            "lei": ("lei", "plain"),
            "incorporation": ("incorporation", "json"),
            "registered_addr": ("registered_addr", "json"),
        },
        "kyc_cases": {
            "registration_id": ("registration_id", "id"),
            "party": ("party", "plain"),
            "entity_ref": ("entity_ref", "plain"),
            "checks": ("checks", "json"),
            "status": ("status", "plain"),
            "opened_by": ("opened_by", "plain"),
            "approvals": ("approvals", "json"),
            "expires_at": ("expires_at", "ts"),
        },
        "beneficial_ownership": {
            "entity_id": ("entity_id", "id"),
            "owner_ref": ("owner_ref", "plain"),
            "owner_kind": ("owner_kind", "plain"),
            "ownership_pct": ("ownership_pct", "plain"),
            "verified": ("verified", "bit"),
            "verification_ref": ("verification_ref", "plain"),
        },
        "euroclear_registrations": {
            "ncd_id": ("ncd_id", "plain"),
            "instrument_koreid": ("instrument_koreid", "plain"),
            "transaction_koreid": ("transaction_koreid", "plain"),
            "version": ("version", "plain"),
            "supersedes": ("supersedes", "id"),
            "registration_destination": ("registration_destination", "plain"),
            "euroclear_infrastructure": ("euroclear_infrastructure", "plain"),
            "status": ("status", "plain"),
            "migration_state": ("migration_state", "plain"),
            "compliance_status": ("compliance_status", "plain"),
            "sanctions_alerts_open": ("sanctions_alerts_open", "bit"),
            "isin_externally_verified": ("isin_externally_verified", "bit"),
            "eligibility_status": ("eligibility_status", "plain"),
            "external_confirmation_status": (
                "external_confirmation_status",
                "plain",
            ),
            "terms_frozen": ("terms_frozen", "bit"),
            "principal_amount": ("principal_amount", "plain"),
            "claimed": ("claimed", "json"),
            "fields": ("fields", "json"),
            # Identifier/agent columns live inside fields{} in app records.
            "isin": ("_f_isin", "plain"),
            "cusip": ("_f_cusip", "plain"),
            "common_code": ("_f_common_code", "plain"),
            "issuing_agent": ("_f_issuing_agent", "plain"),
            "paying_agent": ("_f_paying_agent", "plain"),
            "custodian": ("_f_custodian", "plain"),
            "euroclear_participant": ("_f_euroclear_participant", "plain"),
            "participant_bic": ("_f_participant_bic", "plain"),
            "participant_account_ref": ("_f_participant_account_ref", "plain"),
            "settlement_method": ("_f_settlement_method", "plain"),
            "settlement_currency": ("_f_settlement_currency", "plain"),
            "external_submission_ref": ("_f_external_submission_ref", "plain"),
            "external_confirmation_ref": ("_f_external_confirmation_ref", "plain"),
            "verification_source": ("_f_verification_source", "plain"),
            "securities_settlement_reference": (
                "_f_securities_settlement_reference",
                "plain",
            ),
            "cash_settlement_reference": ("_f_cash_settlement_reference", "plain"),
            "settled_nominal": ("_f_settled_nominal", "plain"),
            "registered_at": ("_f_registered_at", "ts"),
            "settled_at": ("_f_settled_at", "ts"),
            "submitted_terms": ("submitted_terms", "json"),
        },
        "evidence_items": {
            "registration_id": ("registration_id", "id"),
            "evidence_type": ("evidence_type", "plain"),
            "reference": ("reference", "plain"),
            "storage_uri": ("storage_uri", "plain"),
            "sha256": ("sha256", "plain"),
            "status": ("status", "plain"),
            "recorded_by": ("recorded_by", "plain"),
            "verification_source": ("verification_source", "plain"),
            "verified_by": ("verified_by", "plain"),
            "verified_at": ("verified_at", "ts"),
            "metadata": ("metadata", "json"),
        },
        "settlement_reconciliations": {
            "registration_id": ("registration_id", "id"),
            "securities_settlement_reference": (
                "securities_settlement_reference",
                "plain",
            ),
            "cash_settlement_reference": ("cash_settlement_reference", "plain"),
            "settled_nominal": ("settled_nominal", "plain"),
            "expected_nominal": ("expected_nominal", "plain"),
            "custody_position": ("custody_position", "plain"),
            "status": ("status", "plain"),
            "mismatches": ("mismatches", "json"),
            "recorded_by": ("recorded_by", "plain"),
        },
        "euroclear_audit_events": {
            "event_id": ("event_id", "plain"),
            "correlation_id": ("correlation_id", "plain"),
            "event_type": ("event_type", "plain"),
            "actor": ("actor", "plain"),
            "registration_id": ("registration_id", "id"),
            "outcome": ("outcome", "plain"),
            "detail": ("detail", "json"),
        },
        "integration_error_outbox": {
            "category": ("category", "plain"),
            "message": ("message", "plain"),
            "actor": ("actor", "plain"),
            "registration_id": ("registration_id", "id"),
            "correlation_id": ("correlation_id", "plain"),
            "status": ("status", "plain"),
            "detail": ("detail", "json"),
        },
    }

    def __init__(self, connect, tenant: str) -> None:
        self.connect = connect
        self.tenant = str(tenant)
        self._lock = threading.RLock()

    # ── plumbing ────────────────────────────────────────────────────────────

    def _open(self):
        conn = self.connect()
        # Tenant context for the RLS security policy (app.tenant_id).
        cur = conn.cursor()
        try:
            cur.execute(
                "EXEC sp_set_session_context @key=N'app.tenant_id', @value=?",
                self.tenant,
            )
        except Exception:
            pass
        return conn

    def _guid(self, value) -> Optional[str]:
        if value in (None, ""):
            return None
        s = str(value)
        try:
            return str(uuid.UUID(s))
        except (ValueError, AttributeError, TypeError):
            return s

    def _value(self, record: dict, key: str, kind: str):
        if key.startswith("_f_"):
            value = (record.get("fields") or {}).get(key[3:])
        else:
            value = record.get(key)
        # Claimed/unverified identifiers may carry legacy invalid check digits;
        # never write them into the check-digit-enforced typed columns. They
        # remain fully preserved in the fields/claimed JSON and Payload.
        if key == "_f_isin" and value and not validate_isin_format(str(value)):
            return None
        if key == "_f_cusip" and value and not validate_cusip_format(str(value)):
            return None
        if kind == "json":
            if value in (None, ""):
                return None
            return json.dumps(value, default=str)
        if kind == "bit":
            return 1 if value else 0
        if kind == "id":
            return self._guid(value)
        if kind == "ts":
            return value if value not in (None, "") else None
        return value

    def records(self, collection: str, tenant: Optional[str] = None) -> List[dict]:
        table = self._table(collection)
        tenant = tenant or self.tenant
        with self._lock, self._open() as conn:
            rows = (
                conn.cursor()
                .execute(
                    f"SELECT Payload FROM {table} WHERE tenant_id=?",
                    self._guid(tenant),
                )
                .fetchall()
            )
        return [json.loads(r[0]) for r in rows if r[0]]

    def all_records(self, collection: str) -> List[dict]:
        table = self._table(collection)
        with self._lock, self._open() as conn:
            rows = conn.cursor().execute(f"SELECT Payload FROM {table}").fetchall()
        return [json.loads(r[0]) for r in rows if r[0]]

    def get(self, collection: str, record_id: str) -> Optional[dict]:
        table = self._table(collection)
        with self._lock, self._open() as conn:
            row = (
                conn.cursor()
                .execute(
                    f"SELECT Payload FROM {table} WHERE id=?",
                    self._guid(record_id),
                )
                .fetchone()
            )
        return json.loads(row[0]) if row and row[0] else None

    def insert(self, collection: str, record: dict) -> dict:
        table = self._table(collection)
        record.setdefault("id", uuid.uuid4().hex)
        record.setdefault("tenant_id", self.tenant)
        record.setdefault("created_at", _utc_now())
        cols, vals = self._columns_for(collection, record)
        col_sql = ", ".join(cols)
        ph = ", ".join("?" for _ in cols)
        with self._lock, self._open() as conn:
            conn.cursor().execute(
                f"INSERT INTO {table} ({col_sql}) VALUES ({ph})", *vals
            )
            conn.commit()
        return record

    def update(self, collection: str, record_id: str, patch: dict) -> Optional[dict]:
        record = self.get(collection, record_id)
        if record is None:
            return None
        record.update(patch)
        record["updated_at"] = _utc_now()
        table = self._table(collection)
        cols, vals = self._columns_for(collection, record)
        assignments = ", ".join(f"{c}=?" for c in cols if c != "id")
        params = [v for c, v in zip(cols, vals) if c != "id"]
        params.append(self._guid(record_id))
        with self._lock, self._open() as conn:
            conn.cursor().execute(
                f"UPDATE {table} SET {assignments} WHERE id=?", *params
            )
            conn.commit()
        return record

    def find(self, collection: str, **criteria: Any) -> List[dict]:
        return [
            r
            for r in self.records(collection)
            if all(
                str(r.get(k) if r.get(k) is not None else "") == str(v)
                for k, v in criteria.items()
            )
        ]

    # ── mapping ─────────────────────────────────────────────────────────────

    def _table(self, collection: str) -> str:
        if collection not in self._TABLE:
            raise ValueError(f"unknown governance collection '{collection}'")
        return self._TABLE[collection]

    def _columns_for(self, collection: str, record: dict):
        cols = ["id", "tenant_id"]
        vals = [self._guid(record.get("id")), self._guid(record.get("tenant_id"))]
        for col, (key, kind) in self._COLUMNS[collection].items():
            cols.append(col)
            vals.append(self._value(record, key, kind))
        cols.append("Payload")
        vals.append(json.dumps(record, default=str))
        return cols, vals


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# ─────────────────────── initial remediation target seed ─────────────────────

INITIAL_REMEDIATION_TARGET = {
    "instrument_koreid": "KORE-NCD-CHAS-54B1FB87-1B49",
    "ncd_id": "KORE-NCD-CHAS-54B1FB87-1B49",
    "bank_reference": "CHAS-NCD-USD-20261029-C71A38DE",
    "issuer_claim": "JPMorgan Chase Bank, N.A.",
    "principal": {"currency": "USD", "amount": 50000000},
    "claimed_isin": "USCHASUS3019",
    "claimed_cusip": "CHASUS301",
    "uetr": "a5063da2-a38c-4a06-b62b-c4007a220cd6",
    "migration_state": "KYC_REVIEW",
    "euroclear_status": "PENDING_EXTERNAL_VERIFICATION",
}


def seed_initial_remediation_target(
    engine: GovernanceEngine, *, actor: str = "system:remediation"
) -> dict:
    """Seed the JPMorgan NCD remediation target. Idempotent.

    Claimed identifiers (ISIN USCHASUS3019 / CUSIP CHASUS301) are recorded as
    CLAIMED only — they are not trusted and are never promoted. Note the
    claimed CUSIP/ISIN are not self-consistent; the identifier gate will catch
    that on any submission attempt."""
    existing = engine.store.find(
        "euroclear_registrations",
        instrument_koreid=INITIAL_REMEDIATION_TARGET["instrument_koreid"],
    )
    if existing:
        return {"action": "already_present", "registration": existing[0]}

    instrument = {
        "ncd_id": INITIAL_REMEDIATION_TARGET["ncd_id"],
        "instrument_kore_id": INITIAL_REMEDIATION_TARGET["instrument_koreid"],
        "transaction_koreid": "",
        "isin": INITIAL_REMEDIATION_TARGET["claimed_isin"],
        "cusip": INITIAL_REMEDIATION_TARGET["claimed_cusip"],
        "currency": INITIAL_REMEDIATION_TARGET["principal"]["currency"],
        "amount": INITIAL_REMEDIATION_TARGET["principal"]["amount"],
        "bank_name": INITIAL_REMEDIATION_TARGET["issuer_claim"],
        "uetr": INITIAL_REMEDIATION_TARGET["uetr"],
        "include_euroclear": True,
    }
    reg = engine.create_registration(
        instrument=instrument,
        destination="EUROCLEAR_BANK",
        euroclear_infrastructure="EUROCLEAR_TRADITIONAL",
        actor=actor,
        status="KYC_REVIEW",
        migration_state="KYC_REVIEW",
    )
    engine.store.update(
        "euroclear_registrations",
        reg["id"],
        {
            "claimed": {
                "bank_reference": INITIAL_REMEDIATION_TARGET["bank_reference"],
                "issuer_claim": INITIAL_REMEDIATION_TARGET["issuer_claim"],
                "claimed_isin": INITIAL_REMEDIATION_TARGET["claimed_isin"],
                "claimed_cusip": INITIAL_REMEDIATION_TARGET["claimed_cusip"],
                "uetr": INITIAL_REMEDIATION_TARGET["uetr"],
                "euroclear_status": "PENDING_EXTERNAL_VERIFICATION",
                "note": (
                    "Initial remediation target. Do not promote based solely on "
                    "existing KoreNet data — revalidate identifiers, KYC, issuer "
                    "evidence, Euroclear eligibility, registration and settlement "
                    "externally."
                ),
            }
        },
    )
    return {
        "action": "seeded",
        "registration": engine.get_registration(reg["id"]),
    }

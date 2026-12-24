"""Shadow ledger: canonicalisation, deterministic idempotency, append-only store.

The shadow ledger is a mirror of what the BANK reported. It is never a source of
balance truth for KoreNet, and observing an event never creates a ledger entry —
a bank message is evidence that something happened at the bank, not authority to
post. Posting is a separate, recorded, single-shot act (``record_sync_attempt``).

IDEMPOTENCY
-----------
The key is derived from identifiers the BANK owns, in priority order:

    1. UETR                     (globally unique per ISO 20022 / SWIFT gpi)
    2. bank transaction id + account + value date + amount + currency
    3. end-to-end id + account + value date + amount + currency

Identifiers are never invented. If the bank supplied nothing that can identify
the event, ``derive_idempotency_key`` raises — an unidentifiable event is
quarantined, not assigned a random id that would let the same payment post twice.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import sqlserver

import schemas
import sqlserver

SCHEMA_VERSION = schemas.SCHEMA_VERSION

# UETR must be a UUIDv4 per the SWIFT gpi specification. Hand-typed sequential
# values have been presented as UETRs in this estate before; validating the
# version nibble rejects them at the door.
_UUID4 = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$",
    re.IGNORECASE,
)

_LEDGER_STATES = (
    "OBSERVED",
    "CANONICALIZED",
    "PUBLISHED",
    "SYNCED",
    "SYNC_FAILED",
    "DEAD_LETTERED",
)
RECONCILIATION_VERDICTS = (
    "MATCHED",
    "MISSING",
    "DUPLICATE",
    "AMOUNT_MISMATCH",
    "CURRENCY_MISMATCH",
    "REFERENCE_MISMATCH",
    "STATE_MISMATCH",
    "TIMESTAMP_EXCEPTION",
    "UNRESOLVED",
)

_SYNC_OUTCOMES = (
    "POSTED",
    "ALREADY_POSTED",
    "REJECTED",
    "RETRYABLE_FAILURE",
    "DEAD_LETTERED",
)


class UnidentifiableEventError(ValueError):
    """The bank event carries no usable identity. Quarantine, never guess."""


class CanonicalisationError(ValueError):
    """The bank event cannot be represented canonically."""


def is_valid_uetr(value: Optional[str]) -> bool:
    return bool(value) and bool(_UUID4.match(value.strip()))


def _decimal(value: Any, field: str) -> Decimal:
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise CanonicalisationError(
            f"{field} is not a valid decimal: {value!r}"
        ) from exc
    if not amount.is_finite():
        raise CanonicalisationError(f"{field} is not finite: {value!r}")
    return amount


def _normalise_amount(value: Any) -> str:
    """Fixed 6dp string form.

    Money is compared and hashed as a string so 1000 and 1000.00 produce the same
    idempotency key, and so no float rounding ever enters an identifier. The
    amount is never silently rounded — more than 6dp raises.
    """
    try:
        quantised = sqlserver.exact_amount(value)
    except ValueError as exc:
        raise CanonicalisationError(
            "amount exceeds decimal(38,6); refusing to round a monetary value"
        ) from exc
    return f"{quantised:.6f}"


def _normalise_date(value: Any) -> str:
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    text = str(value or "").strip()
    if not text:
        return ""
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")).date().isoformat()
    except ValueError as exc:
        raise CanonicalisationError(f"unparseable value date: {value!r}") from exc


def _normalise_timestamp(value: Any) -> datetime:
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    text = str(value or "").strip()
    if not text:
        raise CanonicalisationError(
            "event timestamp is required; the bank states when it happened"
        )
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError as exc:
        raise CanonicalisationError(f"unparseable event timestamp: {value!r}") from exc
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def normalise_timestamp(value: Any) -> datetime:
    """Parse a bank-stated timestamp to aware UTC. Raises on anything ambiguous."""
    return _normalise_timestamp(value)


def derive_idempotency_key(canonical: Mapping[str, Any]) -> str:
    """Deterministic key over bank-owned identifiers. Same event -> same key."""
    bank_id = canonical["bankId"]
    environment = canonical["environment"]
    uetr = canonical.get("uetr")

    if is_valid_uetr(uetr):
        basis = ("uetr", uetr.lower())
    else:
        reference = canonical.get("bankTransactionId") or canonical.get("endToEndId")
        if not reference:
            raise UnidentifiableEventError(
                "bank event carries no UETR, bank transaction id or end-to-end id; "
                "it cannot be deduplicated and must be quarantined rather than "
                "assigned a synthetic identifier"
            )
        basis = (
            "ref",
            str(reference),
            str(canonical.get("accountId") or ""),
            canonical["valueDate"],
            canonical["amount"],
            canonical["currency"],
            canonical["direction"],
        )

    material = "|".join(("korenet.bank-rail.v1", bank_id, environment, *basis))
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def canonicalize(
    raw: Mapping[str, Any],
    *,
    bank_id: str,
    environment: str,
    source_node_id: str,
    destination_node_id: str,
) -> Dict[str, Any]:
    """Map a bank payload onto the canonical shape. Raises on anything ambiguous."""
    currency = str(raw.get("currency") or "").strip().upper()
    if len(currency) != 3:
        raise CanonicalisationError(
            f"currency must be a 3-letter ISO 4217 code, got {currency!r}"
        )

    direction = str(raw.get("direction") or "").strip().upper()
    if direction not in ("DEBIT", "CREDIT"):
        raise CanonicalisationError(
            f"direction must be DEBIT or CREDIT, got {direction!r}"
        )

    uetr = str(raw.get("uetr") or "").strip() or None
    if uetr and not is_valid_uetr(uetr):
        # Recorded but not trusted as an identifier — a malformed UETR must not
        # silently become the deduplication basis.
        uetr_valid = False
    else:
        uetr_valid = bool(uetr)

    canonical: Dict[str, Any] = {
        "schemaVersion": SCHEMA_VERSION,
        "bankId": bank_id,
        "environment": environment,
        "sourceNodeId": source_node_id,
        "destinationNodeId": destination_node_id,
        "bankTransactionId": str(raw.get("bankTransactionId") or "").strip() or None,
        "uetr": uetr if uetr_valid else None,
        "uetrAsStated": uetr,
        "uetrValid": uetr_valid,
        "correlationId": str(raw.get("correlationId") or "").strip() or None,
        "externalReference": str(raw.get("externalReference") or "").strip() or None,
        "endToEndId": str(raw.get("endToEndId") or "").strip() or None,
        "accountId": str(raw.get("accountId") or "").strip() or None,
        "valueDate": _normalise_date(raw.get("valueDate")),
        "amount": _normalise_amount(raw.get("amount")),
        "currency": currency,
        "direction": direction,
        "bankState": str(raw.get("bankState") or raw.get("status") or "").strip()
        or None,
        "eventTimestamp": _normalise_timestamp(
            raw.get("eventTimestamp") or raw.get("timestamp")
        ),
    }
    return canonical


def raw_payload_hash(raw: Mapping[str, Any]) -> str:
    return schemas.payload_hash(raw)


def canonical_hash(canonical: Mapping[str, Any]) -> str:
    return schemas.payload_hash(canonical)


_ENVELOPE_FIELDS = ("correlationId", "externalReference", "eventTimestamp")


def _same_bank_observation(
    stored: Mapping[str, Any], presented: Mapping[str, Any]
) -> bool:
    """True when two canonicals agree on every bank-truth field.

    The transport envelope (correlationId, externalReference, eventTimestamp)
    is excluded: it annotates delivery, it is not bank-stated economic content.
    A redelivery differing only in the envelope is the same observation —
    a duplicate, not an integrity conflict.
    """
    stored_projection = {k: v for k, v in stored.items() if k not in _ENVELOPE_FIELDS}
    presented_projection = {
        k: v for k, v in presented.items() if k not in _ENVELOPE_FIELDS
    }
    # Serialise both sides so a jsonb-decoded stored row (all strings) compares
    # equal to a native canonical (Decimal / date / datetime values).
    return schemas.canonical_json(stored_projection) == schemas.canonical_json(
        presented_projection
    )


def reconcile(
    canonical: Mapping[str, Any],
    primary: Optional[Mapping[str, Any]],
    *,
    duplicates: int = 0,
    timestamp_tolerance_s: int = 86400,
) -> Tuple[str, Dict[str, Any]]:
    """Compare the bank's statement to our book. Returns (verdict, difference).

    Every mismatch class is reported as itself. There is no branch that resolves
    a difference to MATCHED, and no tolerance band on amount or currency — a
    cent of drift is a reconciliation break, not a rounding opinion.
    """
    if duplicates > 1:
        return "DUPLICATE", {"observedCount": duplicates}
    if primary is None:
        return "MISSING", {"reason": "no corresponding entry in the primary ledger"}
    if primary.get("reconciliationException"):
        return "REFERENCE_MISMATCH", dict(primary["reconciliationException"])

    difference: Dict[str, Any] = {}

    if str(primary.get("currency", "")).upper() != canonical["currency"]:
        difference["currency"] = {
            "bank": canonical["currency"],
            "primary": primary.get("currency"),
        }
        return "CURRENCY_MISMATCH", difference

    try:
        primary_amount = _normalise_amount(primary.get("amount"))
    except CanonicalisationError as exc:
        return "AMOUNT_MISMATCH", {"error": str(exc)}
    if primary_amount != canonical["amount"]:
        difference["amount"] = {"bank": canonical["amount"], "primary": primary_amount}
        return "AMOUNT_MISMATCH", difference

    identity_fields = ("uetr", "correlationId", "externalReference")
    matched_by = primary.get("matchedBy") or next(
        (field for field in identity_fields if canonical.get(field)), None
    )
    if (
        matched_by not in identity_fields
        or not canonical.get(matched_by)
        or not primary.get(matched_by)
    ):
        return "REFERENCE_MISMATCH", {"reason": "TRANSACTION_IDENTITY_UNRESOLVED"}
    for field in identity_fields:
        bank_ref = canonical.get(field)
        primary_ref = primary.get(field)
        if not bank_ref:
            continue
        if field == "uetr":
            if not is_valid_uetr(bank_ref):
                return "REFERENCE_MISMATCH", {"reason": "INVALID_UETR"}
        if not primary_ref and identity_fields.index(field) < identity_fields.index(
            matched_by
        ):
            continue
        if field == "uetr":
            if not is_valid_uetr(primary_ref):
                return "REFERENCE_MISMATCH", {"reason": "INVALID_UETR"}
            bank_ref, primary_ref = bank_ref.lower(), primary_ref.lower()
        if bank_ref != primary_ref:
            return "REFERENCE_MISMATCH", {
                "reason": "IDENTIFIER_CONFLICT",
                "fields": [field],
            }

    if str(primary.get("direction", "")).upper() != canonical["direction"]:
        difference["direction"] = {
            "bank": canonical["direction"],
            "primary": primary.get("direction"),
        }
        return "STATE_MISMATCH", difference

    primary_ts = primary.get("eventTimestamp")
    if primary_ts is not None:
        try:
            delta = abs(
                (
                    _normalise_timestamp(primary_ts) - canonical["eventTimestamp"]
                ).total_seconds()
            )
        except CanonicalisationError:
            delta = None
        if delta is not None and delta > timestamp_tolerance_s:
            difference["timestamp"] = {
                "bank": canonical["eventTimestamp"].isoformat(),
                "primary": str(primary_ts),
                "deltaSeconds": delta,
            }
            return "TIMESTAMP_EXCEPTION", difference

    return "MATCHED", {}


# ---------------------------------------------------------------------------
# Persistence
# ---------------------------------------------------------------------------
class LedgerStore:
    """SQL Server-backed evidence store for railsync.* tables.

    Connection material comes from the environment (Key Vault projected). When
    unset the store reports itself unconfigured and every readiness check that
    depends on it returns PENDING — it never falls back to an in-memory store,
    because an in-memory shadow ledger is a shadow ledger that forgets.
    """

    SHADOW_TABLE = "railsync.bank_shadow_ledger"
    SYNC_TABLE = "railsync.bank_ledger_sync"
    RECON_TABLE = "railsync.bank_reconciliation"
    NODE_TABLE = "railsync.bank_agent_node"
    READINESS_TABLE = "railsync.bank_node_readiness"
    BINDING_TABLE = "railsync.bank_vault_binding"

    def __init__(self, connection_string: str = "") -> None:
        self._conn_string = sqlserver.connection_string(connection_string)

    def configured(self) -> bool:
        return bool(self._conn_string)

    def _connect(self):
        return sqlserver.connect(self._conn_string)

    def _read_connect(self):
        return sqlserver.connect(
            sqlserver.connection_string(read_only=True), read_only=True
        )

    # ------------------------------------------------------------ verification
    def highest_sequence(self, stream_id: str) -> Optional[int]:
        if not self.configured():
            raise RuntimeError("shadow ledger not configured")
        with self._read_connect() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT max(sequence_number) FROM railsync.bank_shadow_ledger "
                "WHERE stream_id = ?",
                (stream_id,),
            )
            row = cur.fetchone()
        return row[0] if row and row[0] is not None else None

    def _table_exists(
        self, qualified: str
    ) -> Tuple[bool, str]:  # pragma: no cover - live DB
        with self._read_connect() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT CASE WHEN OBJECT_ID(?, 'U') IS NOT NULL THEN 1 ELSE 0 END",
                (qualified,),
            )
            exists = bool(cur.fetchone()[0])
        return exists, f"{qualified} {'present' if exists else 'MISSING'}"

    def verify_primary(self) -> Tuple[bool, str]:
        if not self.configured():
            return False, "ledger datastore not configured"
        from sync_worker import PrimaryLedgerReader

        return PrimaryLedgerReader().verify()

    def verify_shadow(self) -> Tuple[bool, str]:
        if not self.configured():
            return False, "ledger datastore not configured"
        try:  # pragma: no cover - live DB
            ok, detail = self._table_exists(self.SHADOW_TABLE)
            if not ok:
                return (
                    False,
                    detail
                    + " — apply the reviewed migrations/001_sqlserver.sql offline",
                )
            with self._read_connect() as conn, conn.cursor() as cur:
                cur.execute(
                    "SELECT COUNT(*) FROM sys.triggers WHERE parent_id = OBJECT_ID('railsync.bank_shadow_ledger') AND name = 'bank_shadow_ledger_immutable' AND is_disabled = 0"
                )
                if cur.fetchone()[0] != 1:
                    return (
                        False,
                        "shadow ledger immutable-evidence trigger missing or disabled",
                    )
            return True, detail + " (immutable evidence trigger present)"
        except Exception as exc:  # noqa: BLE001
            return False, f"shadow ledger unreachable: {type(exc).__name__}"

    def verify_vault(self, vault_id: str) -> Tuple[bool, str]:
        """Resolve a vault id against the canonical store.

        Reads `fabric.Vaults` only. Any non-canonical vault mirror is a
        stale abandoned mirror whose balances diverge from canonical by hundreds
        of millions, so resolving against it would validate an id using data
        nobody should read.

        Deliberately reports the balance as ASSERTED, never as funds: a vault
        balance is an internal attribution, not money confirmed by a bank.
        """
        if not self.configured():
            return False, "ledger datastore not configured"
        try:  # pragma: no cover - live DB
            with self._read_connect() as conn, conn.cursor() as cur:
                cur.execute(
                    "SELECT [Currency], [IsLocked], [RegulatoryComplianceLevel], [VaultName] "
                    "FROM fabric.Vaults WHERE [Id] = ?",
                    (vault_id,),
                )
                row = cur.fetchone()
                if row is None:
                    return (
                        False,
                        f"{vault_id} is not present in the canonical vault store",
                    )
                currency, is_locked, compliance, name = row

                cur.execute(
                    "SELECT count(*) FROM fabric.VaultBalances WHERE [VaultId] = ?",
                    (vault_id,),
                )
                has_balance_row = cur.fetchone()[0] == 1

            detail = (
                f"resolved: {name or vault_id} ({currency}), "
                f"locked={is_locked}, compliance={compliance}, "
                f"balanceRow={'present' if has_balance_row else 'MISSING'}"
            )
            if currency == "XXX":
                return (
                    False,
                    detail + " — currency is quarantined (XXX); binding refused",
                )
            return True, detail
        except Exception as exc:  # noqa: BLE001
            return False, f"vault lookup failed: {type(exc).__name__}"

    def verify_sync_pipeline(self) -> Tuple[bool, str]:
        if not self.configured():
            return False, "pipeline datastore not configured"
        try:  # pragma: no cover - live DB
            ok, detail = self._table_exists(self.SYNC_TABLE)
            if not ok:
                return False, detail
            with self._read_connect() as conn, conn.cursor() as cur:
                cur.execute(
                    "SELECT count(*) FROM sys.indexes "
                    "WHERE object_id=OBJECT_ID('railsync.bank_ledger_sync') AND name=? "
                    "AND is_unique=1 AND is_disabled=0 AND has_filter=1",
                    ("bank_ledger_sync_single_posting_uq",),
                )
                guarded = cur.fetchone()[0] == 1
            if not guarded:
                return False, (
                    "duplicate-posting guard index missing; the database would allow "
                    "one bank event to post twice"
                )
            return (
                True,
                "sync pipeline wired; duplicate-posting guard enforced by the database",
            )
        except Exception as exc:  # noqa: BLE001
            return False, f"sync pipeline unverifiable: {type(exc).__name__}"

    def verify_reconciliation(self) -> Tuple[bool, str]:
        if not self.configured():
            return False, "reconciliation datastore not configured"
        try:  # pragma: no cover - live DB
            ok, detail = self._table_exists(self.RECON_TABLE)
            return ok, detail
        except Exception as exc:  # noqa: BLE001
            return False, f"reconciliation unverifiable: {type(exc).__name__}"

    # ------------------------------------------------------------- ingestion
    def record_observation(
        self,
        canonical: Mapping[str, Any],
        *,
        raw_hash: str,
        idempotency_key: str,
        correlation_id: str,
        causation_id: Optional[str] = None,
    ) -> Dict[str, Any]:  # pragma: no cover - live DB
        """Append a bank observation. Re-observing returns the existing row.

        A serializable range-locked lookup followed by INSERT makes redelivery
        safe: the second arrival of the same bank event yields ``duplicate=True``
        and the original shadow_id, so no second posting can be scheduled.
        """
        if not self.configured():
            raise RuntimeError("shadow ledger datastore not configured")

        shadow_id = str(uuid.uuid4())
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT shadow_id, ledger_state, reconciliation_state, canonical_sha256, canonical_payload "
                "FROM railsync.bank_shadow_ledger WITH (UPDLOCK, HOLDLOCK) WHERE idempotency_key = ?",
                (idempotency_key,),
            )
            existing = cur.fetchone()
            if existing is None:
                self._insert_observation(
                    cur,
                    shadow_id,
                    canonical,
                    raw_hash,
                    idempotency_key,
                    correlation_id,
                    causation_id,
                )
        if existing is None:
            return {"shadowId": shadow_id, "duplicate": False, "conflict": False}

        presented_hash = canonical_hash(canonical)
        conflict = existing[3] != presented_hash
        envelope_drift = False
        if conflict:
            stored_canonical = existing[4]
            if isinstance(stored_canonical, str):
                stored_canonical = json.loads(stored_canonical)
            if _same_bank_observation(stored_canonical, canonical):
                conflict = False
                envelope_drift = True
        return {
            "shadowId": existing[0],
            "duplicate": True,
            "ledgerState": existing[1],
            "reconciliationState": existing[2],
            "conflict": conflict,
            "envelopeDrift": envelope_drift,
            "storedCanonicalSha256": existing[3],
            "presentedCanonicalSha256": presented_hash,
        }

    @staticmethod
    def _insert_observation(
        cur,
        shadow_id,
        canonical,
        raw_hash,
        idempotency_key,
        correlation_id,
        causation_id,
    ):
        cur.execute(
            """
                INSERT INTO railsync.bank_shadow_ledger (
                    shadow_id, idempotency_key, bank_id, environment,
                    source_node_id, destination_node_id, bank_transaction_id,
                    uetr, end_to_end_id, account_id, value_date, amount, currency,
                    direction, bank_state, event_timestamp, raw_payload_sha256,
                    canonical_sha256, canonical_payload, ledger_state,
                    reconciliation_state, correlation_id, causation_id, schema_version
                ) VALUES (
                    ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CONVERT(datetimeoffset(6), ?),
                    ?, ?, ?, 'CANONICALIZED', 'UNRESOLVED', ?, ?, ?
                )
                """,
            (
                shadow_id,
                idempotency_key,
                canonical["bankId"],
                canonical["environment"],
                canonical["sourceNodeId"],
                canonical["destinationNodeId"],
                canonical["bankTransactionId"],
                canonical["uetr"],
                canonical["endToEndId"],
                canonical["accountId"],
                canonical["valueDate"] or None,
                sqlserver.exact_amount(canonical["amount"]),
                canonical["currency"],
                canonical["direction"],
                canonical["bankState"],
                sqlserver.timestamp(canonical["eventTimestamp"]),
                raw_hash,
                canonical_hash(canonical),
                schemas.canonical_json(canonical),
                correlation_id,
                causation_id,
                canonical["schemaVersion"],
            ),
        )

    def record_sync_attempt(
        self,
        *,
        shadow_id: str,
        idempotency_key: str,
        bank_id: str,
        attempt: int,
        outcome: str,
        correlation_id: str,
        primary_ledger_ref: Optional[str] = None,
        failure_code: Optional[str] = None,
        failure_detail: Optional[str] = None,
        causation_id: Optional[str] = None,
    ) -> Dict[str, Any]:  # pragma: no cover - live DB
        if outcome not in _SYNC_OUTCOMES:
            raise ValueError(f"unknown sync outcome {outcome!r}")
        if not self.configured():
            raise RuntimeError("sync datastore not configured")

        sync_id = str(uuid.uuid4())
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO railsync.bank_ledger_sync (
                    sync_id, shadow_id, idempotency_key, bank_id, attempt, outcome,
                    primary_ledger_ref, failure_code, failure_detail,
                    correlation_id, causation_id, completed_at
                ) SELECT ?,?,?,?,?,?,?,?,?,?,?, SYSUTCDATETIME()
                WHERE NOT EXISTS (
                    SELECT 1 FROM railsync.bank_ledger_sync WITH (UPDLOCK, HOLDLOCK)
                    WHERE shadow_id = ? AND attempt = ? AND outcome = ?
                )
                """,
                (
                    sync_id,
                    shadow_id,
                    idempotency_key,
                    bank_id,
                    attempt,
                    outcome,
                    primary_ledger_ref,
                    failure_code,
                    failure_detail,
                    correlation_id,
                    causation_id,
                    shadow_id,
                    attempt,
                    outcome,
                ),
            )
            cur.execute(
                "SELECT sync_id FROM railsync.bank_ledger_sync WHERE shadow_id=? AND attempt=? AND outcome=?",
                (shadow_id, attempt, outcome),
            )
            sync_id = str(cur.fetchone()[0])
            cur.execute(
                "UPDATE railsync.bank_shadow_ledger SET ledger_state = ?, processing_attempts = ? "
                "WHERE shadow_id = ?",
                (
                    {
                        "POSTED": "SYNCED",
                        "ALREADY_POSTED": "SYNCED",
                        "REJECTED": "SYNC_FAILED",
                        "RETRYABLE_FAILURE": "SYNC_FAILED",
                        "DEAD_LETTERED": "DEAD_LETTERED",
                    }[outcome],
                    attempt,
                    shadow_id,
                ),
            )
        return {"syncId": sync_id, "outcome": outcome}

    def record_reconciliation(
        self,
        *,
        shadow_id: Optional[str],
        bank_id: str,
        environment: str,
        verdict: str,
        source_side: Mapping[str, Any],
        correlation_id: str,
        primary_side: Optional[Mapping[str, Any]] = None,
        ull_side: Optional[Mapping[str, Any]] = None,
        difference: Optional[Mapping[str, Any]] = None,
    ) -> Dict[str, Any]:  # pragma: no cover - live DB
        if verdict not in RECONCILIATION_VERDICTS:
            raise ValueError(f"unknown reconciliation verdict {verdict!r}")
        if not self.configured():
            raise RuntimeError("reconciliation datastore not configured")

        reconciliation_id = str(uuid.uuid4())
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO railsync.bank_reconciliation (
                    reconciliation_id, shadow_id, bank_id, environment, verdict,
                    source_side, primary_side, ull_side, difference, correlation_id
                                ) SELECT ?,?,?,?,?,?,?,?,?,?
                                WHERE NOT EXISTS (
                                        SELECT 1 FROM railsync.bank_reconciliation WITH (UPDLOCK, HOLDLOCK)
                                        WHERE correlation_id = ? AND bank_id = ? AND environment = ?
                                            AND (shadow_id = ? OR (shadow_id IS NULL AND ? IS NULL))
                                            AND verdict = ? AND source_side = ?
                                            AND ISNULL(primary_side, '') = ISNULL(?, '')
                                            AND ISNULL(ull_side, '') = ISNULL(?, '')
                                            AND ISNULL(difference, '') = ISNULL(?, '')
                                )
                """,
                (
                    reconciliation_id,
                    shadow_id,
                    bank_id,
                    environment,
                    verdict,
                    schemas.canonical_json(source_side),
                    schemas.canonical_json(primary_side) if primary_side else None,
                    schemas.canonical_json(ull_side) if ull_side else None,
                    schemas.canonical_json(difference) if difference else None,
                    correlation_id,
                    correlation_id,
                    bank_id,
                    environment,
                    shadow_id,
                    shadow_id,
                    verdict,
                    schemas.canonical_json(source_side),
                    schemas.canonical_json(primary_side) if primary_side else None,
                    schemas.canonical_json(ull_side) if ull_side else None,
                    schemas.canonical_json(difference) if difference else None,
                ),
            )
            cur.execute(
                "SELECT TOP (1) reconciliation_id FROM railsync.bank_reconciliation WHERE correlation_id=? AND bank_id=? AND environment=? AND (shadow_id=? OR (shadow_id IS NULL AND ? IS NULL)) AND verdict=? AND source_side=? AND ISNULL(primary_side, '')=ISNULL(?, '') AND ISNULL(ull_side, '')=ISNULL(?, '') AND ISNULL(difference, '')=ISNULL(?, '') ORDER BY evaluated_at, reconciliation_id",
                (
                    correlation_id,
                    bank_id,
                    environment,
                    shadow_id,
                    shadow_id,
                    verdict,
                    schemas.canonical_json(source_side),
                    schemas.canonical_json(primary_side) if primary_side else None,
                    schemas.canonical_json(ull_side) if ull_side else None,
                    schemas.canonical_json(difference) if difference else None,
                ),
            )
            reconciliation_id = str(cur.fetchone()[0])
            if shadow_id:
                cur.execute(
                    "UPDATE railsync.bank_shadow_ledger SET reconciliation_state = ? WHERE shadow_id = ?",
                    (verdict, shadow_id),
                )
        return {"reconciliationId": reconciliation_id, "verdict": verdict}

    # ------------------------------------------------------------- registry
    def register_node(
        self, descriptor: Mapping[str, Any]
    ) -> None:  # pragma: no cover - live DB
        if not self.configured():
            raise RuntimeError("node registry datastore not configured")
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                UPDATE railsync.bank_agent_node WITH (UPDLOCK, HOLDLOCK)
                SET capabilities=?, schema_versions=?, endpoint_host=?,
                    credential_reference=?, certificate_reference=?, enabled=?, production_enabled=?
                WHERE node_id=?;
                IF @@ROWCOUNT = 0
                INSERT INTO railsync.bank_agent_node (
                    node_id, bank_id, bank_name, bank_swift, node_side, environment,
                    region, tenant_id, cluster, namespace, protocol, api_version,
                    capabilities, schema_versions, endpoint_host, credential_reference,
                    certificate_reference, enabled, production_enabled
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    schemas.canonical_json(descriptor.get("capabilities", [])),
                    schemas.canonical_json(descriptor.get("schemaVersions", [])),
                    descriptor.get("endpointHost"),
                    descriptor.get("credentialReference"),
                    descriptor.get("certificateReference"),
                    bool(descriptor.get("enabled")),
                    bool(descriptor.get("productionEnabled")),
                    descriptor["nodeId"],
                    descriptor["nodeId"],
                    descriptor["bankId"],
                    descriptor["bankName"],
                    descriptor.get("bankSwift"),
                    descriptor["nodeSide"],
                    descriptor["environment"],
                    descriptor["region"],
                    descriptor["tenantId"],
                    descriptor.get("cluster"),
                    descriptor.get("namespace"),
                    descriptor["protocol"],
                    descriptor["apiVersion"],
                    schemas.canonical_json(descriptor.get("capabilities", [])),
                    schemas.canonical_json(descriptor.get("schemaVersions", [])),
                    descriptor.get("endpointHost"),
                    descriptor.get("credentialReference"),
                    descriptor.get("certificateReference"),
                    bool(descriptor.get("enabled")),
                    bool(descriptor.get("productionEnabled")),
                ),
            )

    def record_readiness(
        self,
        *,
        node_id: str,
        bank_id: str,
        environment: str,
        state: str,
        checks: Sequence[Mapping[str, Any]],
        blocking_gaps: Sequence[str],
        correlation_id: str,
    ) -> str:  # pragma: no cover - live DB
        if not self.configured():
            raise RuntimeError("readiness datastore not configured")
        readiness_id = str(uuid.uuid4())
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO railsync.bank_node_readiness (
                    readiness_id, node_id, bank_id, environment, state,
                    checks, blocking_gaps, correlation_id
                ) VALUES (?,?,?,?,?,?,?,?)
                """,
                (
                    readiness_id,
                    node_id,
                    bank_id,
                    environment,
                    state,
                    schemas.canonical_json(list(checks)),
                    schemas.canonical_json(list(blocking_gaps)),
                    correlation_id,
                ),
            )
            cur.execute(
                "UPDATE railsync.bank_agent_node SET last_readiness_at = SYSUTCDATETIME() WHERE node_id = ?",
                (node_id,),
            )
        return readiness_id

    def metrics(self) -> Dict[str, Any]:  # pragma: no cover - live DB
        """Counters for /metrics. Read-only; returns empty when unconfigured."""
        if not self.configured():
            return {}
        out: Dict[str, Any] = {}
        with self._read_connect() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT ledger_state, count(*) FROM railsync.bank_shadow_ledger GROUP BY ledger_state"
            )
            out["shadowLedgerEntriesByState"] = {r[0]: r[1] for r in cur.fetchall()}
            cur.execute(
                "SELECT outcome, count(*) FROM railsync.bank_ledger_sync GROUP BY outcome"
            )
            out["ledgerSyncByOutcome"] = {r[0]: r[1] for r in cur.fetchall()}
            cur.execute(
                "SELECT verdict, count(*) FROM railsync.bank_reconciliation GROUP BY verdict"
            )
            out["reconciliationByVerdict"] = {r[0]: r[1] for r in cur.fetchall()}
            cur.execute(
                "SELECT CONVERT(nvarchar(40), max(completed_at), 127) FROM railsync.bank_ledger_sync WHERE outcome IN ('POSTED','ALREADY_POSTED')"
            )
            out["lastSuccessfulSync"] = cur.fetchone()[0]
            cur.execute(
                "SELECT CONVERT(nvarchar(40), max(evaluated_at), 127) FROM railsync.bank_reconciliation"
            )
            out["lastReconciliation"] = cur.fetchone()[0]
        return out


__all__: List[str] = [
    "CanonicalisationError",
    "LedgerStore",
    "RECONCILIATION_VERDICTS",
    "UnidentifiableEventError",
    "canonical_hash",
    "canonicalize",
    "derive_idempotency_key",
    "is_valid_uetr",
    "normalise_timestamp",
    "raw_payload_hash",
    "reconcile",
]

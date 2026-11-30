"""Append-only, hash-verified receipt store with lineage and idempotency.

Each receipt belongs to a chain identified by (kind, scope, stage) - or by
(kind, scope, item) for ``external-evidence``. A new receipt in an existing
chain must name the current chain head as its predecessor, so evidence can be
superseded or revoked but never silently overwritten or forked.
"""

from __future__ import annotations

import json
import os
import time
import uuid
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterator, List, Mapping, Optional, Tuple

from korenet_infrastructure.release777.canonical import sha256_of
from korenet_infrastructure.release777.domain import scan_prohibited
from korenet_infrastructure.release777.stages import (
    EXTERNAL_EVIDENCE_KIND,
    valid_scopes,
)

PASS = "PASS"
FAIL = "FAIL"
REVOKED = "REVOKED"
RECEIPT_STATUSES = (PASS, FAIL, REVOKED)


class ReceiptError(ValueError):
    """A receipt failed ingress validation."""


class ReceiptConflictError(ReceiptError):
    """An idempotency key was reused with different content."""


class ReceiptLineageError(ReceiptError):
    """A receipt does not extend its chain head."""


class ReceiptIntegrityError(ReceiptError):
    """A stored receipt no longer matches its recorded evidence hash."""


ChainKey = Tuple[str, str, str, str]


@dataclass(frozen=True)
class Receipt:
    receiptId: str
    kind: str
    scope: str
    stage: str
    status: str
    correlationId: str
    idempotencyKey: str
    issuedAtUtc: str
    source: str
    evidence: Dict[str, Any]
    evidenceSha256: str
    predecessorReceiptId: Optional[str] = None
    reason: Optional[str] = None

    @property
    def chain_key(self) -> ChainKey:
        if self.kind == EXTERNAL_EVIDENCE_KIND:
            return (self.kind, self.scope, "*", str(self.evidence.get("item", "")))
        return (self.kind, self.scope, self.stage, "")

    @property
    def issued_at(self) -> datetime:
        return datetime.fromisoformat(self.issuedAtUtc)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "Receipt":
        try:
            return cls(**{name: data.get(name) for name in cls.__dataclass_fields__})
        except TypeError as exc:
            raise ReceiptError(f"malformed receipt: {exc}") from exc


def _receipt_id(fields: Mapping[str, Any]) -> str:
    """Content address over every receipt field except ``receiptId`` itself.

    Any in-place edit of a stored receipt (status, timestamps, reason, lineage,
    evidence) changes this value, so the read path detects it.
    """
    body = {k: v for k, v in fields.items() if k != "receiptId"}
    return "RCPT-K777-" + sha256_of(body).split(":", 1)[1][:32].upper()


# Fields that define a receipt's meaning; an idempotent replay must match them.
_REPLAY_FIELDS = (
    "kind",
    "scope",
    "stage",
    "status",
    "evidenceSha256",
    "source",
    "reason",
)
# A lock older than this was left by a crashed writer (writes take milliseconds).
STALE_LOCK_SECONDS = 300.0


def is_replay(prior: "Receipt", candidate: "Receipt") -> bool:
    """Same idempotency key and same meaning; issue time and predecessor may differ."""
    return (
        prior.idempotencyKey == candidate.idempotencyKey
        and prior.chain_key == candidate.chain_key
        and all(getattr(prior, f) == getattr(candidate, f) for f in _REPLAY_FIELDS)
    )


def build_receipt(
    *,
    kind: str,
    scope: str,
    stage: str,
    status: str,
    evidence: Mapping[str, Any],
    correlation_id: str,
    idempotency_key: str,
    source: str,
    issued_at_utc: Optional[str] = None,
    predecessor_receipt_id: Optional[str] = None,
    reason: Optional[str] = None,
) -> Receipt:
    evidence_dict = dict(evidence)
    evidence_sha = sha256_of(evidence_dict)
    fields: Dict[str, Any] = {
        "kind": kind,
        "scope": scope,
        "stage": stage,
        "status": status,
        "correlationId": correlation_id,
        "idempotencyKey": idempotency_key,
        "issuedAtUtc": issued_at_utc or datetime.now(timezone.utc).isoformat(),
        "source": source,
        "evidence": evidence_dict,
        "evidenceSha256": evidence_sha,
        "predecessorReceiptId": predecessor_receipt_id,
        "reason": reason,
    }
    return Receipt(receiptId=_receipt_id(fields), **fields)


def validate_receipt(receipt: Receipt, manifest: Mapping[str, Any]) -> List[str]:
    """Ingress validation against the manifest. Empty list = valid."""
    errors: List[str] = []
    allowed_kinds = set(manifest["requiredReceipts"]) | {EXTERNAL_EVIDENCE_KIND}
    if receipt.kind not in allowed_kinds:
        errors.append(f"kind {receipt.kind!r} is not a manifest receipt kind")
    if receipt.scope not in valid_scopes(manifest):
        errors.append(f"scope {receipt.scope!r} is not a site, deploy unit or BUNDLE")
    if receipt.stage not in manifest["installSequence"]:
        errors.append(f"stage {receipt.stage!r} is not in installSequence")
    if receipt.status not in RECEIPT_STATUSES:
        errors.append(f"status {receipt.status!r} must be one of {RECEIPT_STATUSES}")
    try:
        uuid.UUID(str(receipt.correlationId))
    except ValueError:
        errors.append("correlationId must be a UUID")
    if not receipt.idempotencyKey or not isinstance(receipt.idempotencyKey, str):
        errors.append("idempotencyKey is required")
    if not receipt.source or not isinstance(receipt.source, str):
        errors.append("source is required")
    try:
        if receipt.issued_at.tzinfo is None:
            errors.append("issuedAtUtc must carry a timezone")
    except (TypeError, ValueError):
        errors.append("issuedAtUtc must be ISO-8601")
    if not isinstance(receipt.evidence, dict) or not receipt.evidence:
        errors.append("evidence must be a non-empty object")
    elif sha256_of(receipt.evidence) != receipt.evidenceSha256:
        errors.append("evidenceSha256 does not match evidence")
    else:
        errors.extend(
            f"prohibited data at {hit}" for hit in scan_prohibited(receipt.evidence)
        )
    free_text = {
        "reason": receipt.reason,
        "source": receipt.source,
        "idempotencyKey": receipt.idempotencyKey,
    }
    errors.extend(f"prohibited data at {hit}" for hit in scan_prohibited(free_text))
    if receipt.receiptId != _receipt_id(receipt.to_dict()):
        errors.append("receiptId does not match the receipt content")
    if receipt.kind == EXTERNAL_EVIDENCE_KIND:
        if receipt.scope != "BUNDLE":
            errors.append("external-evidence receipts must use scope BUNDLE")
        if (
            isinstance(receipt.evidence, dict)
            and receipt.evidence.get("item") not in manifest["pendingLiveEvidence"]
        ):
            errors.append(
                "external-evidence item must exactly match a pendingLiveEvidence entry"
            )
    if receipt.status == REVOKED and (
        not receipt.predecessorReceiptId or not receipt.reason
    ):
        errors.append("REVOKED receipts require predecessorReceiptId and reason")
    return errors


class ReceiptStore:
    """File-backed store: ``<root>/receipts/<receiptId>.json``, written atomically."""

    def __init__(self, root: Path | str) -> None:
        self.root = Path(root)
        self._dir = self.root / "receipts"
        self._dir.mkdir(parents=True, exist_ok=True)

    def all(self) -> List[Receipt]:
        receipts: List[Receipt] = []
        for path in sorted(self._dir.glob("*.json")):
            try:
                receipt = Receipt.from_dict(
                    json.loads(path.read_text(encoding="utf-8"))
                )
            except (OSError, json.JSONDecodeError) as exc:
                raise ReceiptIntegrityError(
                    f"unreadable receipt {path.name}: {exc}"
                ) from exc
            if (
                path.stem != receipt.receiptId
                or receipt.receiptId != _receipt_id(receipt.to_dict())
                or sha256_of(receipt.evidence) != receipt.evidenceSha256
            ):
                raise ReceiptIntegrityError(
                    f"receipt {path.name} failed integrity verification"
                )
            receipts.append(receipt)
        return sorted(receipts, key=lambda r: (r.issuedAtUtc, r.receiptId))

    @staticmethod
    def heads(receipts: List[Receipt]) -> Dict[ChainKey, Receipt]:
        """Current head of every chain; a forked chain is an integrity failure."""
        by_chain: Dict[ChainKey, List[Receipt]] = {}
        for receipt in receipts:
            by_chain.setdefault(receipt.chain_key, []).append(receipt)
        heads: Dict[ChainKey, Receipt] = {}
        for key, chain in by_chain.items():
            referenced = {
                r.predecessorReceiptId for r in chain if r.predecessorReceiptId
            }
            tips = [r for r in chain if r.receiptId not in referenced]
            if len(tips) != 1:
                raise ReceiptLineageError(f"chain {key} has {len(tips)} heads")
            heads[key] = tips[0]
        return heads

    def head(self, chain_key: ChainKey) -> Optional[Receipt]:
        return self.heads(self.all()).get(chain_key)

    @contextmanager
    def _locked(self, timeout_s: float = 30.0) -> Iterator[None]:
        """Exclusive store lock so concurrent ingests cannot fork a chain."""
        lock = self.root / ".store.lock"
        deadline = time.monotonic() + timeout_s
        while True:
            try:
                fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                break
            except FileExistsError:
                try:
                    age = time.time() - lock.stat().st_mtime
                except FileNotFoundError:
                    continue
                if age > STALE_LOCK_SECONDS:
                    # Left by a crashed writer; removing it is safe because every
                    # add re-validates lineage under the lock it then takes.
                    try:
                        os.unlink(lock)
                    except FileNotFoundError:
                        pass
                    continue
                if time.monotonic() >= deadline:
                    raise ReceiptError(
                        f"receipt store {self.root} is locked by another writer ({lock})"
                    )
                time.sleep(0.05)
        try:
            os.write(fd, f"{os.getpid()}\n".encode("ascii"))
            yield
        finally:
            os.close(fd)
            os.unlink(lock)

    def add(self, receipt: Receipt) -> Tuple[Receipt, bool]:
        """Append ``receipt``. Returns (stored receipt, created). Replays are idempotent."""
        with self._locked():
            return self._add_unlocked(receipt)

    def _add_unlocked(self, receipt: Receipt) -> Tuple[Receipt, bool]:
        existing = self.all()
        for prior in existing:
            if prior.idempotencyKey == receipt.idempotencyKey:
                if is_replay(prior, receipt):
                    return prior, False
                raise ReceiptConflictError(
                    f"idempotencyKey {receipt.idempotencyKey!r} already recorded as {prior.receiptId}"
                )
        head = self.heads(existing).get(receipt.chain_key)
        expected = head.receiptId if head else None
        if receipt.predecessorReceiptId != expected:
            raise ReceiptLineageError(
                f"predecessorReceiptId must be {expected!r} for chain {receipt.chain_key}, "
                f"got {receipt.predecessorReceiptId!r}"
            )
        target = self._dir / f"{receipt.receiptId}.json"
        tmp = target.with_suffix(".json.tmp")
        tmp.write_text(
            json.dumps(receipt.to_dict(), indent=2, sort_keys=True), encoding="utf-8"
        )
        os.replace(tmp, target)
        return receipt, True

    def build_revocation(
        self, receipt_id: str, *, reason: str, correlation_id: str, source: str
    ) -> Receipt:
        receipts = self.all()
        target = next((r for r in receipts if r.receiptId == receipt_id), None)
        if target is None:
            raise ReceiptError(f"receipt {receipt_id} not found")
        if self.heads(receipts).get(target.chain_key) is not target:
            raise ReceiptLineageError(
                f"receipt {receipt_id} is not the head of its chain"
            )
        evidence = {"revokes": receipt_id}
        if target.kind == EXTERNAL_EVIDENCE_KIND:
            evidence["item"] = target.evidence.get("item")
        return build_receipt(
            kind=target.kind,
            scope=target.scope,
            stage=target.stage,
            status=REVOKED,
            evidence=evidence,
            correlation_id=correlation_id,
            idempotency_key=f"revoke:{receipt_id}",
            source=source,
            predecessor_receipt_id=receipt_id,
            reason=reason,
        )

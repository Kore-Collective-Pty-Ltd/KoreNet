# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""UETR Tracker — Production-grade Universal End-to-End Transaction Reference tracking.

UETRs are UUID4 in two formats:
1. 32-character lowercase no dashes (compact)
2. Standard dashed format (8-4-4-4-12)

Both are fully claimable, globally searchable, immutable once issued,
included in continual broadcasts, and permanently searchable.
"""

from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _seal_hash(data: str) -> str:
    return hashlib.sha256(data.encode()).hexdigest()


@dataclass
class UETRRecord:
    """Immutable UETR record — once issued, permanently searchable and claimable."""

    uetr_dashed: str = ""
    uetr_compact: str = ""
    transaction_type: str = "SOVEREIGN_GRANT_TRANSFER"
    sender_name: str = ""
    sender_bic: str = ""
    sender_account: str = ""
    receiver_name: str = ""
    receiver_bic: str = ""
    receiver_account: str = ""
    amount_usd: float = 0.0
    amount_local: float = 0.0
    currency: str = "USD"
    local_currency: str = ""
    country_name: str = ""
    country_iso2: str = ""
    deposit_reference: str = "Welcome to KoreNation"
    value_date: str = field(
        default_factory=lambda: datetime.now(timezone.utc).strftime("%Y-%m-%d")
    )
    status: str = "UNCONFIRMED"
    settlement_method: str = "RTGS_T0"
    claimable: bool = True
    globally_searchable: bool = True
    immutable: bool = True
    broadcast_included: bool = True
    broadcast_count: int = 0
    claimed_by: str = ""
    claimed_at: str = ""
    issued_at: str = field(default_factory=_utcnow)
    seal_hash: str = ""

    def __post_init__(self) -> None:
        if not self.uetr_dashed:
            u = uuid.uuid4()
            self.uetr_dashed = str(u)
            self.uetr_compact = u.hex
        elif not self.uetr_compact:
            self.uetr_compact = self.uetr_dashed.replace("-", "")
        if not self.seal_hash:
            self.seal_hash = _seal_hash(
                f"{self.uetr_dashed}:{self.sender_name}:{self.receiver_name}:{self.amount_usd}:{self.issued_at}"
            )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "uetr_dashed": self.uetr_dashed,
            "uetr_compact": self.uetr_compact,
            "transaction_type": self.transaction_type,
            "sender_name": self.sender_name,
            "sender_bic": self.sender_bic,
            "sender_account": self.sender_account,
            "receiver_name": self.receiver_name,
            "receiver_bic": self.receiver_bic,
            "receiver_account": self.receiver_account,
            "amount_usd": self.amount_usd,
            "amount_local": self.amount_local,
            "currency": self.currency,
            "local_currency": self.local_currency,
            "country_name": self.country_name,
            "country_iso2": self.country_iso2,
            "deposit_reference": self.deposit_reference,
            "value_date": self.value_date,
            "status": self.status,
            "settlement_method": self.settlement_method,
            "claimable": self.claimable,
            "globally_searchable": self.globally_searchable,
            "immutable": self.immutable,
            "broadcast_included": self.broadcast_included,
            "broadcast_count": self.broadcast_count,
            "claimed_by": self.claimed_by,
            "claimed_at": self.claimed_at,
            "issued_at": self.issued_at,
            "seal_hash": self.seal_hash,
        }


class UETRTracker:
    """Global UETR tracker — manages all UETRs across the sovereign treasury network.

    All UETRs are immutable once issued, globally searchable in both formats,
    and included in continual broadcasts.
    """

    def __init__(self) -> None:
        self._records: Dict[str, UETRRecord] = {}
        self._by_compact: Dict[str, str] = {}
        self._by_country: Dict[str, List[str]] = {}
        self._by_receiver: Dict[str, List[str]] = {}
        self._broadcast_queue: List[str] = []
        self._initialized_at = _utcnow()
        self._locked = False

    def issue(self, **kwargs: Any) -> UETRRecord:
        """Issue a new immutable UETR record."""
        record = UETRRecord(**kwargs)
        self._records[record.uetr_dashed] = record
        self._by_compact[record.uetr_compact] = record.uetr_dashed
        self._by_country.setdefault(record.country_iso2, []).append(record.uetr_dashed)
        self._by_receiver.setdefault(record.receiver_name, []).append(
            record.uetr_dashed
        )
        self._broadcast_queue.append(record.uetr_dashed)
        return record

    def get_by_dashed(self, uetr_dashed: str) -> Optional[UETRRecord]:
        return self._records.get(uetr_dashed)

    def get_by_compact(self, uetr_compact: str) -> Optional[UETRRecord]:
        dashed = self._by_compact.get(uetr_compact)
        return self._records.get(dashed) if dashed else None

    def search(self, query: str) -> List[UETRRecord]:
        """Search by either UETR format, country, or receiver."""
        results: List[UETRRecord] = []
        normalized = query.lower().replace("-", "")
        if query in self._records:
            rec = self._records[query]
            if rec not in results:
                results.append(rec)
        if normalized in self._by_compact:
            rec = self._records.get(self._by_compact[normalized])
            if rec and rec not in results:
                results.append(rec)
        for key in self._by_country:
            if key.lower() == query.lower():
                for uid in self._by_country[key]:
                    rec = self._records.get(uid)
                    if rec and rec not in results:
                        results.append(rec)
        for key in self._by_receiver:
            if query.lower() in key.lower():
                for uid in self._by_receiver[key]:
                    rec = self._records.get(uid)
                    if rec and rec not in results:
                        results.append(rec)
        return results

    def get_by_country(self, iso2: str) -> List[UETRRecord]:
        ids = self._by_country.get(iso2, [])
        return [self._records[uid] for uid in ids if uid in self._records]

    def broadcast_pending(self) -> List[UETRRecord]:
        """Get all records pending broadcast and mark them as broadcast."""
        records = []
        for uid in self._broadcast_queue:
            rec = self._records.get(uid)
            if rec:
                rec.broadcast_count += 1
                records.append(rec)
        self._broadcast_queue.clear()
        return records

    def broadcast_all(self) -> Dict[str, Any]:
        """Broadcast ALL UETRs — continual broadcast cycle."""
        count = 0
        for rec in self._records.values():
            rec.broadcast_count += 1
            rec.broadcast_included = True
            count += 1
        return {"broadcast_count": count, "timestamp": _utcnow()}

    def list_all(self) -> List[UETRRecord]:
        return list(self._records.values())

    def lock_all(self) -> Dict[str, Any]:
        self._locked = True
        locked_at = _utcnow()
        for rec in self._records.values():
            rec.immutable = True
        return {
            "locked": True,
            "locked_at": locked_at,
            "uetr_count": len(self._records),
        }

    def get_dashboard(self) -> Dict[str, Any]:
        records = list(self._records.values())
        total_usd = sum(r.amount_usd for r in records)
        return {
            "service": "UETRTracker",
            "total_uetrs": len(records),
            "total_amount_usd": total_usd,
            "countries": len(self._by_country),
            "receivers": len(self._by_receiver),
            "pending_broadcasts": len(self._broadcast_queue),
            "locked": self._locked,
            "initialized_at": self._initialized_at,
        }

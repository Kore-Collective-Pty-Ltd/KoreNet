# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""Usance letter of credit service for trade finance."""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords

import json
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _isoformat(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat()


def _parse_datetime(value: str) -> datetime:
    normalized = value.strip()
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    parsed = datetime.fromisoformat(normalized)
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


@dataclass
class TradeFinanceUsanceLCRecordR467:
    record_id: str = field(default_factory=lambda: f"USLC-{uuid.uuid4().hex[:12].upper()}")
    applicant: str = ""
    beneficiary: str = ""
    issuing_bank: str = ""
    advising_bank: str = ""
    currency: str = "USD"
    amount: float = 0.0
    tenor_days: int = 0
    lc_number: str = field(default_factory=lambda: f"LC-{uuid.uuid4().hex[:10].upper()}")
    incoterm: str = ""
    goods_description: str = ""
    latest_shipment_date: str = ""
    issue_date: str = field(default_factory=lambda: _isoformat(_utc_now()))
    maturity_date: str = ""
    status: str = "ISSUED"
    discrepancy_reason: str = ""
    documents_received_at: str = ""
    settled_at: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=lambda: _isoformat(_utc_now()))
    updated_at: str = field(default_factory=lambda: _isoformat(_utc_now()))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "record_id": self.record_id,
            "applicant": self.applicant,
            "beneficiary": self.beneficiary,
            "issuing_bank": self.issuing_bank,
            "advising_bank": self.advising_bank,
            "currency": self.currency,
            "amount": self.amount,
            "tenor_days": self.tenor_days,
            "lc_number": self.lc_number,
            "incoterm": self.incoterm,
            "goods_description": self.goods_description,
            "latest_shipment_date": self.latest_shipment_date,
            "issue_date": self.issue_date,
            "maturity_date": self.maturity_date,
            "status": self.status,
            "discrepancy_reason": self.discrepancy_reason,
            "documents_received_at": self.documents_received_at,
            "settled_at": self.settled_at,
            "metadata": self.metadata,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


class TradeFinanceUsanceLCR467:
    """In-memory usance LC service with issuance, document handling, and settlement lifecycle."""

    def __init__(self, persistence_file: str | Path | None = None) -> None:
        self._records: Dict[str, TradeFinanceUsanceLCRecordR467] = {}
        self._audit: List[Dict[str, Any]] = []
        self._initialized_at = _isoformat(_utc_now())
        self._persistence_file = Path(persistence_file) if persistence_file else self._default_persistence_file()
        self._load_state()

    def issue_lc(
        self,
        *,
        applicant: str,
        beneficiary: str,
        issuing_bank: str,
        amount: float,
        tenor_days: int,
        currency: str = "USD",
        advising_bank: str = "",
        incoterm: str = "",
        goods_description: str = "",
        latest_shipment_date: str = "",
        issue_date: str | None = None,
        metadata: Dict[str, Any] | None = None,
    ) -> TradeFinanceUsanceLCRecordR467:
        if amount <= 0:
            raise ValueError("Usance LC amount must be greater than zero")
        if tenor_days <= 0:
            raise ValueError("Usance LC tenor_days must be greater than zero")
        if not applicant.strip() or not beneficiary.strip() or not issuing_bank.strip():
            raise ValueError("applicant, beneficiary, and issuing_bank are required")

        issue_dt = _parse_datetime(issue_date) if issue_date else _utc_now()
        maturity_dt = issue_dt + timedelta(days=tenor_days)
        record = TradeFinanceUsanceLCRecordR467(
            applicant=applicant,
            beneficiary=beneficiary,
            issuing_bank=issuing_bank,
            advising_bank=advising_bank,
            currency=currency,
            amount=float(amount),
            tenor_days=int(tenor_days),
            incoterm=incoterm,
            goods_description=goods_description,
            latest_shipment_date=latest_shipment_date,
            issue_date=_isoformat(issue_dt),
            maturity_date=_isoformat(maturity_dt),
            metadata=dict(metadata or {}),
        )
        self._records[record.record_id] = record
        self._append_audit("ISSUE", record)
        self._save_state()
        return record

    def create(self, **kwargs: Any) -> TradeFinanceUsanceLCRecordR467:
        return self.issue_lc(**kwargs)

    def get(self, record_id: str) -> Optional[TradeFinanceUsanceLCRecordR467]:
        return self._records.get(record_id)

    def list_all(self) -> List[TradeFinanceUsanceLCRecordR467]:
        return list(self._records.values())

    def accept_documents(
        self,
        record_id: str,
        *,
        accepted_at: str | None = None,
        metadata: Dict[str, Any] | None = None,
    ) -> TradeFinanceUsanceLCRecordR467:
        record = self._require_record(record_id)
        if record.status not in {"ISSUED", "DISCREPANT"}:
            raise ValueError(f"Cannot accept documents from status {record.status}")

        accepted_dt = _parse_datetime(accepted_at) if accepted_at else _utc_now()
        # Documents-accepted is an internal document-workflow milestone in this
        # system of record, not a rail/settlement claim: the W17 UNVERIFIED
        # relabel stalled the state machine (no LC could ever mature or settle).
        record.status = "DOCUMENTS_ACCEPTED"
        record.documents_received_at = _isoformat(accepted_dt)
        record.discrepancy_reason = ""
        if metadata:
            record.metadata.update(metadata)
        self._touch(record)
        self._append_audit("DOCUMENTS_ACCEPTED", record)
        self._save_state()
        return record

    def mark_discrepancy(
        self,
        record_id: str,
        reason: str,
        *,
        audit_context: Dict[str, Any] | None = None,
    ) -> TradeFinanceUsanceLCRecordR467:
        if not reason.strip():
            raise ValueError("Discrepancy reason is required")
        record = self._require_record(record_id)
        if record.status not in {"ISSUED", "DOCUMENTS_ACCEPTED"}:
            raise ValueError(f"Cannot mark discrepancy from status {record.status}")

        record.status = "DISCREPANT"
        record.discrepancy_reason = reason.strip()
        self._touch(record)
        audit_entry = {"reason": record.discrepancy_reason}
        if audit_context:
            audit_entry.update(audit_context)
        self._append_audit("DISCREPANCY", record, audit_entry)
        self._save_state()
        return record

    def mark_matured(
        self,
        record_id: str,
        *,
        matured_at: str | None = None,
        audit_context: Dict[str, Any] | None = None,
    ) -> TradeFinanceUsanceLCRecordR467:
        record = self._require_record(record_id)
        if record.status != "DOCUMENTS_ACCEPTED":
            raise ValueError(f"Cannot mature LC from status {record.status}")

        matured_dt = _parse_datetime(matured_at) if matured_at else _utc_now()
        if matured_dt < _parse_datetime(record.maturity_date):
            raise ValueError("Cannot mark matured before maturity_date")

        record.status = "MATURED"
        self._touch(record, matured_dt)
        self._append_audit("MATURED", record, audit_context)
        self._save_state()
        return record

    def settle(
        self,
        record_id: str,
        *,
        settled_at: str | None = None,
        settlement_reference: str = "",
        audit_context: Dict[str, Any] | None = None,
    ) -> TradeFinanceUsanceLCRecordR467:
        record = self._require_record(record_id)
        if record.status not in {"DOCUMENTS_ACCEPTED", "MATURED"}:
            raise ValueError(f"Cannot settle LC from status {record.status}")

        settlement_dt = _parse_datetime(settled_at) if settled_at else _utc_now()
        maturity_dt = _parse_datetime(record.maturity_date)
        if settlement_dt < maturity_dt and record.status != "MATURED":
            raise ValueError("Usance LC cannot be settled before maturity_date unless already marked matured")

        record.status = "UNCONFIRMED"
        record.settled_at = _isoformat(settlement_dt)
        if settlement_reference.strip():
            record.metadata["settlement_reference"] = settlement_reference.strip()
        self._touch(record, settlement_dt)
        self._append_audit("SETTLED", record, audit_context)
        self._save_state()
        return record

    def get_dashboard(self) -> Dict[str, Any]:
        status_breakdown: Dict[str, int] = {}
        total_exposure = 0.0
        pending_settlement = 0.0
        for record in self._records.values():
            status_breakdown[record.status] = status_breakdown.get(record.status, 0) + 1
            total_exposure += record.amount
            if record.status != "SETTLED":
                pending_settlement += record.amount
        return {
            "service": "TradeFinanceUsanceLCR467",
            "total": len(self._records),
            "initialized_at": self._initialized_at,
            "status_breakdown": status_breakdown,
            "total_exposure": total_exposure,
            "pending_settlement": pending_settlement,
            "audit_entries": len(self._audit),
            "records": [record.to_dict() for record in self._records.values()],
        }

    def get_audit_log(self) -> List[Dict[str, Any]]:
        return list(self._audit)

    def _require_record(self, record_id: str) -> TradeFinanceUsanceLCRecordR467:
        record = self.get(record_id)
        if record is None:
            raise KeyError(f"Unknown usance LC record_id: {record_id}")
        return record

    def _default_persistence_file(self) -> Path:
        repo_root = Path(__file__).resolve().parents[2]
        return repo_root / "artifacts" / "trade_finance" / "usance_lc_store_r467.json"

    def _load_state(self) -> None:
        if not self._persistence_file.exists():
            return

        payload = json.loads(self._persistence_file.read_text(encoding="utf-8"))
        self._initialized_at = payload.get("initialized_at", self._initialized_at)
        self._audit = list(payload.get("audit", []))
        self._records = {
            record_data["record_id"]: TradeFinanceUsanceLCRecordR467(**record_data)
            for record_data in payload.get("records", [])
        }

    def _save_state(self) -> None:
        self._persistence_file.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "initialized_at": self._initialized_at,
            "saved_at": _isoformat(_utc_now()),
            "records": [record.to_dict() for record in self._records.values()],
            "audit": self._audit,
        }
        self._persistence_file.write_text(
            json.dumps(payload, indent=2, sort_keys=True),
            encoding="utf-8",
        )

    def _touch(self, record: TradeFinanceUsanceLCRecordR467, at: datetime | None = None) -> None:
        record.updated_at = _isoformat(at or _utc_now())

    def _append_audit(
        self,
        action: str,
        record: TradeFinanceUsanceLCRecordR467,
        extra: Dict[str, Any] | None = None,
    ) -> None:
        entry = {
            "action": action,
            "record_id": record.record_id,
            "lc_number": record.lc_number,
            "status": record.status,
            "ts": record.updated_at,
        }
        if extra:
            entry.update(extra)
        self._audit.append(entry)
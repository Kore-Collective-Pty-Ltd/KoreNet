# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
Transaction Search & Filtering — Round 9 Feature 4.

Full-text search, multi-field filtering, date range queries,
amount range filtering, pagination, and saved search templates.
"""

from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

from korenet_infrastructure.services.scaffold_persistence import (
    ScaffoldPersistedDict,
    ScaffoldPersistedRecords,
)


class SortField(Enum):
    CREATED_AT = "CREATED_AT"
    AMOUNT = "AMOUNT"
    STATUS = "STATUS"
    SENDER = "SENDER"
    RECEIVER = "RECEIVER"


class SortOrder(Enum):
    ASC = "ASC"
    DESC = "DESC"


@dataclass
class SearchFilter:
    query: str = ""
    status: Optional[str] = None
    sender_bic: Optional[str] = None
    receiver_bic: Optional[str] = None
    currency: Optional[str] = None
    rail_type: Optional[str] = None
    min_amount: Optional[float] = None
    max_amount: Optional[float] = None
    from_date: Optional[str] = None
    to_date: Optional[str] = None
    kore_id: Optional[str] = None
    uetr: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        result: Dict[str, Any] = {}
        if self.query:
            result["query"] = self.query
        if self.status:
            result["status"] = self.status
        if self.sender_bic:
            result["sender_bic"] = self.sender_bic
        if self.receiver_bic:
            result["receiver_bic"] = self.receiver_bic
        if self.currency:
            result["currency"] = self.currency
        if self.rail_type:
            result["rail_type"] = self.rail_type
        if self.min_amount is not None:
            result["min_amount"] = self.min_amount
        if self.max_amount is not None:
            result["max_amount"] = self.max_amount
        if self.from_date:
            result["from_date"] = self.from_date
        if self.to_date:
            result["to_date"] = self.to_date
        if self.kore_id:
            result["kore_id"] = self.kore_id
        if self.uetr:
            result["uetr"] = self.uetr
        return result


@dataclass
class TransactionRecord:
    record_id: str
    kore_id: str
    uetr: str
    sender_bic: str
    receiver_bic: str
    amount: float
    currency: str = "ZAR"
    status: str = "NOT_EVIDENCED"
    rail_type: str = "EFT"
    sender_name: str = ""
    receiver_name: str = ""
    reference: str = ""
    created_at: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "record_id": self.record_id,
            "kore_id": self.kore_id,
            "uetr": self.uetr,
            "sender_bic": self.sender_bic,
            "receiver_bic": self.receiver_bic,
            "amount": self.amount,
            "currency": self.currency,
            "status": self.status,
            "rail_type": self.rail_type,
            "sender_name": self.sender_name,
            "receiver_name": self.receiver_name,
            "reference": self.reference,
            "created_at": self.created_at,
        }


@dataclass
class SearchResult:
    search_id: str
    total_count: int
    page: int
    page_size: int
    records: List[TransactionRecord]
    filters_applied: Dict[str, Any]
    executed_at: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "search_id": self.search_id,
            "total_count": self.total_count,
            "page": self.page,
            "page_size": self.page_size,
            "records": [r.to_dict() for r in self.records],
            "filters_applied": self.filters_applied,
            "executed_at": self.executed_at,
        }


@dataclass
class SavedSearch:
    saved_id: str
    name: str
    filters: SearchFilter
    created_by: str = ""
    created_at: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "saved_id": self.saved_id,
            "name": self.name,
            "filters": self.filters.to_dict(),
            "created_by": self.created_by,
            "created_at": self.created_at,
        }

    @classmethod
    def from_dict(cls, payload: Dict[str, Any]) -> "SavedSearch":
        raw_filters = payload.get("filters") or {}
        filters = SearchFilter(**raw_filters) if isinstance(raw_filters, dict) else SearchFilter()
        return cls(
            saved_id=str(payload.get("saved_id", "")),
            name=str(payload.get("name", "")),
            filters=filters,
            created_by=str(payload.get("created_by", "")),
            created_at=str(payload.get("created_at", "")),
        )


class TransactionSearchEngine:
    """Full-text transaction search with multi-field filtering and pagination."""

    def __init__(self) -> None:
        self._records = ScaffoldPersistedRecords(
            "transaction_search",
            TransactionRecord,
            id_field="record_id",
        )
        self._saved_searches = ScaffoldPersistedDict(
            "transaction_search_saved",
            SavedSearch,
            id_field="saved_id",
        )
        self._search_count: int = 0
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def index_transaction(
        self,
        kore_id: str,
        uetr: str,
        sender_bic: str,
        receiver_bic: str,
        amount: float,
        currency: str = "ZAR",
        status: str = "NOT_EVIDENCED",
        rail_type: str = "EFT",
        sender_name: str = "",
        receiver_name: str = "",
        reference: str = "",
    ) -> TransactionRecord:
        rid = f"TXR-{uuid.uuid4().hex[:10]}"
        now = datetime.now(timezone.utc).isoformat()
        record = TransactionRecord(
            record_id=rid,
            kore_id=kore_id,
            uetr=uetr,
            sender_bic=sender_bic,
            receiver_bic=receiver_bic,
            amount=amount,
            currency=currency,
            status=status,
            rail_type=rail_type,
            sender_name=sender_name,
            receiver_name=receiver_name,
            reference=reference,
            created_at=now,
        )
        self._records.append(record)
        return record

    def search(
        self,
        query: str = "",
        status: Optional[str] = None,
        sender_bic: Optional[str] = None,
        receiver_bic: Optional[str] = None,
        currency: Optional[str] = None,
        rail_type: Optional[str] = None,
        min_amount: Optional[float] = None,
        max_amount: Optional[float] = None,
        kore_id: Optional[str] = None,
        uetr: Optional[str] = None,
        page: int = 1,
        page_size: int = 50,
        sort_by: str = "CREATED_AT",
        sort_order: str = "DESC",
    ) -> SearchResult:
        self._search_count += 1
        results = self._records.list_all()

        if query:
            q = query.lower()
            results = [r for r in results if (
                q in r.kore_id.lower()
                or q in r.uetr.lower()
                or q in r.sender_name.lower()
                or q in r.receiver_name.lower()
                or q in r.reference.lower()
                or q in r.sender_bic.lower()
                or q in r.receiver_bic.lower()
            )]
        if status:
            results = [r for r in results if r.status == status]
        if sender_bic:
            results = [r for r in results if r.sender_bic == sender_bic]
        if receiver_bic:
            results = [r for r in results if r.receiver_bic == receiver_bic]
        if currency:
            results = [r for r in results if r.currency == currency]
        if rail_type:
            results = [r for r in results if r.rail_type == rail_type]
        if min_amount is not None:
            results = [r for r in results if r.amount >= min_amount]
        if max_amount is not None:
            results = [r for r in results if r.amount <= max_amount]
        if kore_id:
            results = [r for r in results if r.kore_id == kore_id]
        if uetr:
            results = [r for r in results if r.uetr == uetr]

        reverse = sort_order == "DESC"
        if sort_by == "AMOUNT":
            results.sort(key=lambda r: r.amount, reverse=reverse)
        elif sort_by == "STATUS":
            results.sort(key=lambda r: r.status, reverse=reverse)
        else:
            results.sort(key=lambda r: r.created_at, reverse=reverse)

        total = len(results)
        start = (page - 1) * page_size
        end = start + page_size
        page_results = results[start:end]

        filters = SearchFilter(
            query=query, status=status, sender_bic=sender_bic,
            receiver_bic=receiver_bic, currency=currency, rail_type=rail_type,
            min_amount=min_amount, max_amount=max_amount, kore_id=kore_id, uetr=uetr,
        )

        return SearchResult(
            search_id=f"SRC-{uuid.uuid4().hex[:10]}",
            total_count=total,
            page=page,
            page_size=page_size,
            records=page_results,
            filters_applied=filters.to_dict(),
            executed_at=datetime.now(timezone.utc).isoformat(),
        )

    def save_search(
        self,
        name: str,
        filters: Dict[str, Any],
        created_by: str = "",
    ) -> SavedSearch:
        sid = f"SVS-{uuid.uuid4().hex[:10]}"
        sf = SearchFilter(**{k: v for k, v in filters.items() if hasattr(SearchFilter, k)})
        saved = SavedSearch(
            saved_id=sid,
            name=name,
            filters=sf,
            created_by=created_by,
            created_at=datetime.now(timezone.utc).isoformat(),
        )
        self._saved_searches[sid] = saved
        return saved

    def execute_saved_search(self, saved_id: str, page: int = 1, page_size: int = 50) -> SearchResult:
        if saved_id not in self._saved_searches:
            raise ValueError(f"Saved search {saved_id} not found")
        saved = self._saved_searches[saved_id]
        f = saved.filters
        return self.search(
            query=f.query, status=f.status, sender_bic=f.sender_bic,
            receiver_bic=f.receiver_bic, currency=f.currency, rail_type=f.rail_type,
            min_amount=f.min_amount, max_amount=f.max_amount,
            kore_id=f.kore_id, uetr=f.uetr, page=page, page_size=page_size,
        )

    def delete_saved_search(self, saved_id: str) -> SavedSearch:
        if saved_id not in self._saved_searches:
            raise ValueError(f"Saved search {saved_id} not found")
        return self._saved_searches.pop(saved_id)

    def list_saved_searches(self) -> List[SavedSearch]:
        return list(self._saved_searches.values())

    def get_record(self, record_id: str) -> TransactionRecord:
        record = self._records.get_by_id(record_id)
        if record is None:
            raise ValueError(f"Record {record_id} not found")
        return record

    def generate_seed_data(self, count: int = 50) -> int:
        bics = ["SBZAZAJJ", "FIRNZAJJ", "NEDSZAJJ", "ABSAZAJJ", "CABORABJJ", "IVESZAJJ"]
        names = ["Standard Bank", "FNB", "Nedbank", "ABSA", "Capitec", "Investec"]
        rails = ["EFT", "RTGS", "PAYSHAP"]
        statuses = ["COMPLETED", "PENDING", "FAILED", "REVERSED"]
        for idx in range(count):
            si = idx % len(bics)
            ri = (idx + 1) % len(bics)
            self.index_transaction(
                kore_id=f"KID-TXN-{uuid.uuid4().hex[:8]}",
                uetr=str(uuid.uuid4()),
                sender_bic=bics[si],
                receiver_bic=bics[ri],
                amount=round(10.0 + (idx * 1000.0) % 499990.0, 2),
                status=statuses[idx % len(statuses)],
                rail_type=rails[idx % len(rails)],
                sender_name=names[si],
                receiver_name=names[ri],
                reference=f"REF-{uuid.uuid4().hex[:6]}",
            )
        return count

    def get_dashboard(self) -> Dict[str, Any]:
        return {
            "total_records": len(self._records.list_all()),
            "total_searches": self._search_count,
            "saved_searches": len(self._saved_searches),
            "total_amount": sum(r.amount for r in self._records.list_all()),
            "currencies": list({r.currency for r in self._records.list_all()}),
            "rail_types": list({r.rail_type for r in self._records.list_all()}),
            "statuses": list({r.status for r in self._records.list_all()}),
            "initialized_at": self._initialized_at,
        }

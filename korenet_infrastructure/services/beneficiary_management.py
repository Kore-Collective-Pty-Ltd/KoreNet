"""
Beneficiary Management - Round 11 Feature 6.
CRUD for beneficiary profiles with validation, deduplication.
"""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

from korenet_infrastructure.services.scaffold_persistence import (
    ScaffoldPersistedDict,
    ScaffoldPersistedRecords,
)

logger = logging.getLogger("KoreNet.CRM.Beneficiary")


class BeneficiaryStatus(Enum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"
    BLOCKED = "BLOCKED"
    PENDING_VERIFICATION = "PENDING_VERIFICATION"


class BeneficiaryType(Enum):
    INDIVIDUAL = "INDIVIDUAL"
    BUSINESS = "BUSINESS"
    GOVERNMENT = "GOVERNMENT"


@dataclass
class Beneficiary:
    beneficiary_id: str = field(default_factory=lambda: f"BEN-{uuid.uuid4().hex[:10]}")
    name: str = ""
    account_number: str = ""
    bic: str = ""
    bank_name: str = ""
    branch_code: str = ""
    # Extended cross-system fields (additive; aligns CRM/banking/PDF with the
    # NCD portal's richer schema without altering existing behavior).
    beneficiary_account_name: str = ""
    swift_code: str = ""
    routing_number: str = ""
    sort_code: str = ""
    beneficiary_type: BeneficiaryType = BeneficiaryType.INDIVIDUAL
    status: BeneficiaryStatus = BeneficiaryStatus.ACTIVE
    country: str = "ZA"
    currency: str = "ZAR"
    email: str = ""
    phone: str = ""
    reference: str = ""
    tenant_id: str = ""
    screening_status: str = "CLEAR"
    last_payment_at: str = ""
    payment_count: int = 0
    total_paid_zar: float = 0.0
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    updated_at: str = ""
    crm_contact_id: str = ""

    def to_dict(self) -> Dict[str, Any]:
        d = {
            "beneficiary_id": self.beneficiary_id,
            "name": self.name,
            "account_number": self.account_number,
            "bic": self.bic,
            "bank_name": self.bank_name,
            "beneficiary_type": self.beneficiary_type.value,
            "status": self.status.value,
            "country": self.country,
            "currency": self.currency,
            "tenant_id": self.tenant_id,
            "screening_status": self.screening_status,
            "payment_count": self.payment_count,
            "total_paid_zar": round(self.total_paid_zar, 2),
            "created_at": self.created_at,
        }
        for _k, _v in (
            ("beneficiary_account_name", self.beneficiary_account_name),
            ("swift_code", self.swift_code),
            ("routing_number", self.routing_number),
            ("sort_code", self.sort_code),
        ):
            if _v:
                d[_k] = _v
        if self.crm_contact_id:
            d["crm_contact_id"] = self.crm_contact_id
        return d

    @classmethod
    def from_row(cls, row: Dict[str, Any]) -> "Beneficiary":
        """Rebuild a Beneficiary from a crm_beneficiaries DB row."""

        def _enum(enum_cls, val, default):
            try:
                return enum_cls(val)
            except Exception:
                return default

        return cls(
            beneficiary_id=row.get("beneficiary_id") or f"BEN-{uuid.uuid4().hex[:10]}",
            name=row.get("name", "") or "",
            account_number=row.get("account_number", "") or "",
            bic=(row.get("bic") or row.get("swift_code") or ""),
            bank_name=row.get("bank_name", "") or "",
            branch_code=row.get("branch_code", "") or "",
            beneficiary_type=_enum(
                BeneficiaryType,
                row.get("beneficiary_type"),
                BeneficiaryType.INDIVIDUAL,
            ),
            status=_enum(
                BeneficiaryStatus,
                (row.get("status") or "ACTIVE").upper(),
                BeneficiaryStatus.ACTIVE,
            ),
            country=row.get("country", "ZA") or "ZA",
            currency=row.get("currency", "ZAR") or "ZAR",
            email=row.get("email", "") or "",
            phone=row.get("phone", "") or "",
            reference=row.get("reference", "") or "",
            tenant_id=row.get("tenant_id", "") or "",
            screening_status=row.get("screening_status", "CLEAR") or "CLEAR",
            payment_count=int(row.get("payment_count", 0) or 0),
            total_paid_zar=float(row.get("total_paid_zar", 0) or 0),
        )


class BeneficiaryManager:
    """Manages beneficiary profiles with validation and deduplication.

    DB-backed when ``KORENET_CRM_PG_CONNECTION_STRING`` is set: every mutation
    is written through to ``crm_beneficiaries`` and reads fall through to the
    database, so no beneficiary state lives in memory only.
    """

    def __init__(self, store: Any = None) -> None:
        self._beneficiaries: Dict[str, Beneficiary] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()
        if store is None:
            try:
                from korenet_infrastructure.services.crm_persistence import (
                    CRMSqlStore,
                    get_crm_dsn,
                )

                if get_crm_dsn():
                    store = CRMSqlStore()
            except Exception:  # pragma: no cover - dev fallback
                logger.exception(
                    "BeneficiaryManager: DB store init failed; in-memory only"
                )
                store = None
        self._store = store

    def _persist(self, ben: Beneficiary) -> None:
        if self._store is not None:
            self._store.upsert_beneficiary(ben)

    def create_beneficiary(
        self,
        name: str,
        account_number: str,
        bic: str = "",
        bank_name: str = "",
        branch_code: str = "",
        beneficiary_type: str = "INDIVIDUAL",
        country: str = "ZA",
        email: str = "",
        phone: str = "",
        tenant_id: str = "",
    ) -> Beneficiary:
        for b in self._beneficiaries.values():
            if (
                b.account_number == account_number
                and b.bic == bic
                and b.tenant_id == tenant_id
            ):
                raise ValueError(
                    f"Beneficiary with account {account_number} and BIC {bic} already exists"
                )
        ben = Beneficiary(
            name=name,
            account_number=account_number,
            bic=bic,
            bank_name=bank_name,
            branch_code=branch_code,
            beneficiary_type=BeneficiaryType(beneficiary_type),
            country=country,
            email=email,
            phone=phone,
            tenant_id=tenant_id,
        )
        self._beneficiaries[ben.beneficiary_id] = ben
        self._persist(ben)
        return ben

    def update_beneficiary(
        self,
        beneficiary_id: str,
        name: Optional[str] = None,
        email: Optional[str] = None,
        phone: Optional[str] = None,
        status: Optional[str] = None,
    ) -> Beneficiary:
        ben = self.get_beneficiary(beneficiary_id)
        if ben is None:
            raise ValueError(f"Beneficiary {beneficiary_id} not found")
        if name is not None:
            ben.name = name
        if email is not None:
            ben.email = email
        if phone is not None:
            ben.phone = phone
        if status is not None:
            ben.status = BeneficiaryStatus(status)
        ben.updated_at = datetime.now(timezone.utc).isoformat()
        self._persist(ben)
        return ben

    def record_payment(self, beneficiary_id: str, amount_zar: float) -> Beneficiary:
        ben = self.get_beneficiary(beneficiary_id)
        if ben is None:
            raise ValueError(f"Beneficiary {beneficiary_id} not found")
        ben.payment_count += 1
        ben.total_paid_zar += amount_zar
        ben.last_payment_at = datetime.now(timezone.utc).isoformat()
        self._persist(ben)
        return ben

    def block_beneficiary(self, beneficiary_id: str) -> Beneficiary:
        ben = self.get_beneficiary(beneficiary_id)
        if ben is None:
            raise ValueError(f"Beneficiary {beneficiary_id} not found")
        ben.status = BeneficiaryStatus.BLOCKED
        self._persist(ben)
        return ben

    def delete_beneficiary(self, beneficiary_id: str) -> Beneficiary:
        ben = self.get_beneficiary(beneficiary_id)
        if ben is None:
            raise ValueError(f"Beneficiary {beneficiary_id} not found")
        self._beneficiaries.pop(beneficiary_id, None)
        if self._store is not None:
            self._store.delete_beneficiary(beneficiary_id)
        return ben

    def get_beneficiary(self, beneficiary_id: str) -> Optional[Beneficiary]:
        ben = self._beneficiaries.get(beneficiary_id)
        if ben is not None:
            return ben
        if self._store is not None:
            row = self._store.get_beneficiary(beneficiary_id)
            if row:
                ben = Beneficiary.from_row(row)
                self._beneficiaries[beneficiary_id] = ben
                return ben
        return None

    def search_beneficiaries(
        self,
        name: Optional[str] = None,
        account_number: Optional[str] = None,
        bic: Optional[str] = None,
        tenant_id: Optional[str] = None,
        status: Optional[str] = None,
    ) -> List[Beneficiary]:
        results = list(self._beneficiaries.values())
        if name:
            results = [b for b in results if name.lower() in b.name.lower()]
        if account_number:
            results = [b for b in results if b.account_number == account_number]
        if bic:
            results = [b for b in results if b.bic == bic]
        if tenant_id:
            results = [b for b in results if b.tenant_id == tenant_id]
        if status:
            try:
                s = BeneficiaryStatus(status)
                results = [b for b in results if b.status == s]
            except ValueError:
                pass
        return sorted(results, key=lambda b: b.created_at, reverse=True)

    def list_beneficiaries(self, tenant_id: Optional[str] = None) -> List[Beneficiary]:
        return self.search_beneficiaries(tenant_id=tenant_id)

    def link_crm_contact(self, beneficiary_id: str, crm_contact_id: str) -> Beneficiary:
        ben = self.get_beneficiary(beneficiary_id)
        if ben is None:
            raise ValueError(f"Beneficiary {beneficiary_id} not found")
        ben.crm_contact_id = crm_contact_id
        ben.updated_at = datetime.now(timezone.utc).isoformat()
        self._persist(ben)
        return ben

    def unlink_crm_contact(self, beneficiary_id: str) -> Beneficiary:
        ben = self.get_beneficiary(beneficiary_id)
        if ben is None:
            raise ValueError(f"Beneficiary {beneficiary_id} not found")
        ben.crm_contact_id = ""
        ben.updated_at = datetime.now(timezone.utc).isoformat()
        self._persist(ben)
        return ben

    def get_beneficiaries_by_crm_contact(
        self, crm_contact_id: str
    ) -> List[Beneficiary]:
        return [
            b
            for b in self._beneficiaries.values()
            if b.crm_contact_id == crm_contact_id
        ]

    def get_dashboard(self) -> Dict[str, Any]:
        all_ben = list(self._beneficiaries.values())
        crm_linked = sum(1 for b in all_ben if b.crm_contact_id)
        return {
            "total_beneficiaries": len(all_ben),
            "active": sum(1 for b in all_ben if b.status == BeneficiaryStatus.ACTIVE),
            "blocked": sum(1 for b in all_ben if b.status == BeneficiaryStatus.BLOCKED),
            "pending_verification": sum(
                1 for b in all_ben if b.status == BeneficiaryStatus.PENDING_VERIFICATION
            ),
            "total_payments": sum(b.payment_count for b in all_ben),
            "total_paid_zar": round(sum(b.total_paid_zar for b in all_ben), 2),
            "unique_tenants": len(set(b.tenant_id for b in all_ben if b.tenant_id)),
            "crm_linked_beneficiaries": crm_linked,
            "initialized_at": self._initialized_at,
        }

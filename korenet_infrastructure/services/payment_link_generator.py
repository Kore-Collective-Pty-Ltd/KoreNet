"""
Payment Link Generator - Round 11 Feature 5.
Create shareable payment links with expiry, amount limits, tracking.
"""

from __future__ import annotations

import secrets
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

from korenet_infrastructure.services.scaffold_persistence import (
    ScaffoldPersistedDict,
    ScaffoldPersistedRecords,
)


class LinkStatus(Enum):
    ACTIVE = "ACTIVE"
    EXPIRED = "EXPIRED"
    PAID = "PAID"
    CANCELLED = "CANCELLED"


@dataclass
class PaymentLink:
    link_id: str = field(default_factory=lambda: f"PLK-{uuid.uuid4().hex[:10]}")
    short_code: str = ""
    amount_zar: float = 0.0
    currency: str = "ZAR"
    description: str = ""
    beneficiary_name: str = ""
    beneficiary_account: str = ""
    beneficiary_bic: str = ""
    status: LinkStatus = LinkStatus.ACTIVE
    max_uses: int = 1
    use_count: int = 0
    expires_at: str = ""
    created_by: str = ""
    tenant_id: str = ""
    metadata: Dict[str, str] = field(default_factory=dict)
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "link_id": self.link_id,
            "short_code": self.short_code,
            "url": f"https://pay.korenet.cloud/{self.short_code}",
            "amount_zar": self.amount_zar,
            "currency": self.currency,
            "description": self.description,
            "beneficiary_name": self.beneficiary_name,
            "status": self.status.value,
            "max_uses": self.max_uses,
            "use_count": self.use_count,
            "expires_at": self.expires_at,
            "tenant_id": self.tenant_id,
            "created_at": self.created_at,
        }


@dataclass
class LinkPayment:
    payment_id: str = field(default_factory=lambda: f"LPY-{uuid.uuid4().hex[:10]}")
    link_id: str = ""
    payer_name: str = ""
    payer_account: str = ""
    amount_zar: float = 0.0
    kore_id: str = ""
    paid_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> Dict[str, Any]:
        return {
            "payment_id": self.payment_id,
            "link_id": self.link_id,
            "payer_name": self.payer_name,
            "amount_zar": self.amount_zar,
            "kore_id": self.kore_id,
            "paid_at": self.paid_at,
        }


class PaymentLinkManager:
    """Creates and manages shareable payment links."""

    _TOKEN_BYTES = 24
    _MAX_TOKEN_GENERATION_ATTEMPTS = 10

    def __init__(self) -> None:
        self._links: Dict[str, PaymentLink] = {}
        self._payments: List[LinkPayment] = []
        self._code_map: Dict[str, str] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def _generate_short_code(self) -> str:
        """Generate an unguessable URL-safe token (192 bits of entropy)."""
        return secrets.token_urlsafe(self._TOKEN_BYTES)

    def _generate_unique_short_code(self) -> str:
        for _ in range(self._MAX_TOKEN_GENERATION_ATTEMPTS):
            short_code = self._generate_short_code()
            if short_code not in self._code_map:
                return short_code
        raise RuntimeError("Unable to generate a unique payment-link token")

    @staticmethod
    def _raise_if_expired(link: PaymentLink) -> None:
        now = datetime.now(timezone.utc)
        if link.expires_at and datetime.fromisoformat(link.expires_at) < now:
            link.status = LinkStatus.EXPIRED
            raise ValueError(f"Payment link '{link.short_code}' has expired")

    def create_link(
        self,
        amount_zar: float,
        beneficiary_name: str,
        beneficiary_account: str = "",
        beneficiary_bic: str = "",
        description: str = "",
        max_uses: int = 1,
        expires_hours: int = 48,
        created_by: str = "",
        tenant_id: str = "",
    ) -> PaymentLink:
        now = datetime.now(timezone.utc)
        link = PaymentLink(
            amount_zar=amount_zar,
            beneficiary_name=beneficiary_name,
            beneficiary_account=beneficiary_account,
            beneficiary_bic=beneficiary_bic,
            description=description,
            max_uses=max_uses,
            expires_at=(now + timedelta(hours=expires_hours)).isoformat(),
            created_by=created_by,
            tenant_id=tenant_id,
        )
        link.short_code = self._generate_unique_short_code()
        self._links[link.link_id] = link
        self._code_map[link.short_code] = link.link_id
        return link

    def resolve_link(self, short_code: str) -> PaymentLink:
        link_id = self._code_map.get(short_code)
        if not link_id or link_id not in self._links:
            raise ValueError(f"Payment link '{short_code}' not found")
        link = self._links[link_id]
        self._raise_if_expired(link)
        if link.status != LinkStatus.ACTIVE:
            raise ValueError(f"Payment link '{short_code}' is {link.status.value}")
        return link

    def record_payment(
        self,
        link_id: str,
        payer_name: str,
        payer_account: str = "",
        amount_zar: Optional[float] = None,
    ) -> LinkPayment:
        if link_id not in self._links:
            raise ValueError(f"Link {link_id} not found")
        link = self._links[link_id]
        self._raise_if_expired(link)
        if link.status != LinkStatus.ACTIVE:
            raise ValueError(f"Link is {link.status.value}")
        payment = LinkPayment(
            link_id=link_id,
            payer_name=payer_name,
            payer_account=payer_account,
            amount_zar=amount_zar or link.amount_zar,
            kore_id=f"KID-PLK-{uuid.uuid4().hex[:8]}",
        )
        self._payments.append(payment)
        link.use_count += 1
        if link.use_count >= link.max_uses:
            link.status = LinkStatus.PAID
        return payment

    def cancel_link(self, link_id: str) -> PaymentLink:
        if link_id not in self._links:
            raise ValueError(f"Link {link_id} not found")
        self._links[link_id].status = LinkStatus.CANCELLED
        return self._links[link_id]

    def get_link(self, link_id: str) -> Optional[PaymentLink]:
        return self._links.get(link_id)

    def list_links(
        self, status: Optional[str] = None, tenant_id: Optional[str] = None
    ) -> List[PaymentLink]:
        links = list(self._links.values())
        if status:
            try:
                s = LinkStatus(status)
                links = [link for link in links if link.status == s]
            except ValueError:
                pass
        if tenant_id:
            links = [link for link in links if link.tenant_id == tenant_id]
        return sorted(links, key=lambda link: link.created_at, reverse=True)

    def list_payments(self, link_id: Optional[str] = None) -> List[LinkPayment]:
        payments = self._payments
        if link_id:
            payments = [payment for payment in payments if payment.link_id == link_id]
        return payments

    def get_dashboard(self) -> Dict[str, Any]:
        all_links = list(self._links.values())
        return {
            "total_links": len(all_links),
            "active": sum(1 for link in all_links if link.status == LinkStatus.ACTIVE),
            "paid": sum(1 for link in all_links if link.status == LinkStatus.PAID),
            "expired": sum(
                1 for link in all_links if link.status == LinkStatus.EXPIRED
            ),
            "cancelled": sum(
                1 for link in all_links if link.status == LinkStatus.CANCELLED
            ),
            "total_payments": len(self._payments),
            "total_collected_zar": round(
                sum(payment.amount_zar for payment in self._payments), 2
            ),
            "initialized_at": self._initialized_at,
        }

"""Payment Remittance Advice Generator - Production-hardened."""

from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords, ScaffoldSharedDict

import logging
import os
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import requests

logger = logging.getLogger("KoreNet.PaymentRemittanceAdviceGenerator")

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")


@dataclass
class RemittanceAdvice:
    advice_id: str = field(default_factory=lambda: f"RAG-{uuid.uuid4().hex[:10]}")
    kore_id: str = ""
    format_type: str = "MT940"
    payer_name: str = ""
    beneficiary_name: str = ""
    amount_zar: float = 0.0
    reference: str = ""
    status: str = "GENERATED"
    tenant_id: str = ""
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "advice_id": self.advice_id,
            "kore_id": self.kore_id,
            "format_type": self.format_type,
            "payer_name": self.payer_name,
            "beneficiary_name": self.beneficiary_name,
            "amount_zar": self.amount_zar,
            "reference": self.reference,
            "status": self.status,
            "tenant_id": self.tenant_id,
            "created_at": self.created_at,
        }


class PaymentRemittanceAdviceGenerator:
    """Manages payment remittance advice generation via production API."""

    def __init__(self) -> None:
        self._store = ScaffoldSharedDict("payment-remittance-advice-generator", RemittanceAdvice)
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def _post(self, path: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a production POST request with idempotency."""
        url = f"{API_BASE_URL}/remittance/advice/{path}"
        headers = {
            "Content-Type": "application/json",
            "X-Idempotency-Key": str(uuid.uuid4()),
            "X-KoreNet-Service": "PaymentRemittanceAdviceGenerator",
        }
        resp = requests.post(url, json=payload, headers=headers, timeout=15)
        if resp.status_code not in [200, 201, 202]:
            raise RuntimeError(
                f"RemittanceAdvice {path} failed: "
                f"HTTP {resp.status_code} — {resp.text[:300]}"
            )
        return resp.json()

    def create(
        self,
        kore_id: str = "",
        format_type: str = "",
        payer_name: str = "",
        beneficiary_name: str = "",
        amount_zar: float = 0.0,
        reference: str = "",
        status: str = "",
        tenant_id: str = "",
    ) -> RemittanceAdvice:
        item = RemittanceAdvice(
            kore_id=kore_id,
            format_type=format_type,
            payer_name=payer_name,
            beneficiary_name=beneficiary_name,
            amount_zar=amount_zar,
            reference=reference,
            status=status,
            tenant_id=tenant_id,
        )
        payload = item.to_dict()
        result = self._post("generate", payload)
        item.status = result["status"]
        item.advice_id = result["advice_id"]

        self._store[item.advice_id] = item

        logger.info(
            "Remittance advice generated %s (status=%s)",
            item.advice_id,
            item.status,
        )
        return item

    def get(self, advice_id: str) -> Optional[RemittanceAdvice]:
        return self._store.get(advice_id)

    def list_all(self, tenant_id: Optional[str] = None) -> List[RemittanceAdvice]:
        items = list(self._store.values())
        if tenant_id:
            items = [i for i in items if i.tenant_id == tenant_id]
        return items

    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}

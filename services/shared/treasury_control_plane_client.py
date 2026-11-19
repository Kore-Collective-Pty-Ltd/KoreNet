"""Client for the KoreNet Treasury Token Control Plane.

Portals (Crypto, CRM, KCM1, KCM2) use this client — release logic lives only in
the control plane (handoff KORENET-DLT-VAULT-KCM-DEPLOYMENT-001:
CENTRALIZED_CONTROL_PLANE_WITH_SHARED_APIS).

Every call propagates a correlation id; every financial write requires an
idempotency key. Failures raise TreasuryControlPlaneError — never swallowed.
"""

from __future__ import annotations

import os
import uuid
from typing import Any, Dict, List, Mapping, Optional

import requests


class TreasuryControlPlaneError(Exception):
    def __init__(
        self, code: str, message: str, status: int = 0, correlation_id: str = ""
    ):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status
        self.correlation_id = correlation_id


class TreasuryControlPlaneClient:
    """Thin REST client. Configure via env:

    TREASURY_CONTROL_PLANE_URL  e.g. https://treasury.korenet.cloud
    TREASURY_CONTROL_PLANE_TOKEN optional bearer token
    """

    def __init__(
        self,
        base_url: Optional[str] = None,
        token: Optional[str] = None,
        timeout: float = 15.0,
    ):
        self.base_url = (
            base_url or os.getenv("TREASURY_CONTROL_PLANE_URL", "")
        ).rstrip("/")
        self.token = token or os.getenv("TREASURY_CONTROL_PLANE_TOKEN", "")
        self.timeout = timeout
        if not self.base_url:
            raise TreasuryControlPlaneError(
                "NOT_CONFIGURED",
                "TREASURY_CONTROL_PLANE_URL is not set",
            )

    # -- internals ---------------------------------------------------------

    def _headers(self, correlation_id: Optional[str]) -> Dict[str, str]:
        cid = correlation_id or uuid.uuid4().hex
        headers = {
            "Accept": "application/json",
            "Content-Type": "application/json",
            "X-Correlation-Id": cid,
        }
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    def _request(
        self,
        method: str,
        path: str,
        *,
        json_body: Optional[Dict[str, Any]] = None,
        params: Optional[Dict[str, Any]] = None,
        correlation_id: Optional[str] = None,
    ) -> Any:
        cid = correlation_id or uuid.uuid4().hex
        try:
            resp = requests.request(
                method,
                f"{self.base_url}{path}",
                json=json_body,
                params=params,
                headers=self._headers(cid),
                timeout=self.timeout,
            )
        except requests.RequestException as exc:
            raise TreasuryControlPlaneError(
                "CONTROL_PLANE_UNREACHABLE", str(exc), correlation_id=cid
            ) from exc
        if resp.status_code >= 400:
            try:
                data = resp.json()
            except Exception:
                data = {}
            raise TreasuryControlPlaneError(
                data.get("error", f"HTTP_{resp.status_code}"),
                data.get("message", resp.text[:300]),
                status=resp.status_code,
                correlation_id=cid,
            )
        if resp.status_code == 204 or not resp.content:
            return {}
        return resp.json()

    # -- vault releases ------------------------------------------------------

    def create_release(
        self, request: Mapping[str, Any], correlation_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """POST /v1/vault/releases — every financial write needs idempotency_key."""
        body = dict(request)
        body.setdefault("correlation_id", correlation_id or uuid.uuid4().hex)
        return self._request(
            "POST", "/v1/vault/releases", json_body=body, correlation_id=correlation_id
        )

    def get_release(
        self, request_id: str, correlation_id: Optional[str] = None
    ) -> Dict[str, Any]:
        return self._request(
            "GET", f"/v1/vault/releases/{request_id}", correlation_id=correlation_id
        )

    def list_releases(
        self, state: Optional[str] = None, correlation_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        params = {"state": state} if state else None
        return self._request(
            "GET", "/v1/vault/releases", params=params, correlation_id=correlation_id
        )

    def approve_release(
        self,
        request_id: str,
        approval_type: str,
        approver: str,
        role: str = "approver",
        decision: str = "approve",
        reason: Optional[str] = None,
        correlation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        return self._request(
            "POST",
            f"/v1/vault/releases/{request_id}/approve",
            json_body={
                "approval_type": approval_type,
                "approver": approver,
                "role": role,
                "decision": decision,
                "reason": reason,
            },
            correlation_id=correlation_id,
        )

    def reject_release(
        self,
        request_id: str,
        actor: str,
        reason: str,
        correlation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        return self._request(
            "POST",
            f"/v1/vault/releases/{request_id}/reject",
            json_body={"actor": actor, "reason": reason},
            correlation_id=correlation_id,
        )

    def broadcast_release(
        self, request_id: str, correlation_id: Optional[str] = None
    ) -> Dict[str, Any]:
        return self._request(
            "POST",
            f"/v1/vault/releases/{request_id}/broadcast",
            correlation_id=correlation_id,
        )

    def reconcile_release(
        self, request_id: str, correlation_id: Optional[str] = None
    ) -> Dict[str, Any]:
        return self._request(
            "POST",
            f"/v1/vault/releases/{request_id}/reconcile",
            correlation_id=correlation_id,
        )

    def release_audit(
        self, request_id: str, correlation_id: Optional[str] = None
    ) -> Dict[str, Any]:
        return self._request(
            "GET",
            f"/v1/vault/releases/{request_id}/audit",
            correlation_id=correlation_id,
        )

    # -- funds aggregates (M1-M4) ----------------------------------------------

    def funds_aggregates(
        self, classification: Optional[str] = None, correlation_id: Optional[str] = None
    ) -> Any:
        if classification:
            return self._request(
                "GET",
                f"/v1/funds/aggregates/{classification}",
                correlation_id=correlation_id,
            )
        return self._request(
            "GET", "/v1/funds/aggregates", correlation_id=correlation_id
        )

    def reconciliation_exceptions(
        self, state: str = "OPEN", correlation_id: Optional[str] = None
    ) -> Any:
        return self._request(
            "GET",
            "/v1/reconciliation/exceptions",
            params={"state": state},
            correlation_id=correlation_id,
        )

    # -- beneficiary evidence (CRM write path) -----------------------------------

    def register_beneficiary(
        self, record: Mapping[str, Any], correlation_id: Optional[str] = None
    ) -> Dict[str, Any]:
        return self._request(
            "POST",
            "/v1/beneficiaries",
            json_body=dict(record),
            correlation_id=correlation_id,
        )

    def get_beneficiary(
        self, beneficiary_id: str, correlation_id: Optional[str] = None
    ) -> Dict[str, Any]:
        return self._request(
            "GET", f"/v1/beneficiaries/{beneficiary_id}", correlation_id=correlation_id
        )

    def register_wallet(
        self,
        beneficiary_id: str,
        record: Mapping[str, Any],
        correlation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        return self._request(
            "POST",
            f"/v1/beneficiaries/{beneficiary_id}/wallets",
            json_body=dict(record),
            correlation_id=correlation_id,
        )

    def record_compliance(
        self,
        beneficiary_id: str,
        updates: Mapping[str, Any],
        correlation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        return self._request(
            "POST",
            f"/v1/beneficiaries/{beneficiary_id}/compliance",
            json_body=dict(updates),
            correlation_id=correlation_id,
        )

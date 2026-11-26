# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""Read-only Standard Bank H2H reconciliation source (delegates to korenet-api).

Standard Bank H2H is a payment-DISPATCH rail (pain.001 out, pacs.002/pain.002
acks back) with NO balance/statement API — so it does not fit the balance-based
``BankConnectivityAdapter`` model. Payment dispatch itself stays in the gated
.NET ``korenet-api`` path (signature + envelope). This module is the *read side*
only: it reads the SB ack/status that korenet-api already collects and turns it
into a dispatch-vs-ack reconciliation verdict for the treasury engine.

Never dispatches, never moves money, never fabricates: an unreachable/errored
korenet-api raises; a missing ack returns ``None`` (dispatched-not-yet-acked).
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Callable, Optional, Tuple

from .errors import TreasuryClearingError

# pacs.002 / pain.002 ISO-20022 transaction-status codes.
_SETTLED = {"ACSC", "ACCC"}
_ACCEPTED = {"ACSP", "ACTC", "ACWC", "ACWP", "ACCP"}
_REJECTED = {"RJCT"}
_PENDING = {"PDNG", "RCVD", ""}

# Injectable transport: (url, headers, timeout) -> (status_code, json_body_or_None)
HttpGetter = Callable[[str, dict, int], Tuple[int, Optional[dict]]]


class SbStatusError(TreasuryClearingError):
    code = "SB_STATUS_ERROR"
    category = "infrastructure"


@dataclass(frozen=True)
class SbAckStatus:
    uetr: str
    message_type: str
    group_status: Optional[str]
    transaction_status: Optional[str]
    status_reason: Optional[str]
    source: str

    @classmethod
    def from_api(cls, body: dict, uetr: str) -> "SbAckStatus":
        def pick(*keys: str) -> Optional[str]:
            for key in keys:
                val = body.get(key)
                if isinstance(val, str) and val:
                    return val
            return None

        return cls(
            uetr=pick("uetr", "Uetr") or uetr,
            message_type=pick("messageType", "MessageType") or "",
            group_status=pick("groupStatus", "GroupStatus"),
            transaction_status=pick("transactionStatus", "TransactionStatus"),
            status_reason=pick("statusReason", "StatusReason"),
            source=pick("source", "Source") or "",
        )

    def verdict(self) -> str:
        """Reconciliation verdict from the ISO-20022 status (fail-closed to UNKNOWN)."""
        status = (self.transaction_status or self.group_status or "").upper()
        if status in _SETTLED:
            return "SETTLED"
        if status in _REJECTED:
            return "REJECTED"
        if status in _ACCEPTED:
            return "ACCEPTED"
        if status in _PENDING:
            return "PENDING"
        return "UNKNOWN"


class KorenetApiSbStatusClient:
    """Reads SB payment ack/status from korenet-api (read-only, in-cluster)."""

    def __init__(
        self,
        base_url: Optional[str] = None,
        auth_token: Optional[str] = None,
        *,
        timeout: int = 15,
        getter: Optional[HttpGetter] = None,
    ) -> None:
        self._base = (
            base_url
            or os.environ.get("KORENET_API_BASE_URL")
            or "http://korenet-api:8080"
        ).rstrip("/")
        self._token = auth_token or os.environ.get("KORENET_API_AUTH_TOKEN", "")
        self._timeout = timeout
        self._getter = getter

    def _http_get(self, url: str, headers: dict) -> Tuple[int, Optional[dict]]:
        if self._getter is not None:
            return self._getter(url, headers, self._timeout)
        import requests

        resp = requests.get(url, headers=headers, timeout=self._timeout, verify=True)
        try:
            body = resp.json()
        except Exception:
            body = None
        return resp.status_code, body if isinstance(body, dict) else None

    def get_ack(self, uetr: str) -> Optional[SbAckStatus]:
        """Return the SB ack for ``uetr``; ``None`` if not yet acked (404)."""
        if not uetr:
            raise SbStatusError("uetr is required")
        url = f"{self._base}/api/v1/standardbank/iso20022/acks/{uetr}"
        headers = {"Accept": "application/json"}
        if self._token:
            headers["Authorization"] = f"Bearer {self._token}"
        status, body = self._http_get(url, headers)
        if status == 404:
            return None
        if status != 200 or not isinstance(body, dict):
            raise SbStatusError(
                f"korenet-api SB ack read failed for {uetr} (http={status})"
            )
        return SbAckStatus.from_api(body, uetr)

    def reconcile_verdict(self, uetr: str) -> str:
        """Dispatch-vs-ack verdict: PENDING when no ack yet, else the ack verdict."""
        ack = self.get_ack(uetr)
        return "PENDING" if ack is None else ack.verdict()

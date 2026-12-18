"""Read-only evidence sources for the reconciler and the request channel.

Everything here is READ-ONLY. We never write payment state, never activate a credit
line, and never mint/deploy M1 tokens. Lookups fail closed: if a backend is not
configured or does not return a real record, we report UNAVAILABLE / NOT_FOUND rather
than fabricating data.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Protocol

from .config import Settings
from .events import emit_error
from .models import ConfirmationEvidence, PendingPayment

logger = logging.getLogger("pcr.sources")


class Sources(Protocol):
    """Abstraction over pending-payment and evidence lookups (injectable for tests)."""

    def get_pending_payments(
        self,
        max_batch: int,
        *,
        correlation_id: Optional[str] = None,
        causation_id: Optional[str] = None,
    ) -> List[PendingPayment]: ...

    def get_evidence(
        self,
        uetr: str,
        *,
        correlation_id: Optional[str] = None,
        causation_id: Optional[str] = None,
    ) -> Optional[ConfirmationEvidence]: ...

    def get_historical_unconfirmed_payments(
        self,
        bank_bics: List[str],
        max_batch: int,
        *,
        correlation_id: Optional[str] = None,
        causation_id: Optional[str] = None,
    ) -> List[PendingPayment]: ...


def _coerce_pending(item: Dict[str, Any]) -> Optional[PendingPayment]:
    uetr = (item.get("uetr") or item.get("UETR") or "").strip()
    if not uetr:
        return None
    return PendingPayment(
        uetr=uetr,
        trn=item.get("trn") or item.get("TRN"),
        kore_id=item.get("koreId") or item.get("kore_id"),
        beneficiary_bic=item.get("beneficiarySwift") or item.get("beneficiaryBic"),
        amount=(str(item["amount"]) if item.get("amount") is not None else None),
        currency=item.get("currency"),
        dispatched_at=item.get("dispatchedAt") or item.get("timestamp"),
        age_minutes=item.get("ageMinutes"),
        source=item.get("source") or "gbcc.pending_bank_acks",
    )


class DefaultSources:
    """Real sources for pending payments and captured ACK evidence.

    Resolution order (all READ-ONLY, all fail-closed):
      1. Configured in-cluster HTTP endpoints (``PENDING_SOURCE_URL`` /
         ``EVIDENCE_SOURCE_URL``) — an optional override path.
        2. Read-only SQL Server against the authoritative settlement tables
            (``SQL_CONNECTION_STRING``) — the production path.
      3. The in-repo GBCC ops aggregation (``aggregate_pending_bank_acks``) — a
         local/dev fallback, imported lazily and best-effort.
      4. Empty / ``None`` — never fabricated.

    Because either path may be absent in a given deployment, the service still starts
    (and the webhook still works) regardless; lookups simply report nothing found.
    """

    def __init__(self, settings: Optional[Settings] = None) -> None:
        self._settings = settings
        self._agg = None
        self._pg = None
        if settings is not None and settings.pg_connection_string:
            try:
                from .pg_source import PgSources

                pg = PgSources(settings)
                self._pg = pg if pg.enabled else None
            except Exception as exc:  # pragma: no cover - import environment dependent
                logger.warning(
                    '{"severity":"LOW","source":"pcr.sources",'
                    '"message":"PgSources unavailable: %s"}',
                    exc,
                )
        try:
            from korenet_infrastructure.services.gbcc_ops_service import (
                aggregate_pending_bank_acks,
            )

            self._agg = aggregate_pending_bank_acks
        except Exception as exc:  # pragma: no cover - import environment dependent
            logger.warning(
                '{"severity":"LOW","source":"pcr.sources",'
                '"message":"aggregate_pending_bank_acks unavailable: %s"}',
                exc,
            )

    def _timeout(self) -> float:
        return self._settings.backend_timeout_s if self._settings else 15.0

    def _snapshot(
        self,
        *,
        correlation_id: Optional[str] = None,
        causation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        if self._agg is None:
            return {}
        try:
            return self._agg() or {}
        except Exception as exc:  # pragma: no cover
            if self._settings is not None:
                emit_error(
                    self._settings,
                    code="SNAPSHOT_SOURCE_FAILED",
                    message=f"pending-ack snapshot failed: {exc}",
                    correlation_id=correlation_id or "source-unscoped",
                    causation_id=causation_id,
                    severity="MEDIUM",
                    category="settlement",
                )
            return {}

    def get_pending_payments(
        self,
        max_batch: int,
        *,
        correlation_id: Optional[str] = None,
        causation_id: Optional[str] = None,
    ) -> List[PendingPayment]:
        limit = max(0, max_batch)
        url = self._settings.pending_source_url if self._settings else ""
        if url:
            try:
                res = _http_get_json_sync(url, {"limit": str(limit)}, self._timeout())
                body = res.get("body") or {}
                pending = body.get("pending") if isinstance(body, dict) else body
            except Exception as exc:
                emit_error(
                    self._settings,
                    code="PENDING_HTTP_SOURCE_FAILED",
                    message=f"pending source unreachable; falling back: {exc}",
                    correlation_id=correlation_id or "source-unscoped",
                    causation_id=causation_id,
                    category="settlement",
                )
                if self._pg is not None:
                    return self._pg.get_pending_payments(
                        limit,
                        correlation_id=correlation_id,
                        causation_id=causation_id,
                    )
                pending = (
                    self._snapshot(
                        correlation_id=correlation_id, causation_id=causation_id
                    ).get("pending")
                    or []
                )
        elif self._pg is not None:
            return self._pg.get_pending_payments(
                limit,
                correlation_id=correlation_id,
                causation_id=causation_id,
            )
        else:
            pending = (
                self._snapshot(
                    correlation_id=correlation_id, causation_id=causation_id
                ).get("pending")
                or []
            )
        out: List[PendingPayment] = []
        for item in (pending or [])[:limit]:
            if isinstance(item, dict):
                coerced = _coerce_pending(item)
                if coerced is not None:
                    out.append(coerced)
        return out

    def get_historical_unconfirmed_payments(
        self,
        bank_bics: List[str],
        max_batch: int,
        *,
        correlation_id: Optional[str] = None,
        causation_id: Optional[str] = None,
    ) -> List[PendingPayment]:
        if self._pg is None:
            return []
        return self._pg.get_historical_unconfirmed_payments(
            bank_bics,
            max_batch,
            correlation_id=correlation_id,
            causation_id=causation_id,
        )

    def _evidence_from_dict(
        self, uetr: str, cap: Dict[str, Any]
    ) -> Optional[ConfirmationEvidence]:
        ref = (cap.get("reference") or cap.get("bankReference") or "").strip()
        cap_uetr = (cap.get("uetr") or cap.get("UETR") or "").strip()
        # A reference without an exact UETR binding cannot prove which payment it
        # confirms. Reject unscoped and mismatched records rather than attaching
        # unrelated ACK evidence to the requested payment.
        if ref and cap_uetr == uetr:
            from .truth_labels import canonical_evidence_class

            return ConfirmationEvidence(
                uetr=uetr,
                bank_reference=ref,
                source=cap.get("source") or "gbcc.captured_ack",
                evidence_ref=cap.get("evidenceRef"),
                # Propagate the upstream canonical label when present and
                # permitted; otherwise derive from the source. Never upgrades.
                evidence_class=canonical_evidence_class(
                    cap.get("source") or "gbcc.captured_ack",
                    cap.get("evidenceClass")
                    or cap.get("canonicalEvidenceClass")
                    or cap.get("evidence_class"),
                ),
            )
        return None

    def get_evidence(
        self,
        uetr: str,
        *,
        correlation_id: Optional[str] = None,
        causation_id: Optional[str] = None,
    ) -> Optional[ConfirmationEvidence]:
        """Return REAL captured ACK evidence for a UETR, or None. Never fabricated.

        Sources are consulted in priority order and are complementary: the HTTP
        evidence source (e.g. the inbound-confirmation ingestor) is tried first,
        and on a miss/error we fall through to the read-only settlement database,
        then the in-repo snapshot. We only return None once every source has been
        exhausted — never on the first miss.
        """
        if not uetr:
            return None
        url = self._settings.evidence_source_url if self._settings else ""
        if url:
            try:
                res = _http_get_json_sync(url, {"uetr": uetr}, self._timeout())
                if res.get("httpStatus") == 200:
                    body = res.get("body") or {}
                    if isinstance(body, dict) and (
                        body.get("reference") or body.get("bankReference")
                    ):
                        ev = self._evidence_from_dict(uetr, body)
                        if ev is not None:
                            return ev
            except Exception as exc:
                emit_error(
                    self._settings,
                    code="EVIDENCE_HTTP_SOURCE_FAILED",
                    message=f"evidence source unreachable; falling back: {exc}",
                    correlation_id=correlation_id or "source-unscoped",
                    causation_id=causation_id,
                    category="settlement",
                )
        if self._pg is not None:
            ev = self._pg.get_evidence(
                uetr,
                correlation_id=correlation_id,
                causation_id=causation_id,
            )
            if ev is not None:
                return ev
        for cap in (
            self._snapshot(
                correlation_id=correlation_id, causation_id=causation_id
            ).get("captured")
            or []
        ):
            if isinstance(cap, dict):
                ev = self._evidence_from_dict(uetr, cap)
                if ev is not None:
                    return ev
        return None


def _http_get_json_sync(
    url: str, params: Dict[str, str], timeout_s: float
) -> Dict[str, Any]:
    """Synchronous read-only GET returning ``{"httpStatus", "body"}``.

    Uses the standard library so the sync reconcile path needs no extra dependency.
    """
    import json
    import urllib.error
    import urllib.parse
    import urllib.request

    query = urllib.parse.urlencode(params or {})
    full = f"{url}?{query}" if query else url
    req = urllib.request.Request(full, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:  # nosec B310
            raw = resp.read().decode("utf-8") or "{}"
            status = resp.status
    except urllib.error.HTTPError as exc:  # type: ignore[attr-defined]
        raw = "{}"
        status = exc.code
    try:
        body = json.loads(raw)
    except Exception:
        body = {}
    return {"httpStatus": status, "body": body}


async def _http_get_json(
    url: str, params: Dict[str, str], timeout_s: float
) -> Dict[str, Any]:
    import aiohttp

    timeout = aiohttp.ClientTimeout(total=timeout_s)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.get(url, params=params) as resp:
            data = await resp.json(content_type=None)
            return {"httpStatus": resp.status, "body": data or {}}


async def query_credit_line(uetr: str, settings: Settings) -> Dict[str, Any]:
    """READ-ONLY lookup of the credit line backing a transaction.

    Fail-closed: returns {"available": False} when CREDIT_LINE_STATUS_URL is unset or
    the backend is unreachable/errors. NEVER activates a credit line (that is
    /api/CreditLineActivation, a gated financial-execution action out of scope here).
    """
    if not settings.credit_line_status_url:
        return {"available": False, "reason": "CREDIT_LINE_STATUS_URL not configured"}
    try:
        res = await _http_get_json(
            settings.credit_line_status_url,
            {"uetr": uetr},
            settings.backend_timeout_s,
        )
    except Exception as exc:
        return {"available": False, "reason": f"backend unreachable: {exc}"}
    body = res.get("body") or {}
    credit_line_id = body.get("creditLineId") or body.get("credit_line_id")
    if res.get("httpStatus") != 200 or not credit_line_id:
        return {"available": False, "reason": "no credit line record for transaction"}
    return {"available": True, "data": body, "reference": credit_line_id}


async def query_m1_tokens(uetr: str, settings: Settings) -> Dict[str, Any]:
    """READ-ONLY lookup of the M1 tokens for a transaction.

    Fail-closed: returns {"available": False} when M1_TOKEN_STATUS_URL is unset or the
    backend is unreachable/errors. NEVER mints or deploys M1 tokens (that is the
    M1TokenDeployment module, a gated financial-execution action out of scope here).
    """
    if not settings.m1_token_status_url:
        return {"available": False, "reason": "M1_TOKEN_STATUS_URL not configured"}
    try:
        res = await _http_get_json(
            settings.m1_token_status_url,
            {"uetr": uetr},
            settings.backend_timeout_s,
        )
    except Exception as exc:
        return {"available": False, "reason": f"backend unreachable: {exc}"}
    body = res.get("body") or {}
    token_ref = body.get("tokenId") or body.get("m1TokenId") or body.get("batchId")
    if res.get("httpStatus") != 200 or not token_ref:
        return {"available": False, "reason": "no M1 token record for transaction"}
    return {"available": True, "data": body, "reference": token_ref}

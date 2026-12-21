"""Logic App alternate rail for MT202 COV + pacs.009 COV cover-leg handoff.

This module provides a second, real transmission rail for the
:class:`InvestecCov29BOrchestrator` that hands the LICK-signed cover leg
to an **Azure Logic App** HTTPS trigger instead of driving the SWIFT
Alliance Gateway mTLS socket directly.

The Logic App is responsible for the "last mile" — it receives the
LICK-signed envelope, verifies the HMAC, and then forwards the FIN +
MX to the SWIFT network via whichever mechanism the bank has in place
(SFTP drop into SAA, IBM MQ queue into SIL, SWIFT SDK / Microgateway,
or a correspondent's pacs.009 COV API).  From KoreNet's point of view
the Logic App is a single HTTPS endpoint that must:

* accept a POST with a LICK-signed JSON envelope,
* respond 200 for FIN-accepted / MX-accepted with a bank reference,
* respond 4xx/5xx for reject / gateway-unavailable.

No stubs.  The rail performs a real HTTPS POST using
:mod:`urllib.request` over TLS — identical to every other real
external call in the KoreNet infrastructure tree.  Missing URL / auth /
LICK key == fail-closed.

Thread-safety: a fresh :class:`LogicAppMt202CovTransmitter` is created
per orchestrator invocation; it is not designed to be shared across
threads.
"""

from __future__ import annotations

import json
import logging
import ssl
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Dict, Mapping, Optional

from korenet_infrastructure.swift.swift_connector import SWIFTMessage

logger = logging.getLogger(__name__)

_IDEM = None
_IDEM_LOADED = False


def _idem():
    """Lazily load shared payment-idempotency helpers (W10-INFRA-ORCH)."""
    global _IDEM, _IDEM_LOADED
    if _IDEM_LOADED:
        return _IDEM
    _IDEM_LOADED = True
    try:
        from korenet_infrastructure.payment import idempotency as _m

        _IDEM = _m
    except Exception as exc:  # noqa: BLE001
        logger.warning("payment idempotency helpers unavailable: %s", exc)
        _IDEM = None
    return _IDEM


__all__ = [
    "LogicAppDispatchError",
    "LogicAppMt202CovTransmitter",
    "LogicAppTransmissionResult",
]


class LogicAppDispatchError(RuntimeError):
    """Raised on any fail-closed condition while dispatching to the Logic App."""


@dataclass(frozen=True)
class LogicAppTransmissionResult:
    ok: bool
    http_status: int
    bank_reference: str
    gateway_detail: str


class LogicAppMt202CovTransmitter:
    """Real HTTPS transmitter that hands a LICK-signed cover leg to a Logic App.

    Parameters
    ----------
    url:
        The Logic App HTTPS trigger callback URL, including the SAS
        ``sig`` / ``sv`` / ``sp`` query string that the Logic App portal
        issues for a ``Request`` trigger.  The URL must be ``https://``.
    api_key:
        Optional API key sent in the ``X-Kore-Logic-App-Key`` header for
        Logic Apps that enforce an additional API-key gate in front of
        the SAS URL (e.g. via APIM).  Empty string disables the header.
    lick_signature_header:
        HTTP header name carrying the pre-computed LICK HMAC-SHA256
        signature over the canonical JSON body.  Defaults to
        ``X-Kore-Lick-Signature``.
    canonical_sha_header:
        HTTP header name carrying the canonical SHA-256 root hash of
        the JSON body (hex, lowercase).  Defaults to
        ``X-Kore-Canonical-SHA256``.
    timeout_seconds:
        Per-call HTTPS timeout in seconds.  The Logic App workflow is
        synchronous-response mode, so the MT202 COV leg should complete
        well within 60 seconds.
    ssl_context:
        Optional :class:`ssl.SSLContext` override — primarily for tests.
        When omitted, the default system trust store is used.
    url_opener:
        Optional :class:`urllib.request.OpenerDirector` override —
        primarily for tests.  When omitted, a fresh opener is built per
        call from :func:`urllib.request.build_opener`.
    """

    def __init__(
        self,
        *,
        url: str,
        api_key: str = "",
        lick_signature_header: str = "X-Kore-Lick-Signature",
        canonical_sha_header: str = "X-Kore-Canonical-SHA256",
        timeout_seconds: float = 60.0,
        ssl_context: Optional[ssl.SSLContext] = None,
        url_opener: Optional[urllib.request.OpenerDirector] = None,
    ) -> None:
        if not url or not url.strip():
            raise LogicAppDispatchError(
                "LogicAppMt202CovTransmitter requires a non-empty url (fail-closed)."
            )
        if not url.lower().startswith("https://"):
            raise LogicAppDispatchError(
                "LogicAppMt202CovTransmitter url must be HTTPS (fail-closed)."
            )
        if timeout_seconds <= 0:
            raise LogicAppDispatchError(
                "LogicAppMt202CovTransmitter timeout_seconds must be positive."
            )
        self._url = url.strip()
        self._api_key = api_key.strip()
        self._lick_header = lick_signature_header
        self._sha_header = canonical_sha_header
        self._timeout = float(timeout_seconds)
        self._ssl_context = ssl_context or ssl.create_default_context()
        self._opener = url_opener

    # ------------------------------------------------------------------ #
    def dispatch(
        self,
        *,
        leg: str,
        message: SWIFTMessage,
        uetr: str,
        envelope: Mapping[str, Any],
        canonical_sha256: str,
        lick_signature_hex: str,
    ) -> LogicAppTransmissionResult:
        """POST a LICK-signed cover-leg envelope to the Logic App.

        Parameters
        ----------
        leg:
            Either ``"FIN"`` or ``"MX"``.  Sent as a top-level field and
            as the ``X-Kore-Cover-Leg`` header so the Logic App can
            route to the correct downstream SAA/SIL/gateway.
        message:
            The internal :class:`SWIFTMessage` whose ``.content`` /
            ``.content_hash`` / ``.message_id`` are serialised into the
            envelope body.
        uetr:
            The cover leg UETR.  Must match ``message.uetr``.
        envelope:
            The LICK-signed envelope body (already canonicalised by the
            caller — the orchestrator — so both sides see byte-identical
            JSON).
        canonical_sha256:
            Hex-encoded SHA-256 root hash over the canonical envelope.
        lick_signature_hex:
            Hex-encoded HMAC-SHA256 LICK signature over
            ``(canonical_sha256, envelope)``.
        """
        if leg not in {"FIN", "MX"}:
            raise LogicAppDispatchError(
                f"LogicApp dispatch leg must be 'FIN' or 'MX'; got {leg!r}."
            )
        if not uetr:
            raise LogicAppDispatchError("LogicApp dispatch UETR required.")
        if message.uetr != uetr:
            raise LogicAppDispatchError(
                f"LogicApp dispatch UETR mismatch: message.uetr={message.uetr!r} "
                f"envelope.uetr={uetr!r}."
            )
        if not canonical_sha256 or not lick_signature_hex:
            raise LogicAppDispatchError(
                "LogicApp dispatch requires canonical_sha256 + lick_signature_hex."
            )

        # Durable idempotency claim BEFORE transport (W10-INFRA-ORCH).
        # Identity = cover-leg UETR + leg (FIN/MX); instruction carries the
        # stable message content hash so a retry of the same leg dedupes and
        # a mutated leg fails closed. The canonical_sha256 of the envelope is
        # deliberately excluded — the envelope embeds volatile timestamps.
        idem = _idem()
        if idem is None:
            raise LogicAppDispatchError(
                "payment idempotency guard unavailable — refusing Logic App dispatch"
            )
        leg_payment_id = f"LA-COV:{uetr}:{leg}"
        leg_instruction = {
            "rail": "logic_app_mt202cov",
            "leg": leg,
            "uetr": uetr,
            "message_type": message.message_type.value,
            "sender_bic": message.sender_bic,
            "receiver_bic": message.receiver_bic,
            "content_sha256": message.content_hash,
        }
        guard = idem.new_payment_guard()
        claim, claim_err = idem.claim_or_none(
            guard, leg_payment_id, leg_instruction, channel="logic_app_mt202cov")
        if claim is None or getattr(claim, "status", None) != "proceed":
            cstatus = getattr(claim, "status", "error") if claim is not None else "error"
            raise LogicAppDispatchError(
                f"idempotency claim {cstatus} for {leg_payment_id}: "
                f"{getattr(claim, 'detail', '') or claim_err}"
            )

        def _done(result: "LogicAppTransmissionResult") -> "LogicAppTransmissionResult":
            if result.ok:
                outcome = idem.STATUS_ACKNOWLEDGED
            elif 400 <= int(result.http_status or 0) < 500:
                outcome = idem.STATUS_REJECTED
            else:
                outcome = idem.STATUS_INDETERMINATE
            idem.finish_leg(guard, leg_payment_id, leg_instruction, outcome,
                            detail=f"http={result.http_status} ok={result.ok}")
            return result

        body_bytes = json.dumps(
            envelope, separators=(",", ":"), sort_keys=True, ensure_ascii=False
        ).encode("utf-8")

        headers: Dict[str, str] = {
            "Content-Type": "application/json; charset=utf-8",
            "Accept": "application/json",
            "X-Kore-Cover-Leg": leg,
            "X-Kore-UETR": uetr,
            self._sha_header: canonical_sha256,
            self._lick_header: lick_signature_hex,
        }
        if self._api_key:
            headers["X-Kore-Logic-App-Key"] = self._api_key

        req = urllib.request.Request(
            self._url, data=body_bytes, headers=headers, method="POST"
        )

        try:
            if self._opener is not None:
                resp = self._opener.open(req, timeout=self._timeout)
            else:
                resp = urllib.request.urlopen(  # noqa: S310 - HTTPS enforced above
                    req, timeout=self._timeout, context=self._ssl_context
                )
        except urllib.error.HTTPError as exc:
            detail = _read_body_safe(exc)
            logger.warning(
                "LogicApp dispatch %s leg HTTP %s: %s", leg, exc.code, detail[:240]
            )
            return _done(LogicAppTransmissionResult(
                ok=False,
                http_status=int(exc.code),
                bank_reference="",
                gateway_detail=f"HTTP {exc.code}: {detail[:512]}",
            ))
        except urllib.error.URLError as exc:
            logger.warning("LogicApp dispatch %s leg URLError: %s", leg, exc)
            return _done(LogicAppTransmissionResult(
                ok=False,
                http_status=0,
                bank_reference="",
                gateway_detail=f"URLError: {exc!r}",
            ))

        try:
            body = resp.read()
            status = int(getattr(resp, "status", 0) or resp.getcode())
        finally:
            close = getattr(resp, "close", None)
            if callable(close):
                close()

        parsed: Dict[str, Any]
        try:
            parsed = json.loads(body.decode("utf-8")) if body else {}
        except (UnicodeDecodeError, json.JSONDecodeError):
            parsed = {}

        if not isinstance(parsed, dict):
            parsed = {}

        if 200 <= status < 300:
            bank_ref = str(
                parsed.get("bank_reference") or parsed.get("reference") or ""
            )
            detail = str(parsed.get("detail") or parsed.get("status") or "accepted")
            return _done(LogicAppTransmissionResult(
                ok=True,
                http_status=status,
                bank_reference=bank_ref,
                gateway_detail=detail,
            ))

        detail = str(parsed.get("detail") or parsed.get("error") or body[:512])
        return _done(LogicAppTransmissionResult(
            ok=False,
            http_status=status,
            bank_reference="",
            gateway_detail=f"HTTP {status}: {detail}",
        ))


def _read_body_safe(exc: urllib.error.HTTPError) -> str:
    try:
        raw = exc.read() or b""
    except Exception:  # pragma: no cover - defensive
        return ""
    try:
        return raw.decode("utf-8", errors="replace")
    except Exception:  # pragma: no cover - defensive
        return ""

"""Bridge → PaymentFinality unified settlement boundary client.

The six-layer bridge pipeline decides whether value moved; the
PaymentFinality state machine (``/api/payment/*`` on KoreNet.API) is the
platform's single final-settlement boundary. This client projects every
``SETTLED`` bridge transfer into that boundary so bank and DLT transfers
share one finality surface:

    POST /api/payment/initiate                      (Rail = CRYPTO)
    POST /api/payment/{koreId}/instruction-accepted
    POST /api/payment/{koreId}/interbank-settled

DLT transfers stop at ``INTERBANK_SETTLED`` with authenticated evidence
(source/destination tx hashes, oracle proof, KoreChain anchor refs, ISO
20022 creditor parties). Nostro/GL/sub-ledger legs are bank-specific and
are never fabricated — downstream nostro services and the settlement
sentinel drive them exactly as they do for bank settlements.

Fail-visible, never blocking: the bridge receipt is already settled truth
by the time this runs, so a failure to mint or walk the finality row is
reported through ``emit_error_event`` (transactional outbox → Service Bus
topic → Teams ops channel), not silently dropped. Every call is
idempotent — the current row is read first and only the transitions still
needed are attempted, so a retry or replay can never double-advance the
state machine.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import urllib.error
import urllib.request
import uuid
from typing import Any, Dict, Optional

from korenet_infrastructure.api._sovereign_gate import emit_error_event

logger = logging.getLogger("KoreNet.LifeBridge.FinalityBridge")

# ---------------------------------------------------------------------------
# W15-VAULT-RELEASE — durable payment idempotency on the finality boundary
#
# The POSTs below (/api/payment/initiate, .../instruction-accepted,
# .../interbank-settled) assert payment lifecycle state — money-adjacent
# dispatch. Each POST now claims a durable (payment_id, instruction_hash)
# record BEFORE transport via the shared in-package guard
# (``korenet_infrastructure.payment.idempotency`` →
# ``Scripts/payment_idempotency.py::PaymentGuard``) and records
# acknowledged|rejected|indeterminate AFTER. Guard unavailability fails
# closed — an unguarded state assertion is never sent. Read-only GETs pass
# through unguarded. payment_id is the stable economic identity
# (koreId + transition op); the full instruction body is claimed so any
# mutation raises PaymentConflict (fail-closed).
# ---------------------------------------------------------------------------
_IDEM = None
_IDEM_LOADED = False


def _payment_idempotency():
    """Lazily load the shared in-package idempotency helpers (W10 pattern)."""
    global _IDEM, _IDEM_LOADED
    if _IDEM_LOADED:
        return _IDEM
    _IDEM_LOADED = True
    try:
        from korenet_infrastructure.payment import idempotency as _idem_mod

        _IDEM = _idem_mod
    except Exception as exc:  # noqa: BLE001
        logger.warning("payment idempotency helpers unavailable: %s", exc)
        _IDEM = None
    return _IDEM


def _leg_identity(method: str, path: str, body: Optional[Dict[str, Any]]) -> str:
    """Stable economic leg identity for a finality transition."""
    kid = ""
    if isinstance(body, dict):
        kid = str(body.get("koreId") or "")
    if not kid:
        parts = [p for p in str(path).split("/") if p]
        # /api/payment/{koreId}/<op>
        if len(parts) >= 3 and parts[0] == "api" and parts[1] == "payment":
            kid = parts[2]
    op = str(path).rstrip("/").split("/")[-1] or method.lower()
    if not kid:
        canon = json.dumps({"p": path, "b": body}, sort_keys=True, default=str)
        kid = hashlib.sha256(canon.encode("utf-8")).hexdigest()[:16]
    return f"LIFE-FINALITY:{kid}:{op}"

_TIMEOUT_S = 30


def _api_base() -> str:
    return (
        os.environ.get("PAYMENT_FINALITY_API_BASE")
        or os.environ.get("KORENET_DOTNET_API_BASE")
        or "http://korenet-korenet-api:8080"
    ).rstrip("/")


def _headers() -> Dict[str, str]:
    from korenet_infrastructure.runbook.http_auth import auth_headers

    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    headers.update(auth_headers())
    return headers


def _call(method: str, path: str, body: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Call the PaymentFinality API. Returns decoded JSON or {}.

    Raises :class:`RuntimeError` on transport errors and on non-2xx
    responses that represent a real refusal (400/409). 404 is returned as
    ``{"_not_found": True}`` so callers can treat a missing row as "mint it".
    """
    is_post = method.upper() == "POST"
    idem = _payment_idempotency() if is_post else None
    guard = idem.new_payment_guard() if idem is not None else None
    leg_id = instruction = None
    if is_post:
        if guard is None:
            raise RuntimeError(
                f"PaymentFinality {method} {path} refused: payment idempotency "
                "guard unavailable — an unguarded state assertion is never sent"
            )
        leg_id = _leg_identity(method, path, body)
        instruction = {"endpoint": path, "body": body}
        claim, claim_err = idem.claim_or_none(
            guard, leg_id, instruction, channel="life-bridge-finality"
        )
        cstatus = getattr(claim, "status", None) if claim is not None else None
        if claim is None or cstatus != "proceed":
            cdetail = (
                (getattr(claim, "detail", "") or claim_err or "")
                if claim is not None
                else (claim_err or "")
            )
            raise RuntimeError(
                f"PaymentFinality {method} {path} not dispatched: {cdetail}"
            )

    req = urllib.request.Request(
        f"{_api_base()}{path}",
        method=method,
        data=json.dumps(body, default=str).encode("utf-8") if body is not None else None,
        headers=_headers(),
    )
    try:
        with urllib.request.urlopen(req, timeout=_TIMEOUT_S) as resp:
            raw = resp.read().decode("utf-8")
            result = json.loads(raw) if raw else {}
        if is_post:
            idem.finish_leg(
                guard, leg_id, instruction, idem.STATUS_ACKNOWLEDGED,
                detail=f"HTTP {getattr(resp, 'status', 200)}",
            )
        return result
    except urllib.error.HTTPError as exc:
        if is_post:
            idem.finish_leg(
                guard, leg_id, instruction,
                idem.STATUS_REJECTED if 400 <= exc.code < 500
                else idem.STATUS_INDETERMINATE,
                detail=f"HTTP {exc.code}",
            )
        detail = ""
        try:
            detail = exc.read().decode("utf-8")[:500]
        except Exception:  # noqa: BLE001
            pass
        if exc.code == 404:
            return {"_not_found": True}
        raise RuntimeError(
            f"PaymentFinality {method} {path} refused: HTTP {exc.code} {detail}"
        ) from exc
    except (urllib.error.URLError, ValueError, OSError) as exc:
        if is_post:
            idem.finish_leg(
                guard, leg_id, instruction, idem.STATUS_INDETERMINATE,
                detail=f"{type(exc).__name__}: {exc}",
            )
        raise RuntimeError(
            f"PaymentFinality {method} {path} unreachable: {exc}"
        ) from exc


def _current_state(kore_id: str) -> Optional[str]:
    """Return the row's CurrentState, or None when no finality row exists."""
    result = _call("GET", f"/api/payment/{kore_id}/finality", None)
    if result.get("_not_found"):
        return None
    return result.get("currentState") or result.get("CurrentState")


def _dest_tx_hash(receipt: Any) -> str:
    for tx in reversed(getattr(receipt, "chain_txs", []) or []):
        h = str(getattr(tx, "tx_hash", "") or "")
        if h:
            return h
    return ""


def _source_tx_hash(receipt: Any) -> str:
    for tx in getattr(receipt, "chain_txs", []) or []:
        h = str(getattr(tx, "tx_hash", "") or "")
        if h:
            return h
    return ""


def _creditor_block(request: Any) -> Dict[str, str]:
    return {
        "creditorName": str(getattr(request, "creditor_name", "") or ""),
        "creditorAccount": str(getattr(request, "creditor_account", "") or ""),
        "creditorBic": str(getattr(request, "creditor_bic", "") or ""),
        "ultimateCreditor": str(getattr(request, "ultimate_creditor", "") or ""),
    }


def _initiate_body(receipt: Any, request: Any) -> Dict[str, Any]:
    transfer_id = str(getattr(request, "transfer_id", "") or "")
    try:
        uetr = str(uuid.UUID(transfer_id))
    except (ValueError, AttributeError, TypeError):
        uetr = None
    body: Dict[str, Any] = {
        "koreId": str(request.kore_id),
        "rail": "CRYPTO",
        "amount": str(request.amount),
        "currency": str(request.asset_symbol),
        "sourceVaultId": str(getattr(request, "source_vault_id", "") or "") or None,
        "senderInstitution": "KORENET",
        "receiverInstitution": str(getattr(request, "creditor_bic", "") or "KORECHAIN_BRIDGE"),
        # ISO 20022 parties — distinct endpoints, never the wallet address.
        "beneficiaryName": str(getattr(request, "creditor_name", "") or "")
        or str(getattr(request, "to_address", "") or ""),
        "beneficiaryAccount": str(getattr(request, "creditor_account", "") or ""),
        "createdBy": "LifeBridge.FinalityBridge",
        "metadata": {
            "transferId": transfer_id,
            "lane": str(getattr(getattr(receipt, "lane", None), "value", getattr(receipt, "lane", ""))),
            "direction": str(getattr(getattr(request, "direction", None), "value", "")),
            "corridor": str(getattr(request, "corridor", "") or ""),
            "fromAddress": str(getattr(request, "from_address", "") or ""),
            "toAddress": str(getattr(request, "to_address", "") or ""),
            "destinationNetwork": str(getattr(request, "destination_network", "") or ""),
            "settlementModel": "DLT_BRIDGE_SIX_LAYER",
            **_creditor_block(request),
        },
    }
    if uetr:
        body["uetr"] = uetr
    return body


def _accepted_body(receipt: Any, request: Any) -> Dict[str, Any]:
    return {
        "processorReference": str(getattr(request, "transfer_id", "") or ""),
        "processorName": "LIFE_BRIDGE",
        "evidence": {
            "sourceTxHash": _source_tx_hash(receipt),
            "lane": str(getattr(getattr(receipt, "lane", None), "value", getattr(receipt, "lane", ""))),
        },
    }


def _settled_body(receipt: Any, request: Any) -> Dict[str, Any]:
    oracle = getattr(receipt, "oracle_proof", None)
    return {
        "settlementReference": _dest_tx_hash(receipt)
        or str(getattr(request, "transfer_id", "") or ""),
        "settlementSystem": "KORECHAIN_BRIDGE",
        "artifactType": "DLT_TX",
        "settlementAmount": str(request.amount),
        "settlementCurrency": str(request.asset_symbol),
        "rawArtifactHash": (receipt.anchor_refs[-1] if getattr(receipt, "anchor_refs", None) else None)
        or str(getattr(receipt, "ledger_root", "") or ""),
        "evidence": {
            "sourceTxHash": _source_tx_hash(receipt),
            "destinationTxHash": _dest_tx_hash(receipt),
            "oracleProof": oracle.to_dict() if hasattr(oracle, "to_dict") else None,
            "anchorRefs": list(getattr(receipt, "anchor_refs", []) or []),
            "ledgerRoot": str(getattr(receipt, "ledger_root", "") or ""),
            "chainTxs": [t.to_dict() for t in (getattr(receipt, "chain_txs", []) or []) if hasattr(t, "to_dict")],
            **_creditor_block(request),
        },
    }


def _record_bridge_settled(receipt: Any, request: Any) -> Dict[str, Any]:
    """Mint (if needed) and walk the finality row to INTERBANK_SETTLED."""
    kore_id = str(request.kore_id)
    state = _current_state(kore_id)
    transitions = []

    if state is None:
        result = _call("POST", "/api/payment/initiate", _initiate_body(receipt, request))
        if not result.get("success", True):
            raise RuntimeError(
                f"PaymentFinality initiate refused for {kore_id}: "
                f"{result.get('errorMessage') or result.get('error') or result}"
            )
        state = "INITIATED"
        transitions.append("INITIATED")

    if state == "INITIATED":
        result = _call(
            "POST",
            f"/api/payment/{kore_id}/instruction-accepted",
            _accepted_body(receipt, request),
        )
        if not result.get("success", True):
            raise RuntimeError(
                f"instruction-accepted refused for {kore_id}: {result.get('errorMessage')}"
            )
        state = "INSTRUCTION_ACCEPTED"
        transitions.append("INSTRUCTION_ACCEPTED")

    if state == "INSTRUCTION_ACCEPTED":
        result = _call(
            "POST",
            f"/api/payment/{kore_id}/interbank-settled",
            _settled_body(receipt, request),
        )
        if not result.get("success", True):
            raise RuntimeError(
                f"interbank-settled refused for {kore_id}: {result.get('errorMessage')}"
            )
        state = "INTERBANK_SETTLED"
        transitions.append("INTERBANK_SETTLED")

    return {"koreId": kore_id, "state": state, "transitions": transitions}


def record_bridge_settled(receipt: Any, request: Any) -> Optional[Dict[str, Any]]:
    """Project a SETTLED bridge transfer into the PaymentFinality boundary.

    Returns the resulting row state on success. On failure the error is
    routed (outbox → Service Bus → Teams ops channel) and None is returned;
    the function never raises because the bridge receipt already carries
    the settled truth — a missing finality row is an ops gap to alert on,
    not a reason to pretend the settlement did not happen.
    """
    if getattr(receipt, "status", "") != "SETTLED":
        return None
    try:
        result = _record_bridge_settled(receipt, request)
        logger.info(
            "Bridge transfer %s projected into PaymentFinality "
            "(koreId=%s state=%s transitions=%s)",
            getattr(request, "transfer_id", ""),
            result["koreId"],
            result["state"],
            result["transitions"],
        )
        return result
    except Exception as exc:  # noqa: BLE001 - fail-visible, never blocking
        emit_error_event(
            code="FINALITY_BOUNDARY_SYNC_FAILED",
            message=(
                f"Bridge transfer {getattr(request, 'transfer_id', '?')} settled "
                f"but could not be projected into the PaymentFinality boundary: {exc}"
            ),
            category="settlement",
            correlation_id=str(getattr(request, "correlation_id", "") or "")
            or str(getattr(request, "transfer_id", "") or ""),
            source="LifeBridge.FinalityBridge",
            severity="CRITICAL",
            context={
                "transferId": str(getattr(request, "transfer_id", "") or ""),
                "koreId": str(getattr(request, "kore_id", "") or ""),
            },
        )
        return None


def _relay_kore_id(result: Any) -> str:
    return (
        f"LOCKMINT-{int(result.origin_chain_id)}-{int(result.dest_chain_id)}"
        f"-{str(result.action).upper()}-{int(result.key_id)}"
    )


def _record_relay_settled(result: Any, event: Any) -> Dict[str, Any]:
    """Walk a confirmed lockmint relay to INTERBANK_SETTLED on the shared
    boundary. Source tx hash comes from the chain event; destination tx hash
    is the confirmed relay receipt — source-chain finality alone is never
    treated as settlement."""
    kore_id = _relay_kore_id(result)
    action = str(result.action).upper()
    state = _current_state(kore_id)
    transitions = []

    if state is None:
        initiate = {
            "koreId": kore_id,
            "rail": "CRYPTO",
            "amount": str(getattr(event, "amount", "")),
            "currency": str(getattr(event, "asset", getattr(event, "wrapped", ""))),
            "senderInstitution": "KORENET",
            "receiverInstitution": "LOCKMINT_RELAYER",
            "beneficiaryName": "",
            "beneficiaryAccount": "",
            "createdBy": "LockMintRelayer.FinalityBridge",
            "metadata": {
                "transferId": kore_id,
                "settlementModel": "LOCKMINT_RELAYER",
                "action": action,
                "originChainId": int(result.origin_chain_id),
                "destChainId": int(result.dest_chain_id),
                "keyId": int(result.key_id),
                # DLT endpoints live in metadata only — never in the ISO
                # 20022 creditor fields above.
                "walletEndpoint": str(
                    getattr(result, "evidence", {}).get("recipient", "")
                ),
            },
        }
        r = _call("POST", "/api/payment/initiate", initiate)
        if not r.get("success", True):
            raise RuntimeError(f"initiate refused for {kore_id}: {r.get('errorMessage')}")
        state = "INITIATED"
        transitions.append("INITIATED")

    if state == "INITIATED":
        r = _call("POST", f"/api/payment/{kore_id}/instruction-accepted", {
            "processorReference": f"{action}-{int(result.key_id)}",
            "processorName": "LOCKMINT_RELAYER",
            "evidence": {"sourceTxHash": str(getattr(event, "tx_hash", ""))},
        })
        if not r.get("success", True):
            raise RuntimeError(f"instruction-accepted refused for {kore_id}: {r.get('errorMessage')}")
        state = "INSTRUCTION_ACCEPTED"
        transitions.append("INSTRUCTION_ACCEPTED")

    if state == "INSTRUCTION_ACCEPTED":
        r = _call("POST", f"/api/payment/{kore_id}/interbank-settled", {
            "settlementReference": str(result.tx_hash),
            "settlementSystem": "LOCKMINT_BRIDGE",
            "artifactType": "DLT_TX",
            "settlementAmount": str(getattr(event, "amount", "")),
            "settlementCurrency": str(getattr(event, "asset", getattr(event, "wrapped", ""))),
            "evidence": {
                "sourceTxHash": str(getattr(event, "tx_hash", "")),
                "destinationTxHash": str(result.tx_hash),
                "blockNumber": int(result.block_number),
                "sigsCollected": int(result.sigs_collected),
                "relayEvidence": dict(getattr(result, "evidence", {}) or {}),
            },
        })
        if not r.get("success", True):
            raise RuntimeError(f"interbank-settled refused for {kore_id}: {r.get('errorMessage')}")
        state = "INTERBANK_SETTLED"
        transitions.append("INTERBANK_SETTLED")

    return {"koreId": kore_id, "state": state, "transitions": transitions}


def record_relay_settled(result: Any, event: Any) -> Optional[Dict[str, Any]]:
    """Project a confirmed lockmint relay (mintFromLock / releaseFromBurn)
    into the PaymentFinality boundary so relayer settlements share the same
    final-settlement surface as bank and bridge transfers.

    Fail-visible, never blocking: the on-chain receipt already carries the
    settled truth, so a projection failure is routed through the outbox →
    Service Bus → Teams path instead of being dropped.
    """
    try:
        out = _record_relay_settled(result, event)
        logger.info(
            "Lockmint relay %s projected into PaymentFinality (koreId=%s state=%s)",
            str(result.action), out["koreId"], out["state"],
        )
        return out
    except Exception as exc:  # noqa: BLE001 - fail-visible, never blocking
        # The projection failure is very often a malformed/partial result —
        # the same reason _relay_kore_id would raise. The error-report path
        # must never itself throw, or a projection failure becomes a tick
        # failure and the "never blocking" contract is broken.
        try:
            kore_id = _relay_kore_id(result)
        except Exception:  # noqa: BLE001 - correlation fallback, never blocking
            kore_id = (
                f"LOCKMINT-UNKNOWN-{getattr(result, 'key_id', '?')}"
                f"-{getattr(event, 'tx_hash', '')}"
            )
        emit_error_event(
            code="FINALITY_BOUNDARY_SYNC_FAILED",
            message=(
                f"Lockmint relay {getattr(result, 'action', '?')}"
                f"(keyId={getattr(result, 'key_id', '?')}) confirmed on-chain "
                f"but could not be projected into the PaymentFinality boundary: {exc}"
            ),
            category="settlement",
            correlation_id=kore_id,
            source="LockMintRelayer.FinalityBridge",
            severity="CRITICAL",
            context={"koreId": kore_id,
                     "txHash": str(getattr(result, "tx_hash", ""))},
        )
        return None

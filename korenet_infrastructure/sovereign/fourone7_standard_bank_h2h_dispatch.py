"""
4ONE7 phase-2 dispatch via Standard Bank host-to-host ISO 20022.

Submits pain.001 to Standard Bank API, waits for real pain.002 / pacs.002 (poll + webhook store).
No SOVEREIGN_AUTO ACK fabrication.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Dict, Optional

from korenet_infrastructure.sovereign.fourone7_live_swift_dispatch import (
    load_ready_pack,
    resolve_runbook_pack,
)

logger = logging.getLogger("KoreNet.Sovereign.FourOne7StandardBankH2H")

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


def _idem_blocked(runbook_id: str, corr: str, reason: str) -> Dict[str, Any]:
    return {
        "runbook_id": runbook_id,
        "correlation_id": corr,
        "channel": "STANDARD_BANK_H2H",
        "success": False,
        "transmitted": False,
        "idempotency_blocked": True,
        "error": reason,
    }


def transmit_standard_bank_h2h(
    env: Dict[str, str],
    *,
    runbook_id: str,
    hmac_key: bytes,
    correlation_id: Optional[str] = None,
    require_ready: bool = True,
    ack_timeout_seconds: int = 300,
) -> Dict[str, Any]:
    from execute_fnb_dossantos_300k_zar_system_ledger_deposit_production import (  # noqa: WPS433
        API_V1,
        api_post,
    )

    evidence_root = Path(
        env.get("KORENET_SOVEREIGN_EVIDENCE_DIR", "deployments/sovereign_evidence")
    )
    pack_dir = resolve_runbook_pack(evidence_root, runbook_id)
    loaded = load_ready_pack(pack_dir)

    if require_ready and loaded.get("execution_status") not in (None, "READY"):
        raise RuntimeError(
            f"Runbook {runbook_id} is not READY (status={loaded.get('execution_status')})."
        )
    if not loaded.get("uetr"):
        raise RuntimeError(f"UETR could not be resolved for runbook {runbook_id}")

    if env.get("FOURONE7_LIVE_SWIFT", "").strip().lower() not in ("1", "true", "yes", "on"):
        raise RuntimeError("FOURONE7_LIVE_SWIFT=1 required for Standard Bank H2H dispatch.")

    corr = correlation_id or f"4one7-sb-h2h-{runbook_id}"
    txn_id = env.get("FOURONE7_TXN_ID", "KORE-TXN-STDBANK-H2H")

    # Durable idempotency claim keyed on the stable UETR (W10-INFRA-ORCH).
    import hashlib as _hashlib

    idem = _idem()
    if idem is None:
        return _idem_blocked(
            runbook_id, corr,
            "payment idempotency guard unavailable — refusing Standard Bank H2H dispatch")
    leg_payment_id = f"4O7-SB-H2H:{loaded['uetr']}"
    leg_instruction = {
        "rail": "4one7_standard_bank_h2h",
        "uetr": loaded["uetr"],
        "runbook_id": runbook_id,
        "transaction_id": txn_id,
        "pain001_sha256": _hashlib.sha256(
            loaded["pain001_xml"].encode("utf-8")).hexdigest(),
    }
    guard = idem.new_payment_guard()
    claim, claim_err = idem.claim_or_none(
        guard, leg_payment_id, leg_instruction, channel="4one7_standard_bank_h2h")
    if claim is None or getattr(claim, "status", None) != "proceed":
        cstatus = getattr(claim, "status", "error") if claim is not None else "error"
        return _idem_blocked(
            runbook_id, corr,
            f"idempotency claim {cstatus}: "
            f"{getattr(claim, 'detail', '') or claim_err}")

    payload = {
        "runbookId": runbook_id,
        "pain001Xml": loaded["pain001_xml"],
        "uetr": loaded["uetr"],
        "transactionId": txn_id,
        "correlationId": corr,
        "waitForAcks": True,
        "ackTimeoutSeconds": int(env.get("STANDARD_BANK_ACK_TIMEOUT_SECONDS", str(ack_timeout_seconds))),
        "pollIntervalSeconds": int(env.get("STANDARD_BANK_ACK_POLL_INTERVAL_SECONDS", "5")),
    }

    status, body = api_post(
        f"{API_V1}/standardbank/iso20022/4one7/dispatch",
        payload,
        phase="4one7-standardbank-h2h",
        lick_key=hmac_key,
        use_lick=True,
        require_ok=False,
        extra_headers={
            "X-Correlation-Id": corr,
            "X-Runbook-Id": runbook_id,
            "X-Dispatch-Channel": "STANDARD_BANK_H2H",
        },
    )

    ack_state = body.get("ackState") if isinstance(body, dict) else None
    transmitted = bool(body.get("transmitted")) if isinstance(body, dict) else False
    success = status < 400 and bool(body.get("success")) if isinstance(body, dict) else False

    result: Dict[str, Any] = {
        "runbook_id": runbook_id,
        "correlation_id": corr,
        "channel": "STANDARD_BANK_H2H",
        "http_status": status,
        "uetr": loaded["uetr"],
        "pack_dir": str(pack_dir),
        "api_response": body,
        "transmitted": transmitted,
        "success": success,
        "ack_state": ack_state,
    }

    # Record leg outcome: real accept (HTTP<400 + body.success) -> acknowledged;
    # 4xx -> rejected; everything else -> indeterminate.
    if success:
        _outcome = idem.STATUS_ACKNOWLEDGED
    elif 400 <= int(status or 0) < 500:
        _outcome = idem.STATUS_REJECTED
    else:
        _outcome = idem.STATUS_INDETERMINATE
    idem.finish_leg(guard, leg_payment_id, leg_instruction, _outcome,
                    detail=f"http={status} success={success} ack_state={'yes' if ack_state else 'no'}")

    if success and ack_state:
        _seal_standard_bank_acks(pack_dir, ack_state, hmac_key, result)

    return result


def _seal_standard_bank_acks(
    pack_dir: Path,
    ack_state: Dict[str, Any],
    hmac_key: bytes,
    result: Dict[str, Any],
) -> None:
    from korenet_infrastructure.sovereign._evidence import seal_phase  # noqa: WPS433

    pain002 = ack_state.get("pain002") or ack_state.get("Pain002") or {}
    pacs002 = ack_state.get("pacs002") or ack_state.get("Pacs002") or {}

    seal_phase(
        hmac_key,
        pack_dir,
        "standardbank-pain001-submitted",
        {
            "channel": "STANDARD_BANK_H2H",
            "uetr": result.get("uetr"),
            "standard_bank_payment_id": result.get("api_response", {}).get("standardBankPaymentId"),
            "correlation_id": result.get("correlation_id"),
            "transmitted": True,
        },
    )

    if pain002:
        if pain002.get("iso20022Xml"):
            (pack_dir / "pain002_standardbank_live.xml").write_text(
                str(pain002["iso20022Xml"]), encoding="utf-8"
            )
        seal_phase(
            hmac_key,
            pack_dir,
            "pain002-ack",
            {
                "message": "Standard Bank pain.002 (live)",
                "status_code": pain002.get("groupStatus"),
                "transaction_status": pain002.get("transactionStatus"),
                "status_reason": pain002.get("statusReason"),
                "source": pain002.get("source", "STANDARD_BANK_H2H"),
                "uetr": result.get("uetr"),
                "mode": "STANDARD_BANK_H2H_LIVE",
            },
        )

    if pacs002:
        if pacs002.get("iso20022Xml"):
            (pack_dir / "pacs002_standardbank_live.xml").write_text(
                str(pacs002["iso20022Xml"]), encoding="utf-8"
            )
        seal_phase(
            hmac_key,
            pack_dir,
            "pacs002-settlement",
            {
                "message": "Standard Bank pacs.002 (live)",
                "status_code": pacs002.get("groupStatus"),
                "transaction_status": pacs002.get("transactionStatus"),
                "status_reason": pacs002.get("statusReason"),
                "source": pacs002.get("source", "STANDARD_BANK_H2H"),
                "uetr": result.get("uetr"),
                "mode": "STANDARD_BANK_H2H_LIVE",
            },
        )

    seal_phase(
        hmac_key,
        pack_dir,
        "standardbank-h2h-complete",
        {"ack_state": ack_state, "correlation_id": result.get("correlation_id")},
    )

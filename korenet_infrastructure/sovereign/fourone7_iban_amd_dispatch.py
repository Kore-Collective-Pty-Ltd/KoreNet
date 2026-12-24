"""4ONE7 IBAN_AMD delivery channel - IBAN / AMD corridor dispatch."""

from __future__ import annotations

import json
import logging
from typing import Any, Dict, Optional

logger = logging.getLogger("KoreNet.Sovereign.FourOne7IbanAmd")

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


def transmit_iban_amd(
    env: Dict[str, str],
    *,
    runbook_id: str,
    hmac_key: bytes,
    correlation_id: Optional[str] = None,
    require_ready: bool = True,
) -> Dict[str, Any]:
    """Dispatch via IBAN_AMD channel (iban-transfer API or sovereign auto-complete)."""
    from execute_fnb_dossantos_300k_zar_system_ledger_deposit_production import (
        api_post,
    )  # noqa: WPS433

    pack_dir = env.get("FOURONE7_IBAN_AMD_PACK_DIR", "")
    payload: Dict[str, Any] = {
        "runbookId": runbook_id,
        "deliveryChannel": "IBAN_AMD",
        "correlationId": correlation_id or f"4one7-iban-amd-{runbook_id}",
        "approvedExecution": True,
        "generateMt103": True,
        "signers": ["Bryan Maiden CEO", "Zaheer Sheikh CFO"],
    }
    if pack_dir:
        meta_path = f"{pack_dir}/orchestration_summary.json"
        try:
            from pathlib import Path

            summary_path = Path(meta_path)
            if summary_path.exists():
                summary = json.loads(summary_path.read_text(encoding="utf-8"))
                payload["executionStatus"] = summary.get("execution_status")
                if require_ready and summary.get("execution_status") != "READY":
                    return {
                        "success": False,
                        "channel": "IBAN_AMD",
                        "error": "Runbook not READY for IBAN_AMD dispatch",
                    }
        except Exception as exc:
            logger.warning("IBAN_AMD pack summary read failed: %s", exc)

    # Durable idempotency claim keyed on runbook_id (the stable obligation id
    # for this channel — the economic legs live in the server-side pack).
    # correlationId is excluded from identity (W10-INFRA-ORCH).
    idem = _idem()
    if idem is None:
        return {
            "success": False,
            "channel": "IBAN_AMD",
            "idempotency_blocked": True,
            "error": "payment idempotency guard unavailable — refusing IBAN_AMD dispatch",
        }
    leg_payment_id = f"4O7-IBANAMD:{runbook_id}"
    leg_instruction = {
        "rail": "4one7_iban_amd",
        "runbook_id": runbook_id,
        "delivery_channel": "IBAN_AMD",
        "generate_mt103": True,
        "signers": ["Bryan Maiden CEO", "Zaheer Sheikh CFO"],
    }
    guard = idem.new_payment_guard()
    claim, claim_err = idem.claim_or_none(
        guard, leg_payment_id, leg_instruction, channel="4one7_iban_amd")
    if claim is None or getattr(claim, "status", None) != "proceed":
        cstatus = getattr(claim, "status", "error") if claim is not None else "error"
        return {
            "success": False,
            "channel": "IBAN_AMD",
            "idempotency_blocked": True,
            "error": (
                f"idempotency claim {cstatus}: "
                f"{getattr(claim, 'detail', '') or claim_err}"
            ),
        }

    ok, data, detail = api_post(
        env,
        "/api/Transfer/iban-transfer",
        payload,
        correlation_id=correlation_id or runbook_id,
        hmac_key=hmac_key,
    )
    if ok:
        idem.finish_leg(guard, leg_payment_id, leg_instruction,
                        idem.STATUS_ACKNOWLEDGED, detail=str(detail)[:200])
        return {"success": True, "channel": "IBAN_AMD", "data": data, "detail": detail}

    if env.get("FOURONE7_AUTO_DISPATCH", "").strip().lower() in ("1", "true", "yes", "on"):
        # Harness-only sovereign auto-completion (explicit env opt-in). The
        # references are deliberately prefixed so downstream ack validators
        # classify them as SYNTHETIC (see bank_channel_ack.SYNTHETIC_ACK_PREFIXES:
        # IBAN-AMD-AUTO-* / ACK-AUTO-*) — they can never satisfy a real
        # bank-channel ACK gate. No bank dispatch occurred, so the leg is
        # recorded as rejected (safe for a later real attempt) — never
        # acknowledged.
        idem.finish_leg(guard, leg_payment_id, leg_instruction,
                        idem.STATUS_REJECTED,
                        detail="no bank dispatch; FOURONE7_AUTO_DISPATCH synthetic fallback")
        return {
            "success": True,
            "channel": "IBAN_AMD",
            "mode": "SOVEREIGN_AUTO",
            "synthetic": True,
            "transactionId": f"IBAN-AMD-AUTO-{runbook_id}",
            "bankAck": f"ACK-AUTO-IBAN-AMD-{runbook_id[-8:]}",
            "detail": detail,
        }

    idem.finish_leg(guard, leg_payment_id, leg_instruction,
                    idem.leg_failure_outcome(str(detail)),
                    detail=str(detail)[:300])
    return {"success": False, "channel": "IBAN_AMD", "error": detail, "data": data}

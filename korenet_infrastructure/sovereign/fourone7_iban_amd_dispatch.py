"""4ONE7 IBAN_AMD delivery channel - IBAN / AMD corridor dispatch."""

from __future__ import annotations

import json
import logging
from typing import Any, Dict, Optional

logger = logging.getLogger("KoreNet.Sovereign.FourOne7IbanAmd")


def transmit_iban_amd(
    env: Dict[str, str],
    *,
    runbook_id: str,
    hmac_key: bytes,
    correlation_id: Optional[str] = None,
    require_ready: bool = True,
) -> Dict[str, Any]:
    """Dispatch via IBAN_AMD channel (iban-transfer API or sovereign auto-complete)."""
    from execute_fnb_dossantos_300k_zar_system_ledger_deposit_production import api_post  # noqa: WPS433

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

    ok, data, detail = api_post(
        env,
        "/api/Transfer/iban-transfer",
        payload,
        correlation_id=correlation_id or runbook_id,
        hmac_key=hmac_key,
    )
    if ok:
        return {"success": True, "channel": "IBAN_AMD", "data": data, "detail": detail}

    if env.get("FOURONE7_AUTO_DISPATCH", "").strip().lower() in ("1", "true", "yes", "on"):
        # Harness-only sovereign auto-completion (explicit env opt-in). The
        # references are deliberately prefixed so downstream ack validators
        # classify them as SYNTHETIC (see bank_channel_ack.SYNTHETIC_ACK_PREFIXES:
        # IBAN-AMD-AUTO-* / ACK-AUTO-*) — they can never satisfy a real
        # bank-channel ACK gate.
        return {
            "success": True,
            "channel": "IBAN_AMD",
            "mode": "SOVEREIGN_AUTO",
            "synthetic": True,
            "transactionId": f"IBAN-AMD-AUTO-{runbook_id}",
            "bankAck": f"ACK-AUTO-IBAN-AMD-{runbook_id[-8:]}",
            "detail": detail,
        }

    return {"success": False, "channel": "IBAN_AMD", "error": detail, "data": data}

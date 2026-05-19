"""
4ONE7 live SWIFT dispatch — second phase after READY evidence pack.

Posts pain.001 / pacs.008 through KoreNet API live-dispatch (KoreSwiftNet + outbound gateway).
DOES NOT fabricate pain002/pacs002 ACKs; fails closed on gateway errors.
"""

from __future__ import annotations

import json
import logging
import re
import uuid
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

logger = logging.getLogger("KoreNet.Sovereign.FourOne7LiveSwift")

UETR_RE = re.compile(
    r"<(?:[A-Za-z]+:)?UETR[^>]*>([0-9A-Fa-f\-]{36})</(?:[A-Za-z]+:)?UETR>",
    re.IGNORECASE,
)


def resolve_runbook_pack(evidence_root: Path, runbook_id: str) -> Path:
    pack = evidence_root / "4one7_multi_currency" / runbook_id
    if not pack.is_dir():
        raise FileNotFoundError(f"Runbook evidence pack not found: {pack}")
    return pack


def load_ready_pack(pack_dir: Path) -> Dict[str, Any]:
    pain_path = pack_dir / "pain001_initiation.xml"
    if not pain_path.exists():
        raise FileNotFoundError(f"pain001_initiation.xml missing in {pack_dir}")

    pain_xml = pain_path.read_text(encoding="utf-8")
    meta: Dict[str, Any] = {}
    meta_path = pack_dir / "pain001_initiation_meta.json"
    if meta_path.exists():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))

    uetr = meta.get("uetr") or meta.get("UETR")
    if not uetr:
        m = UETR_RE.search(pain_xml)
        uetr = m.group(1).upper() if m else None

    summary_path = pack_dir / "orchestration_summary.json"
    execution_status = None
    if summary_path.exists():
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
        execution_status = summary.get("execution_status") or summary.get("executionStatus")

    return {
        "pack_dir": str(pack_dir),
        "pain001_xml": pain_xml,
        "uetr": uetr,
        "pain_meta": meta,
        "execution_status": execution_status,
    }


def transmit_live_swift(
    env: Dict[str, str],
    *,
    runbook_id: str,
    hmac_key: bytes,
    correlation_id: Optional[str] = None,
    require_ready: bool = True,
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
            f"Runbook {runbook_id} is not READY "
            f"(status={loaded.get('execution_status')}). "
            "Complete phase 'ready' before live SWIFT."
        )

    if not loaded.get("uetr"):
        raise RuntimeError(f"UETR could not be resolved for runbook {runbook_id}")

    if not env.get("FOURONE7_LIVE_SWIFT", "").strip().lower() in ("1", "true", "yes", "on"):
        raise RuntimeError(
            "FOURONE7_LIVE_SWIFT=1 required for live SWIFT transmission."
        )

    txn_id = env.get("FOURONE7_TXN_ID", "KORE-TXN-190526/45362728-8B8A")
    corr = correlation_id or f"4one7-live-swift-{runbook_id}"

    payload = {
        "transactionId": txn_id,
        "runbookId": runbook_id,
        "uetr": loaded["uetr"],
        "pain001Xml": loaded["pain001_xml"],
        "liveTransmit": True,
        "adapters": ["KoreSwiftNet", "FIN"],
        "rebroadcastUetr": True,
        "correlationId": corr,
    }

    status, body = api_post(
        f"{API_V1}/swift/live-dispatch",
        payload,
        phase="4one7-live-swift",
        lick_key=hmac_key,
        use_lick=True,
        require_ok=False,
        extra_headers={
            "X-Correlation-Id": corr,
            "X-Runbook-Id": runbook_id,
            "X-Swift-Live-Transmit": "true",
        },
    )

    result: Dict[str, Any] = {
        "runbook_id": runbook_id,
        "correlation_id": corr,
        "http_status": status,
        "uetr": loaded["uetr"],
        "pack_dir": str(pack_dir),
        "api_response": body,
        "transmitted": bool(body.get("transmitted")) if isinstance(body, dict) else False,
        "success": status < 400 and bool(body.get("transmitted")) if isinstance(body, dict) else False,
    }

    if result["success"]:
        _seal_live_dispatch(pack_dir, result, hmac_key)
    return result


def _seal_live_dispatch(pack_dir: Path, result: Dict[str, Any], hmac_key: bytes) -> None:
    from korenet_infrastructure.sovereign._evidence import seal_phase  # noqa: WPS433

    seal_phase(
        hmac_key,
        pack_dir,
        "live-swift-transmitted",
        {
            "channel": "KORE_SWIFTNET_LIVE",
            "uetr": result.get("uetr"),
            "correlation_id": result.get("correlation_id"),
            "http_status": result.get("http_status"),
            "transmitted": result.get("transmitted"),
            "api_response": {
                k: result["api_response"].get(k)
                for k in ("transaction_id", "uetr", "pain_kore_id", "pacs_kore_id", "adapters_used")
                if isinstance(result.get("api_response"), dict)
            },
        },
    )

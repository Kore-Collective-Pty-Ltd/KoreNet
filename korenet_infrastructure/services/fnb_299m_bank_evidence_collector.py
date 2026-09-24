"""Collect FNB 29.9M bank evidence from live KoreNet bank-documentation / connector APIs."""

from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from korenet_infrastructure.services.fnb_bank_evidence_client import (
    CANONICAL,
    is_failed,
    retrieve_all_documents,
)
from korenet_infrastructure.services.inspector_gadget_forensic_audit import _hash_file

PAYMENT_ID = CANONICAL["transactionId"]


def _save_json(path: Path, data: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")


def collect_bank_api_evidence(output_root: Path) -> Dict[str, Any]:
    """Pull live API responses and persist under bank_evidence/api/."""
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    api_dir = output_root / "bank_evidence" / "api" / ts
    api_dir.mkdir(parents=True, exist_ok=True)

    docs = retrieve_all_documents()
    evidence_path = api_dir / f"api_responses_{ts}.json"
    _save_json(evidence_path, {"timestamp": ts, "transaction": CANONICAL, "responses": docs})

    register: List[Dict[str, Any]] = []
    evd_seq = 100
    repo_root = output_root.parent

    for name, resp in docs.items():
        if name.endswith("_health") or name == "health":
            continue
        if is_failed(resp):
            continue
        entry_id = f"EVD-API-{evd_seq:03d}"
        evd_seq += 1
        doc_path = api_dir / f"{name}.json"
        _save_json(doc_path, resp)
        artifact_file = doc_path
        content = resp.get("content")
        if isinstance(content, str) and content.strip():
            txt_path = api_dir / f"{name}.txt"
            txt_path.write_text(content, encoding="utf-8")
            artifact_file = txt_path
        rel = artifact_file.relative_to(repo_root)
        reg_entry: Dict[str, Any] = {
            "id": entry_id,
            "path": str(rel).replace("\\", "/"),
            "description": f"Live API bank evidence - {name}",
            "type": "API_BANK_EVIDENCE",
            "source": resp.get("retrievalSource", "BANK_CONNECTOR"),
            "httpStatus": resp.get("_http_status"),
            "documentType": resp.get("documentType"),
            "fullPath": str(artifact_file),
        }
        reg_entry.update(_hash_file(artifact_file))
        register.append(reg_entry)

    failed = [k for k, v in docs.items() if is_failed(v)]
    ok = [k for k, v in docs.items() if not is_failed(v)]
    summary = {
        "timestamp": ts,
        "apiEvidenceDir": str(api_dir),
        "apiResponsesFile": str(evidence_path),
        "retrieved": ok,
        "failed": failed,
        "evidenceRegister": register,
        "success": bool(ok),
    }
    _save_json(api_dir / "collection_summary.json", summary)
    return summary


def merge_api_evidence_register(
    base_register: List[Dict[str, Any]], api_summary: Dict[str, Any]
) -> List[Dict[str, Any]]:
    return list(base_register) + list(api_summary.get("evidenceRegister", []))

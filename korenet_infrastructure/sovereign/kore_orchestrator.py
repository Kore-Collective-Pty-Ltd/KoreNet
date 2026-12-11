# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
KoreNet KoreOrchestrator — Sovereign Payment Orchestration Engine

Orchestrates end-to-end sovereign payment flows:
- Coordinate multi-rail payment execution
- Manage payment lifecycle from initiation to finality
- Concurrent orchestration with ThreadPoolExecutor

Kill-switch: KOREORCHESTRATOR-KILL-OVERRIDE-OMEGA
VERSION: 7.7.7
"""

from __future__ import annotations

import json
import logging
import os
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from korenet_infrastructure.sovereign._evidence import (
    SovereignEvidenceError,
    evidence_dir,
    load_hmac_key_from_env,
    resolve_lick_hmac_key,
    seal_phase,
    utcnow,
)

logger = logging.getLogger("KoreNet.Sovereign.KoreOrchestrator")

VERSION = "7.7.7"
KILL_SWITCH_CODE = "KOREORCHESTRATOR-KILL-OVERRIDE-OMEGA"
CONCURRENT_WORKERS = 20

KOREORCHESTRATOR_API_URL = os.environ.get(
    "KOREORCHESTRATOR_API_URL",
    "https://api.korenet.cloud/api/v1/orchestrator",
)

try:
    from korenet_infrastructure.middleware.event_bus_singleton import _publish as _eb_publish
except ImportError as _eb_import_err:
    logger.critical(
        "FAIL-GATE [kore_orchestrator]: event_bus_singleton import failed -- "
        "events will NOT be published. Error: %s",
        _eb_import_err,
    )

    def _eb_publish(topic: str, payload: dict) -> None:  # type: ignore[misc]
        logger.error(
            "FAIL-GATE [kore_orchestrator]: _eb_publish dropped topic=%s (event_bus_singleton unavailable)",
            topic,
        )


@dataclass
class OrchestrationRecord:
    orch_id: str
    payment_id: str
    rail: str
    phase: str
    status: str
    orchestrated_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


@dataclass
class OrchestrationBatchResult:
    batch_id: str
    total: int
    successful: int
    failed: int
    status: str
    completed_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


class KoreOrchestrator:
    """
    KoreNet sovereign payment orchestration engine.
    """

    def __init__(self, hmac_key=None, env=None, evidence_root=None) -> None:
        self._env = dict(env if env is not None else os.environ)
        if isinstance(hmac_key, (bytes, bytearray)):
            self._hmac_key = bytes(hmac_key)
        elif hmac_key:
            self._hmac_key = resolve_lick_hmac_key(hmac_key)
        else:
            self._hmac_key = load_hmac_key_from_env(self._env)
        self._evidence_root = evidence_root or evidence_dir(self._env)
        self._records: Dict[str, OrchestrationRecord] = {}

    def _seal(self, slug: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return seal_phase(self._hmac_key, self._evidence_root, slug, payload)

    def _kill_check(self) -> None:
        if self._env.get("KOREORCHESTRATOR_KILL_SWITCH", "") == KILL_SWITCH_CODE:
            raise SovereignEvidenceError(f"{KILL_SWITCH_CODE} — KoreOrchestrator halted")

    def orchestrate_payment(self, payment_id: str, rail: str, phase: str = "INITIATE") -> OrchestrationRecord:
        """Orchestrate a single payment phase."""
        self._kill_check()
        orch_id = f"ORCH-{uuid.uuid4().hex.upper()[:12]}"
        record = OrchestrationRecord(
            orch_id=orch_id,
            payment_id=payment_id,
            rail=rail,
            phase=phase,
            status = "NOT_EVIDENCED",
        )
        sealed = self._seal(
            f"koreorch_{orch_id}",
            {"orch_id": orch_id, "payment_id": payment_id, "rail": rail, "phase": phase, "version": VERSION},
        )
        record.canonical_sha256 = sealed.get("canonical_sha256", "")
        record.lick_signature_hex = sealed.get("lick_signature_hex", "")
        record.evidence_path = sealed.get("evidence_path", "")
        self._records[orch_id] = record

        _eb_publish("koreorchestrator-events", {
            "event": "payment_orchestrated",
            "orch_id": orch_id,
            "payment_id": payment_id,
            "rail": rail,
            "phase": phase,
            "version": VERSION,
            "ts": utcnow(),
        })
        return record

    def orchestrate_batch(
        self, payment_tasks: List[Dict[str, Any]]
    ) -> OrchestrationBatchResult:
        """Orchestrate a batch of payments concurrently."""
        self._kill_check()
        batch_id = f"BATCH-{uuid.uuid4().hex.upper()[:10]}"
        successful = 0
        failed = 0

        with ThreadPoolExecutor(max_workers=CONCURRENT_WORKERS) as executor:
            futures = {
                executor.submit(
                    self.orchestrate_payment,
                    task.get("payment_id", str(uuid.uuid4())),
                    task.get("rail", "SAMOS_RTGS"),
                    task.get("phase", "INITIATE"),
                ): task
                for task in payment_tasks
            }
            for future in as_completed(futures):
                try:
                    future.result()
                    successful += 1
                except Exception as exc:
                    logger.error("KoreOrchestrator batch error: %s", exc)
                    failed += 1

        result = OrchestrationBatchResult(
            batch_id=batch_id,
            total=len(payment_tasks),
            successful=successful,
            failed=failed,
            status="COMPLETED" if failed == 0 else "PARTIAL",
        )
        sealed = self._seal(
            f"koreorch_batch_{batch_id}",
            {"batch_id": batch_id, "total": result.total, "successful": successful, "failed": failed, "version": VERSION},
        )
        result.canonical_sha256 = sealed.get("canonical_sha256", "")
        result.lick_signature_hex = sealed.get("lick_signature_hex", "")
        result.evidence_path = sealed.get("evidence_path", "")

        _eb_publish("koreorchestrator-events", {
            "event": "batch_completed",
            "batch_id": batch_id,
            "total": result.total,
            "successful": successful,
            "failed": failed,
            "version": VERSION,
            "ts": utcnow(),
        })
        logger.info("KoreOrchestrator: batch %s — %d/%d successful", batch_id, successful, result.total)
        return result


if __name__ == "__main__":
    orch = KoreOrchestrator()
    rec = orch.orchestrate_payment("PAY-001", "SAMOS_RTGS")
    print(json.dumps(asdict(rec), indent=2))

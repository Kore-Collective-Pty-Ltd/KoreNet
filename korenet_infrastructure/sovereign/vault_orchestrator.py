"""
KoreNet Vault Orchestrator — Sovereign Vault Operations Orchestration

Orchestrates all vault operations across KoreNet:
- Coordinate deposit / withdrawal flows
- Vault lock and release sequencing
- Cross-vault settlement
- Vault audit trail with LICK evidence

Kill-switch: VAULT-KILL-OVERRIDE-OMEGA
VERSION: 7.7.7
"""

from __future__ import annotations

import json
import logging
import os
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field, asdict
from typing import Any, Dict, List, Optional

from korenet_infrastructure.sovereign._evidence import (
    SovereignEvidenceError,
    evidence_dir,
    load_hmac_key_from_env,
    resolve_lick_hmac_key,
    seal_phase,
    utcnow,
)

logger = logging.getLogger("KoreNet.Sovereign.VaultOrchestrator")

VERSION = "7.7.7"
KILL_SWITCH_CODE = "VAULT-KILL-OVERRIDE-OMEGA"
CONCURRENT_WORKERS = 20

VAULT_ORCHESTRATOR_API_URL = os.environ.get(
    "VAULT_ORCHESTRATOR_API_URL",
    "https://api.korenet.cloud/api/v1/vault",
)

try:
    from korenet_infrastructure.middleware.event_bus_singleton import _publish as _eb_publish
except ImportError as _eb_import_err:
    logger.critical(
        "FAIL-GATE [vault_orchestrator]: event_bus_singleton import failed -- "
        "events will NOT be published. Error: %s",
        _eb_import_err,
    )

    def _eb_publish(topic: str, payload: dict) -> None:  # type: ignore[misc]
        logger.error(
            "FAIL-GATE [vault_orchestrator]: _eb_publish dropped topic=%s (event_bus_singleton unavailable)",
            topic,
        )


@dataclass
class VaultEntry:
    entry_id: str
    vault_id: str
    operation: str
    amount: float
    currency: str
    status: str
    recorded_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


@dataclass
class VaultLock:
    lock_id: str
    vault_id: str
    payment_id: str
    amount: float
    currency: str
    locked: bool
    locked_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


@dataclass
class VaultSettlement:
    settlement_id: str
    source_vault: str
    destination_vault: str
    amount: float
    currency: str
    status: str
    settled_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


@dataclass
class VaultAuditSummary:
    summary_id: str
    total_entries: int
    total_deposits: float
    total_withdrawals: float
    net_position: float
    generated_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


class VaultOrchestrator:
    """
    KoreNet sovereign vault operations orchestrator.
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
        self._entries: Dict[str, VaultEntry] = {}
        self._locks: Dict[str, VaultLock] = {}

    def _seal(self, slug: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return seal_phase(self._hmac_key, self._evidence_root, slug, payload)

    def _kill_check(self) -> None:
        if self._env.get("VAULT_KILL_SWITCH", "") == KILL_SWITCH_CODE:
            raise SovereignEvidenceError(f"{KILL_SWITCH_CODE} — VaultOrchestrator halted")

    def deposit(self, vault_id: str, amount: float, currency: str = "ZAR") -> VaultEntry:
        """Record a vault deposit (evidence-level record only — no transport)."""
        self._kill_check()
        entry_id = f"VDEP-{uuid.uuid4().hex.upper()[:12]}"
        entry = VaultEntry(
            entry_id=entry_id,
            vault_id=vault_id,
            operation="DEPOSIT",
            amount=amount,
            currency=currency,
            # HONEST LABEL (W10-INFRA-ORCH): this module has no vault/bank
            # transport — the entry is a LICK-sealed RECORD, not a confirmed
            # balance movement.
            status="RECORDED",
        )
        sealed = self._seal(
            f"vault_deposit_{entry_id}",
            {"entry_id": entry_id, "vault_id": vault_id, "operation": "DEPOSIT", "amount": amount, "currency": currency, "version": VERSION},
        )
        entry.canonical_sha256 = sealed.get("canonical_sha256", "")
        entry.lick_signature_hex = sealed.get("lick_signature_hex", "")
        entry.evidence_path = sealed.get("evidence_path", "")
        self._entries[entry_id] = entry

        _eb_publish("vault-events", {
            "event": "vault_deposit",
            "entry_id": entry_id,
            "vault_id": vault_id,
            "amount": amount,
            "currency": currency,
            "version": VERSION,
            "ts": utcnow(),
        })
        return entry

    def withdraw(self, vault_id: str, amount: float, currency: str = "ZAR") -> VaultEntry:
        """Record a vault withdrawal (evidence-level record only — no transport)."""
        self._kill_check()
        entry_id = f"VWDR-{uuid.uuid4().hex.upper()[:12]}"
        entry = VaultEntry(
            entry_id=entry_id,
            vault_id=vault_id,
            operation="WITHDRAWAL",
            amount=amount,
            currency=currency,
            # HONEST LABEL (W10-INFRA-ORCH): evidence-level record only.
            status="RECORDED",
        )
        sealed = self._seal(
            f"vault_withdrawal_{entry_id}",
            {"entry_id": entry_id, "vault_id": vault_id, "operation": "WITHDRAWAL", "amount": amount, "currency": currency, "version": VERSION},
        )
        entry.canonical_sha256 = sealed.get("canonical_sha256", "")
        entry.lick_signature_hex = sealed.get("lick_signature_hex", "")
        entry.evidence_path = sealed.get("evidence_path", "")
        self._entries[entry_id] = entry

        _eb_publish("vault-events", {
            "event": "vault_withdrawal",
            "entry_id": entry_id,
            "vault_id": vault_id,
            "amount": amount,
            "currency": currency,
            "version": VERSION,
            "ts": utcnow(),
        })
        return entry

    def lock_funds(self, vault_id: str, payment_id: str, amount: float, currency: str = "ZAR") -> VaultLock:
        """Lock vault funds for a pending payment."""
        self._kill_check()
        for existing in self._locks.values():
            if (
                existing.locked
                and existing.vault_id == vault_id
                and existing.payment_id == payment_id
                and existing.currency == currency
                and existing.amount == amount
            ):
                logger.info("VaultOrchestrator: funds already locked - %s (payment %s)", existing.lock_id, payment_id)
                return existing
        lock_id = f"VLCK-{uuid.uuid4().hex.upper()[:12]}"
        lock = VaultLock(
            lock_id=lock_id,
            vault_id=vault_id,
            payment_id=payment_id,
            amount=amount,
            currency=currency,
            locked=True,
        )
        sealed = self._seal(
            f"vault_lock_{lock_id}",
            {"lock_id": lock_id, "vault_id": vault_id, "payment_id": payment_id, "amount": amount, "version": VERSION},
        )
        lock.canonical_sha256 = sealed.get("canonical_sha256", "")
        lock.lick_signature_hex = sealed.get("lick_signature_hex", "")
        lock.evidence_path = sealed.get("evidence_path", "")
        self._locks[lock_id] = lock

        _eb_publish("vault-events", {
            "event": "vault_funds_locked",
            "lock_id": lock_id,
            "vault_id": vault_id,
            "payment_id": payment_id,
            "amount": amount,
            "version": VERSION,
            "ts": utcnow(),
        })
        logger.info("VaultOrchestrator: funds locked - %s (%s %s)", lock_id, currency, amount)
        return lock

    def settle(self, source_vault: str, destination_vault: str, amount: float, currency: str = "ZAR") -> VaultSettlement:
        """Record a vault settlement instruction (evidence-level — no transport)."""
        self._kill_check()
        settlement_id = f"VSET-{uuid.uuid4().hex.upper()[:12]}"

        settlement = VaultSettlement(
            settlement_id=settlement_id,
            source_vault=source_vault,
            destination_vault=destination_vault,
            amount=amount,
            currency=currency,
            # HONEST LABEL (W10-INFRA-ORCH): no settlement transport exists in
            # this module — this is a recorded instruction, NOT a settled
            # movement of funds.
            status="RECORDED",
        )
        sealed = self._seal(
            f"vault_settlement_{settlement_id}",
            {
                "settlement_id": settlement_id,
                "source_vault": source_vault,
                "destination_vault": destination_vault,
                "amount": amount,
                "currency": currency,
                "version": VERSION,
            },
        )
        settlement.canonical_sha256 = sealed.get("canonical_sha256", "")
        settlement.lick_signature_hex = sealed.get("lick_signature_hex", "")
        settlement.evidence_path = sealed.get("evidence_path", "")

        _eb_publish("vault-events", {
            "event": "vault_settled",
            "settlement_id": settlement_id,
            "source_vault": source_vault,
            "destination_vault": destination_vault,
            "amount": amount,
            "currency": currency,
            "version": VERSION,
            "ts": utcnow(),
        })
        logger.info(
            "VaultOrchestrator: settled - %s -> %s (%s %s)",
            source_vault,
            destination_vault,
            currency,
            amount,
        )
        return settlement

    def audit(self) -> VaultAuditSummary:
        """Generate a vault audit summary."""
        self._kill_check()
        summary_id = f"VAUD-{uuid.uuid4().hex.upper()[:10]}"
        deposits = sum(e.amount for e in self._entries.values() if e.operation == "DEPOSIT")
        withdrawals = sum(e.amount for e in self._entries.values() if e.operation == "WITHDRAWAL")

        summary = VaultAuditSummary(
            summary_id=summary_id,
            total_entries=len(self._entries),
            total_deposits=deposits,
            total_withdrawals=withdrawals,
            net_position=deposits - withdrawals,
        )
        sealed = self._seal(
            f"vault_audit_{summary_id}",
            {"summary_id": summary_id, "total_entries": len(self._entries), "net_position": summary.net_position, "version": VERSION},
        )
        summary.canonical_sha256 = sealed.get("canonical_sha256", "")
        summary.lick_signature_hex = sealed.get("lick_signature_hex", "")
        summary.evidence_path = sealed.get("evidence_path", "")

        _eb_publish("vault-events", {
            "event": "vault_audit_generated",
            "summary_id": summary_id,
            "total_entries": len(self._entries),
            "net_position": summary.net_position,
            "version": VERSION,
            "ts": utcnow(),
        })
        return summary


if __name__ == "__main__":
    vault = VaultOrchestrator()
    vault.deposit("VAULT-PRIME-JHB", 10_000_000.0, "ZAR")
    vault.withdraw("VAULT-PRIME-JHB", 500_000.0, "ZAR")
    audit = vault.audit()
    print(json.dumps(asdict(audit), indent=2))

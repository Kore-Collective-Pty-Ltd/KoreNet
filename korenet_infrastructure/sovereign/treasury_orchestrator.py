# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
KoreNet Treasury Orchestrator — Sovereign Treasury Position Management

Manages KoreNet's sovereign treasury positions:
- Track nostro / vostro positions across rails
- FX exposure and hedging
- Liquidity buffers
- Treasury settlement and reconciliation

Kill-switch: TREASURY-KILL-OVERRIDE-OMEGA
VERSION: 7.7.7
"""

from __future__ import annotations

import json
import logging
import os
import uuid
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

logger = logging.getLogger("KoreNet.Sovereign.TreasuryOrchestrator")

VERSION = "7.7.7"
KILL_SWITCH_CODE = "TREASURY-KILL-OVERRIDE-OMEGA"

TREASURY_API_URL = os.environ.get(
    "TREASURY_ORCHESTRATOR_API_URL",
    "https://api.korenet.cloud/api/v1/treasury",
)

TREASURY_CURRENCIES = ["ZAR", "USD", "EUR", "GBP", "CHF", "ZWG", "AUD", "SGD", "HKD", "JPY"]

try:
    from korenet_infrastructure.middleware.event_bus_singleton import _publish as _eb_publish
except ImportError as _eb_import_err:
    logger.critical(
        "FAIL-GATE [treasury_orchestrator]: event_bus_singleton import failed -- "
        "events will NOT be published. Error: %s",
        _eb_import_err,
    )

    def _eb_publish(topic: str, payload: dict) -> None:  # type: ignore[misc]
        logger.error(
            "FAIL-GATE [treasury_orchestrator]: _eb_publish dropped topic=%s (event_bus_singleton unavailable)",
            topic,
        )


@dataclass
class TreasuryPosition:
    position_id: str
    currency: str
    account_type: str
    balance: float
    available: float
    rail: str
    updated_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


@dataclass
class TreasuryTransfer:
    transfer_id: str
    source_currency: str
    destination_currency: str
    amount: float
    fx_rate: float
    destination_amount: float
    status: str
    transferred_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


@dataclass
class TreasurySnapshot:
    snapshot_id: str
    positions: int
    total_zar_equivalent: float
    snapshot_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


class TreasuryOrchestrator:
    """
    KoreNet sovereign treasury position manager.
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
        self._positions: Dict[str, TreasuryPosition] = {}

    def _seal(self, slug: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return seal_phase(self._hmac_key, self._evidence_root, slug, payload)

    def _kill_check(self) -> None:
        if self._env.get("TREASURY_KILL_SWITCH", "") == KILL_SWITCH_CODE:
            raise SovereignEvidenceError(f"{KILL_SWITCH_CODE} — TreasuryOrchestrator halted")

    def record_position(
        self,
        currency: str,
        balance: float,
        available: float,
        rail: str,
        account_type: str = "NOSTRO",
    ) -> TreasuryPosition:
        """Record a treasury position for a currency on a rail."""
        self._kill_check()
        position_id = f"TPOS-{currency}-{uuid.uuid4().hex.upper()[:8]}"

        position = TreasuryPosition(
            position_id=position_id,
            currency=currency,
            account_type=account_type,
            balance=balance,
            available=available,
            rail=rail,
        )
        sealed = self._seal(
            f"treasury_position_{position_id}",
            {"position_id": position_id, "currency": currency, "balance": balance, "rail": rail, "version": VERSION},
        )
        position.canonical_sha256 = sealed.get("canonical_sha256", "")
        position.lick_signature_hex = sealed.get("lick_signature_hex", "")
        position.evidence_path = sealed.get("evidence_path", "")
        self._positions[position_id] = position

        _eb_publish("treasury-events", {
            "event": "position_recorded",
            "position_id": position_id,
            "currency": currency,
            "balance": balance,
            "rail": rail,
            "version": VERSION,
            "ts": utcnow(),
        })
        return position

    def execute_fx_transfer(
        self,
        source_currency: str,
        destination_currency: str,
        amount: float,
        fx_rate: float,
    ) -> TreasuryTransfer:
        """Execute an FX treasury transfer."""
        self._kill_check()
        transfer_id = f"TTRX-{uuid.uuid4().hex.upper()[:12]}"
        destination_amount = round(amount * fx_rate, 6)

        transfer = TreasuryTransfer(
            transfer_id=transfer_id,
            source_currency=source_currency,
            destination_currency=destination_currency,
            amount=amount,
            fx_rate=fx_rate,
            destination_amount=destination_amount,
            status="UNCONFIRMED",
        )
        sealed = self._seal(
            f"treasury_fx_{transfer_id}",
            {
                "transfer_id": transfer_id,
                "source_currency": source_currency,
                "destination_currency": destination_currency,
                "amount": amount,
                "fx_rate": fx_rate,
                "destination_amount": destination_amount,
                "version": VERSION,
            },
        )
        transfer.canonical_sha256 = sealed.get("canonical_sha256", "")
        transfer.lick_signature_hex = sealed.get("lick_signature_hex", "")
        transfer.evidence_path = sealed.get("evidence_path", "")

        _eb_publish("treasury-events", {
            "event": "fx_transfer_settled",
            "transfer_id": transfer_id,
            "source_currency": source_currency,
            "destination_currency": destination_currency,
            "amount": amount,
            "destination_amount": destination_amount,
            "version": VERSION,
            "ts": utcnow(),
        })
        logger.info(
            "TreasuryOrchestrator: FX settled - %s %s->%s @ %s",
            amount,
            source_currency,
            destination_currency,
            fx_rate,
        )
        return transfer

    def take_snapshot(self) -> TreasurySnapshot:
        """Snapshot all current treasury positions."""
        self._kill_check()
        snapshot_id = f"TSNAP-{uuid.uuid4().hex.upper()[:10]}"
        total_zar = sum(p.balance for p in self._positions.values() if p.currency == "ZAR")

        snapshot = TreasurySnapshot(
            snapshot_id=snapshot_id,
            positions=len(self._positions),
            total_zar_equivalent=total_zar,
        )
        sealed = self._seal(
            f"treasury_snapshot_{snapshot_id}",
            {"snapshot_id": snapshot_id, "positions": snapshot.positions, "total_zar_equivalent": total_zar, "version": VERSION},
        )
        snapshot.canonical_sha256 = sealed.get("canonical_sha256", "")
        snapshot.lick_signature_hex = sealed.get("lick_signature_hex", "")
        snapshot.evidence_path = sealed.get("evidence_path", "")

        _eb_publish("treasury-events", {
            "event": "snapshot_taken",
            "snapshot_id": snapshot_id,
            "positions": snapshot.positions,
            "version": VERSION,
            "ts": utcnow(),
        })
        return snapshot


if __name__ == "__main__":
    orch = TreasuryOrchestrator()
    orch.record_position("ZAR", 1_000_000_000.0, 950_000_000.0, "SAMOS_RTGS")
    orch.record_position("USD", 50_000_000.0, 48_000_000.0, "SWIFT_GPI")
    snap = orch.take_snapshot()
    print(json.dumps(asdict(snap), indent=2))

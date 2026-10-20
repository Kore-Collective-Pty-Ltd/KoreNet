"""NostroOrchestrationOrchestrator — real LICK-anchored nostro/vostro reconciliation."""

from __future__ import annotations

import logging
import os
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from korenet_infrastructure.sovereign._evidence import (
    SovereignEvidenceError,
    evidence_dir,
    load_hmac_key_from_env,
    resolve_lick_hmac_key,
    seal_phase,
    utcnow,
)

try:
    from korenet_infrastructure.middleware.event_bus_singleton import publish_nostro
except ImportError:
    # event_bus_singleton unavailable (optional dependency). Surface a warning
    # rather than silently dropping the event (NO_SILENT_FAILURES).
    def publish_nostro(event_type: str, details: dict, severity: str = "INFO") -> None:
        logging.getLogger("korenet.nostro_orchestration").warning(
            "event_bus_singleton unavailable - nostro event '%s' not published (severity=%s)",
            event_type,
            severity,
        )


logger = logging.getLogger("korenet.nostro_orchestration")


@dataclass
class NostroAccount:
    nostro_id: str
    holder_bic: str
    counterparty_bic: str
    currency: str
    balance_minor: int


@dataclass
class VostroAccount:
    vostro_id: str
    holder_bic: str
    counterparty_bic: str
    currency: str
    balance_minor: int


@dataclass
class ReconciliationEvent:
    event_id: str
    nostro_id: str
    vostro_id: str
    delta_minor: int
    status: str  # AGREED | DIVERGED | ERROR
    reconciled_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


class NostroOrchestrationOrchestrator:
    """Real LICK-anchored nostro/vostro reconciliation orchestrator."""

    def __init__(
        self,
        hmac_key: Optional[Any] = None,
        env: Optional[Dict[str, str]] = None,
        evidence_root: Optional[Path] = None,
    ) -> None:
        self._env = dict(env if env is not None else os.environ)
        if isinstance(hmac_key, (bytes, bytearray)):
            if not hmac_key:
                raise SovereignEvidenceError(
                    "LICK HMAC key bytes are empty (fail-closed)."
                )
            self._hmac_key = bytes(hmac_key)
        elif hmac_key:
            self._hmac_key = resolve_lick_hmac_key(hmac_key)
        else:
            self._hmac_key = load_hmac_key_from_env(self._env)
        self._evidence_root = evidence_root or evidence_dir(self._env)
        self._nostros: Dict[str, NostroAccount] = {}
        self._vostros: Dict[str, VostroAccount] = {}
        self._events: List[ReconciliationEvent] = []

    def _seal(self, slug: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return seal_phase(self._hmac_key, self._evidence_root, slug, payload)

    def register_nostro(
        self, holder_bic: str, counterparty_bic: str, currency: str, balance_minor: int
    ) -> NostroAccount:
        if not holder_bic or not counterparty_bic or not currency:
            raise SovereignEvidenceError(
                "nostro requires holder+counterparty+currency (fail-closed)."
            )
        acc = NostroAccount(
            nostro_id=f"NSTR-{uuid.uuid4().hex[:10].upper()}",
            holder_bic=holder_bic,
            counterparty_bic=counterparty_bic,
            currency=currency,
            balance_minor=balance_minor,
        )
        self._nostros[acc.nostro_id] = acc
        publish_nostro(
            "NOSTRO_REGISTERED",
            {
                "nostro_id": acc.nostro_id,
                "holder_bic": holder_bic,
                "counterparty_bic": counterparty_bic,
                "currency": currency,
                "balance_minor": balance_minor,
            },
        )
        return acc

    def register_vostro(
        self, holder_bic: str, counterparty_bic: str, currency: str, balance_minor: int
    ) -> VostroAccount:
        if not holder_bic or not counterparty_bic or not currency:
            raise SovereignEvidenceError(
                "vostro requires holder+counterparty+currency (fail-closed)."
            )
        acc = VostroAccount(
            vostro_id=f"VSTR-{uuid.uuid4().hex[:10].upper()}",
            holder_bic=holder_bic,
            counterparty_bic=counterparty_bic,
            currency=currency,
            balance_minor=balance_minor,
        )
        self._vostros[acc.vostro_id] = acc
        publish_nostro(
            "VOSTRO_REGISTERED",
            {
                "vostro_id": acc.vostro_id,
                "holder_bic": holder_bic,
                "counterparty_bic": counterparty_bic,
                "currency": currency,
                "balance_minor": balance_minor,
            },
        )
        return acc

    def reconcile_pair(self, nostro_id: str, vostro_id: str) -> ReconciliationEvent:
        nostro = self._nostros.get(nostro_id)
        vostro = self._vostros.get(vostro_id)
        if nostro is None or vostro is None:
            raise SovereignEvidenceError(
                "reconcile requires registered nostro+vostro ids (fail-closed)."
            )
        delta = nostro.balance_minor - vostro.balance_minor
        status = "AGREED" if delta == 0 else "DIVERGED"
        payload = {
            "nostro": asdict(nostro),
            "vostro": asdict(vostro),
            "delta_minor": delta,
            "status": status,
            "reconciled_at": utcnow(),
        }
        seal = self._seal(f"nostro-recon-{nostro_id}-{vostro_id}", payload)
        ev = ReconciliationEvent(
            event_id=f"RECON-{uuid.uuid4().hex[:10].upper()}",
            nostro_id=nostro_id,
            vostro_id=vostro_id,
            delta_minor=delta,
            status=status,
            canonical_sha256=seal["canonical_sha256"],
            lick_signature_hex=seal["lick_signature_hex"],
            evidence_path=seal["evidence_path"],
        )
        self._events.append(ev)
        publish_nostro(
            (
                "RECONCILIATION_COMPLETE"
                if status == "AGREED"
                else "RECONCILIATION_DIVERGED"
            ),
            {
                "event_id": ev.event_id,
                "nostro_id": nostro_id,
                "vostro_id": vostro_id,
                "delta_minor": delta,
                "status": status,
            },
            severity="INFO" if status == "AGREED" else "WARNING",
        )
        return ev

    def attest_composite(self) -> Dict[str, Any]:
        payload = {
            "nostros": {k: asdict(v) for k, v in self._nostros.items()},
            "vostros": {k: asdict(v) for k, v in self._vostros.items()},
            "events": [asdict(e) for e in self._events],
            "composite_at": utcnow(),
        }
        seal = self._seal("nostro-composite", payload)
        diverged = [e for e in self._events if e.status == "DIVERGED"]
        return {
            "nostro_count": len(self._nostros),
            "vostro_count": len(self._vostros),
            "event_count": len(self._events),
            "diverged_count": len(diverged),
            "canonical_sha256": seal["canonical_sha256"],
            "lick_signature_hex": seal["lick_signature_hex"],
            "evidence_path": seal["evidence_path"],
        }

    @property
    def nostros(self) -> Dict[str, NostroAccount]:
        return dict(self._nostros)

    @property
    def vostros(self) -> Dict[str, VostroAccount]:
        return dict(self._vostros)

    @property
    def events(self) -> List[ReconciliationEvent]:
        return list(self._events)

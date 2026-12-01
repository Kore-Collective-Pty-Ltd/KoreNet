"""
Settlement Netting Engine - Production-hardened.
Net offsetting payments between counterparties.
"""

from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords

import logging
import os
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

import requests

logger = logging.getLogger("KoreNet.SettlementNetting")

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")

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


class NettingStatus(Enum):
    PENDING = "PENDING"
    CALCULATED = "CALCULATED"
    SETTLED = "SETTLED"
    CANCELLED = "CANCELLED"


@dataclass
class NettingObligation:
    obligation_id: str = field(default_factory=lambda: f"OBL-{uuid.uuid4().hex[:10]}")
    sender_bic: str = ""
    receiver_bic: str = ""
    amount_zar: float = 0.0
    currency: str = "ZAR"
    kore_id: str = ""
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "obligation_id": self.obligation_id,
            "sender_bic": self.sender_bic,
            "receiver_bic": self.receiver_bic,
            "amount_zar": round(self.amount_zar, 2),
            "currency": self.currency,
            "kore_id": self.kore_id,
            "created_at": self.created_at,
        }


@dataclass
class NettingSession:
    session_id: str = field(default_factory=lambda: f"NET-{uuid.uuid4().hex[:10]}")
    status: NettingStatus = NettingStatus.PENDING
    obligations: List[NettingObligation] = field(default_factory=list)
    net_positions: Dict[str, float] = field(default_factory=dict)
    gross_total_zar: float = 0.0
    net_total_zar: float = 0.0
    reduction_pct: float = 0.0
    settlement_count: int = 0
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    settled_at: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "session_id": self.session_id,
            "status": self.status.value,
            "obligation_count": len(self.obligations),
            "gross_total_zar": round(self.gross_total_zar, 2),
            "net_total_zar": round(self.net_total_zar, 2),
            "reduction_pct": round(self.reduction_pct, 2),
            "settlement_count": self.settlement_count,
            "net_positions": {k: round(v, 2) for k, v in self.net_positions.items()},
            "created_at": self.created_at,
            "settled_at": self.settled_at,
        }


class SettlementNettingEngine:
    """Nets offsetting payments to reduce gross settlement volume."""

    def __init__(self) -> None:
        self._sessions: Dict[str, NettingSession] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def create_session(self) -> NettingSession:
        session = NettingSession()
        self._sessions[session.session_id] = session
        return session

    def add_obligation(
        self,
        session_id: str,
        sender_bic: str,
        receiver_bic: str,
        amount_zar: float,
        kore_id: str = "",
    ) -> NettingObligation:
        if session_id not in self._sessions:
            raise ValueError(f"Session {session_id} not found")
        session = self._sessions[session_id]
        if session.status != NettingStatus.PENDING:
            raise ValueError(f"Session is {session.status.value}")
        obligation = NettingObligation(
            sender_bic=sender_bic,
            receiver_bic=receiver_bic,
            amount_zar=amount_zar,
            kore_id=kore_id or f"KID-NET-{uuid.uuid4().hex[:8]}",
        )
        session.obligations.append(obligation)
        return obligation

    def calculate_netting(self, session_id: str) -> NettingSession:
        if session_id not in self._sessions:
            raise ValueError(f"Session {session_id} not found")
        session = self._sessions[session_id]
        session.gross_total_zar = sum(o.amount_zar for o in session.obligations)
        positions: Dict[str, float] = {}
        for ob in session.obligations:
            positions[ob.sender_bic] = positions.get(ob.sender_bic, 0) - ob.amount_zar
            positions[ob.receiver_bic] = (
                positions.get(ob.receiver_bic, 0) + ob.amount_zar
            )
        session.net_positions = positions
        session.net_total_zar = sum(abs(v) for v in positions.values()) / 2
        session.settlement_count = sum(1 for v in positions.values() if v != 0)
        if session.gross_total_zar > 0:
            session.reduction_pct = round(
                (1 - session.net_total_zar / session.gross_total_zar) * 100, 2
            )
        session.status = NettingStatus.CALCULATED
        return session

    def _post(
        self,
        path: str,
        payload: Dict[str, Any],
        idempotency_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Execute a production POST request with idempotency."""
        url = f"{API_BASE_URL}/settlement/netting/{path}"
        headers = {
            "Content-Type": "application/json",
            # Deterministic key when supplied so server-side dedupe works.
            "X-Idempotency-Key": idempotency_key or str(uuid.uuid4()),
            "X-KoreNet-Service": "SettlementNettingEngine",
        }
        resp = requests.post(url, json=payload, headers=headers, timeout=15)
        if resp.status_code not in [200, 201, 202]:
            raise RuntimeError(
                f"SettlementNetting {path} failed: "
                f"HTTP {resp.status_code} — {resp.text[:300]}"
            )
        return resp.json()

    def settle_session(self, session_id: str) -> NettingSession:
        if session_id not in self._sessions:
            raise ValueError(f"Session {session_id} not found")
        session = self._sessions[session_id]
        if session.status != NettingStatus.CALCULATED:
            raise ValueError("Session must be CALCULATED before settlement")

        payload = {
            "session_id": session.session_id,
            "net_positions": {k: round(v, 2) for k, v in session.net_positions.items()},
            "gross_total_zar": round(session.gross_total_zar, 2),
            "net_total_zar": round(session.net_total_zar, 2),
            "settlement_count": session.settlement_count,
        }

        # Durable PaymentGuard claim BEFORE transport (W10-INFRA-ORCH).
        # session_id is the stable obligation identity; payload is the full
        # economic instruction.
        idem = _idem()
        if idem is None:
            raise RuntimeError(
                "payment idempotency guard unavailable — refusing netting settlement"
            )
        leg_payment_id = f"NET-SETTLE:{session.session_id}"
        guard = idem.new_payment_guard()
        claim, claim_err = idem.claim_or_none(
            guard, leg_payment_id, dict(payload), channel="settlement_netting")
        if claim is None or getattr(claim, "status", None) != "proceed":
            cstatus = (
                getattr(claim, "status", "error") if claim is not None else "error"
            )
            raise RuntimeError(
                f"idempotency claim {cstatus} for {leg_payment_id}: "
                f"{getattr(claim, 'detail', '') or claim_err}"
            )

        try:
            result = self._post(
                "execute", payload, idempotency_key=leg_payment_id
            )
        except Exception as exc:
            idem.finish_leg(
                guard, leg_payment_id, dict(payload),
                idem.leg_failure_outcome(str(exc)),
                detail=f"netting settle failed: {exc}",
            )
            raise

        _rs = str(result.get("status") or "").upper()
        if _rs in {"SETTLED", "COMPLETED", "SUCCESS", "SUCCEEDED",
                   "ACKNOWLEDGED", "ACCEPTED", "ACSC", "ACSP"} or result.get(
                "settled_at"):
            leg_outcome = idem.STATUS_ACKNOWLEDGED
        elif _rs in {"FAILED", "REJECTED", "RJCT", "CANCELLED"}:
            leg_outcome = idem.STATUS_REJECTED
        else:
            leg_outcome = idem.STATUS_INDETERMINATE
        idem.finish_leg(
            guard, leg_payment_id, dict(payload), leg_outcome,
            detail=f"netting result status={_rs or 'none'}",
        )

        session.status = NettingStatus.SETTLED
        session.settled_at = result["settled_at"]
        logger.info(
            "Netting session %s settled (net=R%.2f, reduction=%.1f%%)",
            session_id,
            session.net_total_zar,
            session.reduction_pct,
        )
        return session

    def cancel_session(self, session_id: str) -> NettingSession:
        if session_id not in self._sessions:
            raise ValueError(f"Session {session_id} not found")
        self._sessions[session_id].status = NettingStatus.CANCELLED
        return self._sessions[session_id]

    def get_session(self, session_id: str) -> Optional[NettingSession]:
        return self._sessions.get(session_id)

    def list_sessions(self, status: Optional[str] = None) -> List[NettingSession]:
        sessions = list(self._sessions.values())
        if status:
            try:
                s = NettingStatus(status)
                sessions = [sess for sess in sessions if sess.status == s]
            except ValueError:
                pass
        return sorted(sessions, key=lambda s: s.created_at, reverse=True)

    def get_dashboard(self) -> Dict[str, Any]:
        all_s = list(self._sessions.values())
        settled = [s for s in all_s if s.status == NettingStatus.SETTLED]
        return {
            "total_sessions": len(all_s),
            "pending": sum(1 for s in all_s if s.status == NettingStatus.PENDING),
            "calculated": sum(1 for s in all_s if s.status == NettingStatus.CALCULATED),
            "settled": len(settled),
            "total_gross_zar": round(sum(s.gross_total_zar for s in settled), 2),
            "total_net_zar": round(sum(s.net_total_zar for s in settled), 2),
            "avg_reduction_pct": round(
                sum(s.reduction_pct for s in settled) / max(len(settled), 1), 2
            ),
            "initialized_at": self._initialized_at,
        }

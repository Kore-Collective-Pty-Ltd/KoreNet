"""Enhancement #10 — Cross-chain messaging bus.

A uniform message envelope for cross-chain / cross-domain messages carrying a
nonce (replay guard), UETR, proof reference, expiry and ack semantics. Bridge
events map into this canonical envelope so downstream internal channels see one
shape regardless of the origin chain.

Fail-closed: expired messages are rejected; a (source_domain, nonce) pair may be
accepted at most once (replay protection).
"""

from __future__ import annotations

import hashlib
import json
import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, Optional, Tuple

from korenet_infrastructure.treasury_clearing.errors import UetrFormatError
from korenet_infrastructure.treasury_clearing.uetr import UetrService

from .envelope import ProofReference
from .errors import SovereignCoreError

_uetr = UetrService()


class CrossChainError(SovereignCoreError):
    code = "CROSS_CHAIN_MESSAGE_ERROR"
    category = "infrastructure"


class MessageStatus(str, Enum):
    CREATED = "CREATED"
    ACCEPTED = "ACCEPTED"
    ACKED = "ACKED"
    EXPIRED = "EXPIRED"
    REJECTED = "REJECTED"


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(frozen=True)
class CrossChainMessage:
    message_id: str
    source_domain: str
    dest_domain: str
    nonce: int
    uetr: str
    payload: Dict[str, Any]
    expiry_epoch: int
    proof: Optional[ProofReference] = None
    created_at: str = field(default_factory=_utcnow)

    def __post_init__(self) -> None:
        if not self.message_id:
            raise CrossChainError("message_id is required")
        if not self.source_domain or not self.dest_domain:
            raise CrossChainError("source_domain and dest_domain are required")
        if self.nonce < 0:
            raise CrossChainError("nonce must be non-negative")
        try:
            object.__setattr__(self, "uetr", _uetr.normalize(self.uetr))
        except UetrFormatError as exc:
            raise CrossChainError(str(exc)) from exc

    def digest(self) -> str:
        canonical = json.dumps(
            {
                "messageId": self.message_id,
                "sourceDomain": self.source_domain,
                "destDomain": self.dest_domain,
                "nonce": self.nonce,
                "uetr": self.uetr,
                "payload": self.payload,
                "expiryEpoch": self.expiry_epoch,
            },
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=True,
        )
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "messageId": self.message_id,
            "sourceDomain": self.source_domain,
            "destDomain": self.dest_domain,
            "nonce": self.nonce,
            "uetr": self.uetr,
            "payload": self.payload,
            "expiryEpoch": self.expiry_epoch,
            "proof": self.proof.to_dict() if self.proof else None,
            "createdAt": self.created_at,
            "digest": self.digest(),
        }


class CrossChainMessageBus:
    """Replay-guarded, expiry-enforced canonical message intake."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._seen: Dict[Tuple[str, int], str] = {}
        self._status: Dict[str, MessageStatus] = {}

    def is_replay(self, source_domain: str, nonce: int) -> bool:
        with self._lock:
            return (source_domain, nonce) in self._seen

    def accept(self, message: CrossChainMessage, *, now_epoch: int) -> MessageStatus:
        with self._lock:
            if now_epoch >= message.expiry_epoch:
                self._status[message.message_id] = MessageStatus.EXPIRED
                raise CrossChainError(
                    f"message {message.message_id} expired "
                    f"(now={now_epoch} >= expiry={message.expiry_epoch})"
                )
            key = (message.source_domain, message.nonce)
            if key in self._seen:
                self._status[message.message_id] = MessageStatus.REJECTED
                raise CrossChainError(
                    f"replay detected for source={message.source_domain} "
                    f"nonce={message.nonce} (already accepted "
                    f"as {self._seen[key]})"
                )
            self._seen[key] = message.message_id
            self._status[message.message_id] = MessageStatus.ACCEPTED
            return MessageStatus.ACCEPTED

    def ack(self, message_id: str) -> MessageStatus:
        with self._lock:
            current = self._status.get(message_id)
            if current != MessageStatus.ACCEPTED:
                raise CrossChainError(
                    f"cannot ack message {message_id} in state {current}"
                )
            self._status[message_id] = MessageStatus.ACKED
            return MessageStatus.ACKED

    def status(self, message_id: str) -> Optional[MessageStatus]:
        with self._lock:
            return self._status.get(message_id)

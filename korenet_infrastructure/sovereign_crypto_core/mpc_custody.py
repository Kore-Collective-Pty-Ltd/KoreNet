"""Enhancement #15 — Threshold-signature / MPC custody quorum binding.

Binds a signing operation to an m-of-n (optionally weighted) quorum of key-share
holders and produces a tamper-evident quorum record. This is the policy/quorum
binding layer — the actual share cryptography is provided by an injected
verifier (e.g. the quantum handshake engine's MPC shares), never fabricated
here.

Fail-closed: shares from unknown holders are ignored; duplicate holders are
counted once; the record is only issued when the verified participating weight
meets or exceeds the threshold.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Callable, Dict, List, Tuple

from .errors import SovereignCoreError


class MpcCustodyError(SovereignCoreError):
    code = "MPC_CUSTODY_ERROR"
    category = "vault"


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(frozen=True)
class KeyShareHolder:
    holder_id: str
    weight: int = 1

    def __post_init__(self) -> None:
        if not self.holder_id:
            raise MpcCustodyError("holder_id is required")
        if self.weight < 1:
            raise MpcCustodyError("holder weight must be >= 1")


@dataclass(frozen=True)
class ThresholdPolicy:
    threshold: int
    holders: Tuple[KeyShareHolder, ...]

    def __post_init__(self) -> None:
        if self.threshold < 1:
            raise MpcCustodyError("threshold must be >= 1")
        ids = [h.holder_id for h in self.holders]
        if len(ids) != len(set(ids)):
            raise MpcCustodyError("duplicate holder_id in threshold policy")
        total = sum(h.weight for h in self.holders)
        if self.threshold > total:
            raise MpcCustodyError(
                f"threshold {self.threshold} exceeds total holder weight {total}"
            )


@dataclass(frozen=True)
class SignatureShare:
    holder_id: str
    share: bytes


@dataclass(frozen=True)
class QuorumRecord:
    message_hash: str
    participating_holders: List[str]
    achieved_weight: int
    threshold: int
    created_at: str
    record_hash: str

    def to_dict(self) -> dict:
        return {
            "messageHash": self.message_hash,
            "participatingHolders": list(self.participating_holders),
            "achievedWeight": self.achieved_weight,
            "threshold": self.threshold,
            "createdAt": self.created_at,
            "recordHash": self.record_hash,
        }


# ShareVerifier: (holder_id, message, share) -> bool. Injected real crypto.
ShareVerifier = Callable[[str, bytes, bytes], bool]


class MpcQuorum:
    def __init__(self, policy: ThresholdPolicy, share_verifier: ShareVerifier) -> None:
        if share_verifier is None:
            raise MpcCustodyError("a share_verifier must be injected (fail-closed)")
        self._policy = policy
        self._verify = share_verifier
        self._weights: Dict[str, int] = {h.holder_id: h.weight for h in policy.holders}

    def combine(self, message: bytes, shares: List[SignatureShare]) -> QuorumRecord:
        participating: List[str] = []
        achieved = 0
        for share in shares:
            if share.holder_id not in self._weights:
                continue  # unknown holder — ignored, never trusted
            if share.holder_id in participating:
                continue  # duplicate — counted once
            if not self._verify(share.holder_id, message, share.share):
                continue  # invalid share — dropped
            participating.append(share.holder_id)
            achieved += self._weights[share.holder_id]

        if achieved < self._policy.threshold:
            raise MpcCustodyError(
                f"quorum not met: achieved weight {achieved} < "
                f"threshold {self._policy.threshold}"
            )
        return self._issue_record(message, sorted(participating), achieved)

    def _issue_record(
        self, message: bytes, participating: List[str], achieved: int
    ) -> QuorumRecord:
        message_hash = hashlib.sha256(message).hexdigest()
        created_at = _utcnow()
        body = json.dumps(
            {
                "messageHash": message_hash,
                "participatingHolders": participating,
                "achievedWeight": achieved,
                "threshold": self._policy.threshold,
                "createdAt": created_at,
            },
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=True,
        )
        record_hash = hashlib.sha256(body.encode("utf-8")).hexdigest()
        return QuorumRecord(
            message_hash=message_hash,
            participating_holders=participating,
            achieved_weight=achieved,
            threshold=self._policy.threshold,
            created_at=created_at,
            record_hash=record_hash,
        )

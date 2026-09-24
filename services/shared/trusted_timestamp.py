"""Trusted timestamping authority for KoreNet (Genesis Block 07, E077).

A hash-linked, monotonic timestamping service. Each timestamp commits to the
hash of the submitted content, the previous timestamp token (chain link), and a
monotonically non-decreasing time from an injectable clock. Tokens are
KoreID-anchored and independently verifiable, giving tamper-evident ordering and
proof-of-existence for any artifact (RFC-3161-style, stdlib only).

Doctrine: NO_CHAIN_LINK_NO_VALID_STATE (each token parents the previous),
NO_SILENT_FAILURES (a backwards clock or broken chain raises).

Pure standard library, deterministic, offline-testable.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence

try:
    import koreid  # services/shared on sys.path (tests + runtime)
except ImportError:  # pragma: no cover - package-style import fallback
    from . import koreid  # type: ignore[no-redef]

__all__ = [
    "TimestampError",
    "TimestampToken",
    "TimestampAuthority",
]

_TYPE = "TSA"
_DOMAIN = "TIME"


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class TimestampError(Exception):
    """Raised on any timestamping rule violation. Fail-closed."""


def _content_hash(content: Any) -> str:
    if isinstance(content, (bytes, bytearray)):
        data = bytes(content)
    else:
        data = str(content).encode("utf-8")
    return hashlib.sha256(data).hexdigest()


@dataclass(frozen=True)
class TimestampToken:
    """A tamper-evident, hash-linked timestamp for a content digest."""

    id: str
    content_hash: str
    prev_token: str
    seq: int
    at: datetime

    def as_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "content_hash": self.content_hash,
            "prev_token": self.prev_token,
            "seq": self.seq,
            "at": self.at.isoformat(),
        }


class TimestampAuthority:
    """Issues monotonic, hash-linked, KoreID-anchored timestamp tokens."""

    def __init__(
        self,
        *,
        clock: Optional[Callable[[], datetime]] = None,
        event_sink: Optional[Callable[[str, Mapping[str, Any]], None]] = None,
    ) -> None:
        self._clock = clock or _utcnow
        self._sink = event_sink
        self._tokens: List[TimestampToken] = []
        self._last_time: Optional[datetime] = None

    def _emit(self, subject: str, body: Mapping[str, Any]) -> None:
        if self._sink is not None:
            self._sink(subject, dict(body))

    def stamp(self, content: Any) -> TimestampToken:
        """Issue a timestamp token committing to ``content`` at the current time."""
        now = self._clock().astimezone(timezone.utc)
        if self._last_time is not None and now < self._last_time:
            # Monotonic guarantee: never issue a token that goes back in time.
            raise TimestampError("clock moved backwards; refusing to timestamp")
        prev = self._tokens[-1].id if self._tokens else koreid.GENESIS_ROOT
        seq = len(self._tokens)
        chash = _content_hash(content)
        kid = koreid.mint(
            _TYPE,
            _DOMAIN,
            {"content_hash": chash, "prev_token": prev, "seq": seq},
            parent=prev,
            when=now,
        )
        token = TimestampToken(
            id=kid, content_hash=chash, prev_token=prev, seq=seq, at=now
        )
        self._tokens.append(token)
        self._last_time = now
        self._emit("timestamp.issued", token.as_dict())
        return token

    def verify(self, content: Any, token: TimestampToken) -> bool:
        """Verify that ``token`` is a valid timestamp of ``content`` (integrity)."""
        if _content_hash(content) != token.content_hash:
            return False
        expected = koreid.mint(
            _TYPE,
            _DOMAIN,
            {
                "content_hash": token.content_hash,
                "prev_token": token.prev_token,
                "seq": token.seq,
            },
            parent=token.prev_token,
            when=token.at,
        )
        return expected == token.id

    def validate_chain(self) -> bool:
        """Confirm the whole token chain links correctly and is monotonic."""
        prev = koreid.GENESIS_ROOT
        last_time: Optional[datetime] = None
        for i, token in enumerate(self._tokens):
            if token.prev_token != prev or token.seq != i:
                return False
            expected = koreid.mint(
                _TYPE,
                _DOMAIN,
                {
                    "content_hash": token.content_hash,
                    "prev_token": token.prev_token,
                    "seq": token.seq,
                },
                parent=token.prev_token,
                when=token.at,
            )
            if expected != token.id:
                return False
            if last_time is not None and token.at < last_time:
                return False
            last_time = token.at
            prev = token.id
        return True

    def tokens(self) -> List[Dict[str, Any]]:
        return [t.as_dict() for t in self._tokens]

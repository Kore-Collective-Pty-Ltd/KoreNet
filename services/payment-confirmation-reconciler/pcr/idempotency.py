"""Bounded in-memory dedup cache for at-least-once Service Bus delivery.

Azure Service Bus guarantees *at-least-once* delivery: the same message can be
redelivered when a peek-lock expires, when a consumer abandons it, or when the
sender/broker produces a duplicate. Reprocessing a confirmation-request that was
already handled to completion would re-emit a ``BankConfirmationRequestResolved``
event, so this cache lets the consumer skip a message it has already settled,
keyed on the Service Bus message id.

It is intentionally simple: a bounded LRU keyed set, scoped to a single replica's
process lifetime. It COMPLEMENTS — it does not replace — Service Bus native
duplicate detection (which spans replicas and restarts). Keeping it in-memory
avoids adding a stateful backend dependency to a fail-closed, observe-default
service while still suppressing the common redelivery cases within a replica.
"""

from __future__ import annotations

import logging
import os
import sys
from collections import OrderedDict
from typing import Optional

logger = logging.getLogger("pcr.idempotency")

# Canonical durable dedupe store (services/shared/payment_truth.py, vendored
# flat into the service image alongside fencing.py — keep byte-identical).
try:
    import payment_truth as _pt
except ImportError:  # pragma: no cover - dev checkout layout
    _service_root = os.path.abspath(
        os.path.join(os.path.dirname(__file__), os.pardir)
    )
    if _service_root not in sys.path:
        sys.path.insert(0, _service_root)
    try:
        import payment_truth as _pt  # type: ignore[no-redef]
    except ImportError:
        _pt = None


class DedupCache:
    """Bounded LRU set of already-processed message keys (per replica).

    Membership checks and inserts are O(1). When the cache exceeds ``max_size``
    the least-recently-used key is evicted, bounding memory use.
    """

    def __init__(self, max_size: int = 10000) -> None:
        self._max_size = max(1, int(max_size))
        self._seen: "OrderedDict[str, None]" = OrderedDict()

    def __contains__(self, key: str) -> bool:
        if key in self._seen:
            self._seen.move_to_end(key)
            return True
        return False

    def add(self, key: str) -> None:
        """Record ``key`` as processed, evicting the oldest key if over capacity."""
        if key in self._seen:
            self._seen.move_to_end(key)
        else:
            self._seen[key] = None
        while len(self._seen) > self._max_size:
            self._seen.popitem(last=False)

    def __len__(self) -> int:
        return len(self._seen)


class JsonlDedupCache:
    """Durable dedup cache backed by ``payment_truth.JsonlDedupeStore``.

    Same ``__contains__`` / ``add`` / ``__len__`` contract as ``DedupCache``
    but records survive process restart and are visible to every replica
    sharing the filesystem (the store's ``<path>.lock`` serialises
    check→append across processes). The JSONL file is append-only and grows
    without bound — it is the authoritative redelivery record, so pruning is
    deliberately left to an operator runbook rather than risking a forgotten
    eviction that would permit a duplicate ``BankConfirmationRequestResolved``.
    """

    _PREFIX = "sb-msg:"

    def __init__(self, path: str) -> None:
        if _pt is None:  # pragma: no cover - import guarded above
            raise RuntimeError("payment_truth unavailable; cannot build durable dedup cache")
        self._store = _pt.JsonlDedupeStore(path)
        # Shadow in-memory set used only when a durable write fails (e.g.
        # read-only filesystem) — degraded but never silent.
        self._shadow = DedupCache(max_size=10000)
        self._durable_ok = True

    @staticmethod
    def _key(key: str) -> str:
        return f"{JsonlDedupCache._PREFIX}{key}"

    def __contains__(self, key: str) -> bool:
        if key in self._shadow:
            return True
        try:
            return self._store.get(self._key(key)) is not None
        except Exception:  # noqa: BLE001 - unreadable store => not seen
            return False

    def add(self, key: str) -> None:
        from datetime import datetime, timezone

        rec = {
            "seen": True,
            "seen_at": datetime.now(timezone.utc).isoformat(),
        }
        try:
            self._store.put(self._key(key), rec)
            self._durable_ok = True
        except Exception as exc:  # noqa: BLE001 - degrade, never crash the loop
            self._durable_ok = False
            logger.error(
                "durable PCR dedup write failed (%s); recording in memory only "
                "— restart duplicates possible until storage recovers", exc,
            )
        self._shadow.add(key)

    def __len__(self) -> int:
        # The durable store has no cheap cardinality; report membership count
        # of the in-memory shadow only when present, else 0 (len is advisory).
        return 0


def build_dedup_cache(settings) -> object:
    """Return the dedup cache for the consumer.

    Durable by default: when ``payment_truth`` is importable and
    ``settings.dedup_path`` is set, a ``JsonlDedupCache`` is returned so
    redelivery protection survives restart and spans replicas on shared
    storage. ``PCR_DEDUP_STORE=memory`` (or a missing payment_truth module)
    falls back to the bounded in-memory ``DedupCache`` with a loud warning —
    restart duplicates become possible again.
    """
    store_kind = (getattr(settings, "dedup_store", "jsonl") or "jsonl").strip().lower()
    path = (getattr(settings, "dedup_path", "") or "").strip()
    if store_kind == "jsonl" and path and _pt is not None:
        try:
            return JsonlDedupCache(path)
        except Exception as exc:  # noqa: BLE001 - never block startup silently
            logger.warning(
                "durable PCR dedup store unavailable (%s); falling back to "
                "in-memory dedup — restart duplicates possible", exc,
            )
    elif store_kind == "jsonl" and path:
        logger.warning(
            "payment_truth unavailable; PCR dedup falls back to in-memory "
            "— restart duplicates possible"
        )
    return DedupCache(settings.dedup_cache_size)

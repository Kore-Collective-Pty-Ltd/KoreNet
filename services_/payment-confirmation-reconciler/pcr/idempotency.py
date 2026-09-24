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

from collections import OrderedDict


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

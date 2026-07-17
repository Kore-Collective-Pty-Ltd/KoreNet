"""KoreRecon matching engine — real, deterministic reconciliation math.

Pure functions, no I/O. Every monetary value is exact ``Money``; malformed input
FAILS CLOSED (``ReconError``). Matching is deterministic (records sorted by
amount then id) so a given pair of ledgers always reconciles the same way.

``reconcile`` matches an internal ledger against an external statement:

  1. EXACT      — same key and equal amount.
  2. WITHIN_TOLERANCE — same key, amounts differ by <= tolerance (variance kept).
  3. Breaks     — everything left over, classified as:
       * MISSING_IN_EXTERNAL — internal record with no external counterpart.
       * MISSING_IN_INTERNAL — external record with no internal counterpart.
       * AMOUNT_MISMATCH      — same key but variance exceeds tolerance.
"""

from __future__ import annotations

from typing import Any, Dict, List

from money import Money

__all__ = ["ReconError", "reconcile"]


class ReconError(Exception):
    """Raised on any invalid reconciliation input (fail-closed)."""


def _rec(record: Dict[str, Any], side: str, currency: str) -> Dict[str, Any]:
    try:
        rid = str(record["id"])
        key = str(record["key"])
        amount = (
            Money.from_dict(record["amount"])
            if isinstance(record["amount"], dict)
            else record["amount"]
        )
    except (KeyError, Exception) as exc:
        raise ReconError(f"invalid {side} record: {exc}") from exc
    if not rid:
        raise ReconError(f"{side} record requires an id")
    if not isinstance(amount, Money):
        raise ReconError(f"{side} record amount must be Money")
    if amount.currency != currency:
        raise ReconError(f"{side} record currency must match reconciliation currency")
    return {"id": rid, "key": key, "amount": amount}


def reconcile(
    internal: List[Dict[str, Any]],
    external: List[Dict[str, Any]],
    tolerance: Money,
    currency: str,
) -> Dict[str, Any]:
    """Reconcile an internal ledger against an external statement."""
    if not isinstance(tolerance, Money):
        raise ReconError("tolerance must be Money")
    if tolerance.currency != currency:
        raise ReconError("tolerance currency must match reconciliation currency")
    if tolerance.is_negative:
        raise ReconError("tolerance must be non-negative")

    ints = [_rec(r, "internal", currency) for r in internal]
    exts = [_rec(r, "external", currency) for r in external]

    # Group external records by key for lookup.
    by_key: Dict[str, List[Dict[str, Any]]] = {}
    for e in exts:
        by_key.setdefault(e["key"], []).append(e)
    for lst in by_key.values():
        lst.sort(key=lambda r: (r["amount"].amount, r["id"]))

    matched: List[Dict[str, Any]] = []
    breaks: List[Dict[str, Any]] = []
    used_external: set = set()

    ints_sorted = sorted(ints, key=lambda r: (r["amount"].amount, r["id"]))

    for i in ints_sorted:
        candidates = [
            e for e in by_key.get(i["key"], []) if e["id"] not in used_external
        ]
        if not candidates:
            breaks.append(_break("MISSING_IN_EXTERNAL", "internal", i))
            continue
        # Prefer an exact-amount candidate; else the closest within tolerance.
        exact = next((e for e in candidates if e["amount"] == i["amount"]), None)
        if exact is not None:
            used_external.add(exact["id"])
            matched.append(_match(i, exact, "EXACT", Money.zero(currency)))
            continue
        best = min(
            candidates, key=lambda e: abs((e["amount"].amount - i["amount"].amount))
        )
        variance = i["amount"].subtract(best["amount"]).abs()
        if variance <= tolerance:
            used_external.add(best["id"])
            matched.append(_match(i, best, "WITHIN_TOLERANCE", variance))
        else:
            used_external.add(best["id"])
            b = _break("AMOUNT_MISMATCH", "both", i)
            b["externalId"] = best["id"]
            b["externalAmount"] = best["amount"].to_dict()
            b["variance"] = variance.to_dict()
            breaks.append(b)

    for e in exts:
        if e["id"] not in used_external:
            breaks.append(_break("MISSING_IN_INTERNAL", "external", e))

    matched_total = Money.zero(currency)
    for m in matched:
        matched_total = matched_total.add(Money.from_dict(m["internalAmount"]))

    return {
        "currency": currency,
        "tolerance": tolerance.to_dict(),
        "matched": matched,
        "breaks": breaks,
        "summary": {
            "internalCount": len(ints),
            "externalCount": len(exts),
            "matchedCount": len(matched),
            "breakCount": len(breaks),
            "matchedTotal": matched_total.to_dict(),
            "reconciled": len(breaks) == 0,
        },
    }


def _match(
    internal: Dict[str, Any], external: Dict[str, Any], status: str, variance: Money
) -> Dict[str, Any]:
    return {
        "internalId": internal["id"],
        "externalId": external["id"],
        "key": internal["key"],
        "status": status,
        "internalAmount": internal["amount"].to_dict(),
        "externalAmount": external["amount"].to_dict(),
        "variance": variance.to_dict(),
    }


def _break(reason: str, side: str, record: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "reason": reason,
        "side": side,
        "id": record["id"],
        "key": record["key"],
        "amount": record["amount"].to_dict(),
    }

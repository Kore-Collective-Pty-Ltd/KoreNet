"""Deterministic settlement reconciliation (exact Decimal arithmetic).

For each account, our-book entries are matched to bank-statement entries by
reference:
  * both sides present, amounts differ beyond tolerance -> amount break
  * both sides present, value dates differ               -> date break
  * reference only on our books                          -> unmatched (our)
  * reference only on the statement                      -> unmatched (their)

Unmatched items are aged; an item at/above `critical_days` makes the account
CRITICAL. Amount breaks at/above `material_break` are material (investigate);
smaller ones are immaterial (write-off review). SHADOW-MODE: nothing is posted.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Dict, List

from .config import Settings
from .models import (
    AccountRecon,
    AccountStatus,
    Break,
    Entry,
    ReconAccount,
    UnmatchedItem,
)


def _index(entries: List[Entry]) -> Dict[str, Entry]:
    return {e.reference: e for e in entries}


def reconcile_account(acct: ReconAccount, settings: Settings) -> AccountRecon:
    ours = _index(acct.our_entries)
    theirs = _index(acct.their_entries)
    tol = settings.amount_tolerance

    breaks: List[Break] = []
    unmatched: List[UnmatchedItem] = []
    matched = 0

    for ref, oe in ours.items():
        te = theirs.get(ref)
        if te is None:
            unmatched.append(
                UnmatchedItem(
                    reference=ref,
                    side="our",
                    amount=oe.amount,
                    ageDays=oe.age_days,
                    stale=oe.age_days >= settings.stale_days,
                    critical=oe.age_days >= settings.critical_days,
                )
            )
            continue
        matched += 1
        delta = (oe.amount - te.amount).copy_abs()
        if delta > tol:
            breaks.append(
                Break(
                    reference=ref,
                    kind="amount",
                    ourValue=str(oe.amount),
                    theirValue=str(te.amount),
                    delta=str(delta),
                    material=delta >= settings.material_break,
                )
            )
        elif oe.value_date_day != te.value_date_day:
            breaks.append(
                Break(
                    reference=ref,
                    kind="date",
                    ourValue=str(oe.value_date_day),
                    theirValue=str(te.value_date_day),
                    delta=str(abs(oe.value_date_day - te.value_date_day)),
                    material=False,
                )
            )

    for ref, te in theirs.items():
        if ref in ours:
            continue
        unmatched.append(
            UnmatchedItem(
                reference=ref,
                side="their",
                amount=te.amount,
                ageDays=te.age_days,
                stale=te.age_days >= settings.stale_days,
                critical=te.age_days >= settings.critical_days,
            )
        )

    breaks.sort(key=lambda b: b.reference)
    unmatched.sort(key=lambda u: (-u.age_days, u.reference))
    oldest = max((u.age_days for u in unmatched), default=0)

    if any(u.critical for u in unmatched):
        status = AccountStatus.CRITICAL
    elif breaks or unmatched:
        status = AccountStatus.BREAKS
    else:
        status = AccountStatus.RECONCILED

    bits: List[str] = []
    if breaks:
        bits.append(f"{len(breaks)} break(s)")
    if unmatched:
        bits.append(f"{len(unmatched)} unmatched (oldest {oldest}d)")
    rationale = (
        "; ".join(bits) if bits else "Fully reconciled: our book matches the statement."
    )

    return AccountRecon(
        account=acct.account,
        currency=acct.currency,
        kind=acct.kind,
        status=status,
        matchedCount=matched,
        breaks=breaks,
        unmatched=unmatched,
        oldestUnmatchedDays=oldest,
        rationale=rationale,
    )


_STATUS_ORDER = {
    AccountStatus.CRITICAL: 0,
    AccountStatus.BREAKS: 1,
    AccountStatus.RECONCILED: 2,
}


def reconcile_accounts(
    accounts: List[ReconAccount], settings: Settings
) -> List[AccountRecon]:
    out = [reconcile_account(a, settings) for a in accounts]
    out.sort(
        key=lambda r: (_STATUS_ORDER[r.status], -r.oldest_unmatched_days, r.account)
    )
    return out

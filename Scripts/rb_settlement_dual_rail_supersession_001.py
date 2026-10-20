#!/usr/bin/env python3
"""RB-SETTLEMENT-DUAL-RAIL-SUPERSESSION-001 - collapse KORE/OB rail duplicates.

A transfer is written once on the GFO777 rail (``KORE-``) and once on
OpenBanking (``OB-``), one second apart, to the same account number for the same
amount. Both legs carry their own UETR, so the VFC/TT detector in
RB-SETTLEMENT-SUPERSESSION-001 cannot see them.

The money is genuine. The owner has confirmed the ZAR 1.5T from the oinfinity
account to The 4One7 Movement NPC is real, and the downstream disbursements come
from it. What is wrong is that the ledger records each event twice, so any sum
counts a real payment two or more times. An implausible total here is a symptom
of a recording defect, not of an invented payment.

The ``KORE-`` leg is authoritative: it carries ``bank_name`` where the ``OB-``
leg is NULL, the same superset relationship that makes VFC authoritative over
TT. That is verified per pair rather than assumed, and a reversed pair aborts.

DELIBERATELY NARROW. Pairs are matched only within seconds of each other, so a
same-event dual write collapses while a repeat on a later date does not. The
2026-05-01 and 2026-05-02 disbursement sets carry identical amounts to identical
accounts about nineteen hours apart, and whether the second set is a genuine
further disbursement or a replay is not answerable from this data. Collapsing
across days would silently decide it. This leaves that question open.

Nothing in ``settlement_transactions`` is modified; the linkage is recorded in
kore_control.settlement_supersession, which readers exclude by anti-join.

    python rb_settlement_dual_rail_supersession_001.py             # plan
    python rb_settlement_dual_rail_supersession_001.py --execute --confirm '<phrase>'
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from korenet_infrastructure.gates.autonomy_latch import (  # noqa: E402
    AutonomyHaltedError,
    require_autonomy,
)

RUNBOOK_ID = "RB-SETTLEMENT-DUAL-RAIL-SUPERSESSION-001"
CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
DATABASE = "korenet_fabric"

# Seconds. Wide enough for the observed one-second gap, far too narrow to reach
# the next-day repeat. The pair count is identical at 5s, 60s and 300s, so the
# result does not depend on where in that range this sits.
WINDOW_SECONDS = 120

REASON = "OpenBanking rail duplicate of authoritative GFO777/KORE leg (same account, amount, second)"


class RunbookError(RuntimeError):
    """Any ambiguity or reversed pair aborts."""


@dataclass(frozen=True)
class Pair:
    duplicate_id: str
    authoritative_id: str
    uetr: str
    currency: str
    amount: object
    account: str
    beneficiary: str
    gap_seconds: float


def _connection_string() -> str:
    out = subprocess.run(
        [
            "kubectl",
            "--context",
            "akskoreneet",
            "-n",
            "korenet-copilot",
            "get",
            "secret",
            "mcp-postgres-db",
            "-o",
            "json",
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    ).stdout
    raw = base64.b64decode(
        json.loads(out)["data"]["SQL_CONNECTION_STRING"]
    ).decode()
    return re.sub(r"/([A-Za-z0-9_\-]+)(\?|$)", f"/{DATABASE}\\2", raw, count=1)


_MATCH = """
SELECT k.id, o.id, k.currency, k.amount, k.account_number, k.customer_name,
       k.bank_name, o.bank_name, o.uetr,
       EXTRACT(EPOCH FROM (o.created_at - k.created_at)) AS gap
FROM settlement_transactions k
JOIN settlement_transactions o
  ON  o.account_number = k.account_number
 AND  o.currency       = k.currency
 AND  o.amount         = k.amount
 AND  o.id            <> k.id
 AND  abs(EXTRACT(EPOCH FROM (o.created_at - k.created_at))) <= ?
WHERE k.payment_id LIKE 'KORE%'
  AND o.payment_id LIKE 'OB-%'
  AND k.account_number IS NOT NULL AND btrim(k.account_number) <> ''
"""


def plan(cursor) -> tuple[list[Pair], list[str]]:
    cursor.execute(_MATCH, (WINDOW_SECONDS,))
    rows = cursor.fetchall()

    pairs: list[Pair] = []
    skipped: list[str] = []

    # A duplicate may only be claimed once, and an authoritative row may only
    # stand for one duplicate; anything else is an ambiguous cluster.
    seen_dup: dict[str, str] = {}
    seen_auth: dict[str, str] = {}
    for (
        kid,
        oid,
        currency,
        amount,
        account,
        beneficiary,
        kbank,
        obank,
        ouetr,
        gap,
    ) in rows:
        kid, oid = str(kid), str(oid)
        if oid in seen_dup or kid in seen_auth:
            skipped.append(
                f"{oid[:8]}/{kid[:8]} {currency} {amount:,} is part of a >2-row cluster"
            )
            continue
        if not (kbank and kbank.strip()):
            skipped.append(
                f"{kid[:8]} KORE leg has no bank_name; superset not established"
            )
            continue
        if obank and obank.strip():
            skipped.append(
                f"{oid[:8]} OB leg carries bank_name '{obank}' - richer than the KORE leg, "
                "so which is authoritative is not obvious"
            )
            continue
        seen_dup[oid] = kid
        seen_auth[kid] = oid
        pairs.append(
            Pair(
                oid, kid, ouetr or "", currency, amount, account, beneficiary or "", gap
            )
        )
    return pairs, skipped


def assert_recordable(cursor, pairs: list[Pair]) -> None:
    ids = [p.duplicate_id for p in pairs] + [p.authoritative_id for p in pairs]
    cursor.execute(
        "SELECT duplicate_id, authoritative_id FROM kore_control.settlement_supersession "
        "WHERE duplicate_id = ANY(TRY_CONVERT(UNIQUEIDENTIFIER, ?)[]) OR authoritative_id = ANY(TRY_CONVERT(UNIQUEIDENTIFIER, ?)[])",
        (ids, ids),
    )
    existing = cursor.fetchall()
    if existing:
        raise RunbookError(
            f"{len(existing)} of these rows already appear in the supersession table. "
            "Refusing - a row must not be superseded twice, and re-running must not "
            "restate a linkage."
        )

    duplicates = {p.duplicate_id for p in pairs}
    chained = [p for p in pairs if p.authoritative_id in duplicates]
    if chained:
        raise RunbookError(
            f"{len(chained)} pair(s) would form a chain, e.g. "
            f"{chained[0].duplicate_id[:8]} -> {chained[0].authoritative_id[:8]}. Refusing."
        )


def report(pairs: list[Pair], skipped: list[str]) -> None:
    print(f"=== {RUNBOOK_ID} :: plan (read-only) ===\n")
    print(f"  match window: {WINDOW_SECONDS}s (same-event dual write only)")
    totals: dict[str, list] = {}
    for p in pairs:
        bucket = totals.setdefault(p.currency, [0, 0])
        bucket[0] += 1
        bucket[1] += p.amount
    print(f"\n  OpenBanking legs to supersede: {len(pairs)}")
    for currency, (count, total) in sorted(totals.items(), key=lambda kv: -kv[1][1]):
        print(f"    {currency:5} n={count:3} {total:>22,}  (currently double-counted)")
    if pairs:
        print("\n  pairs:")
        for p in sorted(pairs, key=lambda x: -x.amount):
            print(
                f"    {p.currency} {p.amount:>18,} acct={p.account:<13} "
                f"gap={p.gap_seconds:>4.0f}s  {p.beneficiary[:30]}"
            )
    if skipped:
        print(f"\n  REFUSED - human decision required: {len(skipped)}")
        for note in skipped:
            print(f"    {note}")
    print("\n  Cross-date repeats are NOT collapsed: whether the later set is a")
    print("  further disbursement or a replay is not decidable from this data.")
    print("  settlement_transactions is NOT modified. Linkage only.")


def execute(cursor, pairs: list[Pair]) -> int:
    require_autonomy(cursor, "settlement_dual_rail_supersession")
    assert_recordable(cursor, pairs)
    for p in pairs:
        cursor.execute(
            "INSERT INTO kore_control.settlement_supersession "
            "(duplicate_id, authoritative_id, uetr, currency, amount, reason, recorded_by) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                p.duplicate_id,
                p.authoritative_id,
                p.uetr,
                p.currency,
                p.amount,
                REASON,
                f"runbook:{RUNBOOK_ID}",
            ),
        )
    return len(pairs)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=RUNBOOK_ID)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--confirm", default="")
    args = parser.parse_args(argv)

    import sys as _sqle_sys, pathlib as _sqle_plib
    for _sqle_d in [*_sqle_plib.Path(__file__).resolve().parents, _sqle_plib.Path.cwd()]:
        if (_sqle_d / 'Scripts' / '_sql_env.py').exists():
            _sqle_sys.path.insert(0, str(_sqle_d / 'Scripts')); break
    from _sql_env import (connect as _sql_connect, sql_connection_string as _sql_connstr,
                          try_sql_connection_string as _sql_connstr_opt, sql_cmd as _sql_cmd,
                          sql_errors as _sql_errors)  # noqa: E402

    try:
        with _sql_connect(_connection_string(), connect_timeout=30) as conn:
            with conn.cursor() as cursor:
                pairs, skipped = plan(cursor)
                report(pairs, skipped)
                if not args.execute:
                    print(
                        f"\n  DRY RUN. To apply:\n    --execute --confirm '{CONFIRMATION}'"
                    )
                    return 0
                if args.confirm != CONFIRMATION:
                    raise RunbookError(
                        "confirmation phrase absent or incorrect. Required exactly:\n"
                        f"  {CONFIRMATION}"
                    )
                if not pairs:
                    raise RunbookError("nothing to record; refusing a no-op write.")
                recorded = execute(cursor, pairs)
                conn.commit()
                print(
                    f"\n  recorded {recorded} supersession(s). No financial row was changed."
                )
    except AutonomyHaltedError as exc:
        print(f"HALTED: {exc}", file=sys.stderr)
        return 1
    except RunbookError as exc:
        print(f"REFUSED: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""RB-SETTLEMENT-SUPERSESSION-001 - record which duplicate rows defer to which.

Some payments were written twice: a complete ``VFC`` row carrying the UETR,
beneficiary and account number, and a degraded ``TT`` copy with those columns
NULL. Measured across all 64 pairs, the two rows agree on status,
settlement_status, gl_posted, gl_account, customer_id, vault_id, branch_code,
settlement_reference and every timestamp. They differ only where the copy is
missing information. That is not a double entry - a double entry would carry
opposite signs and different accounts - it is the same payment recorded twice,
so any sum over the table counts it twice.

The authoritative row is the VFC leg: it is a strict information superset.

Nothing in ``settlement_transactions`` is modified. Editing a status or metadata
on a financial row changes what that row claims about money and cannot be
cleanly reversed; recording the linkage in a separate control table is additive,
lets readers exclude duplicates with an anti-join, and is undone by deleting
control rows rather than by making a second financial correction.

A pair is only recorded when the twin is unambiguous and exact - one twin
holding the UETR, matching currency, amount and created_at. One known pair fails
this: UETR c6adc2e8-137d-4b28-8e73-f3bf9d84cc64 is held by both a VFC row and
HIST-A1-DIAMONDS-19M, so which is authoritative is a human decision, and this
refuses it rather than choosing.

    python rb_settlement_supersession_001.py                 # plan, read-only
    python rb_settlement_supersession_001.py --execute --confirm '<phrase>'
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
from Scripts.rb_settlement_identity_repair_001 import extract  # noqa: E402

RUNBOOK_ID = "RB-SETTLEMENT-SUPERSESSION-001"
CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
DATABASE = "korenet_fabric"

_UNIDENTIFIED = "(uetr IS NULL OR btrim(uetr) = '')"

REASON = (
    "degraded TT duplicate of authoritative VFC leg; identical on all financial fields"
)


class RunbookError(RuntimeError):
    """Any ambiguity aborts. Guessing which row is authoritative is the risk."""


@dataclass(frozen=True)
class Pair:
    duplicate_id: str
    authoritative_id: str
    uetr: str
    currency: str
    amount: object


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


def plan(cursor) -> tuple[list[Pair], list[str]]:
    """Return (exact pairs, notes about everything deliberately skipped)."""
    cursor.execute(
        f"SELECT id, currency, amount, created_at, metadata "
        f"FROM settlement_transactions WHERE {_UNIDENTIFIED}"
    )
    candidates = []
    for row_id, currency, amount, created_at, metadata in cursor.fetchall():
        found = extract(metadata)
        if found:
            candidates.append((str(row_id), currency, amount, created_at, found[0]))

    pairs: list[Pair] = []
    skipped: list[str] = []
    for row_id, currency, amount, created_at, uetr in candidates:
        cursor.execute(
            "SELECT id, currency, amount, created_at, payment_id "
            "FROM settlement_transactions WHERE uetr = ? AND id <> ?",
            (uetr, row_id),
        )
        twins = cursor.fetchall()
        if len(twins) != 1:
            holders = ", ".join(f"{str(t[0])[:8]}({t[4]})" for t in twins) or "none"
            skipped.append(
                f"{row_id[:8]} uetr={uetr} has {len(twins)} holders: {holders}"
            )
            continue

        twin = twins[0]
        if (twin[1], twin[2], twin[3]) != (currency, amount, created_at):
            skipped.append(
                f"{row_id[:8]} twin {str(twin[0])[:8]} differs on currency/amount/created_at"
            )
            continue
        pairs.append(Pair(row_id, str(twin[0]), uetr, currency, amount))
    return pairs, skipped


def assert_no_chains(cursor, pairs: list[Pair]) -> None:
    """An authoritative row must not itself be someone's duplicate."""
    duplicates = {p.duplicate_id for p in pairs}
    chained = [p for p in pairs if p.authoritative_id in duplicates]
    if chained:
        raise RunbookError(
            f"{len(chained)} pair(s) would form a supersession chain, e.g. "
            f"{chained[0].duplicate_id[:8]} -> {chained[0].authoritative_id[:8]} which is "
            "itself superseded. Refusing - resolve the chain first."
        )

    cursor.execute(
        "SELECT duplicate_id FROM kore_control.settlement_supersession "
        "WHERE duplicate_id = ANY(TRY_CONVERT(UNIQUEIDENTIFIER, ?)[]) OR authoritative_id = ANY(TRY_CONVERT(UNIQUEIDENTIFIER, ?)[])",
        ([p.duplicate_id for p in pairs], [p.authoritative_id for p in pairs]),
    )
    existing = [str(r[0]) for r in cursor.fetchall()]
    if existing:
        raise RunbookError(
            f"{len(existing)} row(s) already appear in the supersession table, e.g. "
            f"{existing[:2]}. Refusing - re-running must not restate a linkage."
        )


def report(pairs: list[Pair], skipped: list[str]) -> None:
    print(f"=== {RUNBOOK_ID} :: plan (read-only) ===\n")
    totals: dict[str, list] = {}
    for p in pairs:
        bucket = totals.setdefault(p.currency, [0, 0])
        bucket[0] += 1
        bucket[1] += p.amount
    print(f"  duplicate rows to record: {len(pairs)}")
    for currency, (count, total) in sorted(totals.items(), key=lambda kv: -kv[1][1]):
        print(f"    {currency:5} n={count:3} {total:>22,}  (currently double-counted)")
    if skipped:
        print(f"\n  REFUSED as ambiguous - human decision required: {len(skipped)}")
        for note in skipped:
            print(f"    {note}")
    print("\n  settlement_transactions is NOT modified. Linkage only.")


def execute(cursor, pairs: list[Pair]) -> int:
    require_autonomy(cursor, "settlement_supersession")
    assert_no_chains(cursor, pairs)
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
                print(
                    "  totals must now anti-join kore_control.settlement_supersession."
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

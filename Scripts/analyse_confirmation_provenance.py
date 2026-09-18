"""Separate bank-sourced settlement confirmations from self-sourced ones.

The Payment Confirmation Reconciler's tier-2 Postgres source treats a row as
CONFIRMED when it carries a ``settlement_reference`` that is not merely the UETR
echoed back, plus a ``bank_swift``. Both fields are written by us, so a reference
we minted satisfies the check and the payment reports as bank-confirmed.

This report re-runs that classification alongside the only genuinely external
evidence we hold -- ``settlement.inward_confirmations``, written by the Inward
Confirmation Ingestor from real MT910/camt.054/gpi messages -- and reports the
two populations separately. It changes nothing: every statement runs inside a
READ ONLY transaction with a statement timeout.
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import sys
from typing import Any, Dict, List

sys.path.insert(
    0,
    str(
        pathlib.Path(__file__).resolve().parents[1]
        / "services"
        / "payment-confirmation-reconciler"
    ),
)

from pcr.pg_source import (  # noqa: E402  reuse the tested .NET/Npgsql normaliser
    _normalize_conn,
)

# Mirrors pcr/pg_source.py _EVIDENCE_SQL exactly; BANK_CONFIRMED is checked first so a
# row with real inbound evidence is never counted as self-referenced.
_TIER_SQL = """
SELECT
  CASE
    WHEN EXISTS (SELECT 1 FROM settlement.inward_confirmations ic WHERE ic.uetr = st.uetr)
      THEN 'BANK_CONFIRMED'
    WHEN st.settlement_reference IS NOT NULL
     AND st.settlement_reference <> st.uetr
     AND st.bank_swift IS NOT NULL
      THEN 'SELF_REFERENCED'
    ELSE 'UNCONFIRMED'
  END AS tier,
  count(*) AS rows,
  count(*) FILTER (WHERE st.gl_posted) AS gl_posted,
  count(*) FILTER (WHERE st.status = 'SETTLED') AS settled,
  count(*) FILTER (WHERE st.created_at > now() - (%(window_minutes)s * interval '1 minute'))
    AS within_escalation_window
FROM public.settlement_transactions st
WHERE st.uetr IS NOT NULL
GROUP BY 1
"""

# What the self-referenced population actually contains, so the reader can judge whether
# any of it resembles a bank-assigned account-servicer reference.
_PREFIX_SQL = """
SELECT substring(st.settlement_reference from '^[A-Za-z-]+') AS reference_prefix,
       count(*) AS rows,
       min(st.settlement_reference) AS example
FROM public.settlement_transactions st
WHERE st.uetr IS NOT NULL
  AND st.settlement_reference IS NOT NULL
  AND st.settlement_reference <> st.uetr
  AND st.bank_swift IS NOT NULL
  AND NOT EXISTS (SELECT 1 FROM settlement.inward_confirmations ic WHERE ic.uetr = st.uetr)
GROUP BY 1
ORDER BY rows DESC
LIMIT %(limit)s
"""

# The fabricated-identifier guard (tests/test_no_fabricated_uetrs.py) and this evidence
# lens catch different things. Crossing them shows how little they overlap, so nobody
# concludes the identifier work closed the evidence gap.
_IDENTIFIER_SQL = """
SELECT
  CASE
    WHEN EXISTS (SELECT 1 FROM settlement.inward_confirmations ic WHERE ic.uetr = st.uetr)
      THEN 'BANK_CONFIRMED'
    WHEN st.settlement_reference IS NOT NULL
     AND st.settlement_reference <> st.uetr
     AND st.bank_swift IS NOT NULL
      THEN 'SELF_REFERENCED'
    ELSE 'UNCONFIRMED'
  END AS tier,
  CASE
    WHEN st.uetr ~ '^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$'
      OR st.uetr ~ '^[0-9a-fA-F]{32}$'
      THEN 'well_formed'
    ELSE 'impossible_identifier'
  END AS identifier,
  count(*) AS rows,
  count(*) FILTER (WHERE st.gl_posted) AS gl_posted
FROM public.settlement_transactions st
WHERE st.uetr IS NOT NULL
GROUP BY 1, 2
ORDER BY 1, 2
"""


def query(
    conn_string: str, sql: str, params: Dict[str, Any], timeout_ms: int
) -> List[Dict[str, Any]]:
    import psycopg
    from psycopg.rows import dict_row

    kwargs = _normalize_conn(conn_string)
    kwargs["connect_timeout"] = max(1, timeout_ms // 1000)
    with psycopg.connect(autocommit=False, **kwargs) as conn:
        conn.read_only = True
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(f"SET LOCAL statement_timeout = {int(timeout_ms)}")
            cur.execute(sql, params)
            rows = [dict(r) for r in cur.fetchall()]
        conn.rollback()
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--window-minutes", type=int, default=2880, help="PCR_PENDING_WINDOW_MINUTES"
    )
    parser.add_argument("--prefix-limit", type=int, default=20)
    parser.add_argument("--timeout-ms", type=int, default=30_000)
    parser.add_argument("--json", action="store_true")
    arguments = parser.parse_args()

    conn_string = os.environ.get("POSTGRES_CONNECTION_STRING") or os.environ.get(
        "KORENET_PG_CONNECTION_STRING"
    )
    if not conn_string:
        print(
            "Set POSTGRES_CONNECTION_STRING or KORENET_PG_CONNECTION_STRING "
            "(Key Vault-sourced; never hardcode it).",
            file=sys.stderr,
        )
        return 2

    tiers = query(
        conn_string,
        _TIER_SQL,
        {"window_minutes": arguments.window_minutes},
        arguments.timeout_ms,
    )
    prefixes = query(
        conn_string,
        _PREFIX_SQL,
        {"limit": arguments.prefix_limit},
        arguments.timeout_ms,
    )
    identifiers = query(conn_string, _IDENTIFIER_SQL, {}, arguments.timeout_ms)

    by_tier = {row["tier"]: row for row in tiers}
    total = sum(int(row["rows"]) for row in tiers)
    bank = int(by_tier.get("BANK_CONFIRMED", {}).get("rows", 0))

    if arguments.json:
        print(
            json.dumps(
                {
                    "tiers": tiers,
                    "selfReferencedPrefixes": prefixes,
                    "tierByIdentifier": identifiers,
                },
                default=str,
                indent=2,
            )
        )
        return 0

    print(f"settlement_transactions with a UETR: {total}\n")
    print(f"{'tier':<16}{'rows':>8}{'gl_posted':>11}{'settled':>9}{'in window':>11}")
    for tier in ("BANK_CONFIRMED", "SELF_REFERENCED", "UNCONFIRMED"):
        row = by_tier.get(tier)
        if not row:
            continue
        print(
            f"{tier:<16}{row['rows']:>8}{row['gl_posted']:>11}"
            f"{row['settled']:>9}{row['within_escalation_window']:>11}"
        )

    print(
        f"\nBank-sourced confirmation coverage: {bank}/{total} ({100 * bank / total:.2f}%)"
    )
    print("PCR would additionally report the SELF_REFERENCED rows as CONFIRMED.")
    print(
        f"\nWhat the SELF_REFERENCED rows carry as a 'bank reference' (top {arguments.prefix_limit}):"
    )
    for row in prefixes:
        print(
            f"  {row['rows']:>6}  {str(row['reference_prefix']):<28}  e.g. {row['example']}"
        )

    impossible = sum(
        int(row["rows"]) for row in identifiers if row["identifier"] != "well_formed"
    )
    print("\nAgainst the fabricated-identifier guard:")
    print(f"{'tier':<16}{'identifier':<24}{'rows':>8}{'gl_posted':>11}")
    for row in identifiers:
        print(
            f"{row['tier']:<16}{row['identifier']:<24}{row['rows']:>8}{row['gl_posted']:>11}"
        )
    print(
        f"\n{impossible} rows carry an impossible identifier; {total - bank} lack bank "
        "evidence. The two overlap barely, so the identifier work did not close this gap."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

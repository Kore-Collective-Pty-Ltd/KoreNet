#!/usr/bin/env python3
"""Backfill sender/receiver/beneficiary banks and amounts on GFO-36 transactions."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "Scripts"))

from gfo36_transaction_parties import (  # noqa: E402
    CORRELATION_ID,
    GFO36_PAYMENTS,
    party_fields,
    transaction_data_payload,
)

_PG_SECRET_KEYS = (
    "KORENET_PG_CONNECTION_STRING",
    "AZURE_POSTGRESQL_CONNECTION_STRING",
    "ConnectionStrings__KoreNetDb",
)


def _log(event: str, **fields: Any) -> None:
    print(
        json.dumps(
            {
                "correlationId": CORRELATION_ID,
                "event": event,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                **fields,
            },
            default=str,
        ),
        flush=True,
    )


def _resolve_pg() -> str:
    for key in _PG_SECRET_KEYS:
        raw = os.environ.get(key, "").strip()
        if raw:
            return raw
    try:
        import base64

        ns = os.environ.get("KORENET_SECRET_NAMESPACE", "default")
        for key in _PG_SECRET_KEYS:
            out = subprocess.check_output(
                [
                    "kubectl",
                    "get",
                    "secret",
                    "korenet-secrets",
                    "-n",
                    ns,
                    "-o",
                    f"jsonpath={{.data.{key}}}",
                ],
                stderr=subprocess.DEVNULL,
                text=True,
            )
            if out:
                return base64.b64decode(out).decode("utf-8").strip()
    except Exception:
        pass
    return ""


def backfill(*, dry_run: bool = False) -> Dict[str, Any]:
    from korenet_infrastructure.persistence.sync_ledger_schema import (
        psycopg2_connect,
        sync_ledger_database_name,
    )

    conn_str = _resolve_pg()
    if not conn_str:
        raise RuntimeError("PostgreSQL connection string not available")

    db = sync_ledger_database_name()
    conn = psycopg2_connect(conn_str, database=db)
    updated = 0
    try:
        cur = conn.cursor()
        for payment in GFO36_PAYMENTS:
            key = payment["key"]
            party = party_fields(key)
            data = transaction_data_payload(key)
            row = {
                "koreId": payment["koreId"],
                "uetr": payment["uetr"],
                "amount": float(payment["amount"]),
                "currency": payment["currency"],
                "senderBic": party["sender_bic"],
                "receiverBic": party["receiver_bic"],
                "beneficiaryName": party["beneficiary_name"],
                "beneficiaryAccount": party["beneficiary_account"],
                "beneficiaryBic": party["beneficiary_bic"],
                "senderBank": party["sender_bank"],
                "receiverBank": party["receiver_bank"],
                "beneficiaryBank": party["beneficiary_bank"],
                "referenceLine": party["reference_line"],
                "paymentReference": party["payment_reference"],
                "runbookId": party["runbook_id"],
                "transactionReference": party["transaction_id"],
            }
            _log("party_backfill_row", dryRun=dry_run, **row)
            if dry_run:
                continue
            cur.execute(
                "SELECT data FROM transactions WHERE kore_id = %s",
                (payment["koreId"],),
            )
            existing_row = cur.fetchone()
            existing_data: Dict[str, Any] = {}
            if existing_row and existing_row[0]:
                raw_data = existing_row[0]
                existing_data = (
                    raw_data
                    if isinstance(raw_data, dict)
                    else json.loads(raw_data)
                )
            merged_data = {**existing_data, **data}

            cur.execute(
                """
                UPDATE transactions SET
                    sender_bic = %s,
                    receiver_bic = %s,
                    amount = %s,
                    currency = %s,
                    beneficiary_name = %s,
                    beneficiary_account = %s,
                    beneficiary_bic = %s,
                    data = %s,
                    updated_at = %s
                WHERE kore_id = %s
                """,
                (
                    party["sender_bic"],
                    party["receiver_bic"],
                    float(payment["amount"]),
                    payment["currency"],
                    party["beneficiary_name"],
                    party["beneficiary_account"],
                    party["beneficiary_bic"],
                    json.dumps(merged_data),
                    datetime.now(timezone.utc).isoformat(),
                    payment["koreId"],
                ),
            )
            updated += cur.rowcount
        if not dry_run:
            conn.commit()
    finally:
        conn.close()
    return {"updated": updated, "dryRun": dry_run, "database": db}


def main() -> int:
    parser = argparse.ArgumentParser(description="Backfill GFO-36 transaction party fields")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    result = backfill(dry_run=args.dry_run)
    _log("party_backfill_complete", **result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

<<<<<<< origin/main
#!/usr/bin/env python3
"""Backfill sender/receiver/beneficiary banks, references, and normalized tables."""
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
    payment_reference_row,
    settlement_party_row,
    transaction_column_values,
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
        pyodbc_connect,
        sync_ledger_database_name,
    )

    conn_str = _resolve_pg()
    if not conn_str:
        raise RuntimeError("PostgreSQL connection string not available")

    db = sync_ledger_database_name()
    conn = pyodbc_connect(conn_str, database=db)
    updated = 0
    try:
        cur = conn.cursor()
        for payment in GFO36_PAYMENTS:
            key = payment["key"]
            cols = transaction_column_values(key, payment)
            party_row = settlement_party_row(key, payment)
            ref_row = payment_reference_row(key, payment)
            data = transaction_data_payload(key)

            _log(
                "party_backfill_row",
                dryRun=dry_run,
                koreId=payment["koreId"],
                uetr=payment["uetr"],
                transactionReference=cols["transaction_reference"],
                referenceLine=cols["reference_line"],
                senderBank=cols["sender_bank"],
                receiverBank=cols["receiver_bank"],
            )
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
                    raw_data if isinstance(raw_data, dict) else json.loads(raw_data)
                )
            merged_data = {**existing_data, **data}

            cur.execute(
                """
                UPDATE transactions SET
                    sender_bic = %s,
                    sender_bank = %s,
                    sender_account = %s,
                    receiver_bic = %s,
                    receiver_bank = %s,
                    amount = %s,
                    currency = %s,
                    beneficiary_name = %s,
                    beneficiary_account = %s,
                    beneficiary_bic = %s,
                    beneficiary_bank = %s,
                    transaction_reference = %s,
                    end_to_end_id = %s,
                    payment_reference = %s,
                    reference_line = %s,
                    remittance_info = %s,
                    runbook_id = %s,
                    purpose_code = %s,
                    gfo_protocol = %s,
                    settlement = %s,
                    correlation_id = %s,
                    payment_key = %s,
                    rail = %s,
                    label = %s,
                    data = %s,
                    updated_at = %s
                WHERE kore_id = %s
                """,
                (
                    cols["sender_bic"],
                    cols["sender_bank"],
                    cols["sender_account"],
                    cols["receiver_bic"],
                    cols["receiver_bank"],
                    cols["amount"],
                    cols["currency"],
                    cols["beneficiary_name"],
                    cols["beneficiary_account"],
                    cols["beneficiary_bic"],
                    cols["beneficiary_bank"],
                    cols["transaction_reference"],
                    cols["end_to_end_id"],
                    cols["payment_reference"],
                    cols["reference_line"],
                    cols["remittance_info"],
                    cols["runbook_id"],
                    cols["purpose_code"],
                    cols["gfo_protocol"],
                    cols["settlement"],
                    cols["correlation_id"],
                    cols["payment_key"],
                    cols["rail"],
                    cols["label"],
                    json.dumps(merged_data),
                    datetime.now(timezone.utc).isoformat(),
                    payment["koreId"],
                ),
            )
            updated += cur.rowcount

            cur.execute(
                """
                INSERT INTO transaction_settlement_parties (
                    kore_id, uetr, sender_bic, sender_bank, sender_account,
                    receiver_bic, receiver_bank, beneficiary_name, beneficiary_account,
                    beneficiary_bic, beneficiary_bank, rail, amount, currency, updated_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NOW())
                ON CONFLICT (kore_id) DO UPDATE SET
                    uetr = EXCLUDED.uetr,
                    sender_bic = EXCLUDED.sender_bic,
                    sender_bank = EXCLUDED.sender_bank,
                    sender_account = EXCLUDED.sender_account,
                    receiver_bic = EXCLUDED.receiver_bic,
                    receiver_bank = EXCLUDED.receiver_bank,
                    beneficiary_name = EXCLUDED.beneficiary_name,
                    beneficiary_account = EXCLUDED.beneficiary_account,
                    beneficiary_bic = EXCLUDED.beneficiary_bic,
                    beneficiary_bank = EXCLUDED.beneficiary_bank,
                    rail = EXCLUDED.rail,
                    amount = EXCLUDED.amount,
                    currency = EXCLUDED.currency,
                    updated_at = NOW()
                """,
                (
                    party_row["kore_id"],
                    party_row["uetr"],
                    party_row["sender_bic"],
                    party_row["sender_bank"],
                    party_row["sender_account"],
                    party_row["receiver_bic"],
                    party_row["receiver_bank"],
                    party_row["beneficiary_name"],
                    party_row["beneficiary_account"],
                    party_row["beneficiary_bic"],
                    party_row["beneficiary_bank"],
                    party_row["rail"],
                    party_row["amount"],
                    party_row["currency"],
                ),
            )

            cur.execute(
                """
                INSERT INTO transaction_payment_references (
                    kore_id, transaction_reference, end_to_end_id, payment_reference,
                    reference_line, remittance_info, runbook_id, purpose_code,
                    gfo_protocol, settlement, correlation_id, payment_key, label, updated_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NOW())
                ON CONFLICT (kore_id) DO UPDATE SET
                    transaction_reference = EXCLUDED.transaction_reference,
                    end_to_end_id = EXCLUDED.end_to_end_id,
                    payment_reference = EXCLUDED.payment_reference,
                    reference_line = EXCLUDED.reference_line,
                    remittance_info = EXCLUDED.remittance_info,
                    runbook_id = EXCLUDED.runbook_id,
                    purpose_code = EXCLUDED.purpose_code,
                    gfo_protocol = EXCLUDED.gfo_protocol,
                    settlement = EXCLUDED.settlement,
                    correlation_id = EXCLUDED.correlation_id,
                    payment_key = EXCLUDED.payment_key,
                    label = EXCLUDED.label,
                    updated_at = NOW()
                """,
                (
                    ref_row["kore_id"],
                    ref_row["transaction_reference"],
                    ref_row["end_to_end_id"],
                    ref_row["payment_reference"],
                    ref_row["reference_line"],
                    ref_row["remittance_info"],
                    ref_row["runbook_id"],
                    ref_row["purpose_code"],
                    ref_row["gfo_protocol"],
                    ref_row["settlement"],
                    ref_row["correlation_id"],
                    ref_row["payment_key"],
                    ref_row["label"],
                ),
            )

        if not dry_run:
            conn.commit()
    finally:
        conn.close()
    return {"updated": updated, "dryRun": dry_run, "database": db}


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Backfill GFO-36 transaction party fields"
    )
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    result = backfill(dry_run=args.dry_run)
    _log("party_backfill_complete", **result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
=======
#!/usr/bin/env python3
"""Backfill sender/receiver/beneficiary banks, references, and normalized tables."""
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
    payment_reference_row,
    settlement_party_row,
    transaction_column_values,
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
        pyodbc_connect,
        sync_ledger_database_name,
    )

    conn_str = _resolve_pg()
    if not conn_str:
        raise RuntimeError("PostgreSQL connection string not available")

    db = sync_ledger_database_name()
    conn = pyodbc_connect(conn_str, database=db)
    updated = 0
    try:
        cur = conn.cursor()
        for payment in GFO36_PAYMENTS:
            key = payment["key"]
            cols = transaction_column_values(key, payment)
            party_row = settlement_party_row(key, payment)
            ref_row = payment_reference_row(key, payment)
            data = transaction_data_payload(key)

            _log(
                "party_backfill_row",
                dryRun=dry_run,
                koreId=payment["koreId"],
                uetr=payment["uetr"],
                transactionReference=cols["transaction_reference"],
                referenceLine=cols["reference_line"],
                senderBank=cols["sender_bank"],
                receiverBank=cols["receiver_bank"],
            )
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
                    raw_data if isinstance(raw_data, dict) else json.loads(raw_data)
                )
            merged_data = {**existing_data, **data}

            cur.execute(
                """
                UPDATE transactions SET
                    sender_bic = %s,
                    sender_bank = %s,
                    sender_account = %s,
                    receiver_bic = %s,
                    receiver_bank = %s,
                    amount = %s,
                    currency = %s,
                    beneficiary_name = %s,
                    beneficiary_account = %s,
                    beneficiary_bic = %s,
                    beneficiary_bank = %s,
                    transaction_reference = %s,
                    end_to_end_id = %s,
                    payment_reference = %s,
                    reference_line = %s,
                    remittance_info = %s,
                    runbook_id = %s,
                    purpose_code = %s,
                    gfo_protocol = %s,
                    settlement = %s,
                    correlation_id = %s,
                    payment_key = %s,
                    rail = %s,
                    label = %s,
                    data = %s,
                    updated_at = %s
                WHERE kore_id = %s
                """,
                (
                    cols["sender_bic"],
                    cols["sender_bank"],
                    cols["sender_account"],
                    cols["receiver_bic"],
                    cols["receiver_bank"],
                    cols["amount"],
                    cols["currency"],
                    cols["beneficiary_name"],
                    cols["beneficiary_account"],
                    cols["beneficiary_bic"],
                    cols["beneficiary_bank"],
                    cols["transaction_reference"],
                    cols["end_to_end_id"],
                    cols["payment_reference"],
                    cols["reference_line"],
                    cols["remittance_info"],
                    cols["runbook_id"],
                    cols["purpose_code"],
                    cols["gfo_protocol"],
                    cols["settlement"],
                    cols["correlation_id"],
                    cols["payment_key"],
                    cols["rail"],
                    cols["label"],
                    json.dumps(merged_data),
                    datetime.now(timezone.utc).isoformat(),
                    payment["koreId"],
                ),
            )
            updated += cur.rowcount

            cur.execute(
                """
                INSERT INTO transaction_settlement_parties (
                    kore_id, uetr, sender_bic, sender_bank, sender_account,
                    receiver_bic, receiver_bank, beneficiary_name, beneficiary_account,
                    beneficiary_bic, beneficiary_bank, rail, amount, currency, updated_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NOW())
                ON CONFLICT (kore_id) DO UPDATE SET
                    uetr = EXCLUDED.uetr,
                    sender_bic = EXCLUDED.sender_bic,
                    sender_bank = EXCLUDED.sender_bank,
                    sender_account = EXCLUDED.sender_account,
                    receiver_bic = EXCLUDED.receiver_bic,
                    receiver_bank = EXCLUDED.receiver_bank,
                    beneficiary_name = EXCLUDED.beneficiary_name,
                    beneficiary_account = EXCLUDED.beneficiary_account,
                    beneficiary_bic = EXCLUDED.beneficiary_bic,
                    beneficiary_bank = EXCLUDED.beneficiary_bank,
                    rail = EXCLUDED.rail,
                    amount = EXCLUDED.amount,
                    currency = EXCLUDED.currency,
                    updated_at = NOW()
                """,
                (
                    party_row["kore_id"],
                    party_row["uetr"],
                    party_row["sender_bic"],
                    party_row["sender_bank"],
                    party_row["sender_account"],
                    party_row["receiver_bic"],
                    party_row["receiver_bank"],
                    party_row["beneficiary_name"],
                    party_row["beneficiary_account"],
                    party_row["beneficiary_bic"],
                    party_row["beneficiary_bank"],
                    party_row["rail"],
                    party_row["amount"],
                    party_row["currency"],
                ),
            )

            cur.execute(
                """
                INSERT INTO transaction_payment_references (
                    kore_id, transaction_reference, end_to_end_id, payment_reference,
                    reference_line, remittance_info, runbook_id, purpose_code,
                    gfo_protocol, settlement, correlation_id, payment_key, label, updated_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NOW())
                ON CONFLICT (kore_id) DO UPDATE SET
                    transaction_reference = EXCLUDED.transaction_reference,
                    end_to_end_id = EXCLUDED.end_to_end_id,
                    payment_reference = EXCLUDED.payment_reference,
                    reference_line = EXCLUDED.reference_line,
                    remittance_info = EXCLUDED.remittance_info,
                    runbook_id = EXCLUDED.runbook_id,
                    purpose_code = EXCLUDED.purpose_code,
                    gfo_protocol = EXCLUDED.gfo_protocol,
                    settlement = EXCLUDED.settlement,
                    correlation_id = EXCLUDED.correlation_id,
                    payment_key = EXCLUDED.payment_key,
                    label = EXCLUDED.label,
                    updated_at = NOW()
                """,
                (
                    ref_row["kore_id"],
                    ref_row["transaction_reference"],
                    ref_row["end_to_end_id"],
                    ref_row["payment_reference"],
                    ref_row["reference_line"],
                    ref_row["remittance_info"],
                    ref_row["runbook_id"],
                    ref_row["purpose_code"],
                    ref_row["gfo_protocol"],
                    ref_row["settlement"],
                    ref_row["correlation_id"],
                    ref_row["payment_key"],
                    ref_row["label"],
                ),
            )

        if not dry_run:
            conn.commit()
    finally:
        conn.close()
    return {"updated": updated, "dryRun": dry_run, "database": db}


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Backfill GFO-36 transaction party fields"
    )
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    result = backfill(dry_run=args.dry_run)
    _log("party_backfill_complete", **result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f

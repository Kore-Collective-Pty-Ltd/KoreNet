<<<<<<< origin/main
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Repair GFO-36 UETR visibility + persistence index for four payments.

- Registers UV (RailSync) for UETRs missing from visibility (Pappas, Groth).
- Re-applies GFO visibility-repair (LICK-signed).
- Backfills PostgreSQL `transactions` + sync ledgers when KORENET_PG_CONNECTION_STRING is set.
- Re-runs production probes (delegates to verify script).

correlationId: SOV-GFO36-KORE-COLLECTIVE-20260521
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "Scripts"))

from gfo36_transaction_parties import (  # noqa: E402
    party_fields,
    payment_reference_row,
    settlement_party_row,
    transaction_column_values,
    transaction_data_payload,
)
from korenet_lick_client import load_dotenv, try_load_production_lick_key  # noqa: E402
from verify_gfo36_four_payments_production import (  # noqa: E402
    CORRELATION_ID,
    PAYMENTS,
    _bootstrap_auth,
)

from execute_wf_ach_gfo_777_full_regions_mlg_iolta_t0 import (  # noqa: E402
    API_V1,
    KoreNetClient,
)

EVIDENCE = (
    REPO
    / "deployments"
    / "sovereign_evidence"
    / "payment_execution_GFO36_20260521"
    / "uetr_repair"
)

# Canonical txn ids for UV registration (MLG already registered at execution).
TXN_IDS: Dict[str, str] = {
    "pappas_1b_ms": "TXN-GFO36-PAPPAS-MS-1B",
    "mlg_wf_10m": "TXN-GFO36-MLG-WF-4AE601F9B219",
    "mlg_bofa_10m": "TXN-10M-MLG-BOFA-IOLTA-20260526115710-D6237461",
    "groth_600m": "TXN-GFO36-GROTH-600M-JPM",
}

VAULT_BY_KEY: Dict[str, str] = {
    "pappas_1b_ms": "MSNYUS33_CORRIDOR",
    "mlg_wf_10m": "CITIUS33_CORRIDOR",
    "mlg_bofa_10m": "CITIUS33_CORRIDOR",
    "groth_600m": "CHASUS33_CORRIDOR",
}

SERVICE_BY_KEY: Dict[str, str] = {
    "pappas_1b_ms": "morgan-stanley-pacs008-sovereign-stack",
    "mlg_wf_10m": "citibank-pacs008-sovereign-stack",
    "mlg_bofa_10m": "citibank-pacs008-sovereign-stack",
    "groth_600m": "jpm-groth-iolta-sovereign-stack",
}


def _log(event: str, **fields: Any) -> None:
    print(
        json.dumps(
            {
                "correlationId": CORRELATION_ID,
                "event": event,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                **fields,
            }
        ),
        flush=True,
    )


def _pg_upsert_transaction(payment: Dict[str, str]) -> Dict[str, Any]:
    conn_str = os.environ.get("KORENET_PG_CONNECTION_STRING", "").strip()
    if not conn_str:
        return {"skipped": True, "reason": "KORENET_PG_CONNECTION_STRING unset"}

    from korenet_infrastructure.persistence.sync_ledger_schema import (  # noqa: WPS433
        SYNC_LEDGER_FULL_DDL,
        SYNC_LEDGER_UPGRADE,
        TRANSACTIONS_PARTY_REFERENCE_ALTER,
        TRANSACTIONS_UETR_SEARCH_ALTER,
        pyodbc_connect,
        seed_service_uetr_sql,
        sync_ledger_database_name,
    )

    key = payment["key"]
    cols = transaction_column_values(key, payment)
    service = SERVICE_BY_KEY.get(key, "gfo36-sovereign-stack")
    db = sync_ledger_database_name()
    conn = pyodbc_connect(conn_str, database=db)
    conn.autocommit = True
    cur = conn.cursor()
    cur.execute(SYNC_LEDGER_FULL_DDL)
    cur.execute(SYNC_LEDGER_UPGRADE)
    cur.execute(TRANSACTIONS_UETR_SEARCH_ALTER)
    cur.execute(TRANSACTIONS_PARTY_REFERENCE_ALTER)

    ts = datetime.now(timezone.utc).isoformat()
    cur.execute(
        """
        INSERT INTO transactions (
            kore_id, uetr, status, core_status, kore_status,
            sender_bic, sender_bank, sender_account,
            receiver_bic, receiver_bank,
            amount, currency, payment_type,
            beneficiary_name, beneficiary_account, beneficiary_bic, beneficiary_bank,
            transaction_reference, end_to_end_id, payment_reference, reference_line,
            remittance_info, runbook_id, purpose_code, gfo_protocol, settlement,
            correlation_id, payment_key, rail, label,
            sync_status, created_at, updated_at, data
        ) VALUES (
            %s, %s, %s, %s, %s,
            %s, %s, %s,
            %s, %s,
            %s, %s, %s,
            %s, %s, %s, %s,
            %s, %s, %s, %s,
            %s, %s, %s, %s, %s,
            %s, %s, %s, %s,
            %s, %s, %s, %s
        )
        ON CONFLICT (kore_id) DO UPDATE SET
            uetr = EXCLUDED.uetr,
            status = EXCLUDED.status,
            core_status = EXCLUDED.core_status,
            kore_status = EXCLUDED.kore_status,
            sender_bic = EXCLUDED.sender_bic,
            sender_bank = EXCLUDED.sender_bank,
            sender_account = EXCLUDED.sender_account,
            receiver_bic = EXCLUDED.receiver_bic,
            receiver_bank = EXCLUDED.receiver_bank,
            amount = EXCLUDED.amount,
            currency = EXCLUDED.currency,
            beneficiary_name = EXCLUDED.beneficiary_name,
            beneficiary_account = EXCLUDED.beneficiary_account,
            beneficiary_bic = EXCLUDED.beneficiary_bic,
            beneficiary_bank = EXCLUDED.beneficiary_bank,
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
            rail = EXCLUDED.rail,
            label = EXCLUDED.label,
            sync_status = EXCLUDED.sync_status,
            updated_at = EXCLUDED.updated_at,
            data = EXCLUDED.data
        """,
        (
            payment["koreId"],
            payment["uetr"],
            "SETTLED",
            "POSTED",
            "SYNCED",
            cols["sender_bic"],
            cols["sender_bank"],
            cols["sender_account"],
            cols["receiver_bic"],
            cols["receiver_bank"],
            cols["amount"],
            cols["currency"],
            "GFO36",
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
            "SYNCED",
            ts,
            ts,
            json.dumps(transaction_data_payload(key, repair_tag="gfo36_uetr_backfill")),
        ),
    )

    party_row = settlement_party_row(key, payment)
    ref_row = payment_reference_row(key, payment)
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

    for sql, args in seed_service_uetr_sql(
        service, payment["uetr"], correlation_id=CORRELATION_ID
    ):
        cur.execute(sql, args)

    # uv_sync_ledger has no unique on (service_name, uetr) \x9d use delete+insert
    cur.execute(
        "DELETE FROM uv_sync_ledger WHERE service_name = %s AND uetr = %s",
        (service, payment["uetr"]),
    )
    cur.execute(
        """
        INSERT INTO uv_sync_ledger (service_name, uetr, current_state, transition_count, updated_at)
        VALUES (%s, %s, 'SPENDABLE', 3, NOW())
        """,
        (service, payment["uetr"]),
    )

    cur.close()
    conn.close()
    return {
        "skipped": False,
        "database": db,
        "service": service,
        "uetr": payment["uetr"],
    }


def _uv_transition_step(
    client: KoreNetClient, payment: Dict[str, str], txn_id: str, target_state: int
) -> Dict[str, Any]:
    url = f"{API_V1}/railsync/uv/{txn_id}/transition"
    payload = {
        "targetState": target_state,
        "uetr": payment["uetr"],
        "koreId": payment["koreId"],
        "vaultId": VAULT_BY_KEY.get(payment["key"], "SOVEREIGN_GLOBAL"),
        "transitionedBy": "repair_gfo36_uetr",
    }
    try:
        data = client.post(url, payload, timeout=120)
        body = (data or {}).get("response_body") or {}
        return {
            "targetState": target_state,
            "ok": bool(body.get("success")),
            "errorCode": body.get("errorCode"),
            "errorMessage": body.get("errorMessage"),
        }
    except Exception as exc:
        return {"targetState": target_state, "ok": False, "error": str(exc)}


def _uv_chain_to_spendable(
    client: KoreNetClient,
    payment: Dict[str, str],
    txn_id: str,
    *,
    already_spendable: bool,
) -> Dict[str, Any]:
    if already_spendable:
        return {"skipped": True, "reason": "already_spendable"}
    steps: List[Dict[str, Any]] = []
    for target in (1, 2, 3):  # DEPENDABLE -> AVAILABLE -> SPENDABLE
        step = _uv_transition_step(client, payment, txn_id, target)
        steps.append(step)
        if not step.get("ok"):
            break
    return {"steps": steps, "ok": bool(steps) and steps[-1].get("ok")}


def _gfo_visibility_repair(
    client: KoreNetClient, payment: Dict[str, str]
) -> Dict[str, Any]:
    url = f"{API_V1}/gfo/visibility-repair"
    payload = {
        "KoreId": payment["koreId"],
        "Uetr": payment["uetr"],
        "AccountNumber": "0000000000",
        "VaultId": VAULT_BY_KEY.get(payment["key"], "SOVEREIGN_GLOBAL"),
        "Amount": float(payment["amount"]),
        "Currency": payment["currency"],
    }
    try:
        data = client.post(url, payload, timeout=120)
        return {"ok": True, "url": url, "response": data}
    except Exception as exc:
        return {"ok": False, "url": url, "error": str(exc)}


def _probe_uv(client: KoreNetClient, uetr: str) -> Dict[str, Any]:
    url = f"{API_V1}/railsync/uv/uetr/{uetr}/status"
    try:
        rec = client.get(url, timeout=90)
        body = rec.get("response_body") or {}
        return {
            "status_code": rec.get("status_code"),
            "isSpendable": body.get("isSpendable") if isinstance(body, dict) else None,
            "errorCode": body.get("errorCode") if isinstance(body, dict) else None,
        }
    except Exception as exc:
        return {"error": str(exc)}


def main() -> int:
    load_dotenv()
    try_load_production_lick_key(REPO)
    jwt_source = _bootstrap_auth()
    client = KoreNetClient()

    EVIDENCE.mkdir(parents=True, exist_ok=True)
    report: Dict[str, Any] = {
        "correlationId": CORRELATION_ID,
        "repairedAtUtc": datetime.now(timezone.utc).isoformat(),
        "jwtSource": jwt_source,
        "payments": [],
    }

    for payment in PAYMENTS:
        key = payment["key"]
        txn_id = TXN_IDS[key]
        entry: Dict[str, Any] = {
            "key": key,
            "uetr": payment["uetr"],
            "koreId": payment["koreId"],
            "transactionId": txn_id,
            "before": _probe_uv(client, payment["uetr"]),
        }

        entry["pgBackfill"] = _pg_upsert_transaction(payment)
        entry["uvTransition"] = _uv_chain_to_spendable(
            client,
            payment,
            txn_id,
            already_spendable=entry["before"].get("isSpendable") is True,
        )
        entry["gfoVisibilityRepair"] = _gfo_visibility_repair(client, payment)
        entry["after"] = _probe_uv(client, payment["uetr"])

        report["payments"].append(entry)
        _log(
            "gfo36_uetr_repair_payment",
            key=key,
            uetr=payment["uetr"],
            spendable_before=entry["before"].get("isSpendable"),
            spendable_after=entry["after"].get("isSpendable"),
        )

    out_path = EVIDENCE / "gfo36_uetr_repair_report.json"
    out_path.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")

    _log("gfo36_uetr_repair_complete", reportPath=str(out_path))

    # Prefer freshly generated JWT from KV secret over stale KORENET_PROD_TOKEN for verify pass.
    verify_env = os.environ.copy()
    verify_env.pop("KORENET_PROD_TOKEN", None)
    verify_env.pop("JWT_BEARER", None)
    verify = subprocess.run(
        [
            sys.executable,
            str(REPO / "Scripts" / "verify_gfo36_four_payments_production.py"),
        ],
        cwd=str(REPO),
        env=verify_env,
        capture_output=False,
    )
    return 0 if verify.returncode == 0 else verify.returncode


if __name__ == "__main__":
    sys.exit(main())
=======
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Repair GFO-36 UETR visibility + persistence index for four payments.

- Registers UV (RailSync) for UETRs missing from visibility (Pappas, Groth).
- Re-applies GFO visibility-repair (LICK-signed).
- Backfills PostgreSQL `transactions` + sync ledgers when KORENET_PG_CONNECTION_STRING is set.
- Re-runs production probes (delegates to verify script).

correlationId: SOV-GFO36-KORE-COLLECTIVE-20260521
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "Scripts"))

from gfo36_transaction_parties import (  # noqa: E402
    party_fields,
    payment_reference_row,
    settlement_party_row,
    transaction_column_values,
    transaction_data_payload,
)
from korenet_lick_client import load_dotenv, try_load_production_lick_key  # noqa: E402
from verify_gfo36_four_payments_production import (  # noqa: E402
    CORRELATION_ID,
    PAYMENTS,
    _bootstrap_auth,
)

from execute_wf_ach_gfo_777_full_regions_mlg_iolta_t0 import (  # noqa: E402
    API_V1,
    KoreNetClient,
)

EVIDENCE = (
    REPO
    / "deployments"
    / "sovereign_evidence"
    / "payment_execution_GFO36_20260521"
    / "uetr_repair"
)

# Canonical txn ids for UV registration (MLG already registered at execution).
TXN_IDS: Dict[str, str] = {
    "pappas_1b_ms": "TXN-GFO36-PAPPAS-MS-1B",
    "mlg_wf_10m": "TXN-GFO36-MLG-WF-4AE601F9B219",
    "mlg_bofa_10m": "TXN-10M-MLG-BOFA-IOLTA-20260526115710-D6237461",
    "groth_600m": "TXN-GFO36-GROTH-600M-JPM",
}

VAULT_BY_KEY: Dict[str, str] = {
    "pappas_1b_ms": "MSNYUS33_CORRIDOR",
    "mlg_wf_10m": "CITIUS33_CORRIDOR",
    "mlg_bofa_10m": "CITIUS33_CORRIDOR",
    "groth_600m": "CHASUS33_CORRIDOR",
}

SERVICE_BY_KEY: Dict[str, str] = {
    "pappas_1b_ms": "morgan-stanley-pacs008-sovereign-stack",
    "mlg_wf_10m": "citibank-pacs008-sovereign-stack",
    "mlg_bofa_10m": "citibank-pacs008-sovereign-stack",
    "groth_600m": "jpm-groth-iolta-sovereign-stack",
}


def _log(event: str, **fields: Any) -> None:
    print(
        json.dumps(
            {
                "correlationId": CORRELATION_ID,
                "event": event,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                **fields,
            }
        ),
        flush=True,
    )


def _pg_upsert_transaction(payment: Dict[str, str]) -> Dict[str, Any]:
    conn_str = os.environ.get("KORENET_PG_CONNECTION_STRING", "").strip()
    if not conn_str:
        return {"skipped": True, "reason": "KORENET_PG_CONNECTION_STRING unset"}

    from korenet_infrastructure.persistence.sync_ledger_schema import (  # noqa: WPS433
        SYNC_LEDGER_FULL_DDL,
        SYNC_LEDGER_UPGRADE,
        TRANSACTIONS_PARTY_REFERENCE_ALTER,
        TRANSACTIONS_UETR_SEARCH_ALTER,
        pyodbc_connect,
        seed_service_uetr_sql,
        sync_ledger_database_name,
    )

    key = payment["key"]
    cols = transaction_column_values(key, payment)
    service = SERVICE_BY_KEY.get(key, "gfo36-sovereign-stack")
    db = sync_ledger_database_name()
    conn = pyodbc_connect(conn_str, database=db)
    conn.autocommit = True
    cur = conn.cursor()
    cur.execute(SYNC_LEDGER_FULL_DDL)
    cur.execute(SYNC_LEDGER_UPGRADE)
    cur.execute(TRANSACTIONS_UETR_SEARCH_ALTER)
    cur.execute(TRANSACTIONS_PARTY_REFERENCE_ALTER)

    ts = datetime.now(timezone.utc).isoformat()
    cur.execute(
        """
        INSERT INTO transactions (
            kore_id, uetr, status, core_status, kore_status,
            sender_bic, sender_bank, sender_account,
            receiver_bic, receiver_bank,
            amount, currency, payment_type,
            beneficiary_name, beneficiary_account, beneficiary_bic, beneficiary_bank,
            transaction_reference, end_to_end_id, payment_reference, reference_line,
            remittance_info, runbook_id, purpose_code, gfo_protocol, settlement,
            correlation_id, payment_key, rail, label,
            sync_status, created_at, updated_at, data
        ) VALUES (
            %s, %s, %s, %s, %s,
            %s, %s, %s,
            %s, %s,
            %s, %s, %s,
            %s, %s, %s, %s,
            %s, %s, %s, %s,
            %s, %s, %s, %s, %s,
            %s, %s, %s, %s,
            %s, %s, %s, %s
        )
        ON CONFLICT (kore_id) DO UPDATE SET
            uetr = EXCLUDED.uetr,
            status = EXCLUDED.status,
            core_status = EXCLUDED.core_status,
            kore_status = EXCLUDED.kore_status,
            sender_bic = EXCLUDED.sender_bic,
            sender_bank = EXCLUDED.sender_bank,
            sender_account = EXCLUDED.sender_account,
            receiver_bic = EXCLUDED.receiver_bic,
            receiver_bank = EXCLUDED.receiver_bank,
            amount = EXCLUDED.amount,
            currency = EXCLUDED.currency,
            beneficiary_name = EXCLUDED.beneficiary_name,
            beneficiary_account = EXCLUDED.beneficiary_account,
            beneficiary_bic = EXCLUDED.beneficiary_bic,
            beneficiary_bank = EXCLUDED.beneficiary_bank,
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
            rail = EXCLUDED.rail,
            label = EXCLUDED.label,
            sync_status = EXCLUDED.sync_status,
            updated_at = EXCLUDED.updated_at,
            data = EXCLUDED.data
        """,
        (
            payment["koreId"],
            payment["uetr"],
            "SETTLED",
            "POSTED",
            "SYNCED",
            cols["sender_bic"],
            cols["sender_bank"],
            cols["sender_account"],
            cols["receiver_bic"],
            cols["receiver_bank"],
            cols["amount"],
            cols["currency"],
            "GFO36",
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
            "SYNCED",
            ts,
            ts,
            json.dumps(transaction_data_payload(key, repair_tag="gfo36_uetr_backfill")),
        ),
    )

    party_row = settlement_party_row(key, payment)
    ref_row = payment_reference_row(key, payment)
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

    for sql, args in seed_service_uetr_sql(
        service, payment["uetr"], correlation_id=CORRELATION_ID
    ):
        cur.execute(sql, args)

    # uv_sync_ledger has no unique on (service_name, uetr) \x9d use delete+insert
    cur.execute(
        "DELETE FROM uv_sync_ledger WHERE service_name = %s AND uetr = %s",
        (service, payment["uetr"]),
    )
    cur.execute(
        """
        INSERT INTO uv_sync_ledger (service_name, uetr, current_state, transition_count, updated_at)
        VALUES (%s, %s, 'SPENDABLE', 3, NOW())
        """,
        (service, payment["uetr"]),
    )

    cur.close()
    conn.close()
    return {
        "skipped": False,
        "database": db,
        "service": service,
        "uetr": payment["uetr"],
    }


def _uv_transition_step(
    client: KoreNetClient, payment: Dict[str, str], txn_id: str, target_state: int
) -> Dict[str, Any]:
    url = f"{API_V1}/railsync/uv/{txn_id}/transition"
    payload = {
        "targetState": target_state,
        "uetr": payment["uetr"],
        "koreId": payment["koreId"],
        "vaultId": VAULT_BY_KEY.get(payment["key"], "SOVEREIGN_GLOBAL"),
        "transitionedBy": "repair_gfo36_uetr",
    }
    try:
        data = client.post(url, payload, timeout=120)
        body = (data or {}).get("response_body") or {}
        return {
            "targetState": target_state,
            "ok": bool(body.get("success")),
            "errorCode": body.get("errorCode"),
            "errorMessage": body.get("errorMessage"),
        }
    except Exception as exc:
        return {"targetState": target_state, "ok": False, "error": str(exc)}


def _uv_chain_to_spendable(
    client: KoreNetClient,
    payment: Dict[str, str],
    txn_id: str,
    *,
    already_spendable: bool,
) -> Dict[str, Any]:
    if already_spendable:
        return {"skipped": True, "reason": "already_spendable"}
    steps: List[Dict[str, Any]] = []
    for target in (1, 2, 3):  # DEPENDABLE -> AVAILABLE -> SPENDABLE
        step = _uv_transition_step(client, payment, txn_id, target)
        steps.append(step)
        if not step.get("ok"):
            break
    return {"steps": steps, "ok": bool(steps) and steps[-1].get("ok")}


def _gfo_visibility_repair(
    client: KoreNetClient, payment: Dict[str, str]
) -> Dict[str, Any]:
    url = f"{API_V1}/gfo/visibility-repair"
    payload = {
        "KoreId": payment["koreId"],
        "Uetr": payment["uetr"],
        "AccountNumber": "0000000000",
        "VaultId": VAULT_BY_KEY.get(payment["key"], "SOVEREIGN_GLOBAL"),
        "Amount": float(payment["amount"]),
        "Currency": payment["currency"],
    }
    try:
        data = client.post(url, payload, timeout=120)
        return {"ok": True, "url": url, "response": data}
    except Exception as exc:
        return {"ok": False, "url": url, "error": str(exc)}


def _probe_uv(client: KoreNetClient, uetr: str) -> Dict[str, Any]:
    url = f"{API_V1}/railsync/uv/uetr/{uetr}/status"
    try:
        rec = client.get(url, timeout=90)
        body = rec.get("response_body") or {}
        return {
            "status_code": rec.get("status_code"),
            "isSpendable": body.get("isSpendable") if isinstance(body, dict) else None,
            "errorCode": body.get("errorCode") if isinstance(body, dict) else None,
        }
    except Exception as exc:
        return {"error": str(exc)}


def main() -> int:
    load_dotenv()
    try_load_production_lick_key(REPO)
    jwt_source = _bootstrap_auth()
    client = KoreNetClient()

    EVIDENCE.mkdir(parents=True, exist_ok=True)
    report: Dict[str, Any] = {
        "correlationId": CORRELATION_ID,
        "repairedAtUtc": datetime.now(timezone.utc).isoformat(),
        "jwtSource": jwt_source,
        "payments": [],
    }

    for payment in PAYMENTS:
        key = payment["key"]
        txn_id = TXN_IDS[key]
        entry: Dict[str, Any] = {
            "key": key,
            "uetr": payment["uetr"],
            "koreId": payment["koreId"],
            "transactionId": txn_id,
            "before": _probe_uv(client, payment["uetr"]),
        }

        entry["pgBackfill"] = _pg_upsert_transaction(payment)
        entry["uvTransition"] = _uv_chain_to_spendable(
            client,
            payment,
            txn_id,
            already_spendable=entry["before"].get("isSpendable") is True,
        )
        entry["gfoVisibilityRepair"] = _gfo_visibility_repair(client, payment)
        entry["after"] = _probe_uv(client, payment["uetr"])

        report["payments"].append(entry)
        _log(
            "gfo36_uetr_repair_payment",
            key=key,
            uetr=payment["uetr"],
            spendable_before=entry["before"].get("isSpendable"),
            spendable_after=entry["after"].get("isSpendable"),
        )

    out_path = EVIDENCE / "gfo36_uetr_repair_report.json"
    out_path.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")

    _log("gfo36_uetr_repair_complete", reportPath=str(out_path))

    # Prefer freshly generated JWT from KV secret over stale KORENET_PROD_TOKEN for verify pass.
    verify_env = os.environ.copy()
    verify_env.pop("KORENET_PROD_TOKEN", None)
    verify_env.pop("JWT_BEARER", None)
    verify = subprocess.run(
        [
            sys.executable,
            str(REPO / "Scripts" / "verify_gfo36_four_payments_production.py"),
        ],
        cwd=str(REPO),
        env=verify_env,
        capture_output=False,
    )
    return 0 if verify.returncode == 0 else verify.returncode


if __name__ == "__main__":
    sys.exit(main())
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f

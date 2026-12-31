#!/usr/bin/env python3
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""Complete bank-account pairings for the Barclays and Modhumoti corridors.

Two writes through the governed Fabric gateway:

1. Modhumoti — the onboarding runbook created BAP-MODHBDDH-KORE-FC-USD-001 with
   every enabled flag FALSE, so the agent node reports pairing unconfigured.
   This completes it: LedgerSyncEnabled + EscrowEnabled + STPEnabled TRUE and a
   trust-anchor reference bound to the vault evidence.
2. Barclays — creates the escrow pairing BAP-BUKBGB22-KORE-ESC-USD-001 for
   debtor account ESC-BARC-001-20260418 (BUKBGB22 / barclays-agent-node
   BARCGB22), plus the linked-bank-account row, with the same enabled flags.

Both banks' agent nodes resolve pairing state from these records; this is the
completion of the pairing half of onboarding, not a payment path. No money
moves. Dry-run unless execute=true.
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone

import requests
from azure.identity import DefaultAzureCredential

RUNBOOK_ID = "RB-PAIRING-COMPLETION-KORE-001"
EXPECTED_CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"

KORE_ID = "KORE-COLLECTIVE-PTY-LTD"
OWNER_ID = "KORE-COLLECTIVE-PTY-LTD"

# Modhumoti pairing (created by RB-MODHUMOTI-OBU-KORE-FC-ONBOARD-001, flags off)
MODH_PAIRING_ID = "BAP-MODHBDDH-KORE-FC-USD-001"
MODH_VAULT_ID = "MODHBDDH-USD-VAULT-KORE-FC-001"
MODH_TRUST_ANCHOR = "TA-MODHBDDH-KORE-FC-USD-001"
MODH_BANK_CONFIRMATION_REF = "MMBPLC/HO/OBU/2026/2008"

# Barclays pairing (new — debtor escrow side of the corridor)
BARC_PAIRING_ID = "BAP-BUKBGB22-KORE-ESC-USD-001"
BARC_LINK_ID = "LBA-BUKBGB22-KORE-ESC-USD-001"
BARC_TRUST_ANCHOR = "TA-BUKBGB22-KORE-ESC-USD-001"
BARC_VAULT_ID = "MODHBDDH-USD-VAULT-KORE-FC-001"  # corridor vault (acquired-bank side)
BARC_ACCOUNT = "ESC-BARC-001-20260418"
BARC_SWIFT = "BUKBGB22"
BARC_NODE_BIC = "BARCGB22"
BARC_BANK = "Barclays operational escrow"
BARC_AGREEMENT_REF = "ACQ/MODHUMOTI/KORE/2026-001"


def emit(status: str, reason: str, correlation_id: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "pairing.completion",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "status": status,
                "reason": reason,
                "movesMoney": False,
                **extra,
            },
            indent=2,
        )
    )


def fabric_execute(api_base: str, token: str, correlation_id: str,
                   entity_id: str, sql: str, parameters: list) -> None:
    response = requests.post(
        f"{api_base}/internal/fabric/execute",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "x-correlation-id": correlation_id,
        },
        json={
            "operation": "postgres.execute",
            "entityId": entity_id,
            "payload": {"sql": sql, "parameters": parameters},
            "correlationId": correlation_id,
            "agentId": "copilot-prime",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
        timeout=30,
    )
    if response.status_code not in (200, 201, 202):
        raise RuntimeError(
            f"Fabric gateway HTTP {response.status_code}: {response.text[:500]}"
        )


def main() -> int:
    correlation_id = os.getenv("KORENET_CORRELATION_ID", "")
    if os.getenv("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        emit("REJECTED", "Runbook ID mismatch", correlation_id)
        return 2
    if os.getenv("KORENET_CONFIRMATION_PHRASE") != EXPECTED_CONFIRMATION:
        emit("REJECTED", "Confirmation phrase mismatch", correlation_id)
        return 2
    parameters = json.loads(os.getenv("KORENET_PARAMETERS", "{}"))
    if not parameters.get("execute"):
        emit("DRY_RUN", "execute flag not set — no writes", correlation_id)
        return 0

    api_base = os.environ["KORENET_API_BASE"].rstrip("/")
    token = DefaultAzureCredential().get_token(
        os.getenv("KORENET_API_SCOPE", f"{api_base}/.default")
    ).token

    statements = [
        (
            "modhumoti-pairing-complete",
            MODH_PAIRING_ID,
            """UPDATE public."BankAccountPairings" SET "LedgerSyncEnabled" = TRUE, "EscrowEnabled" = TRUE, "STPEnabled" = TRUE WHERE "Id" = $1""",
            [MODH_PAIRING_ID],
        ),
        (
            "modhumoti-trust-anchor",
            MODH_TRUST_ANCHOR,
            """UPDATE public."BankAccountPairings" SET "AuthorizedSigners" = $2::jsonb WHERE "Id" = $1""",
            [MODH_PAIRING_ID, json.dumps({"trustAnchorId": MODH_TRUST_ANCHOR, "evidenceRef": MODH_BANK_CONFIRMATION_REF, "agentNode": "agent-modhumoti"})],
        ),
        (
            "barclays-pairing",
            BARC_PAIRING_ID,
            """INSERT INTO public."BankAccountPairings" ("Id", "VaultId", "BankName", "AccountNumber", "AuthorizedSigners", "EscrowEnabled", "LedgerSyncEnabled", "STPEnabled", "KoreId", "VaultKoreId") VALUES ($1, $2, $3, $4, $5::jsonb, TRUE, TRUE, TRUE, $6, $7)""",
            [
                BARC_PAIRING_ID,
                BARC_VAULT_ID,
                BARC_BANK,
                BARC_ACCOUNT,
                json.dumps({"trustAnchorId": BARC_TRUST_ANCHOR, "evidenceRef": BARC_AGREEMENT_REF, "agentNode": "agent-barclays", "nodeBic": BARC_NODE_BIC}),
                KORE_ID,
                KORE_ID,
            ],
        ),
        (
            "barclays-linked",
            BARC_LINK_ID,
            """INSERT INTO public.linked_bank_accounts (id, vault_id, kore_id, role, account_name, bank_name, swift_code, account_number, currency, jurisdiction, available_balance, pending_balance, is_reconciled, linked_at, linked_by) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, 0, 0, FALSE, NOW(), $11)""",
            [
                BARC_LINK_ID,
                BARC_VAULT_ID,
                KORE_ID,
                "DEBTOR_ESCROW",
                "Kore Collective Pty Ltd",
                BARC_BANK,
                BARC_SWIFT,
                BARC_ACCOUNT,
                "USD",
                "GB",
                "copilot-prime",
            ],
        ),
    ]

    for label, entity_id, sql, params in statements:
        try:
            fabric_execute(api_base, token, correlation_id, entity_id, sql, params)
        except Exception as exc:
            emit(
                "FAILED",
                f"{label} write failed: {exc}",
                correlation_id,
                stage=label,
            )
            return 6
        emit("STEP_COMPLETED", f"{label} write accepted", correlation_id, stage=label)

    emit(
        "NOT_EVIDENCED",
        "Pairings completed: Modhumoti flags enabled + Barclays escrow pairing created",
        correlation_id,
        mode="EXECUTE",
        modhumotiPairingId=MODH_PAIRING_ID,
        barclaysPairingId=BARC_PAIRING_ID,
        barclaysLinkId=BARC_LINK_ID,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

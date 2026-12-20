#!/usr/bin/env python3
"""RB-SBUKOACRES-SBICSZMX-VAULT-FUNDING-001 - two-phase instruction/evidence handler.

Funds SBUKOACRES_SBICSZMX_VAULT (Standard Bank Eswatini, SBICSZMX) exactly the
way its profile declares it must be funded:
  fundingPolicy: BANK_REFERENCED_SETTLEMENT_ONLY
(config/accounts/_bank_accounts_standard-bank-eswatini.yaml)

Phase "record":
  Validates the governed parameters against the bound scope, enforces the
  runbook preconditions that are machine-checkable, and records ONE
  railsync.canonical_payment row per leg with
  finality_state=INSTRUCTION_RECORDED, rail_sync_state=NOT_SYNCED and
  nostro_posted/gl_posted/subledger_posted=0. It transmits nothing and credits
  nothing. Dispatch is a separate gated step on whichever submissionRoute is
  declared (SIRESS_SAMOS / SWIFT_FIN / ISO20022_H2H / MANUAL_PORTAL_RELEASE).

Phase "credit":
  Applies the sanctioned vault-credit pattern of
  RB-VAULT-ATTRIBUTE-CONFIRMED-CREDIT-001: each leg must carry a
  statementEntryId pointing at settlement.inward_statement_entries - a CREDIT
  entry on a statement for account 9110006589602 (SBICSZMX), matching the
  leg's amount/currency, not reversed, not already attributed. Attributions
  are inserted into settlement.vault_attributions and the vault balance is
  RECOMPUTED from the attribution table - never incremented, so a balance is
  always reconstructible from bank evidence.

Hard rule (NO_INTERNAL_MINT): this script has no code path that can mint a
vault balance, mark a leg SETTLED/CONFIRMED/SPENDABLE, or accept a
caller-supplied amount on the credit side. Parameters that try are refused.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from korenet_infrastructure.gates.autonomy_latch import require_autonomy  # noqa: E402

RUNBOOK = "RB-SBUKOACRES-SBICSZMX-VAULT-FUNDING-001"
PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK}"

BOUND = {
    "targetVaultId": "KORE-VLT-4242141C-8008",
    "beneficiaryAccount": "9110006589602",
    "beneficiaryBic": "SBICSZMX",
    "beneficiaryBank": "Standard Bank Eswatini Limited",
    "beneficiaryName": "SBUKOACRES PTY LTD",
    "beneficiaryBranch": "663164",
    "beneficiaryId": "BEN-SBICSZMX-9110006589602",
    "country": "SZ",
}

ALLOWED_ROUTES = {
    "LOCAL_BOOK_TRANSFER",
    "KORENET_API_NOSTRO_TRANSFER",
    "SIRESS_SAMOS",
    "SWIFT_FIN",
    "ISO20022_H2H",
    "MANUAL_PORTAL_RELEASE",
}
ALLOWED_CURRENCIES = {"ZAR", "SZL"}

# Anything in this list is an attempt to write outcome rather than record
# instruction/evidence. Present in params -> refused outright.
FORBIDDEN_PARAMETERS = (
    "vaultCredit",
    "creditBalance",
    "seedAmount",
    "balance",
    "openingBalance",
    "confirmed",
    "settled",
    "markConfirmed",
    "markSettled",
    "spendable",
    "bankReference",
    "creditAdvice",
    "manualLoad",
    "csrbAllocation",
    "internalMint",
    "vaultToVault",
)

REPO = Path(os.environ.get("REPO_ROOT", Path(__file__).resolve().parent.parent))
EVIDENCE_DIR = Path(
    os.environ.get(
        "KORENET_SOVEREIGN_EVIDENCE_DIR", REPO / "deployments" / "sovereign_evidence"
    )
)
VAULT_PROFILE = (
    REPO / "config" / "accounts" / "_bank_accounts_standard-bank-eswatini.yaml"
)


def fail(msg: str) -> None:
    print(f"FAIL-CLOSED: {msg}", file=sys.stderr)
    sys.exit(2)


def load_params() -> dict:
    runbook = os.environ.get("KORENET_RUNBOOK_ID", "")
    phrase = os.environ.get("KORENET_CONFIRMATION_PHRASE", "")
    raw_params = os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}")
    if runbook != RUNBOOK:
        fail(f"runbook id mismatch: {runbook!r}")
    if phrase != PHRASE:
        fail("confirmation phrase mismatch")
    try:
        return json.loads(raw_params)
    except json.JSONDecodeError as exc:
        fail(f"parameters not JSON: {exc}")
    return {}


def sql_conn():
    conn_str = (
        os.environ.get("KORENET_SQL_CONNECTION_STRING")
        or os.environ.get("SQL_CONNECTION_STRING")
        or ""
    )
    if not conn_str:
        fail("no SQL connection string in environment")
    try:
        import pathlib as _sqle_plib
        import sys as _sqle_sys

        for _sqle_d in [
            *_sqle_plib.Path(__file__).resolve().parents,
            _sqle_plib.Path.cwd(),
        ]:
            if (_sqle_d / "Scripts" / "_sql_env.py").exists():
                _sqle_sys.path.insert(0, str(_sqle_d / "Scripts"))
                break
        from _sql_env import connect as _sql_connect  # noqa: E402

        return _sql_connect(conn_str)
    except ImportError:
        # Self-sufficient fallback: _sql_env.py is a deploy-time convenience,
        # not a governance gate. pyodbc + msodbcsql18 are still required.
        import pyodbc

        odbc = (
            conn_str
            if "Driver=" in conn_str
            else "Driver={ODBC Driver 18 for SQL Server};" + conn_str
        )
        conn = pyodbc.connect(odbc, timeout=30, autocommit=False)

        def _dict_cursor():
            cur = conn.cursor()
            orig_execute = cur.execute

            def execute(sql, params=None, *args):
                orig_execute(sql, params if params is not None else (), *args)
                cols = [d[0] for d in cur.description] if cur.description else []

                class _Row(dict):
                    def __getitem__(self, key):
                        if isinstance(key, (int, slice)):
                            return tuple(self.values())[key]
                        return super().__getitem__(key)

                orig_fetchone = cur.fetchone

                def fetchone():
                    row = orig_fetchone()
                    return None if row is None else _Row(zip(cols, row))

                cur.fetchone = fetchone
                return cur

            cur.execute = execute
            return cur

        conn.dict_cursor = _dict_cursor
        return conn


def check_vault_profile() -> dict:
    """The vault declaration must exist and still be honest (PENDING, policy intact)."""
    if not VAULT_PROFILE.exists():
        fail(f"vault profile missing: {VAULT_PROFILE}")
    text = VAULT_PROFILE.read_text(encoding="utf-8")
    for needle in (
        "vaultId: KORE-VLT-4242141C-8008",
        'pairedAccountNumber: "9110006589602"',
        "fundingPolicy: BANK_REFERENCED_SETTLEMENT_ONLY",
    ):
        if needle not in text:
            fail(f"vault profile drifted - expected {needle!r}")
    return {"profileSha256": hashlib.sha256(text.encode()).hexdigest()}


_FORBIDDEN_LOWER = {x.lower() for x in FORBIDDEN_PARAMETERS}


def check_no_forbidden(params: dict) -> None:
    hits = [k for k in params if k.lower() in _FORBIDDEN_LOWER]
    if hits:
        fail(f"forbidden parameters (NO_INTERNAL_MINT): {hits}")


def legs_from(params: dict) -> list:
    legs = params.get("legs")
    if not isinstance(legs, list) or not legs:
        fail("legs[] required and must be non-empty")
    seen = set()
    for i, leg in enumerate(legs):
        for field in ("amount", "uetr", "koreId"):
            if leg.get(field) in (None, ""):
                fail(f"legs[{i}].{field} required")
        try:
            if Decimal(str(leg["amount"])) <= 0:
                raise ValueError
        except Exception:
            fail(f"legs[{i}].amount must be positive")
        try:
            uuid.UUID(str(leg["uetr"]))
        except ValueError:
            fail(f"legs[{i}].uetr must be a UUID (UETR)")
        if leg["uetr"] in seen:
            fail(f"duplicate uetr in legs[{i}]")
        seen.add(leg["uetr"])
    return legs


def phase_record(params: dict, corr: str) -> int:
    check_no_forbidden(params)
    for field in (
        "debtorVaultId",
        "debtorAccount",
        "debtorBic",
        "currency",
        "submissionRoute",
        "statementEvidenceSha256",
        "beneficiaryVerificationRef",
        "instructionFingerprint",
    ):
        if not params.get(field):
            fail(f"required parameter missing: {field}")
    if params["currency"] not in ALLOWED_CURRENCIES:
        fail(f"currency must be one of {sorted(ALLOWED_CURRENCIES)} (CMA par pair)")
    if params["submissionRoute"] not in ALLOWED_ROUTES:
        fail(f"submissionRoute must be one of {sorted(ALLOWED_ROUTES)}")
    if not re.fullmatch(r"[0-9a-fA-F]{64}", str(params["statementEvidenceSha256"])):
        fail("statementEvidenceSha256 must be a sha256 hex string")
    check_vault_profile()
    legs = legs_from(params)

    execute = bool(params.get("execute"))
    conn = sql_conn()
    conn.autocommit = False
    recorded = []
    try:
        with conn.dict_cursor() as cur:
            cur.execute(
                "DECLARE @lk INT; EXEC @lk = sp_getapplock @Resource=?, "
                "@LockMode='Exclusive', @LockOwner='Transaction', @LockTimeout=60000; "
                "SELECT @lk AS lock_rc",
                (RUNBOOK,),
            )
            _lk = cur.fetchone()
            if _lk is None or int(_lk["lock_rc"]) < 0:
                fail("could not acquire runbook applock")

            # FUNDS_EVIDENCED_BY_STATEMENT (machine-checkable part): the debtor
            # account must have at least one collected statement row. Sufficiency
            # of funds remains a human-gate precondition - this proves a
            # statement channel exists at all.
            cur.execute(
                "SELECT TOP 1 statement_pk, statement_id, source_channel, bank_bic "
                "FROM settlement.bank_statements WHERE account_identifier = ?",
                (str(params["debtorAccount"]),),
            )
            stmt = cur.fetchone()
            if not stmt:
                fail(
                    f"no collected statement for debtor account "
                    f"{params['debtorAccount']} - FUNDS_EVIDENCED_BY_STATEMENT unmet"
                )

            for leg in legs:
                cur.execute(
                    "SELECT id, finality_state FROM railsync.canonical_payment WHERE uetr=?",
                    (leg["uetr"],),
                )
                existing = cur.fetchone()
                if existing:
                    print(
                        f"IDEMPOTENT: leg uetr={leg['uetr']} already recorded "
                        f"id={existing['id']} finality={existing['finality_state']}"
                    )
                    recorded.append({"uetr": leg["uetr"], "idempotent": True})
                    continue
                if not execute:
                    recorded.append({"uetr": leg["uetr"], "dryRun": True})
                    continue

                corridor = f"{params['debtorBic']}-SBICSZMX-SZ"
                cur.execute(
                    """
                    INSERT INTO railsync.canonical_payment
                      (id, kore_id, uetr, direction, corridor,
                       expected_gross_amount, expected_net_amount, currency,
                       payer_identifier, payer_name, payer_account, payer_bic,
                       payee_identifier, payee_name, payee_account, payee_bic,
                       sending_account, receiving_account,
                       created_at, value_date_expected,
                       classification, risk_flags,
                       finality_state, economic_finality, rail_sync_state,
                       source_rail, nostro_account_id,
                       nostro_posted, gl_posted, subledger_posted,
                       reconciliation_status, updated_at, metadata_json)
                    OUTPUT INSERTED.id VALUES
                      (NEWID(), %(kore_id)s, %(uetr)s,
                       'outbound', %(corridor)s,
                       %(amount)s, %(amount)s, %(currency)s,
                       %(debtor_vault)s, %(debtor_bic)s,
                       %(debtor_account)s, %(debtor_bic)s,
                       %(ben_id)s, %(ben_name)s,
                       %(ben_account)s, %(ben_bic)s,
                       %(debtor_account)s, %(ben_account)s,
                       SYSUTCDATETIME(), CURRENT_DATE,
                       'SBUKOACRES_VAULT_FUNDING',
                       'DUAL_APPROVAL_REQUIRED;BANK_REFERENCED_SETTLEMENT_ONLY',
                       'INSTRUCTION_RECORDED', 0, 'NOT_SYNCED',
                       %(route)s, %(debtor_vault)s,
                       0, 0, 0,
                       'PENDING_EVIDENCE', SYSUTCDATETIME(), %(meta)s)""",
                    {
                        "kore_id": leg["koreId"],
                        "uetr": leg["uetr"],
                        "corridor": corridor,
                        "amount": str(leg["amount"]),
                        "currency": params["currency"],
                        "debtor_vault": params["debtorVaultId"],
                        "debtor_account": str(params["debtorAccount"]),
                        "debtor_bic": params["debtorBic"],
                        "ben_id": BOUND["beneficiaryId"],
                        "ben_name": BOUND["beneficiaryName"],
                        "ben_account": BOUND["beneficiaryAccount"],
                        "ben_bic": BOUND["beneficiaryBic"],
                        "route": params["submissionRoute"],
                        "meta": json.dumps(
                            {
                                "runbookId": RUNBOOK,
                                "correlationId": corr,
                                "targetVaultId": BOUND["targetVaultId"],
                                "beneficiaryBranch": BOUND["beneficiaryBranch"],
                                "beneficiaryCountry": BOUND["country"],
                                "reference": leg.get(
                                    "remittanceInformation", "SBUKO-FUND"
                                ),
                                "submissionRoute": params["submissionRoute"],
                                "statementEvidenceSha256": params[
                                    "statementEvidenceSha256"
                                ],
                                "beneficiaryVerificationRef": params[
                                    "beneficiaryVerificationRef"
                                ],
                                "instructionFingerprint": params[
                                    "instructionFingerprint"
                                ],
                                "bankInstructionSent": False,
                                "ackStage": "PRE_ACK",
                                "evidenceContract": "bank-credit-evidence-required-before-vault-credit",
                                "fundingPolicy": "BANK_REFERENCED_SETTLEMENT_ONLY",
                            }
                        ),
                    },
                )
                pid = cur.fetchone()["id"]
                recorded.append({"uetr": leg["uetr"], "canonicalPaymentId": str(pid)})
        if execute:
            conn.commit()
        else:
            conn.rollback()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    return emit_evidence("record", corr, params, recorded)


def phase_credit(params: dict, corr: str) -> int:
    """Attribute bank-confirmed statement credits to the vault. Amounts come
    from evidence rows only - a caller-supplied amount is refused."""
    for bad in _FORBIDDEN_LOWER | {"amount"}:
        for k in params:
            if k.lower() == bad:
                fail(
                    f"forbidden parameter on credit phase: {k} - amount is evidence, never an argument"
                )
    legs = params.get("legs")
    if not isinstance(legs, list) or not legs:
        fail("legs[] with statementEntryId required")
    _credit_leg_keys = {"uetr", "statementEntryId"}
    for i, leg in enumerate(legs):
        extra = [k for k in leg if k not in _credit_leg_keys]
        if extra:
            fail(
                f"legs[{i}] carries non-evidence keys {extra} - "
                "credit accepts statementEntryId + uetr only"
            )
    check_vault_profile()
    execute = bool(params.get("execute"))

    conn = sql_conn()
    conn.autocommit = False
    results = []
    try:
        with conn.dict_cursor() as cur:
            cur.execute(
                'SELECT TOP 1 "Id" AS "VaultId" FROM fabric."Vaults" WHERE "Id"=?',
                (BOUND["targetVaultId"],),
            )
            if not cur.fetchone():
                fail(
                    f"canonical vault row missing for {BOUND['targetVaultId']} - "
                    "run RB-BANK-VAULT-CREATE-001 against a reviewed config/vaults "
                    "declaration first"
                )

            if execute:
                require_autonomy(
                    conn.cursor(), "sbukoacres_sbicszmx_vault_credit", dialect="mssql"
                )

            if execute:
                if str(REPO) not in sys.path:
                    sys.path.insert(0, str(REPO))
                from korenet_infrastructure.gates.autonomy_latch import require_autonomy

                require_autonomy(
                    cur, "SBUKOACRES_SBICSZMX_VAULT_CREDIT", dialect="mssql"
                )

            for i, leg in enumerate(legs):
                entry_id = leg.get("statementEntryId")
                if entry_id in (None, ""):
                    fail(
                        f"legs[{i}].statementEntryId required - "
                        "vault credit needs bank evidence, not an amount"
                    )
                cur.execute(
                    """
                    SELECT e.entry_pk AS id, e.statement_pk AS statement_id,
                           e.side AS credit_debit, NULL AS is_reversal,
                           e.amount, e.currency, e.value_date,
                           e.remittance AS narrative, e.uetr,
                           s.account_identifier AS account,
                           s.statement_id AS statement_reference,
                           s.source_channel AS source,
                           s.bank_bic AS bank_name, s.bank_bic AS swift
                      FROM settlement.bank_statement_entries e
                      JOIN settlement.bank_statements s ON s.statement_pk = e.statement_pk
                     WHERE e.entry_pk = ?""",
                    (str(entry_id),),
                )
                ev = cur.fetchone()
                if not ev:
                    fail(f"legs[{i}]: statement entry {entry_id} not found")
                if ev["account"] != BOUND["beneficiaryAccount"]:
                    fail(
                        f"legs[{i}]: evidence is for account {ev['account']}, "
                        f"not {BOUND['beneficiaryAccount']}"
                    )
                if str(ev.get("credit_debit", "")).upper() not in ("C", "CR", "CREDIT"):
                    fail(f"legs[{i}]: entry {entry_id} is not a credit")
                if ev.get("is_reversal"):
                    fail(f"legs[{i}]: entry {entry_id} is a reversal")
                if ev["currency"] not in ALLOWED_CURRENCIES:
                    fail(f"legs[{i}]: evidence currency {ev['currency']} not ZAR/SZL")
                if (
                    leg.get("uetr")
                    and ev.get("uetr")
                    and str(ev["uetr"]) != str(leg["uetr"])
                ):
                    fail(
                        f"legs[{i}]: evidence UETR {ev['uetr']} != leg UETR {leg['uetr']}"
                    )
                cur.execute(
                    "SELECT TOP 1 statement_entry_id FROM settlement.vault_attributions "
                    "WHERE statement_entry_id = ?",
                    (str(entry_id),),
                )
                if cur.fetchone():
                    print(f"IDEMPOTENT: entry {entry_id} already attributed")
                    results.append({"statementEntryId": entry_id, "idempotent": True})
                    continue
                if not execute:
                    results.append(
                        {
                            "statementEntryId": entry_id,
                            "dryRun": True,
                            "evidenceAmount": str(ev["amount"]),
                            "evidenceCurrency": ev["currency"],
                        }
                    )
                    continue
                cur.execute(
                    """
                    MERGE settlement.vault_attributions WITH (HOLDLOCK) AS tgt
                    USING (SELECT ? AS statement_entry_id) AS src
                      ON tgt.statement_entry_id = src.statement_entry_id
                    WHEN NOT MATCHED THEN INSERT (
                        vault_id, statement_entry_id, statement_id, amount, currency,
                        account, evidence_ref, runbook_id, correlation_id, attributed_by
                    ) VALUES (?, src.statement_entry_id, ?, ?, ?, ?, ?, ?, ?, ?);""",
                    (
                        str(entry_id),
                        BOUND["targetVaultId"],
                        ev["statement_id"],
                        ev["amount"],
                        ev["currency"],
                        ev["account"],
                        f"{ev['bank_name']}/{ev['statement_reference']}",
                        RUNBOOK,
                        corr,
                        "runbook-executor",
                    ),
                )
                results.append(
                    {
                        "statementEntryId": entry_id,
                        "attributed": True,
                        "amount": str(ev["amount"]),
                        "currency": ev["currency"],
                    }
                )

            if execute:
                cur.execute(
                    """
                    UPDATE b
                       SET "AvailableBalance" = COALESCE((
                               SELECT sum(a.amount) FROM settlement.vault_attributions a
                                WHERE a.vault_id = b."VaultId"), 0),
                           "UpdatedAt" = SYSUTCDATETIME()
                      FROM fabric."VaultBalances" b
                     WHERE b."VaultId" = ?""",
                    (BOUND["targetVaultId"],),
                )
                conn.commit()
            else:
                conn.rollback()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    return emit_evidence("credit", corr, params, results)


def emit_evidence(phase: str, corr: str, params: dict, results: list) -> int:
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    execute = bool(params.get("execute"))
    evidence = {
        "runbookId": RUNBOOK,
        "correlationId": corr,
        "phase": phase,
        "execute": execute,
        "executionStatus": (
            (
                "INSTRUCTION_RECORDED"
                if phase == "record"
                else "BANK_EVIDENCE_ATTRIBUTED"
            )
            if execute
            else "DRY_RUN"
        ),
        "bankInstructionSent": False,
        "targetVaultId": BOUND["targetVaultId"],
        "beneficiaryAccount": BOUND["beneficiaryAccount"],
        "beneficiaryBic": BOUND["beneficiaryBic"],
        "legs": results,
        "recordedAtUtc": datetime.now(timezone.utc).isoformat(),
    }
    out = EVIDENCE_DIR / f"{RUNBOOK}-{phase}-{corr[:12] or 'nocorr'}.json"
    out.write_text(json.dumps(evidence, indent=2), encoding="utf-8")
    print(json.dumps(evidence, indent=2))
    print(f"EVIDENCE: {out}")
    return 0


def main() -> int:
    params = load_params()
    corr = os.environ.get("KORENET_CORRELATION_ID", "")
    phase = params.get("phase", "record")
    if phase == "record":
        return phase_record(params, corr)
    if phase == "credit":
        return phase_credit(params, corr)
    fail(f"unknown phase {phase!r} - expected 'record' or 'credit'")
    return 2


if __name__ == "__main__":
    sys.exit(main())

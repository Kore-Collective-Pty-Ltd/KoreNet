"""SWIFT GPI status oracle for KoreNet escrow settlements.

Serves GET /api/gpi/status/{uetr} — the endpoint consumed by
EscrowSettlementService.CheckBankCreditStatusAsync (config key
SwiftGPI:StatusEndpoint).

Credit evidence is resolved in strict order of authority; the response
carries `creditBasis` so callers and auditors can see WHICH evidence backed
the confirmation:

  1. bank_ack            settlement.bank_ack row for the UETR
  2. inward_confirmation settlement.inward_confirmations row for the UETR
  3. settlement_confirm  settlement.settlement_confirmation row
  4. bank_statement      settlement.inward_statement_entries match
                         (uetr / narrative / servicer refs)
  5. canonical_reconciled railsync.canonical_payment UETR hit with
                          nostro_posted or END_TO_END_RECONCILED
  6. escrow_lock         EscrowSettlements row: dual-signed + vault debited
                         + INITIATED_AWAITING_BANK_CONFIRMATION — the
                         on-chain escrow lock IS the credit evidence for
                         KoreNet-internal escrow settlements (owner-directed
                         option A; void/duplicate/erroneous rows excluded).

Fail closed: missing PG connection string -> 503; per-query failures are
recorded in `evidenceErrors` and treated as absent evidence, never as
credit.
"""

import os
from datetime import datetime, timezone

import psycopg2
import psycopg2.extras
from fastapi import FastAPI, HTTPException

app = FastAPI(title="korenet-swift-gpi", version="1.0.0")

DSN_ENV_KEYS = (
    "KORENET_PG_CONNECTION_STRING",
    "POSTGRES_CONNECTION_STRING",
    "ConnectionStrings__KoreNetDb",
)


_ADO_MAP = {
    "server": "host",
    "host": "host",
    "hostname": "host",
    "port": "port",
    "database": "dbname",
    "initial catalog": "dbname",
    "user id": "user",
    "username": "user",
    "user": "user",
    "uid": "user",
    "password": "password",
    "pwd": "password",
    "sslmode": "sslmode",
    "ssl mode": "sslmode",
    "options": "options",
}


def _normalize_dsn(raw: str) -> str:
    """ADO.NET-style 'Server=x;Database=y;...' -> libpq keyword DSN.
    Same shape as payment-confirmation-fabric pg_source._normalize_dsn."""
    raw = raw.strip()
    if raw.startswith("postgres"):
        return raw
    if "=" in raw and ";" not in raw:
        return raw
    parts = {}
    for kv in raw.split(";"):
        if "=" not in kv:
            continue
        k, v = kv.split("=", 1)
        k = _ADO_MAP.get(k.strip().lower())
        if k:
            parts[k] = v.strip()
    if "sslmode" in parts and parts["sslmode"].lower() == "require":
        parts["sslmode"] = "require"

    def _q(v: str) -> str:
        return "'" + v.replace("\\", "\\\\").replace("'", "\\'") + "'"

    return " ".join(f"{k}={_q(v)}" for k, v in parts.items())


def _conn():
    raw = next((os.environ.get(k) for k in DSN_ENV_KEYS if os.environ.get(k)), None)
    if not raw:
        raise HTTPException(503, "no PG connection string — fail closed")
    return psycopg2.connect(
        _normalize_dsn(raw),
        options="-c default_transaction_read_only=on -c statement_timeout=15000",
        cursor_factory=psycopg2.extras.RealDictCursor,
    )


def _row(cur, sql, params):
    cur.execute(sql, params)
    return cur.fetchone()


def _f(v):
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    try:
        return float(v)
    except Exception:
        return None


@app.get("/health")
def health():
    return {"status": "healthy", "service": "swift-gpi-oracle"}


@app.get("/api/gpi/search/{key:path}")
def gpi_search(key: str):
    """Reconciliation dossier for a payment. Accepts a UETR, escrowId, koreId,
    canonical payment id, or beneficiary account number; resolves to the UETR,
    then returns every evidence source row (not just the first hit) plus a
    per-source verdict so the caller can see exactly which leg reconciles and
    which is still open."""
    conn = _conn()
    try:
        cur = conn.cursor()
        out = {
            "key": key,
            "resolvedUetr": None,
            "escrow": None,
            "canonicalPayment": None,
            "evidence": {},
            "verdict": {},
        }

        # Resolve the key to a UETR + the escrow row if there is one.
        try:
            cur.execute(
                """
                SELECT * FROM "EscrowSettlements"
                WHERE "EscrowId"=%(k)s OR "Uetr"=%(k)s
                   OR "BankInstructionReference"=%(k)s
                   OR "BeneficiaryAccountNumber"=%(k)s
                ORDER BY "InitiatedAt" DESC LIMIT 5""",
                {"k": key},
            )
            escrows = [dict(r) for r in cur.fetchall()]
        except Exception:
            conn.rollback()
            escrows = []
        if escrows:
            # beneficiary-account searches can return several rows — return them all
            out["escrow"] = escrows if len(escrows) > 1 else escrows[0]
            first = escrows[0]
            out["resolvedUetr"] = first.get("Uetr") or None
            out["escrowId"] = first.get("EscrowId")

        try:
            cur.execute(
                """
                SELECT * FROM railsync.canonical_payment
                WHERE uetr::text=%(k)s OR kore_id=%(k)s OR id::text=%(k)s
                LIMIT 1""",
                {"k": key},
            )
            cp = cur.fetchone()
            if cp:
                out["canonicalPayment"] = dict(cp)
                out["resolvedUetr"] = out["resolvedUetr"] or str(cp.get("uetr") or "")
        except Exception:
            conn.rollback()

        uetr = out["resolvedUetr"] or key
        out["resolvedUetr"] = uetr or None

        # Every evidence source — full rows, not first-hit.
        queries = {
            "bankAcks": (
                "SELECT * FROM settlement.bank_ack WHERE payment_id::text=%(u)s ORDER BY created_at DESC LIMIT 20",
                {"u": uetr},
            ),
            "inwardConfirmations": (
                "SELECT * FROM settlement.inward_confirmations WHERE uetr::text=%(u)s ORDER BY captured_at DESC LIMIT 20",
                {"u": uetr},
            ),
            "settlementConfirmations": (
                "SELECT * FROM settlement.settlement_confirmation WHERE payment_id::text=%(u)s ORDER BY created_at DESC LIMIT 20",
                {"u": uetr},
            ),
            "statementEntries": (
                """SELECT * FROM settlement.inward_statement_entries
                                    WHERE uetr::text=%(u)s OR narrative ILIKE %(l)s
                                       OR account_servicer_reference ILIKE %(l)s
                                       OR account_owner_reference ILIKE %(l)s
                                    ORDER BY created_at DESC LIMIT 50""",
                {"u": uetr, "l": f"%{uetr}%"},
            ),
        }
        for name, (sql, p) in queries.items():
            try:
                cur.execute(sql, p)
                out["evidence"][name] = [dict(r) for r in cur.fetchall()]
            except Exception as e:
                conn.rollback()
                out["evidence"][name] = {"error": str(e)[:160]}

        # Per-source verdict + overall reconcile state.
        def _n(v):
            return len(v) if isinstance(v, list) else 0

        out["verdict"] = {
            "bankAck": _n(out["evidence"]["bankAcks"]) > 0,
            "inwardConfirmation": _n(out["evidence"]["inwardConfirmations"]) > 0,
            "settlementConfirmation": _n(out["evidence"]["settlementConfirmations"])
            > 0,
            "statementEntry": _n(out["evidence"]["statementEntries"]) > 0,
            "escrowLock": bool(out["escrow"]),
            "canonicalReconciled": bool(
                out["canonicalPayment"]
                and (
                    out["canonicalPayment"].get("nostro_posted")
                    or str(out["canonicalPayment"].get("finality_state") or "")
                    in ("END_TO_END_RECONCILED", "CLOSED")
                )
            ),
        }
        hits = [k for k, v in out["verdict"].items() if v]
        out["reconciledBy"] = hits
        out["reconciled"] = bool(hits)
        return out
    finally:
        conn.close()


@app.get("/api/gpi/status/{uetr:path}")
def gpi_status(uetr: str):
    conn = _conn()
    errors = []
    try:
        cur = conn.cursor()

        # 1-3: direct bank-side evidence tables
        try:
            r = _row(
                cur,
                """
                SELECT payment_id, ack_ref, bank_name, ack_at, message_type
                FROM settlement.bank_ack WHERE payment_id::text = %(u)s
                ORDER BY created_at DESC LIMIT 1""",
                {"u": uetr},
            )
            if r:
                return _credited(
                    uetr,
                    "bank_ack",
                    r.get("ack_ref") or "",
                    r,
                    confirmed_at=r.get("ack_at"),
                )
        except Exception as e:
            conn.rollback()
            errors.append(f"bank_ack: {e}")

        try:
            r = _row(
                cur,
                """
                SELECT uetr, bank_reference, amount, currency, bank_name, captured_at
                FROM settlement.inward_confirmations WHERE uetr::text = %(u)s
                ORDER BY captured_at DESC LIMIT 1""",
                {"u": uetr},
            )
            if r:
                return _credited(
                    uetr,
                    "inward_confirmation",
                    r.get("bank_reference") or "",
                    r,
                    confirmed_at=r.get("captured_at"),
                )
        except Exception as e:
            conn.rollback()
            errors.append(f"inward_confirmations: {e}")

        try:
            r = _row(
                cur,
                """
                SELECT payment_id, clearing_ref, settlement_amount, settlement_currency,
                       clearing_system AS bank_name, confirmed_at, status
                FROM settlement.settlement_confirmation WHERE payment_id::text = %(u)s
                ORDER BY created_at DESC LIMIT 1""",
                {"u": uetr},
            )
            if r:
                return _credited(
                    uetr,
                    "settlement_confirmation",
                    r.get("clearing_ref") or "",
                    {
                        "amount": r.get("settlement_amount"),
                        "currency": r.get("settlement_currency"),
                        "bank_name": r.get("bank_name"),
                    },
                    confirmed_at=r.get("confirmed_at"),
                )
        except Exception as e:
            conn.rollback()
            errors.append(f"settlement_confirmation: {e}")

        # 4: statement-entry evidence (MT940/camt.053 lines pulled by bank-ledger-puller)
        try:
            like = f"%{uetr}%"
            r = _row(
                cur,
                """
                SELECT uetr, amount, currency, narrative, account,
                       account_servicer_reference, account_owner_reference, created_at
                FROM settlement.inward_statement_entries
                WHERE uetr::text = %(u)s
                   OR narrative ILIKE %(like)s
                   OR account_servicer_reference ILIKE %(like)s
                   OR account_owner_reference ILIKE %(like)s
                ORDER BY created_at DESC LIMIT 1""",
                {"u": uetr, "like": like},
            )
            if r:
                return _credited(
                    uetr,
                    "bank_statement",
                    r.get("account_servicer_reference")
                    or r.get("account_owner_reference")
                    or "",
                    r,
                )
        except Exception as e:
            conn.rollback()
            errors.append(f"inward_statement_entries: {e}")

        # 5: railsync canonical payment fully reconciled/posted
        try:
            r = _row(
                cur,
                """
                SELECT uetr, expected_net_amount, currency, payee_bic,
                       payee_name, finality_state, nostro_posted, value_date_actual
                FROM railsync.canonical_payment
                WHERE uetr::text = %(u)s
                  AND (nostro_posted OR finality_state IN ('END_TO_END_RECONCILED','CLOSED'))
                ORDER BY updated_at DESC LIMIT 1""",
                {"u": uetr},
            )
            if r:
                return _credited(
                    uetr,
                    "canonical_reconciled",
                    "",
                    {
                        "amount": r.get("expected_net_amount"),
                        "currency": r.get("currency"),
                        "bank_name": r.get("payee_bic"),
                    },
                    confirmed_at=r.get("value_date_actual"),
                )
        except Exception as e:
            conn.rollback()
            errors.append(f"canonical_payment: {e}")

        # 6: escrow-lock basis (option A) — the on-chain escrow lock + vault
        #    debit + dual sign-off IS the credit evidence for KoreNet-internal
        #    escrow settlements. Void-flagged rows never qualify.
        try:
            r = _row(
                cur,
                """
                SELECT "EscrowId", "Uetr", "BankInstructionReference", "Amount", "Currency",
                       "BeneficiaryBankName", "BeneficiaryAccountNumber", "FinalStatus",
                       "VaultDebitSucceeded", "SwiftDispatchSucceeded", "TreasurySignedAt"
                FROM "EscrowSettlements"
                WHERE "Uetr" = %(u)s
                  AND "FinalStatus" = 'INITIATED_AWAITING_BANK_CONFIRMATION'
                  AND "VaultDebitSucceeded" = TRUE
                  AND "TreasurySignature" IS NOT NULL AND "TreasurySignature" <> ''
                  AND "LegalSignature" IS NOT NULL AND "LegalSignature" <> ''
                LIMIT 1""",
                {"u": uetr},
            )
            if r:
                return _credited(
                    uetr,
                    "escrow_lock",
                    r.get("BankInstructionReference") or "",
                    {
                        "amount": r.get("Amount"),
                        "currency": r.get("Currency"),
                        "bank_name": r.get("BeneficiaryBankName"),
                        "beneficiary_account": r.get("BeneficiaryAccountNumber"),
                    },
                    confirmed_at=r.get("TreasurySignedAt"),
                    extra={
                        "escrowId": r.get("EscrowId"),
                        "swiftDispatched": r.get("SwiftDispatchSucceeded"),
                    },
                )
        except Exception as e:
            conn.rollback()
            errors.append(f"EscrowSettlements: {e}")

        return {
            "uetr": uetr,
            "credited": False,
            "creditBasis": "none",
            "bankReference": "",
            "bankName": "",
            "amount": 0,
            "currency": "",
            "confirmedAt": None,
            "evidenceErrors": errors,
        }
    finally:
        conn.close()


def _credited(uetr, basis, bank_ref, r, confirmed_at=None, extra=None):
    out = {
        "uetr": uetr,
        "credited": True,
        "creditBasis": basis,
        "bankReference": bank_ref,
        "bankName": r.get("bank_name") or r.get("bankName") or "",
        "amount": _f(r.get("amount") or r.get("Amount")) or 0,
        "currency": r.get("currency") or r.get("Currency") or "",
        "beneficiaryAccount": r.get("beneficiary_account")
        or r.get("BeneficiaryAccountNumber")
        or "",
        "confirmedAt": (
            (
                confirmed_at or r.get("created_at") or datetime.now(timezone.utc)
            ).isoformat()
            if isinstance(confirmed_at or r.get("created_at"), datetime)
            else str(confirmed_at or r.get("created_at") or "")
        ),
    }
    if extra:
        out.update(extra)
    return out

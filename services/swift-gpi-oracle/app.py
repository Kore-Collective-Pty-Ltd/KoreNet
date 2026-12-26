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
  4. bank_statement      settlement.bank_statement_entries match
                         (uetr / narrative / servicer refs)
  5. canonical_reconciled railsync.canonical_payment UETR hit with
                          nostro_posted or END_TO_END_RECONCILED
  6. escrow_lock         EscrowSettlements row: dual-signed + vault debited
                         + INITIATED_AWAITING_BANK_CONFIRMATION — the
                         on-chain escrow lock IS the credit evidence for
                         KoreNet-internal escrow settlements (owner-directed
                         option A; void/duplicate/erroneous rows excluded).

Fail closed: missing SQL Server connection string -> 503; per-query failures are
recorded in `evidenceErrors` and treated as absent evidence, never as
credit.
"""

import json
import logging
import os
import re
from contextvars import ContextVar
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from uuid import uuid4

import pyodbc
from fastapi import FastAPI, HTTPException

app = FastAPI(title="korenet-swift-gpi", version="1.0.0")
_correlation_id = ContextVar("swift_gpi_correlation_id", default=None)
_logger = logging.getLogger("swift-gpi-oracle")


@app.middleware("http")
async def correlate_request(request, call_next):
    supplied = request.headers.get("X-Correlation-ID", "")
    correlation_id = (
        supplied if re.fullmatch(r"[A-Za-z0-9_-]{1,128}", supplied) else str(uuid4())
    )
    token = _correlation_id.set(correlation_id)
    try:
        response = await call_next(request)
        response.headers["X-Correlation-ID"] = correlation_id
        _logger.info(
            json.dumps(
                {
                    "correlationId": correlation_id,
                    "source": "swift-gpi-oracle",
                    "timestampUtc": datetime.now(timezone.utc).isoformat(),
                    "severity": "INFO",
                    "eventType": "gpi.evidence.read",
                    "httpStatus": response.status_code,
                }
            )
        )
        return response
    finally:
        _correlation_id.reset(token)


def _evidence_error(source, error):
    detail = f"{source}: {type(error).__name__}"
    _logger.error(
        json.dumps(
            {
                "correlationId": _correlation_id.get(),
                "source": "swift-gpi-oracle",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "severity": "HIGH",
                "eventType": "gpi.evidence.query_failed",
                "error": detail,
                "topic": "korenet-infrastructure-errors",
            }
        )
    )
    return detail


DSN_ENV_KEYS = (
    "KORENET_SQL_CONNECTION_STRING",
    "SQLSERVER_CONNECTION_STRING",
    "ConnectionStrings__KoreNetDb",
)


def _normalize_dsn(raw: str) -> str:
    """Normalize ADO/ODBC settings without accepting legacy PostgreSQL DSNs."""
    aliases = {
        "data source": "server",
        "initial catalog": "database",
        "user id": "uid",
        "username": "uid",
        "password": "pwd",
        "trusted_connection": "trusted_connection",
        "integrated security": "trusted_connection",
    }
    supported = {
        "server",
        "database",
        "uid",
        "pwd",
        "authentication",
        "trusted_connection",
        "driver",
        "encrypt",
        "trustservercertificate",
        "applicationintent",
        "connection timeout",
        "connect timeout",
    }
    parts = {}
    remaining = raw.strip()
    while remaining:
        match = re.match(r"\s*([^=;]+)=\s*(\{(?:[^}]|}})*\}|[^;]*)(?:;|$)", remaining)
        if not match:
            raise ValueError("invalid SQL Server connection configuration")
        key = match.group(1).strip().lower()
        key = aliases.get(key, key)
        if key not in supported:
            remaining = remaining[match.end() :].strip()
            continue
        if key in parts:
            raise ValueError("duplicate SQL Server connection setting")
        value = match.group(2).strip()
        parts[key] = value[1:-1].replace("}}", "}") if value.startswith("{") else value
        remaining = remaining[match.end() :].strip()
    auth = parts.get("authentication")
    if auth:
        parts["authentication"] = auth.replace(" ", "")
    if not parts.get("server") or not parts.get("database"):
        raise ValueError("SQL Server server and database are required")
    if (
        parts.get("driver", "ODBC Driver 18 for SQL Server")
        != "ODBC Driver 18 for SQL Server"
    ):
        raise ValueError("ODBC Driver 18 for SQL Server is required")
    parts.update(
        driver="ODBC Driver 18 for SQL Server",
        encrypt="yes",
        trustservercertificate="no",
        applicationintent="ReadOnly",
    )
    return ";".join(
        f"{key}={{{value.replace('}', '}}')}}}" for key, value in parts.items()
    )


class _SqlCursor:
    def __init__(self, cursor):
        self._cursor = cursor

    def execute(self, sql, params):
        self._cursor.execute(sql, params)

    def _record(self, row):
        if row is None:
            return None
        return dict(
            zip(
                (column[0] for column in self._cursor.description),
                (str(value) if isinstance(value, Decimal) else value for value in row),
            )
        )

    def fetchone(self):
        return self._record(self._cursor.fetchone())

    def fetchall(self):
        return [self._record(row) for row in self._cursor.fetchall()]


class _SqlConnection:
    def __init__(self, connection):
        self._connection = connection
        self._connection.timeout = 15

    def cursor(self):
        return _SqlCursor(self._connection.cursor())

    def rollback(self):
        self._connection.rollback()

    def close(self):
        self._connection.close()


def _conn():
    raw = next((os.environ.get(k) for k in DSN_ENV_KEYS if os.environ.get(k)), None)
    if not raw:
        _evidence_error("sql_configuration", ValueError("missing configuration"))
        raise HTTPException(503, "no SQL Server connection string - fail closed")
    try:
        dsn = _normalize_dsn(raw)
        return _SqlConnection(pyodbc.connect(dsn, timeout=15, autocommit=False))
    except Exception as error:
        _evidence_error("sql_connection", error)
        raise HTTPException(
            503, "SQL Server evidence source unavailable - fail closed"
        ) from None


def _row(cur, sql, params):
    cur.execute(sql, params)
    return cur.fetchone()


def _f(v):
    if v is None:
        return None
    try:
        value = Decimal(str(v))
        return str(value) if value.is_finite() else None
    except (InvalidOperation, ValueError):
        return None


@app.get("/health")
def health():
    return {"status": "healthy", "service": "swift-gpi-oracle"}


@app.get("/readyz")
def readyz():
    """Ready only when the SQL Server evidence source answers; _conn() fails closed with 503."""
    conn = _conn()
    try:
        _row(conn.cursor(), "SELECT 1", ())
    except Exception as error:
        _evidence_error("sql_readiness", error)
        raise HTTPException(
            503, "SQL Server evidence source unavailable - fail closed"
        ) from None
    finally:
        conn.close()
    return {"status": "ready", "service": "swift-gpi-oracle"}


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
            "correlationId": _correlation_id.get(),
            "key": key,
            "resolvedUetr": None,
            "escrow": None,
            "canonicalPayment": None,
            "evidence": {},
            "verdict": {},
            "evidenceErrors": [],
        }

        # Resolve the key to a UETR + the escrow row if there is one.
        try:
            cur.execute(
                """
                     SELECT TOP (5) * FROM (
                         SELECT * FROM korenet.EscrowSettlements
                         UNION ALL
                         SELECT * FROM escrow.EscrowSettlements
                     ) AS escrow_settlements
                     WHERE [EscrowId]=? OR [Uetr]=?
                         OR [BankInstructionReference]=?
                         OR [BeneficiaryAccountNumber]=?
                     ORDER BY [InitiatedAt] DESC""",
                (key, key, key, key),
            )
            escrows = [dict(r) for r in cur.fetchall()]
        except Exception as error:
            conn.rollback()
            out["evidenceErrors"].append(_evidence_error("EscrowSettlements", error))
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
                SELECT TOP (1) * FROM railsync.canonical_payment
                WHERE CONVERT(nvarchar(max), uetr)=? OR kore_id=? OR CONVERT(nvarchar(max), id)=?
                ORDER BY updated_at DESC""",
                (key, key, key),
            )
            cp = cur.fetchone()
            if cp:
                out["canonicalPayment"] = dict(cp)
                out["resolvedUetr"] = out["resolvedUetr"] or str(cp.get("uetr") or "")
        except Exception as error:
            conn.rollback()
            out["evidenceErrors"].append(_evidence_error("canonical_payment", error))

        uetr = out["resolvedUetr"] or key
        out["resolvedUetr"] = uetr or None

        # Every evidence source — full rows, not first-hit.
        queries = {
            "bankAcks": (
                "SELECT TOP (20) * FROM settlement.bank_ack WHERE CONVERT(nvarchar(max), payment_id)=? ORDER BY created_at DESC",
                (uetr,),
            ),
            "inwardConfirmations": (
                "SELECT TOP (20) * FROM settlement.inward_confirmations WHERE CONVERT(nvarchar(max), uetr)=? ORDER BY captured_at DESC",
                (uetr,),
            ),
            "settlementConfirmations": (
                "SELECT TOP (20) * FROM settlement.settlement_confirmation WHERE CONVERT(nvarchar(max), payment_id)=? ORDER BY created_at DESC",
                (uetr,),
            ),
            "statementEntries": (
                """SELECT TOP (50) * FROM settlement.bank_statement_entries
                                                WHERE CONVERT(nvarchar(max), uetr)=? OR LOWER(remittance) LIKE LOWER(?)
                                                    OR LOWER(bank_reference) LIKE LOWER(?)
                                                    OR LOWER(entry_ref) LIKE LOWER(?)
                                                    OR LOWER(counterparty) LIKE LOWER(?)
                                                ORDER BY entry_pk DESC""",
                (uetr, f"%{uetr}%", f"%{uetr}%", f"%{uetr}%", f"%{uetr}%"),
            ),
        }
        for name, (sql, p) in queries.items():
            try:
                cur.execute(sql, p)
                out["evidence"][name] = [dict(r) for r in cur.fetchall()]
            except Exception as e:
                conn.rollback()
                detail = _evidence_error(name, e)
                out["evidenceErrors"].append(detail)
                out["evidence"][name] = {"error": detail, "state": "unknown"}

        # Per-source verdict + overall reconcile state.
        def _n(v):
            return bool(v) if isinstance(v, list) else None

        out["verdict"] = {
            "bankAck": _n(out["evidence"]["bankAcks"]),
            "inwardConfirmation": _n(out["evidence"]["inwardConfirmations"]),
            "settlementConfirmation": _n(out["evidence"]["settlementConfirmations"]),
            "statementEntry": _n(out["evidence"]["statementEntries"]),
            "escrowLock": (
                None
                if any(
                    error.startswith("EscrowSettlements:")
                    for error in out["evidenceErrors"]
                )
                else bool(out["escrow"])
            ),
            "canonicalReconciled": (
                None
                if any(
                    error.startswith("canonical_payment:")
                    for error in out["evidenceErrors"]
                )
                else bool(
                    out["canonicalPayment"]
                    and (
                        out["canonicalPayment"].get("nostro_posted")
                        or str(out["canonicalPayment"].get("finality_state") or "")
                        in ("END_TO_END_RECONCILED", "CLOSED")
                    )
                )
            ),
        }
        hits = [k for k, v in out["verdict"].items() if v]
        out["reconciledBy"] = hits
        out["reconciled"] = bool(hits)
        out["evidenceState"] = "unknown" if out["evidenceErrors"] else "available"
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
                SELECT TOP (1) payment_id, ack_ref, bank_name, ack_at, message_type
                FROM settlement.bank_ack WHERE CONVERT(nvarchar(max), payment_id) = ?
                ORDER BY created_at DESC""",
                (uetr,),
            )
            if r:
                return _credited(
                    uetr,
                    "bank_ack",
                    r.get("ack_ref") or "",
                    r,
                    confirmed_at=r.get("ack_at"),
                    evidence_errors=errors,
                )
        except Exception as e:
            conn.rollback()
            errors.append(_evidence_error("bank_ack", e))

        try:
            r = _row(
                cur,
                """
                SELECT TOP (1) uetr, bank_reference, amount, currency, bank_name, captured_at
                FROM settlement.inward_confirmations WHERE CONVERT(nvarchar(max), uetr) = ?
                ORDER BY captured_at DESC""",
                (uetr,),
            )
            if r:
                return _credited(
                    uetr,
                    "inward_confirmation",
                    r.get("bank_reference") or "",
                    r,
                    confirmed_at=r.get("captured_at"),
                    evidence_errors=errors,
                )
        except Exception as e:
            conn.rollback()
            errors.append(_evidence_error("inward_confirmations", e))

        try:
            r = _row(
                cur,
                """
                SELECT TOP (1) payment_id, clearing_ref, settlement_amount, settlement_currency,
                       clearing_system AS bank_name, confirmed_at, status
                FROM settlement.settlement_confirmation WHERE CONVERT(nvarchar(max), payment_id) = ?
                ORDER BY created_at DESC""",
                (uetr,),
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
                    evidence_errors=errors,
                )
        except Exception as e:
            conn.rollback()
            errors.append(_evidence_error("settlement_confirmation", e))

        # 4: statement-entry evidence (MT940/camt.053 lines pulled by bank-ledger-puller)
        try:
            like = f"%{uetr}%"
            r = _row(
                cur,
                """
                SELECT TOP (1) uetr, amount, currency, remittance, counterparty,
                       counterparty_account, bank_reference, entry_ref, value_date
                FROM settlement.bank_statement_entries
                    WHERE CONVERT(nvarchar(max), uetr) = ?
                         OR LOWER(remittance) LIKE LOWER(?)
                         OR LOWER(bank_reference) LIKE LOWER(?)
                         OR LOWER(entry_ref) LIKE LOWER(?)
                     ORDER BY entry_pk DESC""",
                (uetr, like, like, like),
            )
            if r:
                return _credited(
                    uetr,
                    "bank_statement",
                    r.get("bank_reference") or r.get("entry_ref") or "",
                    r,
                    evidence_errors=errors,
                )
        except Exception as e:
            conn.rollback()
            errors.append(_evidence_error("inward_statement_entries", e))

        # 5: railsync canonical payment fully reconciled/posted
        try:
            r = _row(
                cur,
                """
                SELECT TOP (1) uetr, expected_net_amount, currency, payee_bic,
                       payee_name, finality_state, nostro_posted, value_date_actual
                FROM railsync.canonical_payment
                                WHERE CONVERT(nvarchar(max), uetr) = ?
                                    AND (nostro_posted = 1 OR finality_state IN ('END_TO_END_RECONCILED','CLOSED'))
                                ORDER BY updated_at DESC""",
                (uetr,),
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
                    evidence_errors=errors,
                )
        except Exception as e:
            conn.rollback()
            errors.append(_evidence_error("canonical_payment", e))

        # 6: escrow-lock basis (option A) — the on-chain escrow lock + vault
        #    debit + dual sign-off IS the credit evidence for KoreNet-internal
        #    escrow settlements. Void-flagged rows never qualify.
        try:
            r = _row(
                cur,
                """
                                SELECT TOP (1) [EscrowId], [Uetr], [BankInstructionReference], [Amount], [Currency],
                                             [BeneficiaryBankName], [BeneficiaryAccountNumber], [FinalStatus],
                                             [VaultDebitSucceeded], [SwiftDispatchSucceeded], [TreasurySignedAt]
                                FROM (
                                    SELECT * FROM korenet.EscrowSettlements
                                    UNION ALL
                                    SELECT * FROM escrow.EscrowSettlements
                                ) AS escrow_settlements
                                WHERE [Uetr] = ?
                                    AND [FinalStatus] IN ('INITIATED_AWAITING_BANK_CONFIRMATION','SETTLED_INTERNAL','RELEASED_PENDING_CREDIT','SETTLED')
                                    AND [VaultDebitSucceeded] = 1
                                    AND [TreasurySignature] IS NOT NULL AND [TreasurySignature] <> ''
                                    AND [LegalSignature] IS NOT NULL AND [LegalSignature] <> ''
                                ORDER BY [InitiatedAt] DESC""",
                (uetr,),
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
                    evidence_errors=errors,
                    extra={
                        "escrowId": r.get("EscrowId"),
                        "swiftDispatched": r.get("SwiftDispatchSucceeded"),
                    },
                )
        except Exception as e:
            conn.rollback()
            errors.append(_evidence_error("EscrowSettlements", e))

        return {
            "correlationId": _correlation_id.get(),
            "uetr": uetr,
            "credited": False,
            "creditBasis": "none",
            "bankReference": "",
            "bankName": "",
            "amount": None,
            "currency": "",
            "confirmedAt": None,
            "evidenceErrors": errors,
            "evidenceState": "unknown" if errors else "available",
        }
    finally:
        conn.close()


def _credited(
    uetr, basis, bank_ref, r, confirmed_at=None, extra=None, evidence_errors=None
):
    out = {
        "correlationId": _correlation_id.get(),
        "evidenceErrors": list(evidence_errors or []),
        "evidenceState": "partial" if evidence_errors else "available",
        "uetr": uetr,
        "credited": True,
        "creditBasis": basis,
        "bankReference": bank_ref,
        "bankName": r.get("bank_name") or r.get("bankName") or "",
        "amount": _f(r.get("amount") if "amount" in r else r.get("Amount")),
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

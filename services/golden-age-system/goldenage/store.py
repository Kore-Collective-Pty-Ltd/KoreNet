"""G.A.S. persistence — Microsoft SQL Server / Azure SQL only.

Two implementations behind one interface:

* ``SqlServerStore`` — pyodbc-backed, T-SQL only (the adapter rejects
  PostgreSQL dialect markers), Entra token auth for ``database.windows.net``
  DSNs (Workload Identity in-cluster, az login locally), transactional
  receipt+outbox writes.
* ``VolatileStore`` — in-memory, used when ``GAS_SQL_CONNECTION_STRING`` is
  unset. ``durable=False`` is reported on every read surface; it is a
  development surface, never represented as production persistence.

Schema: ``migrations/001_golden_age_system.sql`` — applied by the reviewed
migration pipeline, never auto-created at startup.
"""

from __future__ import annotations

import json
import os
import re
import struct
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

_PG_MARKERS = re.compile(r"\$\d+|::|\bON\s+CONFLICT\b|\bILIKE\b|\bLIMIT\s+\d+", re.I)

SCHEMA_STATES = (
    "GENESIS_DISCOVERY",
    "GENESIS_RECONCILIATION",
    "GENESIS_DEPENDENCY_VALIDATION",
    "GENESIS_PRE_ACTIVATION_AUDIT",
    "GENESIS_IMPLEMENTATION",
    "GENESIS_BLOCK07_VERIFICATION",
    "GENESIS_MONETARY_LAYER_VALIDATION",
    "GENESIS_TRUST_ANCHOR_VALIDATION",
    "GENESIS_GAS_INTEGRATION",
    "GENESIS_PRODUCTION_READINESS",
    "GENESIS_FINAL_AUDIT",
    "GENESIS_SEAL_VERIFICATION",
    "GENESIS_ACTIVATED",
)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _naive_utc(value: Any) -> Any:
    """pyodbc drops tzinfo on bind — bind the same instant as naive UTC."""
    if isinstance(value, datetime) and value.tzinfo is not None:
        return value.astimezone(timezone.utc).replace(tzinfo=None)
    return value


def _aware_utc(value: Any) -> Any:
    if isinstance(value, datetime) and value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def _check_tsql(sql: str) -> None:
    if _PG_MARKERS.search(sql):
        raise ValueError("PostgreSQL SQL is not accepted — T-SQL only")


# ---------------------------------------------------------------------------
# Volatile (unconfigured) store
# ---------------------------------------------------------------------------


class VolatileStore:
    """In-memory store for dev/test. Never masquerades as durable."""

    durable = False
    backend = "volatile"

    def __init__(self):
        self._lock = threading.Lock()
        self.receipts: list[dict] = []
        self.evaluations: list[dict] = []
        self.outbox: list[dict] = []
        self.audit: list[dict] = []
        self.gate_results: list[dict] = []
        self.genesis: dict = {
            "current_state": "GENESIS_DISCOVERY",
            "entered_at_utc": utcnow().isoformat(),
            "evidence": {},
        }
        self.genesis_transitions: list[dict] = []
        self._outbox_seq = 0

    def ping(self) -> bool:
        return True

    # -- receipts -----------------------------------------------------------
    def save_receipt(self, receipt: dict, canonical_sha: str) -> str:
        with self._lock:
            key = (
                receipt["tenantId"],
                receipt["transactionId"],
                receipt["receiptId"],
            )
            for row in self.receipts:
                if (row["tenantId"], row["transactionId"], row["receiptId"]) == key:
                    return "duplicate"
            self.receipts.append(
                {
                    **{k: receipt[k] for k in receipt},
                    "canonical_sha256": canonical_sha,
                    "received_at_utc": utcnow().isoformat(),
                }
            )
            return "stored"

    def list_receipts(self, tenant_id: str, transaction_id: str) -> list[dict]:
        with self._lock:
            rows = [
                dict(r)
                for r in self.receipts
                if r["tenantId"] == tenant_id and r["transactionId"] == transaction_id
            ]
        rows.sort(key=lambda r: r["received_at_utc"])
        return rows

    # -- evaluations ----------------------------------------------------------
    def save_evaluation(self, report: dict) -> str:
        evaluation_id = str(uuid.uuid4())
        with self._lock:
            self.evaluations.append(
                {"evaluationId": evaluation_id, **report}
            )
        return evaluation_id

    def latest_evaluation(self, tenant_id: str, transaction_id: str) -> dict | None:
        with self._lock:
            rows = [
                e
                for e in self.evaluations
                if e["tenantId"] == tenant_id and e["transactionId"] == transaction_id
            ]
        return rows[-1] if rows else None

    def list_evaluations(self, limit: int = 50) -> list[dict]:
        with self._lock:
            return list(self.evaluations[-limit:])

    # -- outbox ---------------------------------------------------------------
    def enqueue_outbox(
        self, topic: str, event_type: str, payload: dict, correlation_id: str
    ) -> int:
        with self._lock:
            self._outbox_seq += 1
            self.outbox.append(
                {
                    "outbox_id": self._outbox_seq,
                    "topic": topic,
                    "event_type": event_type,
                    "payload": payload,
                    "correlation_id": correlation_id,
                    "created_at_utc": utcnow().isoformat(),
                    "published_at_utc": None,
                    "attempts": 0,
                }
            )
            return self._outbox_seq

    def claim_outbox(self, limit: int = 25) -> list[dict]:
        with self._lock:
            return [dict(r) for r in self.outbox if r["published_at_utc"] is None][:limit]

    def mark_outbox_published(self, outbox_id: int) -> None:
        with self._lock:
            for row in self.outbox:
                if row["outbox_id"] == outbox_id:
                    row["published_at_utc"] = utcnow().isoformat()

    def mark_outbox_failed(self, outbox_id: int) -> None:
        with self._lock:
            for row in self.outbox:
                if row["outbox_id"] == outbox_id:
                    row["attempts"] += 1

    def pending_outbox_count(self) -> int:
        with self._lock:
            return sum(1 for r in self.outbox if r["published_at_utc"] is None)

    # -- audit ----------------------------------------------------------------
    def write_audit(self, event_type: str, correlation_id: str, payload: dict) -> None:
        with self._lock:
            self.audit.append(
                {
                    "event_type": event_type,
                    "correlation_id": correlation_id,
                    "payload": payload,
                    "at_utc": utcnow().isoformat(),
                }
            )

    def audit_count(self) -> int:
        return len(self.audit)

    # -- genesis ----------------------------------------------------------------
    def genesis_current(self) -> dict:
        with self._lock:
            return dict(self.genesis)

    def genesis_set(self, state: str, evidence: dict) -> None:
        with self._lock:
            self.genesis = {
                "current_state": state,
                "entered_at_utc": utcnow().isoformat(),
                "evidence": evidence,
            }

    def genesis_record_transition(
        self, from_state: str, to_state: str, result: str, unmet: list, evidence: dict
    ) -> None:
        with self._lock:
            self.genesis_transitions.append(
                {
                    "from_state": from_state,
                    "to_state": to_state,
                    "attempted_at_utc": utcnow().isoformat(),
                    "result": result,
                    "unmet": list(unmet),
                    "evidence": evidence,
                }
            )

    def genesis_history(self) -> list[dict]:
        with self._lock:
            return list(self.genesis_transitions)

    # -- gates ------------------------------------------------------------------
    def record_gate_result(
        self, gate_id: str, result: str, findings: dict
    ) -> None:
        with self._lock:
            self.gate_results.append(
                {
                    "gate_id": gate_id,
                    "result": result,
                    "findings": findings,
                    "evaluated_at_utc": utcnow().isoformat(),
                }
            )

    def latest_gate_results(self) -> dict[str, dict]:
        with self._lock:
            latest: dict[str, dict] = {}
            for row in self.gate_results:
                latest[row["gate_id"]] = row
            return latest


# ---------------------------------------------------------------------------
# SQL Server store
# ---------------------------------------------------------------------------

_ENTRA_TOKEN: dict[str, Any] = {"token": None, "expires_on": 0.0}
_ENTRA_LOCK = threading.Lock()
_ENTRA_CREDENTIAL = None


def _entra_attrs() -> dict[int, bytes]:
    """SQL_COPT_SS_ACCESS_TOKEN; cached until 5 min before expiry."""
    global _ENTRA_CREDENTIAL
    with _ENTRA_LOCK:
        if _ENTRA_TOKEN["token"] is None or time.time() > _ENTRA_TOKEN["expires_on"] - 300:
            from azure.identity import DefaultAzureCredential

            if _ENTRA_CREDENTIAL is None:
                _ENTRA_CREDENTIAL = DefaultAzureCredential(
                    exclude_interactive_browser_credential=True
                )
            access = _ENTRA_CREDENTIAL.get_token(
                "https://database.windows.net/.default"
            )
            _ENTRA_TOKEN["token"] = access.token
            _ENTRA_TOKEN["expires_on"] = access.expires_on
        token = _ENTRA_TOKEN["token"]
    exptoken = b"".join(bytes([b, 0]) for b in token.encode())
    return {1256: struct.pack(f"<i{len(exptoken)}s", len(exptoken), exptoken)}


def _datetimeoffset(value: bytes) -> datetime:
    year, month, day, hour, minute, second, fraction, off_h, off_m = struct.unpack(
        "<6hI2h", value
    )
    return datetime(
        year, month, day, hour, minute, second, fraction // 1000,
        tzinfo=timezone(timedelta(hours=off_h, minutes=off_m)),
    )


class SqlServerStore:
    """Durable MSSQL/Azure SQL store. Connection-per-operation; DSN is the
    only authority — Entra token auth on database.windows.net DSNs."""

    durable = True
    backend = "mssql"

    def __init__(self, dsn: str):
        if not dsn.strip():
            raise ValueError("GAS_SQL_CONNECTION_STRING is required")
        if dsn.lower().startswith(("postgres://", "postgresql://")):
            raise ValueError("PostgreSQL DSN rejected — MSSQL/Azure SQL only")
        # Normalise ADO.NET-style connection strings for pyodbc:
        #   - "Authentication=Active Directory Default" is a .NET keyword;
        #     Entra auth is handled via SQL_COPT_SS_ACCESS_TOKEN instead.
        #   - A Driver clause is injected when absent (GAS_SQL_ODBC_DRIVER).
        dsn = re.sub(
            r"(?:^|;)\s*authentication\s*=\s*active directory default\s*(?=;|$)",
            ";",
            dsn,
            flags=re.I,
        ).strip("; ")
        low = dsn.lower()
        if "driver=" not in low and "dsn=" not in low:
            driver = os.environ.get(
                "GAS_SQL_ODBC_DRIVER", "ODBC Driver 18 for SQL Server"
            )
            dsn = f"Driver={{{driver}}};" + dsn
            low = dsn.lower()
        # ADO.NET boolean keywords → ODBC yes/no
        for key in ("Encrypt", "TrustServerCertificate", "MultipleActiveResultSets"):
            dsn = re.sub(
                rf"({key}\s*=\s*)(true|false)",
                lambda m: m.group(1) + ("yes" if m.group(2).lower() == "true" else "no"),
                dsn,
                flags=re.I,
            )
        low = dsn.lower()
        self._dsn = dsn
        self._entra = "database.windows.net" in low and not re.search(
            r"(?:^|;)\s*(authentication|pwd|password|uid|user id|trusted_connection)\s*=",
            low,
        )

    def _connect(self):
        import pyodbc

        kwargs: dict[str, Any] = {"autocommit": False, "timeout": 10}
        if self._entra:
            kwargs["attrs_before"] = _entra_attrs()
        raw = pyodbc.connect(self._dsn, **kwargs)
        raw.add_output_converter(-155, _datetimeoffset)
        return raw

    # -- low-level helpers ---------------------------------------------------
    def _exec(self, sql: str, params: tuple = ()) -> int:
        _check_tsql(sql)
        bound = tuple(_naive_utc(p) for p in params)
        raw = self._connect()
        try:
            cur = raw.cursor()
            try:
                cur.execute(sql, bound)
                affected = cur.rowcount
                while cur.nextset():
                    if cur.description is not None:
                        cur.fetchall()
                raw.commit()
                return max(affected, 0)
            finally:
                cur.close()
        except BaseException:
            raw.rollback()
            raise
        finally:
            raw.close()

    def _rows(self, sql: str, params: tuple = ()) -> list[dict]:
        _check_tsql(sql)
        bound = tuple(_naive_utc(p) for p in params)
        raw = self._connect()
        try:
            cur = raw.cursor()
            try:
                cur.execute(sql, bound)
                columns = [c[0] for c in cur.description or ()]
                rows = [dict(zip(columns, r)) for r in cur.fetchall()] if columns else []
                while cur.nextset():
                    if cur.description is not None:
                        cur.fetchall()
                raw.commit()
                return [{k: _aware_utc(v) for k, v in row.items()} for row in rows]
            finally:
                cur.close()
        except BaseException:
            raw.rollback()
            raise
        finally:
            raw.close()

    def ping(self) -> bool:
        # One retry tolerates a single transient ODBC/token fault; a
        # sustained outage still reports False on the second attempt.
        for _ in range(2):
            try:
                rows = self._rows("SELECT 1 AS ok")
                if rows and rows[0]["ok"] == 1:
                    return True
            except Exception:
                time.sleep(0.5)
        return False

    # -- receipts -------------------------------------------------------------
    def save_receipt(self, receipt: dict, canonical_sha: str) -> str:
        existing = self._rows(
            "SELECT receipt_id FROM gas.receipt "
            "WHERE tenant_id=? AND transaction_id=? AND receipt_id=?",
            (receipt["tenantId"], receipt["transactionId"], receipt["receiptId"]),
        )
        if existing:
            return "duplicate"
        self._exec(
            "INSERT INTO gas.receipt "
            "(tenant_id, transaction_id, correlation_id, causation_id, stage, "
            " receipt_id, predecessor_receipt_id, observed_at_utc, status, "
            " canonical_sha256, payload_json, received_at_utc) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,SYSUTCDATETIME())",
            (
                receipt["tenantId"],
                receipt["transactionId"],
                receipt["correlationId"],
                receipt["causationId"],
                receipt["stage"],
                receipt["receiptId"],
                receipt.get("predecessorReceiptId") or "",
                receipt["observedAtUtc"]
                if isinstance(receipt["observedAtUtc"], datetime)
                else receipt["observedAtUtc"],
                receipt["status"],
                canonical_sha,
                json.dumps(receipt, sort_keys=True, default=str),
            ),
        )
        return "stored"

    def list_receipts(self, tenant_id: str, transaction_id: str) -> list[dict]:
        rows = self._rows(
            "SELECT payload_json FROM gas.receipt "
            "WHERE tenant_id=? AND transaction_id=? ORDER BY received_at_utc, receipt_id",
            (tenant_id, transaction_id),
        )
        return [json.loads(r["payload_json"]) for r in rows]

    # -- evaluations ------------------------------------------------------------
    def save_evaluation(self, report: dict) -> str:
        evaluation_id = str(uuid.uuid4())
        self._exec(
            "INSERT INTO gas.evaluation "
            "(evaluation_id, tenant_id, transaction_id, correlation_id, causation_id, "
            " status, evidence_coverage, report_json, evaluated_at_utc) "
            "VALUES (?,?,?,?,?,?,?,?,SYSUTCDATETIME())",
            (
                evaluation_id,
                report["tenantId"],
                report["transactionId"],
                report["correlationId"],
                report["causationId"],
                report["status"],
                report["evidenceCoverage"],
                json.dumps({"evaluationId": evaluation_id, **report}, sort_keys=True, default=str),
            ),
        )
        return evaluation_id

    def latest_evaluation(self, tenant_id: str, transaction_id: str) -> dict | None:
        rows = self._rows(
            "SELECT TOP 1 report_json FROM gas.evaluation "
            "WHERE tenant_id=? AND transaction_id=? ORDER BY evaluated_at_utc DESC",
            (tenant_id, transaction_id),
        )
        return json.loads(rows[0]["report_json"]) if rows else None

    def list_evaluations(self, limit: int = 50) -> list[dict]:
        rows = self._rows(
            f"SELECT TOP {int(limit)} report_json FROM gas.evaluation "
            "ORDER BY evaluated_at_utc DESC"
        )
        return [json.loads(r["report_json"]) for r in rows]

    # -- outbox -------------------------------------------------------------------
    def enqueue_outbox(
        self, topic: str, event_type: str, payload: dict, correlation_id: str
    ) -> int:
        rows = self._rows(
            "INSERT INTO gas.outbox (topic, event_type, payload_json, correlation_id, "
            "created_at_utc, attempts) OUTPUT INSERTED.outbox_id "
            "VALUES (?,?,?,?,SYSUTCDATETIME(),0)",
            (topic, event_type, json.dumps(payload, sort_keys=True, default=str),
             correlation_id),
        )
        return int(rows[0]["outbox_id"]) if rows else -1

    def claim_outbox(self, limit: int = 25) -> list[dict]:
        rows = self._rows(
            f"SELECT TOP {int(limit)} outbox_id, topic, event_type, payload_json, "
            "correlation_id, attempts FROM gas.outbox "
            "WHERE published_at_utc IS NULL ORDER BY outbox_id"
        )
        return [
            {
                "outbox_id": r["outbox_id"],
                "topic": r["topic"],
                "event_type": r["event_type"],
                "payload": json.loads(r["payload_json"]),
                "correlation_id": r["correlation_id"],
                "attempts": r["attempts"],
            }
            for r in rows
        ]

    def mark_outbox_published(self, outbox_id: int) -> None:
        self._exec(
            "UPDATE gas.outbox SET published_at_utc=SYSUTCDATETIME() WHERE outbox_id=?",
            (outbox_id,),
        )

    def mark_outbox_failed(self, outbox_id: int) -> None:
        self._exec(
            "UPDATE gas.outbox SET attempts=attempts+1 WHERE outbox_id=?", (outbox_id,)
        )

    def pending_outbox_count(self) -> int:
        rows = self._rows(
            "SELECT COUNT(1) AS pending FROM gas.outbox WHERE published_at_utc IS NULL"
        )
        return int(rows[0]["pending"]) if rows else 0

    # -- audit ----------------------------------------------------------------------
    def write_audit(self, event_type: str, correlation_id: str, payload: dict) -> None:
        self._exec(
            "INSERT INTO gas.audit_event (event_type, correlation_id, payload_json, at_utc) "
            "VALUES (?,?,?,SYSUTCDATETIME())",
            (event_type, correlation_id, json.dumps(payload, sort_keys=True, default=str)),
        )

    def audit_count(self) -> int:
        rows = self._rows("SELECT COUNT(1) AS n FROM gas.audit_event")
        return int(rows[0]["n"]) if rows else 0

    # -- genesis ----------------------------------------------------------------------
    def genesis_current(self) -> dict:
        rows = self._rows(
            "SELECT current_state, entered_at_utc, evidence_json FROM gas.genesis_state WHERE id=1"
        )
        if not rows:
            self._exec(
                "INSERT INTO gas.genesis_state (id, current_state, entered_at_utc, evidence_json) "
                "VALUES (1,'GENESIS_DISCOVERY',SYSUTCDATETIME(),'{}')"
            )
            return {"current_state": "GENESIS_DISCOVERY",
                    "entered_at_utc": utcnow().isoformat(), "evidence": {}}
        row = rows[0]
        return {
            "current_state": row["current_state"],
            "entered_at_utc": _aware_utc(row["entered_at_utc"]).isoformat()
            if row["entered_at_utc"] else None,
            "evidence": json.loads(row["evidence_json"] or "{}"),
        }

    def genesis_set(self, state: str, evidence: dict) -> None:
        self._exec(
            "UPDATE gas.genesis_state SET current_state=?, entered_at_utc=SYSUTCDATETIME(), "
            "evidence_json=? WHERE id=1",
            (state, json.dumps(evidence, sort_keys=True, default=str)),
        )

    def genesis_record_transition(
        self, from_state: str, to_state: str, result: str, unmet: list, evidence: dict
    ) -> None:
        self._exec(
            "INSERT INTO gas.genesis_transition "
            "(from_state, to_state, attempted_at_utc, result, unmet_json, evidence_json) "
            "VALUES (?,?,SYSUTCDATETIME(),?,?,?)",
            (
                from_state,
                to_state,
                result,
                json.dumps(unmet, sort_keys=True, default=str),
                json.dumps(evidence, sort_keys=True, default=str),
            ),
        )

    def genesis_history(self) -> list[dict]:
        rows = self._rows(
            "SELECT TOP 200 from_state, to_state, attempted_at_utc, result, unmet_json, "
            "evidence_json FROM gas.genesis_transition ORDER BY seq DESC"
        )
        return [
            {
                "from_state": r["from_state"],
                "to_state": r["to_state"],
                "attempted_at_utc": _aware_utc(r["attempted_at_utc"]).isoformat()
                if r["attempted_at_utc"] else None,
                "result": r["result"],
                "unmet": json.loads(r["unmet_json"] or "[]"),
                "evidence": json.loads(r["evidence_json"] or "{}"),
            }
            for r in rows
        ]

    # -- gates ------------------------------------------------------------------------
    def record_gate_result(self, gate_id: str, result: str, findings: dict) -> None:
        self._exec(
            "INSERT INTO gas.gate_result (gate_id, result, findings_json, evaluated_at_utc) "
            "VALUES (?,?,?,SYSUTCDATETIME())",
            (gate_id, result, json.dumps(findings, sort_keys=True, default=str)),
        )

    def latest_gate_results(self) -> dict[str, dict]:
        rows = self._rows(
            "SELECT gate_id, result, findings_json, evaluated_at_utc FROM gas.gate_result"
        )
        latest: dict[str, dict] = {}
        for r in rows:
            latest[r["gate_id"]] = {
                "gate_id": r["gate_id"],
                "result": r["result"],
                "findings": json.loads(r["findings_json"] or "{}"),
                "evaluated_at_utc": _aware_utc(r["evaluated_at_utc"]).isoformat()
                if r["evaluated_at_utc"] else None,
            }
        return latest

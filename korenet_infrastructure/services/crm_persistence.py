"""
CRM Azure SQL persistence store (synchronous, pyodbc).

Provides durable write-through / read-through persistence for the in-process
CRMManager and BeneficiaryManager so that no CRM state lives in memory only.

Backed by the ``korenet_crm`` database via ``KORENET_CRM_SQL_CONNECTION_STRING``
(falling back to the canonical KoreNet SQL connection-string env chain).
When the connection string is unset the managers fall back to pure in-memory
mode (dev/test).

Tables used (live schema):
    crm.crm_contacts(id uniqueidentifier pk, manager_contact_id nvarchar uniq, ..., data nvarchar(max))
    crm.crm_beneficiaries(id uniqueidentifier pk, beneficiary_id nvarchar uniq, ...)
    crm.crm_beneficiary_links(link_id nvarchar pk, contact_id nvarchar, beneficiary_id nvarchar, ...)
    crm.crm_interactions(interaction_id nvarchar pk, contact_id nvarchar, ..., data nvarchar(max))
    crm.crm_audit_trail(audit_id nvarchar pk, entity_type, entity_id, action, ..., data nvarchar(max))

All writes are best-effort-but-loud: a persistence failure is logged and
re-raised so callers never silently lose financial CRM state.
"""

from __future__ import annotations

import json
import logging
import os
import threading
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

logger = logging.getLogger("KoreNet.CRM.Persistence")

ENV_DSN = "KORENET_CRM_SQL_CONNECTION_STRING"


def get_crm_dsn() -> str:
    """CRM SQL connection string: module env, else canonical KoreNet chain."""
    raw = os.environ.get(ENV_DSN, "").strip()
    if raw:
        return raw
    try:
        from korenet_infrastructure.persistence.sync_ledger_schema import (
            resolve_sql_connection_string,
        )

        return resolve_sql_connection_string()
    except Exception:  # noqa: BLE001 - resolver absent/broken: no CRM DSN
        return ""


def _sql_dt_or_raw(value: Any) -> Any:
    """Parse ISO-8601 strings to naive-UTC datetime for DATETIME2 columns."""
    if value is None or isinstance(value, datetime):
        if isinstance(value, datetime) and value.tzinfo is not None:
            return value.replace(tzinfo=None)
        return value
    text = str(value).strip()
    if not text:
        return None
    try:
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
        return dt.replace(tzinfo=None)
    except ValueError:
        return value


class CRMPostgresStore:
    """Synchronous pyodbc-backed store for CRM entities.

    The historical ``CRMPostgresStore`` name is retained so existing callers
    keep resolving; the backend is Azure SQL via pyodbc.
    """

    def __init__(self, dsn: Optional[str] = None) -> None:
        self._dsn = (dsn or get_crm_dsn()).strip()
        if not self._dsn:
            raise ValueError("CRMPostgresStore requires a non-empty connection string")
        self._conn = None
        self._lock = threading.Lock()
        self._schema_ready = False
        self.ensure_schema()
        logger.info("CRMPostgresStore initialised (DB-backed CRM persistence active)")

    # ------------------------------------------------------------------
    # connection management
    # ------------------------------------------------------------------
    def _connect(self):
        from korenet_infrastructure.persistence.sync_ledger_schema import (
            pyodbc_connect,
        )

        conn = pyodbc_connect(
            self._dsn,
            database=os.environ.get("KORENET_DB_CRM", "KoreNetProd"),
        )
        conn.autocommit = True
        return conn

    def _c(self):
        if self._conn is None:
            self._conn = self._connect()
        return self._conn

    def _exec(self, sql: str, params: tuple = ()) -> None:
        with self._lock:
            try:
                with self._c().cursor() as cur:
                    cur.execute(sql, params)
            except Exception:
                # drop the connection so the next call reconnects cleanly
                try:
                    if self._conn is not None:
                        self._conn.close()
                finally:
                    self._conn = None
                logger.exception("CRM persistence write failed: %s", sql.split()[0])
                raise

    def _fetchone(self, sql: str, params: tuple = ()) -> Optional[Dict[str, Any]]:
        with self._lock:
            with self._c().cursor() as cur:
                cur.execute(sql, params)
                row = cur.fetchone()
                if row is None:
                    return None
                cols = [d[0] for d in cur.description]
                return dict(zip(cols, row))

    def _fetchall(self, sql: str, params: tuple = ()) -> List[Dict[str, Any]]:
        with self._lock:
            with self._c().cursor() as cur:
                cur.execute(sql, params)
                rows = cur.fetchall()
                cols = [d[0] for d in cur.description]
                return [dict(zip(cols, r)) for r in rows]

    # ------------------------------------------------------------------
    # schema bridge (additive, idempotent)
    # ------------------------------------------------------------------
    def ensure_schema(self) -> None:
        if self._schema_ready:
            return
        # Bridge column for the CRMManager text contact_id (live PK is uniqueidentifier id).
        self._exec(
            "IF COL_LENGTH('crm.crm_contacts', 'manager_contact_id') IS NULL "
            "ALTER TABLE crm.crm_contacts ADD manager_contact_id NVARCHAR(450)"
        )
        self._exec(
            "IF NOT EXISTS (SELECT 1 FROM sys.indexes "
            "WHERE name = N'uq_crm_contacts_manager_id' "
            "AND object_id = OBJECT_ID(N'crm.crm_contacts')) "
            "CREATE UNIQUE INDEX uq_crm_contacts_manager_id "
            "ON crm.crm_contacts(manager_contact_id) "
            "WHERE manager_contact_id IS NOT NULL"
        )
        self._schema_ready = True

    # ------------------------------------------------------------------
    # contacts
    # ------------------------------------------------------------------
    def upsert_contact(self, d: Dict[str, Any]) -> None:
        cid = d["contact_id"]
        p = self._contact_params(d, cid)
        self._exec(
            """
            MERGE crm.crm_contacts WITH (HOLDLOCK) AS target
            USING (
                SELECT ? AS manager_contact_id, ? AS contact_type, ? AS status,
                       ? AS full_name, ? AS organization_name, ? AS email,
                       ? AS phone, ? AS mobile, ? AS country, ? AS primary_bic,
                       ? AS primary_account, ? AS primary_bank_name,
                       ? AS primary_currency, ? AS kyc_status, ? AS risk_rating,
                       ? AS sanctions_status, ? AS pep_status, ? AS segment,
                       ? AS tier, ? AS assigned_to, ? AS tenant_id,
                       ? AS total_payments, ? AS total_payment_value_zar,
                       ? AS total_settlements, ? AS created_by,
                       ? AS lick_signature, ? AS data
            ) AS source
            ON target.manager_contact_id = source.manager_contact_id
            WHEN MATCHED THEN UPDATE SET
                contact_type = source.contact_type,
                status = source.status,
                full_name = source.full_name,
                name = source.full_name,
                organization_name = source.organization_name,
                email = source.email,
                phone = source.phone,
                mobile = source.mobile,
                country = source.country,
                primary_bic = source.primary_bic,
                primary_account = source.primary_account,
                primary_bank_name = source.primary_bank_name,
                primary_currency = source.primary_currency,
                kyc_status = source.kyc_status,
                risk_rating = source.risk_rating,
                sanctions_status = source.sanctions_status,
                pep_status = source.pep_status,
                segment = source.segment,
                tier = source.tier,
                assigned_to = source.assigned_to,
                tenant_id = source.tenant_id,
                total_payments = source.total_payments,
                total_payment_value_zar = source.total_payment_value_zar,
                total_settlements = source.total_settlements,
                created_by = source.created_by,
                lick_signature = source.lick_signature,
                data = source.data,
                updated_at = SYSUTCDATETIME()
            WHEN NOT MATCHED THEN INSERT (
                id, manager_contact_id, contact_type, status, full_name, name,
                organization_name, email, phone, mobile, country,
                primary_bic, primary_account, primary_bank_name, primary_currency,
                kyc_status, risk_rating, sanctions_status, pep_status,
                segment, tier, assigned_to, tenant_id,
                total_payments, total_payment_value_zar, total_settlements,
                created_by, lick_signature, data, created_at, updated_at
            ) VALUES (
                NEWID(), source.manager_contact_id, source.contact_type,
                source.status, source.full_name, source.full_name,
                source.organization_name, source.email, source.phone,
                source.mobile, source.country, source.primary_bic,
                source.primary_account, source.primary_bank_name,
                source.primary_currency, source.kyc_status, source.risk_rating,
                source.sanctions_status, source.pep_status, source.segment,
                source.tier, source.assigned_to, source.tenant_id,
                source.total_payments, source.total_payment_value_zar,
                source.total_settlements, source.created_by,
                source.lick_signature, source.data,
                SYSUTCDATETIME(), SYSUTCDATETIME()
            );
            """,
            (
                p["contact_id"],
                p["contact_type"],
                p["status"],
                p["full_name"],
                p["organization_name"],
                p["email"],
                p["phone"],
                p["mobile"],
                p["country"],
                p["primary_bic"],
                p["primary_account"],
                p["primary_bank_name"],
                p["primary_currency"],
                p["kyc_status"],
                p["risk_rating"],
                p["sanctions_status"],
                p["pep_status"],
                p["segment"],
                p["tier"],
                p["assigned_to"],
                p["tenant_id"],
                p["total_payments"],
                p["total_payment_value_zar"],
                p["total_settlements"],
                p["created_by"],
                p["lick_signature"],
                p["data"],
            ),
        )

    @staticmethod
    def _contact_params(d: Dict[str, Any], cid: str) -> Dict[str, Any]:
        return {
            "contact_id": cid,
            "contact_type": d.get("contact_type", "INDIVIDUAL"),
            "status": d.get("status", "ACTIVE"),
            "full_name": d.get("full_name", ""),
            "organization_name": d.get("organization_name", ""),
            "email": d.get("email", ""),
            "phone": d.get("phone", ""),
            "mobile": d.get("mobile", ""),
            "country": d.get("country", "ZA"),
            "primary_bic": d.get("primary_bic", ""),
            "primary_account": d.get("primary_account", ""),
            "primary_bank_name": d.get("primary_bank_name", ""),
            "primary_currency": d.get("primary_currency", "ZAR"),
            "kyc_status": d.get("kyc_status", "NOT_STARTED"),
            "risk_rating": d.get("risk_rating", "UNRATED"),
            "sanctions_status": d.get("sanctions_status", "CLEAR"),
            "pep_status": d.get("pep_status", "NOT_CHECKED"),
            "segment": d.get("segment", ""),
            "tier": d.get("tier", ""),
            "assigned_to": d.get("assigned_to", ""),
            "tenant_id": d.get("tenant_id", ""),
            "total_payments": int(d.get("total_payments", 0) or 0),
            "total_payment_value_zar": float(d.get("total_payment_value_zar", 0) or 0),
            "total_settlements": int(d.get("total_settlements", 0) or 0),
            "created_by": d.get("created_by", "system"),
            "lick_signature": d.get("lick_signature", ""),
            "data": json.dumps(d, default=str),
        }

    def get_contact(self, contact_id: str) -> Optional[Dict[str, Any]]:
        row = self._fetchone(
            "SELECT data FROM crm.crm_contacts WHERE manager_contact_id = ?",
            (contact_id,),
        )
        if not row or row.get("data") is None:
            return None
        data = row["data"]
        return data if isinstance(data, dict) else json.loads(data)

    def delete_contact(self, contact_id: str) -> None:
        self._exec(
            "DELETE FROM crm.crm_contacts WHERE manager_contact_id = ?", (contact_id,)
        )

    def list_contacts(self, tenant_id: Optional[str] = None) -> List[Dict[str, Any]]:
        if tenant_id:
            rows = self._fetchall(
                "SELECT data FROM crm.crm_contacts "
                "WHERE manager_contact_id IS NOT NULL AND tenant_id = ?",
                (tenant_id,),
            )
        else:
            rows = self._fetchall(
                "SELECT data FROM crm.crm_contacts WHERE manager_contact_id IS NOT NULL"
            )
        out = []
        for r in rows:
            data = r.get("data")
            if data is None:
                continue
            out.append(data if isinstance(data, dict) else json.loads(data))
        return out

    # ------------------------------------------------------------------
    # beneficiaries
    # ------------------------------------------------------------------
    def upsert_beneficiary(self, b: Any) -> None:
        self._exec(
            """
            MERGE crm.crm_beneficiaries WITH (HOLDLOCK) AS target
            USING (
                SELECT ? AS beneficiary_id, ? AS name, ? AS account_number,
                       ? AS bic, ? AS bank_name, ? AS branch_code,
                       ? AS beneficiary_type, ? AS status, ? AS country,
                       ? AS currency, ? AS email, ? AS phone, ? AS reference,
                       ? AS tenant_id, ? AS screening_status,
                       ? AS payment_count, ? AS total_paid_zar
            ) AS source
            ON target.beneficiary_id = source.beneficiary_id
            WHEN MATCHED THEN UPDATE SET
                name = source.name,
                account_number = source.account_number,
                bic = source.bic,
                swift_code = source.bic,
                bank_name = source.bank_name,
                branch_code = source.branch_code,
                beneficiary_type = source.beneficiary_type,
                status = source.status,
                country = source.country,
                currency = source.currency,
                email = source.email,
                phone = source.phone,
                reference = source.reference,
                tenant_id = source.tenant_id,
                screening_status = source.screening_status,
                payment_count = source.payment_count,
                total_paid_zar = source.total_paid_zar,
                updated_at = SYSUTCDATETIME()
            WHEN NOT MATCHED THEN INSERT (
                id, beneficiary_id, name, account_number, bic, swift_code,
                bank_name, branch_code, beneficiary_type, status, country,
                currency, email, phone, reference, tenant_id, screening_status,
                payment_count, total_paid_zar, created_at, updated_at
            ) VALUES (
                NEWID(), source.beneficiary_id, source.name, source.account_number,
                source.bic, source.bic, source.bank_name, source.branch_code,
                source.beneficiary_type, source.status, source.country,
                source.currency, source.email, source.phone, source.reference,
                source.tenant_id, source.screening_status, source.payment_count,
                source.total_paid_zar, SYSUTCDATETIME(), SYSUTCDATETIME()
            );
            """,
            (
                b.beneficiary_id,
                b.name,
                b.account_number,
                b.bic,
                b.bank_name,
                getattr(b, "branch_code", "") or "",
                (
                    b.beneficiary_type.value
                    if hasattr(b.beneficiary_type, "value")
                    else str(b.beneficiary_type)
                ),
                (b.status.value if hasattr(b.status, "value") else str(b.status)),
                b.country,
                b.currency,
                getattr(b, "email", "") or "",
                getattr(b, "phone", "") or "",
                getattr(b, "reference", "") or "",
                b.tenant_id,
                b.screening_status,
                int(b.payment_count or 0),
                float(b.total_paid_zar or 0),
            ),
        )

    def get_beneficiary(self, beneficiary_id: str) -> Optional[Dict[str, Any]]:
        return self._fetchone(
            "SELECT beneficiary_id, name, account_number, bic, swift_code, "
            "bank_name, branch_code, beneficiary_type, status, country, currency, "
            "email, phone, reference, tenant_id, screening_status, payment_count, "
            "total_paid_zar, last_payment_at, created_at "
            "FROM crm.crm_beneficiaries WHERE beneficiary_id = ?",
            (beneficiary_id,),
        )

    def delete_beneficiary(self, beneficiary_id: str) -> None:
        self._exec(
            "DELETE FROM crm.crm_beneficiaries WHERE beneficiary_id = ?",
            (beneficiary_id,),
        )

    def list_beneficiaries(
        self, tenant_id: Optional[str] = None, limit: int = 1000
    ) -> List[Dict[str, Any]]:
        if tenant_id:
            return self._fetchall(
                "SELECT TOP (?) beneficiary_id, name, account_number, bic, bank_name, "
                "beneficiary_type, status, country, currency, tenant_id, "
                "screening_status FROM crm.crm_beneficiaries WHERE tenant_id = ?",
                (limit, tenant_id),
            )
        return self._fetchall(
            "SELECT TOP (?) beneficiary_id, name, account_number, bic, bank_name, "
            "beneficiary_type, status, country, currency, tenant_id, "
            "screening_status FROM crm.crm_beneficiaries",
            (limit,),
        )

    # ------------------------------------------------------------------
    # beneficiary links
    # ------------------------------------------------------------------
    def upsert_link(self, d: Dict[str, Any]) -> None:
        self._exec(
            """
            MERGE crm.crm_beneficiary_links WITH (HOLDLOCK) AS target
            USING (
                SELECT ? AS link_id, ? AS contact_id, ? AS beneficiary_id,
                       ? AS is_primary, ? AS linked_at, ? AS linked_by,
                       ? AS tenant_id
            ) AS source
            ON target.link_id = source.link_id
            WHEN MATCHED THEN UPDATE SET
                is_primary = source.is_primary,
                linked_by = source.linked_by,
                tenant_id = source.tenant_id
            WHEN NOT MATCHED THEN INSERT (
                link_id, contact_id, beneficiary_id, is_primary,
                linked_at, linked_by, tenant_id
            ) VALUES (
                source.link_id, source.contact_id, source.beneficiary_id,
                source.is_primary, source.linked_at, source.linked_by,
                source.tenant_id
            );
            """,
            (
                d["link_id"],
                d["contact_id"],
                d["beneficiary_id"],
                bool(d.get("is_primary", False)),
                _sql_dt_or_raw(d.get("linked_at", "")),
                d.get("linked_by", "system"),
                d.get("tenant_id", ""),
            ),
        )

    def delete_link(self, contact_id: str, beneficiary_id: str) -> None:
        self._exec(
            "DELETE FROM crm.crm_beneficiary_links "
            "WHERE contact_id = ? AND beneficiary_id = ?",
            (contact_id, beneficiary_id),
        )

    def links_for_contact(self, contact_id: str) -> List[Dict[str, Any]]:
        return self._fetchall(
            "SELECT link_id, contact_id, beneficiary_id, is_primary, linked_at, "
            "linked_by, tenant_id FROM crm.crm_beneficiary_links WHERE contact_id = ?",
            (contact_id,),
        )

    def link_for_beneficiary(self, beneficiary_id: str) -> Optional[Dict[str, Any]]:
        return self._fetchone(
            "SELECT TOP 1 link_id, contact_id, beneficiary_id, is_primary "
            "FROM crm.crm_beneficiary_links WHERE beneficiary_id = ?",
            (beneficiary_id,),
        )

    # ------------------------------------------------------------------
    # interactions + audit
    # ------------------------------------------------------------------
    def insert_interaction(self, d: Dict[str, Any]) -> None:
        interaction_id = d.get("interaction_id") or f"INT-{uuid.uuid4().hex[:12]}"
        self._exec(
            """
            INSERT INTO crm.crm_interactions (
                interaction_id, contact_id, interaction_type, subject, description,
                outcome, reference_id, reference_type, performed_by, tenant_id,
                created_at, data
            )
            SELECT ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
            WHERE NOT EXISTS (
                SELECT 1 FROM crm.crm_interactions WHERE interaction_id = ?
            )
            """,
            (
                interaction_id,
                d.get("contact_id", ""),
                d.get("interaction_type", "NOTE"),
                d.get("subject", ""),
                d.get("description", ""),
                d.get("outcome", ""),
                d.get("reference_id", ""),
                d.get("reference_type", ""),
                d.get("performed_by", "system"),
                d.get("tenant_id", ""),
                _sql_dt_or_raw(d.get("created_at", "")),
                json.dumps(d.get("metadata", {}) or {}, default=str),
                interaction_id,
            ),
        )

    def insert_audit(self, d: Dict[str, Any]) -> None:
        audit_id = d.get("audit_id") or f"AUD-{uuid.uuid4().hex[:12]}"
        self._exec(
            """
            INSERT INTO crm.crm_audit_trail (
                audit_id, entity_type, entity_id, action, actor, tenant_id,
                lick_signature, [timestamp], data
            )
            SELECT ?, ?, ?, ?, ?, ?, ?, ?, ?
            WHERE NOT EXISTS (
                SELECT 1 FROM crm.crm_audit_trail WHERE audit_id = ?
            )
            """,
            (
                audit_id,
                d.get("entity_type", ""),
                d.get("entity_id", ""),
                d.get("action", ""),
                d.get("actor", "system"),
                d.get("tenant_id", ""),
                d.get("lick_signature", ""),
                _sql_dt_or_raw(d.get("timestamp", "")),
                json.dumps(d, default=str),
                audit_id,
            ),
        )

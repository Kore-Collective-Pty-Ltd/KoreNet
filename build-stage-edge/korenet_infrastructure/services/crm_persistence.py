"""
CRM PostgreSQL persistence store (synchronous, psycopg v3).

Provides durable write-through / read-through persistence for the in-process
CRMManager and BeneficiaryManager so that no CRM state lives in memory only.

Backed by the ``korenet_crm`` database via ``KORENET_CRM_PG_CONNECTION_STRING``.
When the DSN is unset the managers fall back to pure in-memory mode (dev/test).

Tables used (live schema):
    crm_contacts(id uuid pk, manager_contact_id text uniq, ..., data jsonb)
    crm_beneficiaries(id uuid pk, beneficiary_id text uniq, ...)
    crm_beneficiary_links(link_id text pk, contact_id text, beneficiary_id text, ...)
    crm_interactions(interaction_id text pk, contact_id text, ..., data jsonb)
    crm_audit_trail(audit_id text pk, entity_type, entity_id, action, ..., data jsonb)

All writes are best-effort-but-loud: a persistence failure is logged and
re-raised so callers never silently lose financial CRM state.
"""

from __future__ import annotations

import json
import logging
import os
import threading
import uuid
from typing import Any, Dict, List, Optional

logger = logging.getLogger("KoreNet.CRM.Persistence")

ENV_DSN = "KORENET_CRM_PG_CONNECTION_STRING"


def get_crm_dsn() -> str:
    return os.environ.get(ENV_DSN, "").strip()


class CRMPostgresStore:
    """Synchronous psycopg-backed store for CRM entities."""

    def __init__(self, dsn: Optional[str] = None) -> None:
        self._dsn = (dsn or get_crm_dsn()).strip()
        if not self._dsn:
            raise ValueError("CRMPostgresStore requires a non-empty DSN")
        self._conn = None
        self._lock = threading.Lock()
        self._schema_ready = False
        self.ensure_schema()
        logger.info("CRMPostgresStore initialised (DB-backed CRM persistence active)")

    # ------------------------------------------------------------------
    # connection management
    # ------------------------------------------------------------------
    def _connect(self):
        import psycopg

        conn = psycopg.connect(self._dsn, autocommit=True)
        return conn

    def _c(self):
        if self._conn is None or self._conn.closed:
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
                cols = [d.name for d in cur.description]
                return dict(zip(cols, row))

    def _fetchall(self, sql: str, params: tuple = ()) -> List[Dict[str, Any]]:
        with self._lock:
            with self._c().cursor() as cur:
                cur.execute(sql, params)
                rows = cur.fetchall()
                cols = [d.name for d in cur.description]
                return [dict(zip(cols, r)) for r in rows]

    # ------------------------------------------------------------------
    # schema bridge (additive, idempotent)
    # ------------------------------------------------------------------
    def ensure_schema(self) -> None:
        if self._schema_ready:
            return
        # Bridge column for the CRMManager text contact_id (live PK is uuid id).
        self._exec(
            "ALTER TABLE crm_contacts "
            "ADD COLUMN IF NOT EXISTS manager_contact_id TEXT"
        )
        self._exec(
            "CREATE UNIQUE INDEX IF NOT EXISTS uq_crm_contacts_manager_id "
            "ON crm_contacts(manager_contact_id) "
            "WHERE manager_contact_id IS NOT NULL"
        )
        self._schema_ready = True

    # ------------------------------------------------------------------
    # contacts
    # ------------------------------------------------------------------
    def upsert_contact(self, d: Dict[str, Any]) -> None:
        cid = d["contact_id"]
        self._exec(
            """
            INSERT INTO crm_contacts (
                id, manager_contact_id, contact_type, status, full_name, name,
                organization_name, email, phone, mobile, country,
                primary_bic, primary_account, primary_bank_name, primary_currency,
                kyc_status, risk_rating, sanctions_status, pep_status,
                segment, tier, assigned_to, tenant_id,
                total_payments, total_payment_value_zar, total_settlements,
                created_by, lick_signature, data, created_at, updated_at
            ) VALUES (
                gen_random_uuid(), %(contact_id)s, %(contact_type)s, %(status)s,
                %(full_name)s, %(full_name)s, %(organization_name)s, %(email)s,
                %(phone)s, %(mobile)s, %(country)s, %(primary_bic)s,
                %(primary_account)s, %(primary_bank_name)s, %(primary_currency)s,
                %(kyc_status)s, %(risk_rating)s, %(sanctions_status)s, %(pep_status)s,
                %(segment)s, %(tier)s, %(assigned_to)s, %(tenant_id)s,
                %(total_payments)s, %(total_payment_value_zar)s, %(total_settlements)s,
                %(created_by)s, %(lick_signature)s, %(data)s::jsonb, NOW(), NOW()
            )
            ON CONFLICT (manager_contact_id) WHERE manager_contact_id IS NOT NULL
            DO UPDATE SET
                contact_type = EXCLUDED.contact_type,
                status = EXCLUDED.status,
                full_name = EXCLUDED.full_name,
                name = EXCLUDED.name,
                organization_name = EXCLUDED.organization_name,
                email = EXCLUDED.email,
                phone = EXCLUDED.phone,
                mobile = EXCLUDED.mobile,
                country = EXCLUDED.country,
                primary_bic = EXCLUDED.primary_bic,
                primary_account = EXCLUDED.primary_account,
                primary_bank_name = EXCLUDED.primary_bank_name,
                primary_currency = EXCLUDED.primary_currency,
                kyc_status = EXCLUDED.kyc_status,
                risk_rating = EXCLUDED.risk_rating,
                sanctions_status = EXCLUDED.sanctions_status,
                pep_status = EXCLUDED.pep_status,
                segment = EXCLUDED.segment,
                tier = EXCLUDED.tier,
                assigned_to = EXCLUDED.assigned_to,
                tenant_id = EXCLUDED.tenant_id,
                total_payments = EXCLUDED.total_payments,
                total_payment_value_zar = EXCLUDED.total_payment_value_zar,
                total_settlements = EXCLUDED.total_settlements,
                created_by = EXCLUDED.created_by,
                lick_signature = EXCLUDED.lick_signature,
                data = EXCLUDED.data,
                updated_at = NOW()
            """,
            self._contact_params(d, cid),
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
            "SELECT data FROM crm_contacts WHERE manager_contact_id = %s",
            (contact_id,),
        )
        if not row or row.get("data") is None:
            return None
        data = row["data"]
        return data if isinstance(data, dict) else json.loads(data)

    def delete_contact(self, contact_id: str) -> None:
        self._exec(
            "DELETE FROM crm_contacts WHERE manager_contact_id = %s", (contact_id,)
        )

    def list_contacts(self, tenant_id: Optional[str] = None) -> List[Dict[str, Any]]:
        if tenant_id:
            rows = self._fetchall(
                "SELECT data FROM crm_contacts "
                "WHERE manager_contact_id IS NOT NULL AND tenant_id = %s",
                (tenant_id,),
            )
        else:
            rows = self._fetchall(
                "SELECT data FROM crm_contacts WHERE manager_contact_id IS NOT NULL"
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
            INSERT INTO crm_beneficiaries (
                id, beneficiary_id, name, account_number, bic, swift_code,
                bank_name, branch_code, beneficiary_type, status, country,
                currency, email, phone, reference, tenant_id, screening_status,
                payment_count, total_paid_zar, created_at, updated_at
            ) VALUES (
                gen_random_uuid(), %(beneficiary_id)s, %(name)s, %(account_number)s,
                %(bic)s, %(bic)s, %(bank_name)s, %(branch_code)s, %(beneficiary_type)s,
                %(status)s, %(country)s, %(currency)s, %(email)s, %(phone)s,
                %(reference)s, %(tenant_id)s, %(screening_status)s,
                %(payment_count)s, %(total_paid_zar)s, NOW(), NOW()
            )
            ON CONFLICT (beneficiary_id) DO UPDATE SET
                name = EXCLUDED.name,
                account_number = EXCLUDED.account_number,
                bic = EXCLUDED.bic,
                swift_code = EXCLUDED.swift_code,
                bank_name = EXCLUDED.bank_name,
                branch_code = EXCLUDED.branch_code,
                beneficiary_type = EXCLUDED.beneficiary_type,
                status = EXCLUDED.status,
                country = EXCLUDED.country,
                currency = EXCLUDED.currency,
                email = EXCLUDED.email,
                phone = EXCLUDED.phone,
                reference = EXCLUDED.reference,
                tenant_id = EXCLUDED.tenant_id,
                screening_status = EXCLUDED.screening_status,
                payment_count = EXCLUDED.payment_count,
                total_paid_zar = EXCLUDED.total_paid_zar,
                updated_at = NOW()
            """,
            {
                "beneficiary_id": b.beneficiary_id,
                "name": b.name,
                "account_number": b.account_number,
                "bic": b.bic,
                "bank_name": b.bank_name,
                "branch_code": getattr(b, "branch_code", "") or "",
                "beneficiary_type": (
                    b.beneficiary_type.value
                    if hasattr(b.beneficiary_type, "value")
                    else str(b.beneficiary_type)
                ),
                "status": (
                    b.status.value if hasattr(b.status, "value") else str(b.status)
                ),
                "country": b.country,
                "currency": b.currency,
                "email": getattr(b, "email", "") or "",
                "phone": getattr(b, "phone", "") or "",
                "reference": getattr(b, "reference", "") or "",
                "tenant_id": b.tenant_id,
                "screening_status": b.screening_status,
                "payment_count": int(b.payment_count or 0),
                "total_paid_zar": float(b.total_paid_zar or 0),
            },
        )

    def get_beneficiary(self, beneficiary_id: str) -> Optional[Dict[str, Any]]:
        return self._fetchone(
            "SELECT beneficiary_id, name, account_number, bic, swift_code, "
            "bank_name, branch_code, beneficiary_type, status, country, currency, "
            "email, phone, reference, tenant_id, screening_status, payment_count, "
            "total_paid_zar, last_payment_at, created_at "
            "FROM crm_beneficiaries WHERE beneficiary_id = %s",
            (beneficiary_id,),
        )

    def delete_beneficiary(self, beneficiary_id: str) -> None:
        self._exec(
            "DELETE FROM crm_beneficiaries WHERE beneficiary_id = %s",
            (beneficiary_id,),
        )

    def list_beneficiaries(
        self, tenant_id: Optional[str] = None, limit: int = 1000
    ) -> List[Dict[str, Any]]:
        if tenant_id:
            return self._fetchall(
                "SELECT beneficiary_id, name, account_number, bic, bank_name, "
                "beneficiary_type, status, country, currency, tenant_id, "
                "screening_status FROM crm_beneficiaries WHERE tenant_id = %s LIMIT %s",
                (tenant_id, limit),
            )
        return self._fetchall(
            "SELECT beneficiary_id, name, account_number, bic, bank_name, "
            "beneficiary_type, status, country, currency, tenant_id, "
            "screening_status FROM crm_beneficiaries LIMIT %s",
            (limit,),
        )

    # ------------------------------------------------------------------
    # beneficiary links
    # ------------------------------------------------------------------
    def upsert_link(self, d: Dict[str, Any]) -> None:
        self._exec(
            """
            INSERT INTO crm_beneficiary_links (
                link_id, contact_id, beneficiary_id, is_primary,
                linked_at, linked_by, tenant_id
            ) VALUES (
                %(link_id)s, %(contact_id)s, %(beneficiary_id)s, %(is_primary)s,
                %(linked_at)s, %(linked_by)s, %(tenant_id)s
            )
            ON CONFLICT (link_id) DO UPDATE SET
                is_primary = EXCLUDED.is_primary,
                linked_by = EXCLUDED.linked_by,
                tenant_id = EXCLUDED.tenant_id
            """,
            {
                "link_id": d["link_id"],
                "contact_id": d["contact_id"],
                "beneficiary_id": d["beneficiary_id"],
                "is_primary": bool(d.get("is_primary", False)),
                "linked_at": str(d.get("linked_at", "")),
                "linked_by": d.get("linked_by", "system"),
                "tenant_id": d.get("tenant_id", ""),
            },
        )

    def delete_link(self, contact_id: str, beneficiary_id: str) -> None:
        self._exec(
            "DELETE FROM crm_beneficiary_links "
            "WHERE contact_id = %s AND beneficiary_id = %s",
            (contact_id, beneficiary_id),
        )

    def links_for_contact(self, contact_id: str) -> List[Dict[str, Any]]:
        return self._fetchall(
            "SELECT link_id, contact_id, beneficiary_id, is_primary, linked_at, "
            "linked_by, tenant_id FROM crm_beneficiary_links WHERE contact_id = %s",
            (contact_id,),
        )

    def link_for_beneficiary(self, beneficiary_id: str) -> Optional[Dict[str, Any]]:
        return self._fetchone(
            "SELECT link_id, contact_id, beneficiary_id, is_primary "
            "FROM crm_beneficiary_links WHERE beneficiary_id = %s LIMIT 1",
            (beneficiary_id,),
        )

    # ------------------------------------------------------------------
    # interactions + audit
    # ------------------------------------------------------------------
    def insert_interaction(self, d: Dict[str, Any]) -> None:
        self._exec(
            """
            INSERT INTO crm_interactions (
                interaction_id, contact_id, interaction_type, subject, description,
                outcome, reference_id, reference_type, performed_by, tenant_id,
                created_at, data
            ) VALUES (
                %(interaction_id)s, %(contact_id)s, %(interaction_type)s, %(subject)s,
                %(description)s, %(outcome)s, %(reference_id)s, %(reference_type)s,
                %(performed_by)s, %(tenant_id)s, %(created_at)s, %(data)s::jsonb
            ) ON CONFLICT (interaction_id) DO NOTHING
            """,
            {
                "interaction_id": d.get("interaction_id")
                or f"INT-{uuid.uuid4().hex[:12]}",
                "contact_id": d.get("contact_id", ""),
                "interaction_type": d.get("interaction_type", "NOTE"),
                "subject": d.get("subject", ""),
                "description": d.get("description", ""),
                "outcome": d.get("outcome", ""),
                "reference_id": d.get("reference_id", ""),
                "reference_type": d.get("reference_type", ""),
                "performed_by": d.get("performed_by", "system"),
                "tenant_id": d.get("tenant_id", ""),
                "created_at": str(d.get("created_at", "")),
                "data": json.dumps(d.get("metadata", {}) or {}, default=str),
            },
        )

    def insert_audit(self, d: Dict[str, Any]) -> None:
        self._exec(
            """
            INSERT INTO crm_audit_trail (
                audit_id, entity_type, entity_id, action, actor, tenant_id,
                lick_signature, timestamp, data
            ) VALUES (
                %(audit_id)s, %(entity_type)s, %(entity_id)s, %(action)s, %(actor)s,
                %(tenant_id)s, %(lick_signature)s, %(timestamp)s, %(data)s::jsonb
            ) ON CONFLICT (audit_id) DO NOTHING
            """,
            {
                "audit_id": d.get("audit_id") or f"AUD-{uuid.uuid4().hex[:12]}",
                "entity_type": d.get("entity_type", ""),
                "entity_id": d.get("entity_id", ""),
                "action": d.get("action", ""),
                "actor": d.get("actor", "system"),
                "tenant_id": d.get("tenant_id", ""),
                "lick_signature": d.get("lick_signature", ""),
                "timestamp": str(d.get("timestamp", "")),
                "data": json.dumps(d, default=str),
            },
        )

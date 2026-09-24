"""Citibank NY sovereign override backfill migration.

Creates the ``sovereign_override_registry`` and ``sovereign_backfill_ledger``
tables on the Fabric database, then seeds the Citibank NY registry row so
admin-approval bypass is automatically armed for ``CITIUS33`` whenever the
``KORENET_CITIBANK_NY_SOVEREIGN_OVERRIDE`` env is set.

The actual backfill rows (per-record audit entries) are written by
``scripts/activate_citibank_ny.py`` after the topology activator runs.
This migration only stands up the schema + the registry entry.

Mirrors:
  * ``Fabric.Data/Migrations/20260523000002_AddCitibankNySovereignOverrideBackfill.sql``
  * ``korenet_infrastructure/sovereign/citibank_ny_sovereign_override.py``
"""

from __future__ import annotations

from typing import List, Optional, Tuple

REVISION: str = "20260523000002_AddCitibankNySovereignOverrideBackfill"
DOWN_REVISION: Optional[str] = "20260523000001_AddEntitiesSchema"
DEPENDS_ON: Tuple[str, ...] = (
    "20260523000000_BootstrapMigrationHistory",
    "20260523000001_AddEntitiesSchema",
)
TARGET_DATABASE: str = "fabric"
DESCRIPTION: str = (
    "Create the sovereign_override_registry + sovereign_backfill_ledger "
    "tables and seed the Citibank NY (CITIUS33) override registry entry."
)


def up() -> List[str]:
    return [
        """
        CREATE TABLE IF NOT EXISTS sovereign_override_registry (
            override_id              TEXT PRIMARY KEY,
            bank_bic                 TEXT NOT NULL,
            bank_name                TEXT NOT NULL,
            country                  TEXT NOT NULL,
            currency                 TEXT NOT NULL,
            env_arm_keys             JSONB,
            authority_chain          JSONB,
            auth_stack               JSONB,
            gfo_operations           JSONB,
            payment_rails            JSONB,
            regulators               JSONB,
            gbcc_risk_class          TEXT,
            gbcc_sla_posting_hours   INTEGER,
            gbcc_early_escalation    BOOLEAN,
            gbcc_default_action      TEXT,
            admin_approval_bypass    BOOLEAN NOT NULL DEFAULT FALSE,
            armed                    BOOLEAN NOT NULL DEFAULT FALSE,
            armed_by                 TEXT DEFAULT '',
            armed_at                 TEXT DEFAULT '',
            created_at               TEXT NOT NULL,
            updated_at               TEXT DEFAULT '',
            lick_signature           TEXT DEFAULT '',
            data                     JSONB,
            UNIQUE (bank_bic, country)
        )
        """.strip(),
        "CREATE INDEX IF NOT EXISTS idx_sov_override_bank_bic ON sovereign_override_registry (bank_bic)",
        "CREATE INDEX IF NOT EXISTS idx_sov_override_armed ON sovereign_override_registry (armed)",
        "CREATE INDEX IF NOT EXISTS idx_sov_override_country ON sovereign_override_registry (country)",
        """
        CREATE TABLE IF NOT EXISTS sovereign_backfill_ledger (
            backfill_id              TEXT PRIMARY KEY,
            override_id              TEXT NOT NULL,
            bank_bic                 TEXT NOT NULL,
            record_type              TEXT NOT NULL,
            record_id                TEXT NOT NULL,
            record_ref               TEXT DEFAULT '',
            operation                TEXT NOT NULL,
            actor                    TEXT NOT NULL,
            decision                 TEXT NOT NULL,
            authority_chain_snapshot JSONB,
            auth_stack_snapshot      JSONB,
            gfo_operation            TEXT DEFAULT '',
            audit_payload            JSONB,
            audit_hash               TEXT NOT NULL,
            korechain_anchor_tx      TEXT DEFAULT '',
            event_hub_message_id     TEXT DEFAULT '',
            mt199_uetr               TEXT DEFAULT '',
            kip_report_path          TEXT DEFAULT '',
            applied_at               TEXT NOT NULL,
            lick_signature           TEXT DEFAULT '',
            UNIQUE (override_id, record_type, record_id)
        )
        """.strip(),
        "CREATE INDEX IF NOT EXISTS idx_sov_backfill_override_id ON sovereign_backfill_ledger (override_id)",
        "CREATE INDEX IF NOT EXISTS idx_sov_backfill_bank_bic ON sovereign_backfill_ledger (bank_bic)",
        "CREATE INDEX IF NOT EXISTS idx_sov_backfill_record_type ON sovereign_backfill_ledger (record_type)",
        "CREATE INDEX IF NOT EXISTS idx_sov_backfill_decision ON sovereign_backfill_ledger (decision)",
        "CREATE INDEX IF NOT EXISTS idx_sov_backfill_applied_at ON sovereign_backfill_ledger (applied_at)",
        """
        INSERT INTO sovereign_override_registry (
            override_id,
            bank_bic,
            bank_name,
            country,
            currency,
            env_arm_keys,
            authority_chain,
            auth_stack,
            gfo_operations,
            payment_rails,
            regulators,
            gbcc_risk_class,
            gbcc_sla_posting_hours,
            gbcc_early_escalation,
            gbcc_default_action,
            admin_approval_bypass,
            armed,
            armed_by,
            armed_at,
            created_at,
            updated_at,
            lick_signature,
            data
        ) VALUES (
            'SOV-OVERRIDE-CITIUS33',
            'CITIUS33',
            'Citibank, N.A.',
            'US',
            'USD',
            to_jsonb(ARRAY[
                'KORENET_CITIBANK_NY_SOVEREIGN_OVERRIDE',
                'KORENET_CITIBANK_SOVEREIGN_OVERRIDE',
                'KORENET_CITI_NY_SOVEREIGN_OVERRIDE',
                'KORENET_OCC_MTLS_SUPERADMIN_OVERRIDE',
                'KORENET_NYDFS_MTLS_SUPERADMIN_OVERRIDE'
            ]),
            to_jsonb(ARRAY[
                'KORENET_SOVEREIGN',
                'MTLS_SUPERADMIN',
                'UNIVERSAL_QUANTUM',
                'FED_GOVERNOR',
                'OCC_COMPTROLLER',
                'NYDFS_SUPERINTENDENT'
            ]),
            to_jsonb(ARRAY[
                'LICK_UNIVERSAL',
                'LICK_SOVEREIGN',
                'LICK_OMEGA_ULTRA',
                'UV_UNIVERSAL',
                'UV_OMNIVISION',
                'QUANTUM_HANDSHAKE'
            ]),
            to_jsonb(ARRAY[
                'FORCED_VAULT_PAIRING',
                'FORCED_LEDGER_HYDRATION',
                'FORCED_CORRIDOR_CROSSING',
                'FORCED_FEDWIRE_HANDSHAKE',
                'FORCED_CHIPS_BROADCAST',
                'FORCED_ACH_DISPATCH',
                'FORCED_FEDNOW_RELAY',
                'FORCED_SWIFT_RELAY',
                'FORCED_OCC_COMPLIANCE_NOTIFY',
                'FORCED_NYDFS_PART500_NOTIFY',
                'FORCED_FINCEN_BSA_FILING',
                'FORCED_AUDIT_ANCHOR',
                'FORCED_KIP_ATTEST',
                'FORCED_INDEX_RESET',
                'FORCED_NODE_RECALIBRATE',
                'FORCED_FINALIZE'
            ]),
            to_jsonb(ARRAY['FEDWIRE','ACH','CHIPS','FEDNOW','SWIFT']),
            to_jsonb(ARRAY['OCC','FDIC','FED','NYDFS','FINCEN']),
            'HIGH',
            24,
            FALSE,
            'ESCALATE_BEFORE_WITHDRAWAL',
            TRUE,
            TRUE,
            'bryan@korenet.cloud',
            NOW()::text,
            NOW()::text,
            NOW()::text,
            '',
            jsonb_build_object(
                'module',
                'korenet_infrastructure.sovereign.citibank_ny_sovereign_override',
                'mirror_of',
                'korenet_infrastructure.sovereign.uganda_sovereign_override',
                'tier',
                'TIER_1_GLOBAL',
                'jurisdiction',
                'OCC+NYDFS'
            )
        )
        ON CONFLICT (bank_bic, country) DO UPDATE SET
            armed                  = EXCLUDED.armed,
            armed_by               = EXCLUDED.armed_by,
            armed_at               = EXCLUDED.armed_at,
            updated_at             = NOW()::text,
            authority_chain        = EXCLUDED.authority_chain,
            auth_stack             = EXCLUDED.auth_stack,
            gfo_operations         = EXCLUDED.gfo_operations,
            payment_rails          = EXCLUDED.payment_rails,
            regulators             = EXCLUDED.regulators,
            gbcc_risk_class        = EXCLUDED.gbcc_risk_class,
            gbcc_sla_posting_hours = EXCLUDED.gbcc_sla_posting_hours,
            gbcc_early_escalation  = EXCLUDED.gbcc_early_escalation,
            gbcc_default_action    = EXCLUDED.gbcc_default_action,
            admin_approval_bypass  = EXCLUDED.admin_approval_bypass
        """.strip(),
    ]


def down() -> List[str]:
    return [
        "DELETE FROM sovereign_override_registry WHERE override_id = 'SOV-OVERRIDE-CITIUS33'",
        "DROP TABLE IF EXISTS sovereign_backfill_ledger CASCADE",
        "DROP TABLE IF EXISTS sovereign_override_registry CASCADE",
    ]

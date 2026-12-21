"""Citibank NY sovereign override backfill migration.

Creates the ``sovereign_override_registry`` and ``sovereign_backfill_ledger``
tables in the ``fabric`` schema of the consolidated ``KoreNetProd`` Azure SQL
database, then seeds the Citibank NY registry row so admin-approval bypass is
automatically armed for ``CITIUS33`` whenever the
``KORENET_CITIBANK_NY_SOVEREIGN_OVERRIDE`` env is set.

The actual backfill rows (per-record audit entries) are written by
``Scripts/activate_citibank_ny.py`` after the topology activator runs.
This migration only stands up the schema + the registry entry.

Related artifacts:
  * PostgreSQL counterpart: ``db/postgres/migrations/20260523000002_AddCitibankNySovereignOverrideBackfill.sql``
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
TARGET_SCHEMA: str = "fabric"
DESCRIPTION: str = (
    "Create the sovereign_override_registry + sovereign_backfill_ledger "
    "tables and seed the Citibank NY (CITIUS33) override registry entry."
)

SCHEMA = TARGET_SCHEMA


def up() -> List[str]:
    return [
        f"""
        IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'{SCHEMA}')
            EXEC(N'CREATE SCHEMA {SCHEMA}')
        """.strip(),
        f"""
        IF OBJECT_ID(N'{SCHEMA}.sovereign_override_registry', 'U') IS NULL
        CREATE TABLE {SCHEMA}.sovereign_override_registry (
            override_id              NVARCHAR(450) PRIMARY KEY,
            bank_bic                 NVARCHAR(64) NOT NULL,
            bank_name                NVARCHAR(512) NOT NULL,
            country                  NVARCHAR(64) NOT NULL,
            currency                 NVARCHAR(16) NOT NULL,
            env_arm_keys             NVARCHAR(MAX),
            authority_chain          NVARCHAR(MAX),
            auth_stack               NVARCHAR(MAX),
            gfo_operations           NVARCHAR(MAX),
            payment_rails            NVARCHAR(MAX),
            regulators               NVARCHAR(MAX),
            gbcc_risk_class          NVARCHAR(64),
            gbcc_sla_posting_hours   INT,
            gbcc_early_escalation    BIT,
            gbcc_default_action      NVARCHAR(128),
            admin_approval_bypass    BIT NOT NULL DEFAULT 0,
            armed                    BIT NOT NULL DEFAULT 0,
            armed_by                 NVARCHAR(256) DEFAULT '',
            armed_at                 NVARCHAR(64) DEFAULT '',
            created_at               NVARCHAR(64) NOT NULL,
            updated_at               NVARCHAR(64) DEFAULT '',
            lick_signature           NVARCHAR(MAX) DEFAULT '',
            data                     NVARCHAR(MAX),
            UNIQUE (bank_bic, country)
        )
        """.strip(),
        f"""
        IF NOT EXISTS (SELECT 1 FROM sys.indexes
                       WHERE name = N'idx_sov_override_bank_bic'
                         AND object_id = OBJECT_ID(N'{SCHEMA}.sovereign_override_registry'))
        CREATE INDEX idx_sov_override_bank_bic ON {SCHEMA}.sovereign_override_registry (bank_bic)
        """.strip(),
        f"""
        IF NOT EXISTS (SELECT 1 FROM sys.indexes
                       WHERE name = N'idx_sov_override_armed'
                         AND object_id = OBJECT_ID(N'{SCHEMA}.sovereign_override_registry'))
        CREATE INDEX idx_sov_override_armed ON {SCHEMA}.sovereign_override_registry (armed)
        """.strip(),
        f"""
        IF NOT EXISTS (SELECT 1 FROM sys.indexes
                       WHERE name = N'idx_sov_override_country'
                         AND object_id = OBJECT_ID(N'{SCHEMA}.sovereign_override_registry'))
        CREATE INDEX idx_sov_override_country ON {SCHEMA}.sovereign_override_registry (country)
        """.strip(),
        f"""
        IF OBJECT_ID(N'{SCHEMA}.sovereign_backfill_ledger', 'U') IS NULL
        CREATE TABLE {SCHEMA}.sovereign_backfill_ledger (
            backfill_id              NVARCHAR(450) PRIMARY KEY,
            override_id              NVARCHAR(200) NOT NULL,
            bank_bic                 NVARCHAR(64) NOT NULL,
            record_type              NVARCHAR(64) NOT NULL,
            record_id                NVARCHAR(150) NOT NULL,
            record_ref               NVARCHAR(256) DEFAULT '',
            operation                NVARCHAR(64) NOT NULL,
            actor                    NVARCHAR(256) NOT NULL,
            decision                 NVARCHAR(64) NOT NULL,
            authority_chain_snapshot NVARCHAR(MAX),
            auth_stack_snapshot      NVARCHAR(MAX),
            gfo_operation            NVARCHAR(128) DEFAULT '',
            audit_payload            NVARCHAR(MAX),
            audit_hash               NVARCHAR(128) NOT NULL,
            korechain_anchor_tx      NVARCHAR(256) DEFAULT '',
            event_hub_message_id     NVARCHAR(256) DEFAULT '',
            mt199_uetr               NVARCHAR(64) DEFAULT '',
            kip_report_path          NVARCHAR(1024) DEFAULT '',
            applied_at               NVARCHAR(64) NOT NULL,
            lick_signature           NVARCHAR(MAX) DEFAULT '',
            UNIQUE (override_id, record_type, record_id)
        )
        """.strip(),
        f"""
        IF NOT EXISTS (SELECT 1 FROM sys.indexes
                       WHERE name = N'idx_sov_backfill_override_id'
                         AND object_id = OBJECT_ID(N'{SCHEMA}.sovereign_backfill_ledger'))
        CREATE INDEX idx_sov_backfill_override_id ON {SCHEMA}.sovereign_backfill_ledger (override_id)
        """.strip(),
        f"""
        IF NOT EXISTS (SELECT 1 FROM sys.indexes
                       WHERE name = N'idx_sov_backfill_bank_bic'
                         AND object_id = OBJECT_ID(N'{SCHEMA}.sovereign_backfill_ledger'))
        CREATE INDEX idx_sov_backfill_bank_bic ON {SCHEMA}.sovereign_backfill_ledger (bank_bic)
        """.strip(),
        f"""
        IF NOT EXISTS (SELECT 1 FROM sys.indexes
                       WHERE name = N'idx_sov_backfill_record_type'
                         AND object_id = OBJECT_ID(N'{SCHEMA}.sovereign_backfill_ledger'))
        CREATE INDEX idx_sov_backfill_record_type ON {SCHEMA}.sovereign_backfill_ledger (record_type)
        """.strip(),
        f"""
        IF NOT EXISTS (SELECT 1 FROM sys.indexes
                       WHERE name = N'idx_sov_backfill_decision'
                         AND object_id = OBJECT_ID(N'{SCHEMA}.sovereign_backfill_ledger'))
        CREATE INDEX idx_sov_backfill_decision ON {SCHEMA}.sovereign_backfill_ledger (decision)
        """.strip(),
        f"""
        IF NOT EXISTS (SELECT 1 FROM sys.indexes
                       WHERE name = N'idx_sov_backfill_applied_at'
                         AND object_id = OBJECT_ID(N'{SCHEMA}.sovereign_backfill_ledger'))
        CREATE INDEX idx_sov_backfill_applied_at ON {SCHEMA}.sovereign_backfill_ledger (applied_at)
        """.strip(),
        # Upsert keyed on (bank_bic, country) — ported from the PostgreSQL
        # conflict-target update to a guarded T-SQL MERGE on the natural key.
        f"""
        MERGE {SCHEMA}.sovereign_override_registry WITH (HOLDLOCK) AS target
        USING (
            SELECT
                'SOV-OVERRIDE-CITIUS33' AS override_id,
                'CITIUS33' AS bank_bic,
                'Citibank, N.A.' AS bank_name,
                'US' AS country,
                'USD' AS currency,
                N'["KORENET_CITIBANK_NY_SOVEREIGN_OVERRIDE","KORENET_CITIBANK_SOVEREIGN_OVERRIDE","KORENET_CITI_NY_SOVEREIGN_OVERRIDE","KORENET_OCC_MTLS_SUPERADMIN_OVERRIDE","KORENET_NYDFS_MTLS_SUPERADMIN_OVERRIDE"]' AS env_arm_keys,
                N'["KORENET_SOVEREIGN","MTLS_SUPERADMIN","UNIVERSAL_QUANTUM","FED_GOVERNOR","OCC_COMPTROLLER","NYDFS_SUPERINTENDENT"]' AS authority_chain,
                N'["LICK_UNIVERSAL","LICK_SOVEREIGN","LICK_OMEGA_ULTRA","UV_UNIVERSAL","UV_OMNIVISION","QUANTUM_HANDSHAKE"]' AS auth_stack,
                N'["FORCED_VAULT_PAIRING","FORCED_LEDGER_HYDRATION","FORCED_CORRIDOR_CROSSING","FORCED_FEDWIRE_HANDSHAKE","FORCED_CHIPS_BROADCAST","FORCED_ACH_DISPATCH","FORCED_FEDNOW_RELAY","FORCED_SWIFT_RELAY","FORCED_OCC_COMPLIANCE_NOTIFY","FORCED_NYDFS_PART500_NOTIFY","FORCED_FINCEN_BSA_FILING","FORCED_AUDIT_ANCHOR","FORCED_KIP_ATTEST","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE"]' AS gfo_operations,
                N'["FEDWIRE","ACH","CHIPS","FEDNOW","SWIFT"]' AS payment_rails,
                N'["OCC","FDIC","FED","NYDFS","FINCEN"]' AS regulators,
                'HIGH' AS gbcc_risk_class,
                24 AS gbcc_sla_posting_hours,
                CAST(0 AS BIT) AS gbcc_early_escalation,
                'ESCALATE_BEFORE_WITHDRAWAL' AS gbcc_default_action,
                CAST(1 AS BIT) AS admin_approval_bypass,
                CAST(1 AS BIT) AS armed,
                'bryan@korenet.cloud' AS armed_by,
                CONVERT(NVARCHAR(64), SYSDATETIMEOFFSET(), 126) AS armed_at,
                CONVERT(NVARCHAR(64), SYSDATETIMEOFFSET(), 126) AS created_at,
                CONVERT(NVARCHAR(64), SYSDATETIMEOFFSET(), 126) AS updated_at,
                '' AS lick_signature,
                N'{{"module":"korenet_infrastructure.sovereign.citibank_ny_sovereign_override","mirror_of":"korenet_infrastructure.sovereign.uganda_sovereign_override","tier":"TIER_1_GLOBAL","jurisdiction":"OCC+NYDFS"}}' AS data
        ) AS source
        ON target.bank_bic = source.bank_bic AND target.country = source.country
        WHEN MATCHED THEN UPDATE SET
            armed                  = source.armed,
            armed_by               = source.armed_by,
            armed_at               = source.armed_at,
            updated_at             = source.updated_at,
            authority_chain        = source.authority_chain,
            auth_stack             = source.auth_stack,
            gfo_operations         = source.gfo_operations,
            payment_rails          = source.payment_rails,
            regulators             = source.regulators,
            gbcc_risk_class        = source.gbcc_risk_class,
            gbcc_sla_posting_hours = source.gbcc_sla_posting_hours,
            gbcc_early_escalation  = source.gbcc_early_escalation,
            gbcc_default_action    = source.gbcc_default_action,
            admin_approval_bypass  = source.admin_approval_bypass
        WHEN NOT MATCHED THEN INSERT (
            override_id, bank_bic, bank_name, country, currency,
            env_arm_keys, authority_chain, auth_stack, gfo_operations,
            payment_rails, regulators, gbcc_risk_class,
            gbcc_sla_posting_hours, gbcc_early_escalation,
            gbcc_default_action, admin_approval_bypass, armed,
            armed_by, armed_at, created_at, updated_at,
            lick_signature, data
        ) VALUES (
            source.override_id, source.bank_bic, source.bank_name,
            source.country, source.currency, source.env_arm_keys,
            source.authority_chain, source.auth_stack, source.gfo_operations,
            source.payment_rails, source.regulators, source.gbcc_risk_class,
            source.gbcc_sla_posting_hours, source.gbcc_early_escalation,
            source.gbcc_default_action, source.admin_approval_bypass,
            source.armed, source.armed_by, source.armed_at, source.created_at,
            source.updated_at, source.lick_signature, source.data
        );
        """.strip(),
    ]


def down() -> List[str]:
    return [
        f"DELETE FROM {SCHEMA}.sovereign_override_registry WHERE override_id = 'SOV-OVERRIDE-CITIUS33'",
        f"IF OBJECT_ID(N'{SCHEMA}.sovereign_backfill_ledger', 'U') IS NOT NULL DROP TABLE {SCHEMA}.sovereign_backfill_ledger",
        f"IF OBJECT_ID(N'{SCHEMA}.sovereign_override_registry', 'U') IS NOT NULL DROP TABLE {SCHEMA}.sovereign_override_registry",
    ]

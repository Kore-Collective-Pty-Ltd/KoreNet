-- D4 (owner-approved 2026-10-12): CRM-owned PNR go-live anchor table for KoreNetProd.
-- Prepared, not applied. Run only through the approved CRM migration runbook with
-- PNR preflight, after 002_crm_prod_alignment.sql. Never at application startup.
--
-- Creates crm.crm_pnr_go_live_anchor with the CRM contract shape (same DDL as
-- 001). The legacy crm.crm_pnr_go_live_state table (id uniqueidentifier, state,
-- kill_switch_armed, ...) is NOT read, altered or dropped; it is not gate state.
-- The anchor is a mirror written by KoreOps.PNR.Module; the PNR module remains
-- authoritative. Its row is carried over from PostgreSQL by the D8 cutover re-sync
-- or re-anchored on the next PNR state change.
--
-- Stamps crm-main-sqlserver-v1 because, after 002 and this script (004), the schema
-- satisfies main_schema_contract.json (with the D2 datetime2-as-UTC rule).
-- The stamp is schema readiness only, not data parity.

SET XACT_ABORT ON;

BEGIN TRANSACTION;

IF COL_LENGTH(N'crm.crm_card_fund_settlements', N'apo_visible_at') IS NULL
    OR OBJECT_ID(N'crm.crm_sql_schema_versions', N'U') IS NULL
    THROW 50001, N'002_crm_prod_alignment.sql must be applied before 004', 1;

IF OBJECT_ID(N'crm.crm_pnr_go_live_anchor', N'U') IS NULL
BEGIN
CREATE TABLE crm.[crm_pnr_go_live_anchor] (
    id SMALLINT PRIMARY KEY,
    go_live_status NVARCHAR(MAX) NOT NULL,
    correlation_id NVARCHAR(MAX),
    source NVARCHAR(MAX),
    metadata NVARCHAR(MAX) DEFAULT CAST('{}' AS NVARCHAR(MAX)),
    updated_at DATETIMEOFFSET(6) DEFAULT SYSUTCDATETIME()
);
END;

IF NOT EXISTS (SELECT 1 FROM crm.crm_sql_schema_versions WHERE version = N'crm-main-sqlserver-v1')
    INSERT INTO crm.crm_sql_schema_versions (version) VALUES (N'crm-main-sqlserver-v1');

COMMIT TRANSACTION;

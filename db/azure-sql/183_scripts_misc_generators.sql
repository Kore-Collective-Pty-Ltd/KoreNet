-- 183_scripts_misc_generators.sql
-- pg2sql wave 2 (p18-scripts-misc-root-generators).
--
-- Quarantine + audit tables used by the owner-gated `--apply --confirm APPLY`
-- path of Scripts/reconcile_simulated_placeholder_hashes.py (W5 reconciler).
-- PostgreSQL equivalents were created at runtime by the script
-- (public.payment_mirror_tranche_quarantine / ..._reconciliation_audit);
-- on Azure SQL they are migration-owned and the script fails closed when
-- they are absent. Source table: dbo.payment_mirror_tranches
-- (KorePaymentMirror.Module/Services/SqlTrancheRepository.cs).
--
-- Idempotent. NOT applied by the porting worker.

IF OBJECT_ID(N'dbo.payment_mirror_tranche_quarantine', 'U') IS NULL
CREATE TABLE [dbo].[payment_mirror_tranche_quarantine] (
    [uetr]               NVARCHAR(450)  NOT NULL,
    [quarantined_at]     DATETIMEOFFSET NOT NULL
        CONSTRAINT [DF_pmt_quarantine_quarantined_at] DEFAULT SYSDATETIMEOFFSET(),
    [reason]             NVARCHAR(MAX)  NOT NULL,
    [original_tx_hashes] NVARCHAR(MAX)  NOT NULL,
    CONSTRAINT [PK_payment_mirror_tranche_quarantine] PRIMARY KEY ([uetr]),
    CONSTRAINT [CK_pmt_quarantine_original_tx_hashes_json]
        CHECK (ISJSON([original_tx_hashes]) = 1)
);

IF OBJECT_ID(N'dbo.payment_mirror_tranche_reconciliation_audit', 'U') IS NULL
CREATE TABLE [dbo].[payment_mirror_tranche_reconciliation_audit] (
    [id]         BIGINT IDENTITY(1,1) NOT NULL,
    [uetr]       NVARCHAR(450)  NOT NULL,
    [field]      NVARCHAR(128)  NOT NULL,
    [old_value]  NVARCHAR(MAX)  NULL,
    [new_value]  NVARCHAR(MAX)  NULL,
    [applied_at] DATETIMEOFFSET NOT NULL
        CONSTRAINT [DF_pmt_recon_audit_applied_at] DEFAULT SYSDATETIMEOFFSET(),
    [applied_by] NVARCHAR(256)  NOT NULL
        CONSTRAINT [DF_pmt_recon_audit_applied_by] DEFAULT SUSER_SNAME(),
    CONSTRAINT [PK_payment_mirror_tranche_reconciliation_audit] PRIMARY KEY ([id])
);

IF NOT EXISTS (
    SELECT 1 FROM sys.indexes
    WHERE name = N'IX_pmt_recon_audit_uetr'
      AND object_id = OBJECT_ID(N'dbo.payment_mirror_tranche_reconciliation_audit')
)
CREATE INDEX [IX_pmt_recon_audit_uetr]
    ON [dbo].[payment_mirror_tranche_reconciliation_audit] ([uetr]);

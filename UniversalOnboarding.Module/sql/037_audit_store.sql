-- =====================================================================
-- Universal Onboarding Factory — §57 Master Quantum Sovereign Global Audit
-- Fragment 037: query-store covering indexes on audit.audit_events.
-- Engine: Microsoft SQL Server 2022+ / Azure SQL Database ONLY.
-- Idempotent: every statement is guarded IF NOT EXISTS.
--
-- These covering variants serve the AuditQueryService hot paths and
-- supersede the narrow row-locator indexes created in
-- 001_universal_onboarding_mssql.sql (IX_audit_onboarding,
-- IX_audit_correlation) — the originals may be dropped once this fragment
-- is deployed; they are left in place for rolling-upgrade safety.
-- =====================================================================
SET NOCOUNT ON;
GO

-- Hot path: GET /api/audit?onboardingId=&from=&to= and
-- GET /api/audit/verify/{onboardingId} (chain replay ordered by id/time).
-- Includes carry every column the verification read touches so the replay
-- never leaves the index.
IF NOT EXISTS (SELECT 1 FROM sys.indexes
    WHERE name = N'IX_audit_onboarding_cover'
      AND object_id = OBJECT_ID(N'audit.audit_events'))
BEGIN
    CREATE NONCLUSTERED INDEX IX_audit_onboarding_cover
        ON audit.audit_events (onboarding_id, occurred_at)
        INCLUDE (action, correlation_id, actor, event_hash, previous_event_hash);
END
GO

-- Hot path: GET /api/audit/correlation/{id} — end-to-end request trace.
IF NOT EXISTS (SELECT 1 FROM sys.indexes
    WHERE name = N'IX_audit_correlation_cover'
      AND object_id = OBJECT_ID(N'audit.audit_events'))
BEGIN
    CREATE NONCLUSTERED INDEX IX_audit_correlation_cover
        ON audit.audit_events (correlation_id)
        INCLUDE (onboarding_id, occurred_at, action, actor);
END
GO

-- Hot path: GET /api/audit?actor=&tenantId= slices and the coverage
-- action-histogram scan.
IF NOT EXISTS (SELECT 1 FROM sys.indexes
    WHERE name = N'IX_audit_tenant_actor'
      AND object_id = OBJECT_ID(N'audit.audit_events'))
BEGIN
    CREATE NONCLUSTERED INDEX IX_audit_tenant_actor
        ON audit.audit_events (tenant_id, actor, occurred_at)
        INCLUDE (onboarding_id, action, correlation_id);
END
GO

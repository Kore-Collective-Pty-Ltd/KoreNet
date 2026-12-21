-- omega-evidence-expiry-backfill.sql — one-time operational backfill (MQSGA wave 3)
--
-- PURPOSE
--   Rows ingested before retention classes existed carry expires_at = NULL and
--   can never lapse — 121k+ rows, 99%+ of them continuously regenerated probe
--   noise. This script assigns expires_at = issued_at + class retention to
--   rows that have none, using the same classes as OmegaEvidenceRetention:
--
--     self-probe scope / RUNTIME_HEALTH / OPERATIONAL_MONITORING  ->  24 hours
--     SECURITY_SCAN                                               ->  30 days
--     everything else                                             ->  90 days
--
-- HARD PREREQUISITE — READ BEFORE RUNNING
--   The deployed worker MUST be running the wave-3 sweep (batched per-capability
--   drift with lapse detection) before any row is allowed to expire. The pre-
--   wave-3 sweep raises one drift row PER EVIDENCE ITEM: running this backfill
--   against a pre-wave-3 worker floods omega_drift_signals with ~100k rows in
--   a single sweep. Verify the deployed image digest post-dates the wave-3
--   commit before executing. There is no partial credit on this ordering.
--
-- WHAT HAPPENS WHEN IT RUNS (post-wave-3 worker)
--   Probe rows written days ago expire immediately in the first sweep. Because
--   probes write fresh rows every 15 minutes, lapse detection finds valid
--   unexpired replacements for healthy capabilities and raises NO drift — the
--   noise retires silently. Where a capability's probes have genuinely stopped,
--   the evidence base really has lapsed and one batched drift row per
--   capability is the correct signal.
--
-- Idempotent: only NULL rows are touched. Batched to keep transactions small.
-- Run with sqlcmd/pyodbc against KoreNetProd. Estimated rows: ~120k, mostly
-- probe scope.

SET NOCOUNT ON;

DECLARE @batch INT = 5000;
DECLARE @done INT = 0;
DECLARE @total INT = 0;

-- ---- class 1: continuous signals — 24h from issuance ------------------------
WHILE 1 = 1
BEGIN
    UPDATE TOP (@batch) certification.omega_evidence_items
    SET expires_at = DATEADD(hour, 24, issued_at)
    WHERE expires_at IS NULL
      AND issued_at IS NOT NULL
      AND ((scope = 'self-probe' AND provenance = 'INTERNAL_GENERATED')
           OR evidence_type IN ('RUNTIME_HEALTH', 'OPERATIONAL_MONITORING'));
    SET @done = @@ROWCOUNT;
    SET @total += @done;
    IF @done = 0 BREAK;
END
PRINT 'continuous-signal rows backfilled: ' + CAST(@total AS varchar(12));

-- ---- class 2: security scans — 30 days --------------------------------------
SET @total = 0;
WHILE 1 = 1
BEGIN
    UPDATE TOP (@batch) certification.omega_evidence_items
    SET expires_at = DATEADD(day, 30, issued_at)
    WHERE expires_at IS NULL
      AND issued_at IS NOT NULL
      AND evidence_type = 'SECURITY_SCAN';
    SET @done = @@ROWCOUNT;
    SET @total += @done;
    IF @done = 0 BREAK;
END
PRINT 'security-scan rows backfilled: ' + CAST(@total AS varchar(12));

-- ---- class 3: everything else — the 90-day certification horizon ------------
SET @total = 0;
WHILE 1 = 1
BEGIN
    UPDATE TOP (@batch) certification.omega_evidence_items
    SET expires_at = DATEADD(day, 90, issued_at)
    WHERE expires_at IS NULL
      AND issued_at IS NOT NULL;
    SET @done = @@ROWCOUNT;
    SET @total += @done;
    IF @done = 0 BREAK;
END
PRINT 'certification-horizon rows backfilled: ' + CAST(@total AS varchar(12));

-- Rows with NULL issued_at (should not exist — the column is populated at
-- ingestion) are deliberately untouched: inventing an issuance date for
-- evidence whose observation time is unknown would be fabrication, and an
-- immortal unknown is more honest than a synthetic one. Count them loudly.
DECLARE @undated INT;
SELECT @undated = COUNT(*) FROM certification.omega_evidence_items
WHERE expires_at IS NULL AND issued_at IS NULL;
PRINT 'rows left immortal because issued_at is null (investigate if non-zero): '
    + CAST(@undated AS varchar(12));

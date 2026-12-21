-- dc18: expose the canonical ledger_finality write model through the sentinel
-- schema consumed by Fabric.Data's sentinel projection. Synonyms keep one
-- authoritative store and avoid duplicating finality state across schemas.
-- Idempotent; existing sentinel tables are never replaced.
IF SCHEMA_ID(N'sentinel') IS NULL
    EXEC(N'CREATE SCHEMA [sentinel]');
GO
IF OBJECT_ID(N'ledger_finality.transactions', N'U') IS NOT NULL AND OBJECT_ID(N'sentinel.transactions', N'U') IS NULL AND NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='transactions' AND schema_id=SCHEMA_ID('sentinel'))
    EXEC(N'CREATE SYNONYM [sentinel].[transactions] FOR [ledger_finality].[transactions]');
IF OBJECT_ID(N'ledger_finality.state_transitions', N'U') IS NOT NULL AND OBJECT_ID(N'sentinel.state_transitions', N'U') IS NULL AND NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='state_transitions' AND schema_id=SCHEMA_ID('sentinel'))
    EXEC(N'CREATE SYNONYM [sentinel].[state_transitions] FOR [ledger_finality].[state_transitions]');
IF OBJECT_ID(N'ledger_finality.posting_attestations', N'U') IS NOT NULL AND OBJECT_ID(N'sentinel.posting_attestations', N'U') IS NULL AND NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='posting_attestations' AND schema_id=SCHEMA_ID('sentinel'))
    EXEC(N'CREATE SYNONYM [sentinel].[posting_attestations] FOR [ledger_finality].[posting_attestations]');
IF OBJECT_ID(N'ledger_finality.hard_sla_clock_entries', N'U') IS NOT NULL AND OBJECT_ID(N'sentinel.hard_sla_clock_entries', N'U') IS NULL AND NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='hard_sla_clock_entries' AND schema_id=SCHEMA_ID('sentinel'))
    EXEC(N'CREATE SYNONYM [sentinel].[hard_sla_clock_entries] FOR [ledger_finality].[hard_sla_clock_entries]');
IF OBJECT_ID(N'ledger_finality.regulator_bundles', N'U') IS NOT NULL AND OBJECT_ID(N'sentinel.regulator_bundles', N'U') IS NULL AND NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='regulator_bundles' AND schema_id=SCHEMA_ID('sentinel'))
    EXEC(N'CREATE SYNONYM [sentinel].[regulator_bundles] FOR [ledger_finality].[regulator_bundles]');
IF OBJECT_ID(N'ledger_finality.narrative_locks', N'U') IS NOT NULL AND OBJECT_ID(N'sentinel.narrative_locks', N'U') IS NULL AND NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='narrative_locks' AND schema_id=SCHEMA_ID('sentinel'))
    EXEC(N'CREATE SYNONYM [sentinel].[narrative_locks] FOR [ledger_finality].[narrative_locks]');
IF OBJECT_ID(N'ledger_finality.pattern_exposure_reports', N'U') IS NOT NULL AND OBJECT_ID(N'sentinel.pattern_exposure_reports', N'U') IS NULL AND NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='pattern_exposure_reports' AND schema_id=SCHEMA_ID('sentinel'))
    EXEC(N'CREATE SYNONYM [sentinel].[pattern_exposure_reports] FOR [ledger_finality].[pattern_exposure_reports]');
IF OBJECT_ID(N'ledger_finality.pattern_trackers', N'U') IS NOT NULL AND OBJECT_ID(N'sentinel.pattern_trackers', N'U') IS NULL AND NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='pattern_trackers' AND schema_id=SCHEMA_ID('sentinel'))
    EXEC(N'CREATE SYNONYM [sentinel].[pattern_trackers] FOR [ledger_finality].[pattern_trackers]');
IF OBJECT_ID(N'ledger_finality.violation_events', N'U') IS NOT NULL AND OBJECT_ID(N'sentinel.violation_events', N'U') IS NULL AND NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='violation_events' AND schema_id=SCHEMA_ID('sentinel'))
    EXEC(N'CREATE SYNONYM [sentinel].[violation_events] FOR [ledger_finality].[violation_events]');
IF OBJECT_ID(N'ledger_finality.auto_action_logs', N'U') IS NOT NULL AND OBJECT_ID(N'sentinel.auto_action_logs', N'U') IS NULL AND NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='auto_action_logs' AND schema_id=SCHEMA_ID('sentinel'))
    EXEC(N'CREATE SYNONYM [sentinel].[auto_action_logs] FOR [ledger_finality].[auto_action_logs]');
IF OBJECT_ID(N'ledger_finality.spendability_tests', N'U') IS NOT NULL AND OBJECT_ID(N'sentinel.spendability_tests', N'U') IS NULL AND NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='spendability_tests' AND schema_id=SCHEMA_ID('sentinel'))
    EXEC(N'CREATE SYNONYM [sentinel].[spendability_tests] FOR [ledger_finality].[spendability_tests]');
IF OBJECT_ID(N'ledger_finality.replay_settlement_records', N'U') IS NOT NULL AND OBJECT_ID(N'sentinel.replay_settlement_records', N'U') IS NULL AND NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name='replay_settlement_records' AND schema_id=SCHEMA_ID('sentinel'))
    EXEC(N'CREATE SYNONYM [sentinel].[replay_settlement_records] FOR [ledger_finality].[replay_settlement_records]');
GO

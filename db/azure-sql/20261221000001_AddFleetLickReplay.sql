-- 20261221000001_AddFleetLickReplay.sql
-- Fleet LICK replay protection: shared single-use signature window for all
-- FastAPI replicas. The runtime identity has DML on schema auth but no
-- CREATE TABLE permission, so this additive migration is applied out-of-band
-- like the rest of db/azure-sql.
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = 'auth')
    EXEC('CREATE SCHEMA [auth]');
GO
IF OBJECT_ID(N'auth.fleet_lick_replay', 'U') IS NULL
CREATE TABLE [auth].[fleet_lick_replay] (
    [sig_hash] nvarchar(255) NOT NULL,
    [first_seen] nvarchar(255) NOT NULL,
    CONSTRAINT [PK_fleet_lick_replay] PRIMARY KEY ([sig_hash])
);
GO

-- Migration: AddFabricSchemaWatchdog
-- Created: 2026-11-29
-- Description: Watchdog consolidated schema (watchdog.*) -
--   generated from the EF Core SQL Server model (dotnet ef dbcontext script)
--   so column types, nullability, precision, defaults, keys and indexes match the
--   runtime mapping exactly (Watchdog* entities, FabricDbContext.Watchdog.cs / WatchdogConfigurations.cs.)
--   Every statement is additive and idempotent: IF OBJECT_ID / IF NOT EXISTS
--   guards make re-application a no-op, and pre-existing tables left behind by the
--   module-private migrations are never touched. Splitter-safe for
--   Scripts/_apply_module_ddl_sqlserver.py: no interior line ends with a semicolon.

IF SCHEMA_ID(N'watchdog') IS NULL
EXEC(N'CREATE SCHEMA [watchdog]');


IF OBJECT_ID(N'watchdog.health_check_history', N'U') IS NULL
CREATE TABLE [watchdog].[health_check_history] (
    [id] bigint NOT NULL IDENTITY,
    [service_id] nvarchar(100) NOT NULL,
    [status] nvarchar(50) NOT NULL,
    [response_time] bigint NOT NULL,
    [message] nvarchar(1000) NOT NULL,
    [checked_at] datetime2 NOT NULL,
    CONSTRAINT [PK_health_check_history] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'watchdog.service_metrics', N'U') IS NULL
CREATE TABLE [watchdog].[service_metrics] (
    [id] bigint NOT NULL IDENTITY,
    [service_id] nvarchar(100) NOT NULL,
    [service_name] nvarchar(200) NOT NULL,
    [total_checks] bigint NOT NULL,
    [successful_checks] bigint NOT NULL,
    [failed_checks] bigint NOT NULL,
    [average_response_time] float NOT NULL,
    [last_response_time] bigint NOT NULL,
    [last_status] nvarchar(50) NOT NULL,
    [priority] nvarchar(50) NOT NULL,
    [endpoint] nvarchar(500) NOT NULL,
    [last_checked] datetime2 NOT NULL,
    [created_at] datetime2 NOT NULL,
    [updated_at] datetime2 NOT NULL,
    CONSTRAINT [PK_service_metrics] PRIMARY KEY ([id])
);

IF OBJECT_ID(N'watchdog.system_health_snapshots', N'U') IS NULL
CREATE TABLE [watchdog].[system_health_snapshots] (
    [id] bigint NOT NULL IDENTITY,
    [overall_health] nvarchar(50) NOT NULL,
    [total_services] int NOT NULL,
    [healthy_services] int NOT NULL,
    [degraded_services] int NOT NULL,
    [unhealthy_services] int NOT NULL,
    [snapshot_data] nvarchar(max) NOT NULL DEFAULT N'{}',
    [created_at] datetime2 NOT NULL,
    CONSTRAINT [PK_system_health_snapshots] PRIMARY KEY ([id])
);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_health_check_history_checked_at' AND object_id = OBJECT_ID(N'watchdog.health_check_history'))
CREATE INDEX [ix_health_check_history_checked_at] ON [watchdog].[health_check_history] ([checked_at]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_health_check_history_service_checked' AND object_id = OBJECT_ID(N'watchdog.health_check_history'))
CREATE INDEX [ix_health_check_history_service_checked] ON [watchdog].[health_check_history] ([service_id], [checked_at]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_health_check_history_service_id' AND object_id = OBJECT_ID(N'watchdog.health_check_history'))
CREATE INDEX [ix_health_check_history_service_id] ON [watchdog].[health_check_history] ([service_id]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_health_check_history_status' AND object_id = OBJECT_ID(N'watchdog.health_check_history'))
CREATE INDEX [ix_health_check_history_status] ON [watchdog].[health_check_history] ([status]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_service_metrics_last_checked' AND object_id = OBJECT_ID(N'watchdog.service_metrics'))
CREATE INDEX [ix_service_metrics_last_checked] ON [watchdog].[service_metrics] ([last_checked]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_service_metrics_last_status' AND object_id = OBJECT_ID(N'watchdog.service_metrics'))
CREATE INDEX [ix_service_metrics_last_status] ON [watchdog].[service_metrics] ([last_status]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_service_metrics_priority' AND object_id = OBJECT_ID(N'watchdog.service_metrics'))
CREATE INDEX [ix_service_metrics_priority] ON [watchdog].[service_metrics] ([priority]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_service_metrics_service_id' AND object_id = OBJECT_ID(N'watchdog.service_metrics'))
CREATE UNIQUE INDEX [ix_service_metrics_service_id] ON [watchdog].[service_metrics] ([service_id]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_system_health_snapshots_created_at' AND object_id = OBJECT_ID(N'watchdog.system_health_snapshots'))
CREATE INDEX [ix_system_health_snapshots_created_at] ON [watchdog].[system_health_snapshots] ([created_at]);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_system_health_snapshots_overall_health' AND object_id = OBJECT_ID(N'watchdog.system_health_snapshots'))
CREATE INDEX [ix_system_health_snapshots_overall_health] ON [watchdog].[system_health_snapshots] ([overall_health]);

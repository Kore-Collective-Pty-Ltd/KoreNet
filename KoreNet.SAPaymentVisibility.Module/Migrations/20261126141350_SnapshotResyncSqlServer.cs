using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace KoreNet.SAPaymentVisibility.Module.Migrations
{
    /// <inheritdoc />
    public partial class SnapshotResyncSqlServer : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            // Snapshot resync only: the previous model snapshot carried legacy PostgreSQL-provider
            // store-type annotations while KoreDb.UseKoreDb() now binds SQL Server.
            // The scaffolded diff is exclusively column store-type rewrites
            // (uuid/text/timestamptz -> uniqueidentifier/nvarchar/datetime2) and
            // FK drop/re-add pairs - no tables, columns, indexes or keys are added
            // or removed. Up/Down are intentionally no-ops so the migration-runner
            // records this migration without emitting DDL against the live schema;
            // the regenerated snapshot is what resolves PendingModelChangesWarning.
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {

            // Snapshot resync only: the previous model snapshot carried legacy PostgreSQL-provider
            // store-type annotations while KoreDb.UseKoreDb() now binds SQL Server.
            // The scaffolded diff is exclusively column store-type rewrites
            // (uuid/text/timestamptz -> uniqueidentifier/nvarchar/datetime2) and
            // FK drop/re-add pairs - no tables, columns, indexes or keys are added
            // or removed. Up/Down are intentionally no-ops so the migration-runner
            // records this migration without emitting DDL against the live schema;
            // the regenerated snapshot is what resolves PendingModelChangesWarning.
        }
    }
}

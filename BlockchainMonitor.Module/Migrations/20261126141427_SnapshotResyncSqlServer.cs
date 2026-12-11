using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace BlockchainMonitor.Module.Migrations
{
    /// <inheritdoc />
    public partial class SnapshotResyncSqlServer : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            // Snapshot bootstrap: this project had no ModelSnapshot, so EF scaffolded
            // the full current model as CreateTable/CreateIndex DDL. The identical
            // schema is already created by the earlier SqlServerBaseline migration,
            // so Up/Down are intentionally no-ops to avoid duplicate-DDL failures;
            // the regenerated snapshot is what resolves PendingModelChangesWarning.
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {

            // Snapshot bootstrap: this project had no ModelSnapshot, so EF scaffolded
            // the full current model as CreateTable/CreateIndex DDL. The identical
            // schema is already created by the earlier SqlServerBaseline migration,
            // so Up/Down are intentionally no-ops to avoid duplicate-DDL failures;
            // the regenerated snapshot is what resolves PendingModelChangesWarning.
        }
    }
}

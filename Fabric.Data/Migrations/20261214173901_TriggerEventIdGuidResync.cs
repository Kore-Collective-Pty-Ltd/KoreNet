using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Fabric.Data.Migrations._inspect2
{
    /// <inheritdoc />
    public partial class TriggerEventIdGuidResync : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            // DDL already applied live via db/azure-sql/20261214_ops_trigger_event_id_guid.sql
            // (deterministic uuid5 mapping for the SAMOS reference row, original
            // preserved in metadata_json). No-op here: applying records the
            // convergence row only.
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            // DDL already applied live via db/azure-sql/20261214_ops_trigger_event_id_guid.sql
            // (deterministic uuid5 mapping for the SAMOS reference row, original
            // preserved in metadata_json). No-op here: applying records the
            // convergence row only.
        }
    }
}

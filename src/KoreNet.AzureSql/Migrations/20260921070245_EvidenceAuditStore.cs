using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace KoreNet.AzureSql.Migrations
{
    /// <inheritdoc />
    public partial class EvidenceAuditStore : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.EnsureSchema(
                name: "evidence");

            migrationBuilder.CreateTable(
                name: "artefacts",
                schema: "evidence",
                columns: table => new
                {
                    artefact_pk = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    artefact_type = table.Column<string>(type: "nvarchar(40)", maxLength: 40, nullable: false),
                    provenance = table.Column<string>(type: "nvarchar(24)", maxLength: 24, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    source_sha256 = table.Column<string>(type: "char(64)", nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    source_file_name = table.Column<string>(type: "nvarchar(512)", maxLength: 512, nullable: true),
                    source_channel = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false),
                    bank_reference = table.Column<string>(type: "nvarchar(140)", maxLength: 140, nullable: true, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    provider_reference = table.Column<string>(type: "nvarchar(140)", maxLength: 140, nullable: true, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    supports_external_assertion = table.Column<bool>(type: "bit", nullable: false, defaultValue: false),
                    uetr = table.Column<string>(type: "nvarchar(36)", maxLength: 36, nullable: true, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    correlation_id = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    reporting_state = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    originated_at = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: true),
                    received_at = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: false, defaultValueSql: "SYSDATETIMEOFFSET()"),
                    detail = table.Column<string>(type: "nvarchar(max)", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_artefacts", x => x.artefact_pk);
                    table.CheckConstraint("CK_evidence_artefacts_external_support_earned", "[supports_external_assertion] = 0 OR ([provenance] IN ('EXTERNAL_BANK','EXTERNAL_PROVIDER') AND ([bank_reference] IS NOT NULL OR [provider_reference] IS NOT NULL))");
                    table.CheckConstraint("CK_evidence_artefacts_provenance", "[provenance] IN ('EXTERNAL_BANK','EXTERNAL_PROVIDER','INTERNAL_GENERATED','DERIVED')");
                    table.CheckConstraint("CK_evidence_artefacts_reporting_state", "[reporting_state] IN ('CODE_DEFINED','RESOURCE_DISCOVERED','RESOURCE_PROVISIONED','RESOURCE_HEALTHY','RESOURCE_CERTIFIED','BLOCKED_BY_EXTERNAL_DEPENDENCY')");
                    table.CheckConstraint("CK_evidence_artefacts_sha256_length", "LEN([source_sha256]) = 64");
                });

            migrationBuilder.CreateTable(
                name: "audit_events",
                schema: "evidence",
                columns: table => new
                {
                    event_pk = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    event_id = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    event_type = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    entity_type = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    entity_id = table.Column<string>(type: "nvarchar(140)", maxLength: 140, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    action = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    actor = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false),
                    correlation_id = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    uetr = table.Column<string>(type: "nvarchar(36)", maxLength: 36, nullable: true, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    kore_id = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: true, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    occurred_at = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: false),
                    recorded_at = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: false, defaultValueSql: "SYSDATETIMEOFFSET()"),
                    detail = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    previous_hash = table.Column<string>(type: "char(64)", nullable: true, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    entry_hash = table.Column<string>(type: "char(64)", nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_audit_events", x => x.event_pk);
                    table.CheckConstraint("CK_audit_events_actor_present", "LEN(LTRIM([actor])) > 0");
                    table.CheckConstraint("CK_audit_events_hash_length", "LEN([entry_hash]) = 64");
                    table.CheckConstraint("CK_audit_events_previous_hash_length", "[previous_hash] IS NULL OR LEN([previous_hash]) = 64");
                });

            migrationBuilder.CreateIndex(
                name: "IX_evidence_artefacts_provenance",
                schema: "evidence",
                table: "artefacts",
                columns: new[] { "provenance", "supports_external_assertion" });

            migrationBuilder.CreateIndex(
                name: "IX_evidence_artefacts_uetr",
                schema: "evidence",
                table: "artefacts",
                column: "uetr",
                filter: "[uetr] IS NOT NULL");

            migrationBuilder.CreateIndex(
                name: "UX_evidence_artefacts_sha256",
                schema: "evidence",
                table: "artefacts",
                column: "source_sha256",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_audit_events_correlation",
                schema: "evidence",
                table: "audit_events",
                column: "correlation_id");

            migrationBuilder.CreateIndex(
                name: "IX_audit_events_entity",
                schema: "evidence",
                table: "audit_events",
                columns: new[] { "entity_type", "entity_id" });

            migrationBuilder.CreateIndex(
                name: "UX_audit_events_entry_hash",
                schema: "evidence",
                table: "audit_events",
                column: "entry_hash",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "UX_audit_events_event_id",
                schema: "evidence",
                table: "audit_events",
                column: "event_id",
                unique: true);

            // Append-only. An audit trail that can be edited proves only what
            // someone was last willing to say.
            migrationBuilder.Sql(@"
CREATE OR ALTER TRIGGER evidence.TR_audit_events_append_only
ON evidence.audit_events
AFTER UPDATE, DELETE
AS
BEGIN
    SET NOCOUNT ON;
    IF EXISTS (SELECT 1 FROM deleted)
    BEGIN
        ROLLBACK TRANSACTION;
        THROW 50020,
            'evidence.audit_events is append-only. Records cannot be altered or removed; emit a correcting event instead.',
            1;
    END
END;
");

            // The chain must reference the immediately preceding event, so a gap
            // or a fork is rejected at write time rather than found at audit time.
            migrationBuilder.Sql(@"
CREATE OR ALTER TRIGGER evidence.TR_audit_events_chain_intact
ON evidence.audit_events
AFTER INSERT
AS
BEGIN
    SET NOCOUNT ON;

    DECLARE @expected char(64) =
        (SELECT TOP 1 entry_hash FROM evidence.audit_events
         WHERE event_pk < (SELECT MIN(event_pk) FROM inserted)
         ORDER BY event_pk DESC);

    IF EXISTS (
        SELECT 1 FROM inserted i
        WHERE (@expected IS NULL AND i.previous_hash IS NOT NULL)
           OR (@expected IS NOT NULL AND ISNULL(i.previous_hash, '') <> @expected)
    )
    BEGIN
        ROLLBACK TRANSACTION;
        THROW 50021,
            'previous_hash must be the entry_hash of the preceding audit event, or NULL for the first.',
            1;
    END
END;
");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.Sql("DROP TRIGGER IF EXISTS evidence.TR_audit_events_chain_intact;");
            migrationBuilder.Sql("DROP TRIGGER IF EXISTS evidence.TR_audit_events_append_only;");
            migrationBuilder.DropTable(
                name: "artefacts",
                schema: "evidence");

            migrationBuilder.DropTable(
                name: "audit_events",
                schema: "evidence");
        }
    }
}

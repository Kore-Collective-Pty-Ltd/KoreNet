using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace KoreNet.AzureSql.Migrations
{
    /// <inheritdoc />
    public partial class KrptAndComplianceStore : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.EnsureSchema(
                name: "certification");

            migrationBuilder.EnsureSchema(
                name: "krpt");

            migrationBuilder.CreateTable(
                name: "compliance_checks",
                schema: "certification",
                columns: table => new
                {
                    check_pk = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    check_reference = table.Column<string>(type: "nvarchar(140)", maxLength: 140, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    regulation = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    entity_type = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    entity_id = table.Column<string>(type: "nvarchar(140)", maxLength: 140, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    status = table.Column<string>(type: "nvarchar(16)", maxLength: 16, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    blocking_violation_count = table.Column<int>(type: "int", nullable: false, defaultValue: 0),
                    score = table.Column<decimal>(type: "decimal(9,4)", precision: 9, scale: 4, nullable: true),
                    performed_at = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: false, defaultValueSql: "SYSDATETIMEOFFSET()"),
                    performed_by = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false),
                    correlation_id = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    evidence_artefact_pk = table.Column<long>(type: "bigint", nullable: true),
                    detail = table.Column<string>(type: "nvarchar(max)", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_compliance_checks", x => x.check_pk);
                    table.CheckConstraint("CK_compliance_checks_blocking_nonneg", "[blocking_violation_count] >= 0");
                    table.CheckConstraint("CK_compliance_checks_pass_has_no_blocker", "[status] <> 'PASS' OR [blocking_violation_count] = 0");
                    table.CheckConstraint("CK_compliance_checks_status", "[status] IN ('PENDING','PASS','FAIL','ERROR')");
                });

            migrationBuilder.CreateTable(
                name: "trigger_runs",
                schema: "krpt",
                columns: table => new
                {
                    run_pk = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    krpt_id = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    version = table.Column<string>(type: "nvarchar(16)", maxLength: 16, nullable: false),
                    issuer = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    vault_id = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    instruction_type = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false),
                    amount = table.Column<decimal>(type: "decimal(38,2)", precision: 38, scale: 2, nullable: false),
                    currency = table.Column<string>(type: "char(3)", nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    target_vault_id = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: true, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    operation_reference = table.Column<string>(type: "nvarchar(140)", maxLength: 140, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    signature_threshold = table.Column<int>(type: "int", nullable: false),
                    status = table.Column<string>(type: "nvarchar(24)", maxLength: 24, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    created_at = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: false, defaultValueSql: "SYSDATETIMEOFFSET()"),
                    expires_at = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: true),
                    executed_at = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: true),
                    correlation_id = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    detail = table.Column<string>(type: "nvarchar(max)", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_trigger_runs", x => x.run_pk);
                    table.CheckConstraint("CK_krpt_runs_amount_nonneg", "[amount] >= 0");
                    table.CheckConstraint("CK_krpt_runs_currency_iso", "[currency] LIKE '[A-Z][A-Z][A-Z]'");
                    table.CheckConstraint("CK_krpt_runs_executed_dated", "CASE WHEN [status] = 'EXECUTED' THEN 1 ELSE 0 END = CASE WHEN [executed_at] IS NULL THEN 0 ELSE 1 END");
                    table.CheckConstraint("CK_krpt_runs_status", "[status] IN ('DRAFT','AWAITING_SIGNATURES','AUTHORISED','EXECUTED','REJECTED','EXPIRED')");
                    table.CheckConstraint("CK_krpt_runs_target_differs", "[target_vault_id] IS NULL OR [target_vault_id] <> [vault_id]");
                    table.CheckConstraint("CK_krpt_runs_threshold_positive", "[signature_threshold] > 0");
                });

            migrationBuilder.CreateTable(
                name: "compliance_violations",
                schema: "certification",
                columns: table => new
                {
                    violation_pk = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    check_pk = table.Column<long>(type: "bigint", nullable: false),
                    regulation = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    violation_type = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    description = table.Column<string>(type: "nvarchar(1024)", maxLength: 1024, nullable: false),
                    severity = table.Column<string>(type: "nvarchar(16)", maxLength: 16, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    raised_at = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: false, defaultValueSql: "SYSDATETIMEOFFSET()"),
                    resolved_at = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: true),
                    resolution = table.Column<string>(type: "nvarchar(1024)", maxLength: 1024, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_compliance_violations", x => x.violation_pk);
                    table.CheckConstraint("CK_compliance_violations_resolution_paired", "CASE WHEN [resolved_at] IS NULL THEN 1 ELSE 0 END = CASE WHEN [resolution] IS NULL THEN 1 ELSE 0 END");
                    table.CheckConstraint("CK_compliance_violations_severity", "[severity] IN ('BLOCKING','HIGH','MEDIUM','LOW')");
                    table.ForeignKey(
                        name: "FK_compliance_violations_compliance_checks_check_pk",
                        column: x => x.check_pk,
                        principalSchema: "certification",
                        principalTable: "compliance_checks",
                        principalColumn: "check_pk",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "signatures",
                schema: "krpt",
                columns: table => new
                {
                    signature_pk = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    run_pk = table.Column<long>(type: "bigint", nullable: false),
                    signer = table.Column<string>(type: "nvarchar(140)", maxLength: 140, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    signer_role = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    signer_kind = table.Column<string>(type: "nvarchar(16)", maxLength: 16, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    signature_value = table.Column<string>(type: "nvarchar(512)", maxLength: 512, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    signed_at = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: false, defaultValueSql: "SYSDATETIMEOFFSET()")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_signatures", x => x.signature_pk);
                    table.CheckConstraint("CK_krpt_signatures_kind", "[signer_kind] IN ('HUMAN','AUTOMATED')");
                    table.CheckConstraint("CK_krpt_signatures_signer_present", "LEN(LTRIM([signer])) > 0");
                    table.ForeignKey(
                        name: "FK_signatures_trigger_runs_run_pk",
                        column: x => x.run_pk,
                        principalSchema: "krpt",
                        principalTable: "trigger_runs",
                        principalColumn: "run_pk",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateIndex(
                name: "IX_compliance_checks_entity",
                schema: "certification",
                table: "compliance_checks",
                columns: new[] { "entity_type", "entity_id" });

            migrationBuilder.CreateIndex(
                name: "UX_compliance_checks_reference",
                schema: "certification",
                table: "compliance_checks",
                column: "check_reference",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_compliance_violations_check",
                schema: "certification",
                table: "compliance_violations",
                columns: new[] { "check_pk", "severity" });

            migrationBuilder.CreateIndex(
                name: "UX_krpt_signatures_run_signer",
                schema: "krpt",
                table: "signatures",
                columns: new[] { "run_pk", "signer" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_krpt_runs_vault_status",
                schema: "krpt",
                table: "trigger_runs",
                columns: new[] { "vault_id", "status" });

            migrationBuilder.CreateIndex(
                name: "UX_krpt_runs_krpt_id",
                schema: "krpt",
                table: "trigger_runs",
                column: "krpt_id",
                unique: true);

            // signature_threshold is only a number until something counts the
            // signatures actually collected. The in-memory predecessor defaulted
            // its signer list to four names, so an unsigned record read as signed.
            migrationBuilder.Sql(@"
CREATE OR ALTER TRIGGER krpt.TR_krpt_runs_threshold_met
ON krpt.trigger_runs
AFTER INSERT, UPDATE
AS
BEGIN
    SET NOCOUNT ON;

    IF NOT EXISTS (SELECT 1 FROM inserted WHERE status IN ('AUTHORISED','EXECUTED'))
        RETURN;

    IF EXISTS (
        SELECT 1
        FROM inserted r
        WHERE r.status IN ('AUTHORISED','EXECUTED')
          AND (SELECT COUNT(*) FROM krpt.signatures s WHERE s.run_pk = r.run_pk)
              < r.signature_threshold
    )
    BEGIN
        ROLLBACK TRANSACTION;
        THROW 50030,
            'KRPT cannot be AUTHORISED or EXECUTED with fewer signatures than its threshold.',
            1;
    END
END;
");

            // Removing a signature from an authorised run would silently drop it
            // below threshold while it still reads as authorised.
            migrationBuilder.Sql(@"
CREATE OR ALTER TRIGGER krpt.TR_krpt_signatures_preserve_quorum
ON krpt.signatures
AFTER DELETE, UPDATE
AS
BEGIN
    SET NOCOUNT ON;

    IF EXISTS (
        SELECT 1
        FROM deleted d
        JOIN krpt.trigger_runs r ON r.run_pk = d.run_pk
        WHERE r.status IN ('AUTHORISED','EXECUTED')
          AND (SELECT COUNT(*) FROM krpt.signatures s WHERE s.run_pk = r.run_pk)
              < r.signature_threshold
    )
    BEGIN
        ROLLBACK TRANSACTION;
        THROW 50031,
            'Removing this signature would drop an authorised KRPT below its signature threshold.',
            1;
    END
END;
");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {

            migrationBuilder.Sql("DROP TRIGGER IF EXISTS krpt.TR_krpt_signatures_preserve_quorum;");
            migrationBuilder.Sql("DROP TRIGGER IF EXISTS krpt.TR_krpt_runs_threshold_met;");
            migrationBuilder.DropTable(
                name: "compliance_violations",
                schema: "certification");

            migrationBuilder.DropTable(
                name: "signatures",
                schema: "krpt");

            migrationBuilder.DropTable(
                name: "compliance_checks",
                schema: "certification");

            migrationBuilder.DropTable(
                name: "trigger_runs",
                schema: "krpt");
        }
    }
}

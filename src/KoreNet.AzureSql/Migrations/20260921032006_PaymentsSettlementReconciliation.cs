using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace KoreNet.AzureSql.Migrations
{
    /// <inheritdoc />
    public partial class PaymentsSettlementReconciliation : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.EnsureSchema(
                name: "reconciliation");

            migrationBuilder.EnsureSchema(
                name: "payments");

            migrationBuilder.CreateTable(
                name: "bank_acknowledgements",
                schema: "settlement",
                columns: table => new
                {
                    acknowledgement_pk = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    bank_bic = table.Column<string>(type: "nvarchar(11)", maxLength: 11, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    bank_reference = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    message_type = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false),
                    status = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false),
                    reason_code = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: true),
                    acknowledged_amount = table.Column<decimal>(type: "decimal(38,4)", precision: 38, scale: 4, nullable: true),
                    currency = table.Column<string>(type: "char(3)", nullable: true, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    source_sha256 = table.Column<string>(type: "char(64)", nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    source_channel = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false),
                    source_file_name = table.Column<string>(type: "nvarchar(512)", maxLength: 512, nullable: true),
                    is_internally_generated = table.Column<bool>(type: "bit", nullable: false, defaultValue: false),
                    uetr = table.Column<string>(type: "nvarchar(36)", maxLength: 36, nullable: true, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    end_to_end_id = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: true, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    correlation_id = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    received_at = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: false, defaultValueSql: "SYSDATETIMEOFFSET()"),
                    bank_timestamp = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_bank_acknowledgements", x => x.acknowledgement_pk);
                    table.CheckConstraint("CK_bank_acks_currency_iso", "[currency] IS NULL OR [currency] LIKE '[A-Z][A-Z][A-Z]'");
                    table.CheckConstraint("CK_bank_acks_sha256_length", "LEN([source_sha256]) = 64");
                });

            migrationBuilder.CreateTable(
                name: "breaks",
                schema: "reconciliation",
                columns: table => new
                {
                    break_pk = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    break_reference = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    break_type = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false),
                    state = table.Column<string>(type: "nvarchar(16)", maxLength: 16, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    severity = table.Column<string>(type: "nvarchar(16)", maxLength: 16, nullable: false),
                    instruction_pk = table.Column<long>(type: "bigint", nullable: true),
                    settlement_pk = table.Column<long>(type: "bigint", nullable: true),
                    statement_entry_pk = table.Column<long>(type: "bigint", nullable: true),
                    internal_amount = table.Column<decimal>(type: "decimal(38,4)", precision: 38, scale: 4, nullable: true),
                    external_amount = table.Column<decimal>(type: "decimal(38,4)", precision: 38, scale: 4, nullable: true),
                    variance = table.Column<decimal>(type: "decimal(38,4)", precision: 38, scale: 4, nullable: true),
                    currency = table.Column<string>(type: "char(3)", nullable: true, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    opened_at = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: false, defaultValueSql: "SYSDATETIMEOFFSET()"),
                    first_escalated_at = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: true),
                    closed_at = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: true),
                    resolution = table.Column<string>(type: "nvarchar(1024)", maxLength: 1024, nullable: true),
                    assigned_to = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: true),
                    correlation_id = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    detail = table.Column<string>(type: "nvarchar(max)", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_breaks", x => x.break_pk);
                    table.CheckConstraint("CK_breaks_state", "[state] IN ('OPEN','INVESTIGATING','RESOLVED','WRITTEN_OFF')");
                    table.CheckConstraint("CK_breaks_terminal_needs_resolution", "[state] NOT IN ('RESOLVED','WRITTEN_OFF') OR ([resolution] IS NOT NULL AND [closed_at] IS NOT NULL)");
                });

            migrationBuilder.CreateTable(
                name: "payment_instructions",
                schema: "payments",
                columns: table => new
                {
                    instruction_pk = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    idempotency_key = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    instruction_type = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false),
                    status = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false),
                    tier = table.Column<string>(type: "nvarchar(16)", maxLength: 16, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    amount = table.Column<decimal>(type: "decimal(38,4)", precision: 38, scale: 4, nullable: false),
                    currency = table.Column<string>(type: "char(3)", nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    settlement_amount = table.Column<decimal>(type: "decimal(38,4)", precision: 38, scale: 4, nullable: true),
                    settlement_currency = table.Column<string>(type: "char(3)", nullable: true, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    charge_bearer = table.Column<string>(type: "nvarchar(3)", maxLength: 3, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    debtor_account = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: true, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    debtor_name = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: true),
                    debtor_bic = table.Column<string>(type: "nvarchar(11)", maxLength: 11, nullable: true, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    creditor_account = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: true, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    creditor_name = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: true),
                    creditor_bic = table.Column<string>(type: "nvarchar(11)", maxLength: 11, nullable: true, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    clearing_rail = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: true),
                    remittance_information = table.Column<string>(type: "nvarchar(1024)", maxLength: 1024, nullable: true),
                    value_date = table.Column<DateOnly>(type: "date", nullable: true),
                    kore_id = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: true, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    uetr = table.Column<string>(type: "nvarchar(36)", maxLength: 36, nullable: true, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    correlation_id = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    external_reference = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: true, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    bank_reference = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: true, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    provider_reference = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: true, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    end_to_end_id = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: true, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    instruction_id = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: true, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    created_at = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: false, defaultValueSql: "SYSDATETIMEOFFSET()"),
                    created_by = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false),
                    source_system = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_payment_instructions", x => x.instruction_pk);
                    table.CheckConstraint("CK_payment_instructions_amount_positive", "[amount] > 0");
                    table.CheckConstraint("CK_payment_instructions_bank_ref_not_internal", "[bank_reference] IS NULL OR [external_reference] IS NULL OR [bank_reference] <> [external_reference]");
                    table.CheckConstraint("CK_payment_instructions_charge_bearer", "[charge_bearer] IN ('OUR','SHA','BEN')");
                    table.CheckConstraint("CK_payment_instructions_currency_iso", "[currency] LIKE '[A-Z][A-Z][A-Z]'");
                    table.CheckConstraint("CK_payment_instructions_provider_ref_not_internal", "[provider_reference] IS NULL OR [external_reference] IS NULL OR [provider_reference] <> [external_reference]");
                    table.CheckConstraint("CK_payment_instructions_tier", "[tier] IN ('DEFENSIBLE','UNPOSTED','IMPLAUSIBLE','UNCLASSIFIED')");
                });

            migrationBuilder.CreateTable(
                name: "settlements",
                schema: "settlement",
                columns: table => new
                {
                    settlement_pk = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    instruction_pk = table.Column<long>(type: "bigint", nullable: false),
                    settlement_reference = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    state = table.Column<string>(type: "nvarchar(16)", maxLength: 16, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    amount = table.Column<decimal>(type: "decimal(38,4)", precision: 38, scale: 4, nullable: false),
                    currency = table.Column<string>(type: "char(3)", nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    acknowledgement_pk = table.Column<long>(type: "bigint", nullable: true),
                    submitted_at = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: true),
                    acknowledged_at = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: true),
                    became_final_at = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: true),
                    journal_entry_pk = table.Column<long>(type: "bigint", nullable: true),
                    correlation_id = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    created_at = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: false, defaultValueSql: "SYSDATETIMEOFFSET()"),
                    last_error = table.Column<string>(type: "nvarchar(1024)", maxLength: 1024, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_settlements", x => x.settlement_pk);
                    table.CheckConstraint("CK_settlements_amount_positive", "[amount] > 0");
                    table.CheckConstraint("CK_settlements_currency_iso", "[currency] LIKE '[A-Z][A-Z][A-Z]'");
                    table.CheckConstraint("CK_settlements_evidence_required", "[state] NOT IN ('ACKNOWLEDGED','FINAL') OR [acknowledgement_pk] IS NOT NULL");
                    table.CheckConstraint("CK_settlements_finality_dated", "(CASE WHEN [state] = 'FINAL' THEN 1 ELSE 0 END) = (CASE WHEN [became_final_at] IS NULL THEN 0 ELSE 1 END)");
                    table.CheckConstraint("CK_settlements_state", "[state] IN ('PENDING','SUBMITTED','ACKNOWLEDGED','FINAL','REJECTED','RETURNED')");
                    table.ForeignKey(
                        name: "FK_settlements_bank_acknowledgements_acknowledgement_pk",
                        column: x => x.acknowledgement_pk,
                        principalSchema: "settlement",
                        principalTable: "bank_acknowledgements",
                        principalColumn: "acknowledgement_pk",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateIndex(
                name: "IX_bank_acks_uetr",
                schema: "settlement",
                table: "bank_acknowledgements",
                column: "uetr",
                filter: "[uetr] IS NOT NULL");

            migrationBuilder.CreateIndex(
                name: "UX_bank_acks_identity",
                schema: "settlement",
                table: "bank_acknowledgements",
                columns: new[] { "bank_bic", "bank_reference" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_breaks_aging",
                schema: "reconciliation",
                table: "breaks",
                columns: new[] { "state", "opened_at" });

            migrationBuilder.CreateIndex(
                name: "UX_breaks_reference",
                schema: "reconciliation",
                table: "breaks",
                column: "break_reference",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_payment_instructions_correlation",
                schema: "payments",
                table: "payment_instructions",
                column: "correlation_id");

            migrationBuilder.CreateIndex(
                name: "IX_payment_instructions_tier",
                schema: "payments",
                table: "payment_instructions",
                columns: new[] { "tier", "status" });

            migrationBuilder.CreateIndex(
                name: "IX_payment_instructions_uetr",
                schema: "payments",
                table: "payment_instructions",
                column: "uetr",
                filter: "[uetr] IS NOT NULL");

            migrationBuilder.CreateIndex(
                name: "UX_payment_instructions_idempotency",
                schema: "payments",
                table: "payment_instructions",
                column: "idempotency_key",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_settlements_acknowledgement_pk",
                schema: "settlement",
                table: "settlements",
                column: "acknowledgement_pk");

            migrationBuilder.CreateIndex(
                name: "IX_settlements_instruction",
                schema: "settlement",
                table: "settlements",
                column: "instruction_pk");

            migrationBuilder.CreateIndex(
                name: "IX_settlements_state",
                schema: "settlement",
                table: "settlements",
                column: "state");

            migrationBuilder.CreateIndex(
                name: "UX_settlements_reference",
                schema: "settlement",
                table: "settlements",
                column: "settlement_reference",
                unique: true);

            // The check constraint requires AN acknowledgement. It cannot tell
            // whether the acknowledgement came from a bank.
            // public.bankserv_settlement_confirmations holds 234 rows that look
            // like BankServ acknowledgements but were written by
            // sa-historical-ingestion and gbcc-directive-executor. Without this,
            // migrating those rows would let 234 settlements claim finality on
            // evidence KoreNet produced about itself.
            migrationBuilder.Sql(@"
CREATE OR ALTER TRIGGER settlement.TR_settlements_require_external_evidence
ON settlement.settlements
AFTER INSERT, UPDATE
AS
BEGIN
    SET NOCOUNT ON;

    IF EXISTS (
        SELECT 1
        FROM inserted s
        JOIN settlement.bank_acknowledgements a
          ON a.acknowledgement_pk = s.acknowledgement_pk
        WHERE s.state IN ('ACKNOWLEDGED','FINAL')
          AND a.is_internally_generated = 1
    )
    BEGIN
        ROLLBACK TRANSACTION;
        THROW 50010,
            'A settlement cannot be ACKNOWLEDGED or FINAL on an internally generated acknowledgement. External bank evidence is required.',
            1;
    END

    -- An acknowledgement for a different amount or currency is a reconciliation
    -- break, not a settlement.
    IF EXISTS (
        SELECT 1
        FROM inserted s
        JOIN settlement.bank_acknowledgements a
          ON a.acknowledgement_pk = s.acknowledgement_pk
        WHERE s.state IN ('ACKNOWLEDGED','FINAL')
          AND a.acknowledged_amount IS NOT NULL
          AND (a.acknowledged_amount <> s.amount OR ISNULL(a.currency, s.currency) <> s.currency)
    )
    BEGIN
        ROLLBACK TRANSACTION;
        THROW 50011,
            'The acknowledgement does not agree with the settlement amount or currency. Raise a reconciliation break instead of settling.',
            1;
    END
END;
");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.Sql("DROP TRIGGER IF EXISTS settlement.TR_settlements_require_external_evidence;");
            migrationBuilder.DropTable(
                name: "breaks",
                schema: "reconciliation");

            migrationBuilder.DropTable(
                name: "payment_instructions",
                schema: "payments");

            migrationBuilder.DropTable(
                name: "settlements",
                schema: "settlement");

            migrationBuilder.DropTable(
                name: "bank_acknowledgements",
                schema: "settlement");
        }
    }
}

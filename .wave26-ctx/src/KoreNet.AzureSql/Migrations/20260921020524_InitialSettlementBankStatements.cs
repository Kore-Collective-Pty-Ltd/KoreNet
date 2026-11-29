using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace KoreNet.AzureSql.Migrations
{
    /// <inheritdoc />
    public partial class InitialSettlementBankStatements : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.EnsureSchema(
                name: "settlement");

            migrationBuilder.CreateTable(
                name: "bank_statement_collections",
                schema: "settlement",
                columns: table => new
                {
                    collection_pk = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    bank_bic = table.Column<string>(type: "nvarchar(11)", maxLength: 11, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    account_identifier = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: true, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    source_channel = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false),
                    attempted_at = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: false, defaultValueSql: "SYSDATETIMEOFFSET()"),
                    outcome = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    files_found = table.Column<int>(type: "int", nullable: false, defaultValue: 0),
                    statements_ingested = table.Column<int>(type: "int", nullable: false, defaultValue: 0),
                    detail = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    correlation_id = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: true, collation: "SQL_Latin1_General_CP1_CS_AS")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_bank_statement_collections", x => x.collection_pk);
                    table.CheckConstraint("CK_bank_statement_collections_outcome", "[outcome] IN ('INGESTED','NO_STATEMENT','UNBALANCED','PARSE_FAILED','TRANSPORT_FAILED','NOT_CONFIGURED')");
                });

            migrationBuilder.CreateTable(
                name: "bank_statements",
                schema: "settlement",
                columns: table => new
                {
                    statement_pk = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    bank_bic = table.Column<string>(type: "nvarchar(11)", maxLength: 11, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    statement_id = table.Column<string>(type: "nvarchar(140)", maxLength: 140, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    account_identifier = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    account_name = table.Column<string>(type: "nvarchar(255)", maxLength: 255, nullable: true),
                    currency = table.Column<string>(type: "char(3)", nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    opening_balance = table.Column<decimal>(type: "decimal(38,2)", precision: 38, scale: 2, nullable: false),
                    closing_balance = table.Column<decimal>(type: "decimal(38,2)", precision: 38, scale: 2, nullable: false),
                    credit_total = table.Column<decimal>(type: "decimal(38,2)", precision: 38, scale: 2, nullable: false, defaultValue: 0m),
                    debit_total = table.Column<decimal>(type: "decimal(38,2)", precision: 38, scale: 2, nullable: false, defaultValue: 0m),
                    entry_count = table.Column<int>(type: "int", nullable: false, defaultValue: 0),
                    balanced = table.Column<bool>(type: "bit", nullable: false),
                    statement_date = table.Column<DateOnly>(type: "date", nullable: true),
                    period_from = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: true),
                    period_to = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: true),
                    source_channel = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false),
                    source_format = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false),
                    source_file_name = table.Column<string>(type: "nvarchar(512)", maxLength: 512, nullable: false),
                    source_sha256 = table.Column<string>(type: "char(64)", nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    collected_at = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: false),
                    ingested_at = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: false, defaultValueSql: "SYSDATETIMEOFFSET()"),
                    correlation_id = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: true, collation: "SQL_Latin1_General_CP1_CS_AS")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_bank_statements", x => x.statement_pk);
                    table.CheckConstraint("CK_bank_statements_currency_iso", "[currency] LIKE '[A-Z][A-Z][A-Z]'");
                    table.CheckConstraint("CK_bank_statements_totals_nonneg", "[credit_total] >= 0 AND [debit_total] >= 0");
                });

            migrationBuilder.CreateTable(
                name: "bank_statement_entries",
                schema: "settlement",
                columns: table => new
                {
                    entry_pk = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    statement_pk = table.Column<long>(type: "bigint", nullable: false),
                    entry_ref = table.Column<string>(type: "nvarchar(140)", maxLength: 140, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    side = table.Column<string>(type: "nvarchar(6)", maxLength: 6, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    amount = table.Column<decimal>(type: "decimal(38,2)", precision: 38, scale: 2, nullable: false),
                    currency = table.Column<string>(type: "char(3)", nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    value_date = table.Column<DateOnly>(type: "date", nullable: true),
                    booking_date = table.Column<DateOnly>(type: "date", nullable: true),
                    counterparty = table.Column<string>(type: "nvarchar(255)", maxLength: 255, nullable: true),
                    counterparty_account = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: true, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    remittance = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    uetr = table.Column<string>(type: "nvarchar(36)", maxLength: 36, nullable: true, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    end_to_end_id = table.Column<string>(type: "nvarchar(140)", maxLength: 140, nullable: true, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    bank_reference = table.Column<string>(type: "nvarchar(140)", maxLength: 140, nullable: true, collation: "SQL_Latin1_General_CP1_CS_AS")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_bank_statement_entries", x => x.entry_pk);
                    table.CheckConstraint("CK_bank_statement_entries_amount_positive", "[amount] > 0");
                    table.CheckConstraint("CK_bank_statement_entries_currency_iso", "[currency] LIKE '[A-Z][A-Z][A-Z]'");
                    table.CheckConstraint("CK_bank_statement_entries_side", "[side] IN ('CREDIT','DEBIT')");
                    table.ForeignKey(
                        name: "FK_bank_statement_entries_bank_statements_statement_pk",
                        column: x => x.statement_pk,
                        principalSchema: "settlement",
                        principalTable: "bank_statements",
                        principalColumn: "statement_pk",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateIndex(
                name: "IX_bank_statement_collections_bic_attempted",
                schema: "settlement",
                table: "bank_statement_collections",
                columns: new[] { "bank_bic", "attempted_at" },
                descending: new[] { false, true });

            migrationBuilder.CreateIndex(
                name: "IX_bank_statement_entries_e2e",
                schema: "settlement",
                table: "bank_statement_entries",
                column: "end_to_end_id",
                filter: "[end_to_end_id] IS NOT NULL");

            migrationBuilder.CreateIndex(
                name: "IX_bank_statement_entries_statement",
                schema: "settlement",
                table: "bank_statement_entries",
                column: "statement_pk");

            migrationBuilder.CreateIndex(
                name: "IX_bank_statement_entries_uetr",
                schema: "settlement",
                table: "bank_statement_entries",
                column: "uetr",
                filter: "[uetr] IS NOT NULL");

            migrationBuilder.CreateIndex(
                name: "UX_bank_statement_entries_identity",
                schema: "settlement",
                table: "bank_statement_entries",
                columns: new[] { "statement_pk", "entry_ref" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_bank_statements_account",
                schema: "settlement",
                table: "bank_statements",
                columns: new[] { "account_identifier", "statement_date" },
                descending: new[] { false, true });

            migrationBuilder.CreateIndex(
                name: "IX_bank_statements_bic_collected",
                schema: "settlement",
                table: "bank_statements",
                columns: new[] { "bank_bic", "collected_at" },
                descending: new[] { false, true });

            migrationBuilder.CreateIndex(
                name: "IX_bank_statements_unbalanced",
                schema: "settlement",
                table: "bank_statements",
                column: "bank_bic",
                filter: "[balanced] = 0");

            migrationBuilder.CreateIndex(
                name: "UX_bank_statements_identity",
                schema: "settlement",
                table: "bank_statements",
                columns: new[] { "bank_bic", "statement_id" },
                unique: true);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "bank_statement_collections",
                schema: "settlement");

            migrationBuilder.DropTable(
                name: "bank_statement_entries",
                schema: "settlement");

            migrationBuilder.DropTable(
                name: "bank_statements",
                schema: "settlement");
        }
    }
}

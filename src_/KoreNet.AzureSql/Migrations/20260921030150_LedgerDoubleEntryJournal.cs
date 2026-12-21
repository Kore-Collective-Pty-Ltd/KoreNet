using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace KoreNet.AzureSql.Migrations
{
    /// <inheritdoc />
    public partial class LedgerDoubleEntryJournal : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.EnsureSchema(
                name: "ledger");

            migrationBuilder.CreateTable(
                name: "accounts",
                schema: "ledger",
                columns: table => new
                {
                    account_pk = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    account_code = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    account_name = table.Column<string>(type: "nvarchar(255)", maxLength: 255, nullable: false),
                    purpose = table.Column<string>(type: "nvarchar(16)", maxLength: 16, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    currency = table.Column<string>(type: "char(3)", nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    kore_id = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: true, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    beneficial_owner = table.Column<string>(type: "nvarchar(255)", maxLength: 255, nullable: true),
                    is_active = table.Column<bool>(type: "bit", nullable: false, defaultValue: true),
                    opened_at = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: false, defaultValueSql: "SYSDATETIMEOFFSET()"),
                    closed_at = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_accounts", x => x.account_pk);
                    table.CheckConstraint("CK_ledger_accounts_currency_iso", "[currency] LIKE '[A-Z][A-Z][A-Z]'");
                    table.CheckConstraint("CK_ledger_accounts_purpose", "[purpose] IN ('SAFEGUARDING','OPERATIONAL','SETTLEMENT','NOSTRO','SUSPENSE','FEE')");
                    table.CheckConstraint("CK_ledger_accounts_safeguarding_has_owner", "[purpose] <> 'SAFEGUARDING' OR [beneficial_owner] IS NOT NULL");
                });

            migrationBuilder.CreateTable(
                name: "journal_entries",
                schema: "ledger",
                columns: table => new
                {
                    entry_pk = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    entry_reference = table.Column<string>(type: "nvarchar(140)", maxLength: 140, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    entry_type = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false),
                    currency = table.Column<string>(type: "char(3)", nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    debit_total = table.Column<decimal>(type: "decimal(38,2)", precision: 38, scale: 2, nullable: false),
                    credit_total = table.Column<decimal>(type: "decimal(38,2)", precision: 38, scale: 2, nullable: false),
                    line_count = table.Column<int>(type: "int", nullable: false, defaultValue: 0),
                    occurred_at = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: false),
                    posted_at = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: true),
                    narrative = table.Column<string>(type: "nvarchar(512)", maxLength: 512, nullable: true),
                    kore_id = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: true, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    uetr = table.Column<string>(type: "nvarchar(36)", maxLength: 36, nullable: true, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    correlation_id = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    external_reference = table.Column<string>(type: "nvarchar(140)", maxLength: 140, nullable: true, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    bank_reference = table.Column<string>(type: "nvarchar(140)", maxLength: 140, nullable: true, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    provider_reference = table.Column<string>(type: "nvarchar(140)", maxLength: 140, nullable: true, collation: "SQL_Latin1_General_CP1_CS_AS")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_journal_entries", x => x.entry_pk);
                    table.CheckConstraint("CK_journal_entries_balanced", "[posted_at] IS NULL OR ([debit_total] = [credit_total] AND [debit_total] > 0)");
                    table.CheckConstraint("CK_journal_entries_bank_ref_not_internal", "[bank_reference] IS NULL OR [external_reference] IS NULL OR [bank_reference] <> [external_reference]");
                    table.CheckConstraint("CK_journal_entries_currency_iso", "[currency] LIKE '[A-Z][A-Z][A-Z]'");
                    table.CheckConstraint("CK_journal_entries_line_count", "[posted_at] IS NULL OR [line_count] >= 2");
                    table.CheckConstraint("CK_journal_entries_provider_ref_not_internal", "[provider_reference] IS NULL OR [external_reference] IS NULL OR [provider_reference] <> [external_reference]");
                });

            migrationBuilder.CreateTable(
                name: "journal_lines",
                schema: "ledger",
                columns: table => new
                {
                    line_pk = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    entry_pk = table.Column<long>(type: "bigint", nullable: false),
                    account_pk = table.Column<long>(type: "bigint", nullable: false),
                    direction = table.Column<string>(type: "nvarchar(6)", maxLength: 6, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    amount = table.Column<decimal>(type: "decimal(38,2)", precision: 38, scale: 2, nullable: false),
                    currency = table.Column<string>(type: "char(3)", nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    line_number = table.Column<int>(type: "int", nullable: false),
                    narrative = table.Column<string>(type: "nvarchar(512)", maxLength: 512, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_journal_lines", x => x.line_pk);
                    table.CheckConstraint("CK_journal_lines_amount_positive", "[amount] > 0");
                    table.CheckConstraint("CK_journal_lines_currency_iso", "[currency] LIKE '[A-Z][A-Z][A-Z]'");
                    table.CheckConstraint("CK_journal_lines_direction", "[direction] IN ('DEBIT','CREDIT')");
                    table.ForeignKey(
                        name: "FK_journal_lines_accounts_account_pk",
                        column: x => x.account_pk,
                        principalSchema: "ledger",
                        principalTable: "accounts",
                        principalColumn: "account_pk",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_journal_lines_journal_entries_entry_pk",
                        column: x => x.entry_pk,
                        principalSchema: "ledger",
                        principalTable: "journal_entries",
                        principalColumn: "entry_pk",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateIndex(
                name: "IX_ledger_accounts_purpose",
                schema: "ledger",
                table: "accounts",
                columns: new[] { "purpose", "currency" });

            migrationBuilder.CreateIndex(
                name: "UX_ledger_accounts_code",
                schema: "ledger",
                table: "accounts",
                column: "account_code",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_journal_entries_correlation",
                schema: "ledger",
                table: "journal_entries",
                column: "correlation_id");

            migrationBuilder.CreateIndex(
                name: "IX_journal_entries_uetr",
                schema: "ledger",
                table: "journal_entries",
                column: "uetr",
                filter: "[uetr] IS NOT NULL");

            migrationBuilder.CreateIndex(
                name: "IX_journal_entries_unposted",
                schema: "ledger",
                table: "journal_entries",
                column: "posted_at",
                filter: "[posted_at] IS NULL");

            migrationBuilder.CreateIndex(
                name: "UX_journal_entries_reference",
                schema: "ledger",
                table: "journal_entries",
                column: "entry_reference",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_journal_lines_account",
                schema: "ledger",
                table: "journal_lines",
                column: "account_pk");

            migrationBuilder.CreateIndex(
                name: "UX_journal_lines_entry_line",
                schema: "ledger",
                table: "journal_lines",
                columns: new[] { "entry_pk", "line_number" },
                unique: true);

            // The header constraint proves debit_total = credit_total. It does not
            // prove the LINES sum to those totals - without this an entry could be
            // posted whose declared totals agree with each other and with nothing
            // else. That is precisely how a balance gets written rather than posted.
            migrationBuilder.Sql(@"
CREATE OR ALTER TRIGGER ledger.TR_journal_entries_enforce_balance
ON ledger.journal_entries
AFTER INSERT, UPDATE
AS
BEGIN
    SET NOCOUNT ON;

    IF NOT EXISTS (SELECT 1 FROM inserted WHERE posted_at IS NOT NULL)
        RETURN;

    IF EXISTS (
        SELECT 1
        FROM inserted e
        OUTER APPLY (
            SELECT
                SUM(CASE WHEN l.direction = 'DEBIT'  THEN l.amount ELSE 0 END) AS dr,
                SUM(CASE WHEN l.direction = 'CREDIT' THEN l.amount ELSE 0 END) AS cr,
                COUNT(*) AS n
            FROM ledger.journal_lines l
            WHERE l.entry_pk = e.entry_pk
        ) s
        WHERE e.posted_at IS NOT NULL
          AND (   s.n IS NULL
               OR s.n <> e.line_count
               OR ISNULL(s.dr, 0) <> e.debit_total
               OR ISNULL(s.cr, 0) <> e.credit_total
               OR EXISTS (SELECT 1 FROM ledger.journal_lines m
                          WHERE m.entry_pk = e.entry_pk AND m.currency <> e.currency))
    )
    BEGIN
        ROLLBACK TRANSACTION;
        THROW 50001,
            'Journal entry does not balance: posted lines must sum to the declared debit and credit totals, match line_count, and share the entry currency.',
            1;
    END
END;
");

            // A posted entry is a historical fact. Correcting it means posting a
            // reversal, not editing the original.
            migrationBuilder.Sql(@"
CREATE OR ALTER TRIGGER ledger.TR_journal_lines_immutable_once_posted
ON ledger.journal_lines
AFTER UPDATE, DELETE
AS
BEGIN
    SET NOCOUNT ON;

    IF EXISTS (
        SELECT 1
        FROM deleted d
        JOIN ledger.journal_entries e ON e.entry_pk = d.entry_pk
        WHERE e.posted_at IS NOT NULL
    )
    BEGIN
        ROLLBACK TRANSACTION;
        THROW 50002,
            'Lines of a posted journal entry are immutable. Post a reversing entry instead.',
            1;
    END
END;
");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {

            migrationBuilder.Sql(
                "DROP TRIGGER IF EXISTS ledger.TR_journal_lines_immutable_once_posted;");
            migrationBuilder.Sql(
                "DROP TRIGGER IF EXISTS ledger.TR_journal_entries_enforce_balance;");
            migrationBuilder.DropTable(
                name: "journal_lines",
                schema: "ledger");

            migrationBuilder.DropTable(
                name: "accounts",
                schema: "ledger");

            migrationBuilder.DropTable(
                name: "journal_entries",
                schema: "ledger");
        }
    }
}

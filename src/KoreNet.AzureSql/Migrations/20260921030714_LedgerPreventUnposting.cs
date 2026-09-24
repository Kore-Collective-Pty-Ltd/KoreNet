using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace KoreNet.AzureSql.Migrations
{
    /// <inheritdoc />
    public partial class LedgerPreventUnposting : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            // Found by testing: the line-immutability trigger only fires while
            // posted_at IS NOT NULL, so clearing posted_at unlocked the lines, let
            // them be rewritten, and allowed the entry to be posted again at a
            // different value. An entry that can be un-posted is not immutable.
            migrationBuilder.Sql(@"
CREATE OR ALTER TRIGGER ledger.TR_journal_entries_no_unpost
ON ledger.journal_entries
AFTER UPDATE
AS
BEGIN
    SET NOCOUNT ON;

    IF EXISTS (
        SELECT 1
        FROM deleted d
        JOIN inserted i ON i.entry_pk = d.entry_pk
        WHERE d.posted_at IS NOT NULL
          AND (i.posted_at IS NULL OR i.posted_at <> d.posted_at)
    )
    BEGIN
        ROLLBACK TRANSACTION;
        THROW 50003,
            'A posted journal entry cannot be un-posted or re-dated. Post a reversing entry instead.',
            1;
    END

    -- Amounts and identity are equally fixed once posted. Externally assigned
    -- references are the exception: the bank and the provider supply theirs
    -- after the fact, so those stay settable once, from NULL.
    IF EXISTS (
        SELECT 1
        FROM deleted d
        JOIN inserted i ON i.entry_pk = d.entry_pk
        WHERE d.posted_at IS NOT NULL
          AND (   i.debit_total  <> d.debit_total
               OR i.credit_total <> d.credit_total
               OR i.line_count   <> d.line_count
               OR i.currency     <> d.currency
               OR i.entry_reference <> d.entry_reference
               OR ISNULL(i.correlation_id,'') <> ISNULL(d.correlation_id,'')
               OR (d.uetr IS NOT NULL AND ISNULL(i.uetr,'') <> d.uetr)
               OR (d.bank_reference IS NOT NULL
                   AND ISNULL(i.bank_reference,'') <> d.bank_reference)
               OR (d.provider_reference IS NOT NULL
                   AND ISNULL(i.provider_reference,'') <> d.provider_reference))
    )
    BEGIN
        ROLLBACK TRANSACTION;
        THROW 50004,
            'A posted journal entry is immutable except for externally assigned references being supplied for the first time.',
            1;
    END
END;
");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.Sql("DROP TRIGGER IF EXISTS ledger.TR_journal_entries_no_unpost;");
        }
    }
}

using KoreNet.AzureSql.Entities.Ledger;
using KoreNet.AzureSql.Entities.Settlement;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.AzureSql;

/// <summary>
/// The single EF Core context that owns tables in the Azure SQL architecture
/// schemas (PLANE 08).
/// </summary>
/// <remarks>
/// One DDL author per object. Schema namespaces themselves are created by
/// <c>db/azure-sql/001_schemas.sql</c>; everything inside them is owned here.
/// Nothing else may issue DDL against these tables.
/// </remarks>
public class KoreNetSqlDbContext : DbContext
{
    public const string MigrationsHistoryTable = "__EFMigrationsHistory";
    public const string MigrationsHistorySchema = "operations";

    public DbSet<BankStatement> BankStatements => Set<BankStatement>();
    public DbSet<BankStatementEntry> BankStatementEntries => Set<BankStatementEntry>();
    public DbSet<BankStatementCollection> BankStatementCollections => Set<BankStatementCollection>();

    public DbSet<LedgerAccount> LedgerAccounts => Set<LedgerAccount>();
    public DbSet<JournalEntry> JournalEntries => Set<JournalEntry>();
    public DbSet<JournalLine> JournalLines => Set<JournalLine>();

    public KoreNetSqlDbContext(DbContextOptions<KoreNetSqlDbContext> options)
        : base(options)
    {
    }

    protected override void OnModelCreating(ModelBuilder b)
    {
        base.OnModelCreating(b);

        b.Entity<BankStatement>(e =>
        {
            e.ToTable("bank_statements", "settlement", t =>
            {
                t.HasCheckConstraint(
                    "CK_bank_statements_currency_iso",
                    "[currency] LIKE '[A-Z][A-Z][A-Z]'");
                t.HasCheckConstraint(
                    "CK_bank_statements_totals_nonneg",
                    "[credit_total] >= 0 AND [debit_total] >= 0");
            });

            e.HasKey(x => x.StatementPk);
            e.Property(x => x.StatementPk).HasColumnName("statement_pk").UseIdentityColumn();

            e.Property(x => x.BankBic).HasColumnName("bank_bic")
                .HasMaxLength(11).IsRequired()
                .UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.StatementId).HasColumnName("statement_id")
                .HasMaxLength(140).IsRequired()
                .UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.AccountIdentifier).HasColumnName("account_identifier")
                .HasMaxLength(64).IsRequired()
                .UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.AccountName).HasColumnName("account_name").HasMaxLength(255);
            e.Property(x => x.Currency).HasColumnName("currency")
                .HasColumnType("char(3)").IsRequired()
                .UseCollation(KoreNetCollations.CaseSensitive);

            e.Property(x => x.OpeningBalance).HasColumnName("opening_balance").HasPrecision(38, 2);
            e.Property(x => x.ClosingBalance).HasColumnName("closing_balance").HasPrecision(38, 2);
            e.Property(x => x.CreditTotal).HasColumnName("credit_total").HasPrecision(38, 2).HasDefaultValue(0m);
            e.Property(x => x.DebitTotal).HasColumnName("debit_total").HasPrecision(38, 2).HasDefaultValue(0m);
            e.Property(x => x.EntryCount).HasColumnName("entry_count").HasDefaultValue(0);
            e.Property(x => x.Balanced).HasColumnName("balanced").IsRequired();

            e.Property(x => x.StatementDate).HasColumnName("statement_date");
            e.Property(x => x.PeriodFrom).HasColumnName("period_from");
            e.Property(x => x.PeriodTo).HasColumnName("period_to");

            e.Property(x => x.SourceChannel).HasColumnName("source_channel").HasMaxLength(32).IsRequired();
            e.Property(x => x.SourceFormat).HasColumnName("source_format").HasMaxLength(32).IsRequired();
            e.Property(x => x.SourceFileName).HasColumnName("source_file_name").HasMaxLength(512).IsRequired();
            e.Property(x => x.SourceSha256).HasColumnName("source_sha256")
                .HasColumnType("char(64)").IsRequired()
                .UseCollation(KoreNetCollations.CaseSensitive);

            e.Property(x => x.CollectedAt).HasColumnName("collected_at").IsRequired();
            e.Property(x => x.IngestedAt).HasColumnName("ingested_at")
                .IsRequired().HasDefaultValueSql("SYSDATETIMEOFFSET()");
            e.Property(x => x.CorrelationId).HasColumnName("correlation_id")
                .HasMaxLength(64)
                .UseCollation(KoreNetCollations.CaseSensitive);

            // Structural idempotency: a replayed collection cannot double-post.
            e.HasIndex(x => new { x.BankBic, x.StatementId })
                .IsUnique().HasDatabaseName("UX_bank_statements_identity");

            e.HasIndex(x => new { x.AccountIdentifier, x.StatementDate })
                .HasDatabaseName("IX_bank_statements_account")
                .IsDescending(false, true);
            e.HasIndex(x => new { x.BankBic, x.CollectedAt })
                .HasDatabaseName("IX_bank_statements_bic_collected")
                .IsDescending(false, true);
            e.HasIndex(x => x.BankBic)
                .HasDatabaseName("IX_bank_statements_unbalanced")
                .HasFilter("[balanced] = 0");
        });

        b.Entity<BankStatementEntry>(e =>
        {
            e.ToTable("bank_statement_entries", "settlement", t =>
            {
                t.HasCheckConstraint(
                    "CK_bank_statement_entries_side",
                    "[side] IN ('CREDIT','DEBIT')");
                t.HasCheckConstraint(
                    "CK_bank_statement_entries_amount_positive",
                    "[amount] > 0");
                t.HasCheckConstraint(
                    "CK_bank_statement_entries_currency_iso",
                    "[currency] LIKE '[A-Z][A-Z][A-Z]'");
            });

            e.HasKey(x => x.EntryPk);
            e.Property(x => x.EntryPk).HasColumnName("entry_pk").UseIdentityColumn();
            e.Property(x => x.StatementPk).HasColumnName("statement_pk").IsRequired();

            e.Property(x => x.EntryRef).HasColumnName("entry_ref")
                .HasMaxLength(140).IsRequired()
                .UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.Side).HasColumnName("side")
                .HasMaxLength(6).IsRequired()
                .UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.Amount).HasColumnName("amount").HasPrecision(38, 2).IsRequired();
            e.Property(x => x.Currency).HasColumnName("currency")
                .HasColumnType("char(3)").IsRequired()
                .UseCollation(KoreNetCollations.CaseSensitive);

            e.Property(x => x.ValueDate).HasColumnName("value_date");
            e.Property(x => x.BookingDate).HasColumnName("booking_date");
            e.Property(x => x.Counterparty).HasColumnName("counterparty").HasMaxLength(255);
            e.Property(x => x.CounterpartyAccount).HasColumnName("counterparty_account")
                .HasMaxLength(64)
                .UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.Remittance).HasColumnName("remittance");

            e.Property(x => x.Uetr).HasColumnName("uetr")
                .HasMaxLength(36)
                .UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.EndToEndId).HasColumnName("end_to_end_id")
                .HasMaxLength(140)
                .UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.BankReference).HasColumnName("bank_reference")
                .HasMaxLength(140)
                .UseCollation(KoreNetCollations.CaseSensitive);

            e.HasOne(x => x.Statement)
                .WithMany(x => x.Entries)
                .HasForeignKey(x => x.StatementPk)
                .OnDelete(DeleteBehavior.Cascade);

            e.HasIndex(x => new { x.StatementPk, x.EntryRef })
                .IsUnique().HasDatabaseName("UX_bank_statement_entries_identity");
            e.HasIndex(x => x.StatementPk)
                .HasDatabaseName("IX_bank_statement_entries_statement");
            e.HasIndex(x => x.Uetr)
                .HasDatabaseName("IX_bank_statement_entries_uetr")
                .HasFilter("[uetr] IS NOT NULL");
            e.HasIndex(x => x.EndToEndId)
                .HasDatabaseName("IX_bank_statement_entries_e2e")
                .HasFilter("[end_to_end_id] IS NOT NULL");
        });

        b.Entity<BankStatementCollection>(e =>
        {
            e.ToTable("bank_statement_collections", "settlement", t =>
            {
                t.HasCheckConstraint(
                    "CK_bank_statement_collections_outcome",
                    "[outcome] IN ('INGESTED','NO_STATEMENT','UNBALANCED','PARSE_FAILED','TRANSPORT_FAILED','NOT_CONFIGURED')");
            });

            e.HasKey(x => x.CollectionPk);
            e.Property(x => x.CollectionPk).HasColumnName("collection_pk").UseIdentityColumn();

            e.Property(x => x.BankBic).HasColumnName("bank_bic")
                .HasMaxLength(11).IsRequired()
                .UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.AccountIdentifier).HasColumnName("account_identifier")
                .HasMaxLength(64)
                .UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.SourceChannel).HasColumnName("source_channel").HasMaxLength(32).IsRequired();
            e.Property(x => x.AttemptedAt).HasColumnName("attempted_at")
                .IsRequired().HasDefaultValueSql("SYSDATETIMEOFFSET()");
            e.Property(x => x.Outcome).HasColumnName("outcome")
                .HasMaxLength(32).IsRequired()
                .UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.FilesFound).HasColumnName("files_found").HasDefaultValue(0);
            e.Property(x => x.StatementsIngested).HasColumnName("statements_ingested").HasDefaultValue(0);
            e.Property(x => x.Detail).HasColumnName("detail");
            e.Property(x => x.CorrelationId).HasColumnName("correlation_id")
                .HasMaxLength(64)
                .UseCollation(KoreNetCollations.CaseSensitive);

            e.HasIndex(x => new { x.BankBic, x.AttemptedAt })
                .HasDatabaseName("IX_bank_statement_collections_bic_attempted")
                .IsDescending(false, true);
        });

        ConfigureLedger(b);
    }

    private static void ConfigureLedger(ModelBuilder b)
    {
        b.Entity<LedgerAccount>(e =>
        {
            e.ToTable("accounts", "ledger", t =>
            {
                t.HasCheckConstraint(
                    "CK_ledger_accounts_purpose",
                    $"[purpose] IN ({AccountPurpose.SqlInList()})");
                t.HasCheckConstraint(
                    "CK_ledger_accounts_currency_iso",
                    "[currency] LIKE '[A-Z][A-Z][A-Z]'");
                // Client money must be attributable, or a shortfall can be detected
                // but not assigned to anyone.
                t.HasCheckConstraint(
                    "CK_ledger_accounts_safeguarding_has_owner",
                    "[purpose] <> 'SAFEGUARDING' OR [beneficial_owner] IS NOT NULL");
            });

            e.HasKey(x => x.AccountPk);
            e.Property(x => x.AccountPk).HasColumnName("account_pk").UseIdentityColumn();
            e.Property(x => x.AccountCode).HasColumnName("account_code")
                .HasMaxLength(64).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.AccountName).HasColumnName("account_name")
                .HasMaxLength(255).IsRequired();
            e.Property(x => x.Purpose).HasColumnName("purpose")
                .HasMaxLength(16).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.Currency).HasColumnName("currency")
                .HasColumnType("char(3)").IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.KoreId).HasColumnName("kore_id")
                .HasMaxLength(64).UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.BeneficialOwner).HasColumnName("beneficial_owner").HasMaxLength(255);
            e.Property(x => x.IsActive).HasColumnName("is_active").HasDefaultValue(true);
            e.Property(x => x.OpenedAt).HasColumnName("opened_at")
                .IsRequired().HasDefaultValueSql("SYSDATETIMEOFFSET()");
            e.Property(x => x.ClosedAt).HasColumnName("closed_at");

            e.HasIndex(x => x.AccountCode).IsUnique().HasDatabaseName("UX_ledger_accounts_code");
            e.HasIndex(x => new { x.Purpose, x.Currency }).HasDatabaseName("IX_ledger_accounts_purpose");
        });

        b.Entity<JournalEntry>(e =>
        {
            e.ToTable("journal_entries", "ledger", t =>
            {
                // The core invariant. An entry cannot be posted unless it balances.
                t.HasCheckConstraint(
                    "CK_journal_entries_balanced",
                    "[posted_at] IS NULL OR ([debit_total] = [credit_total] AND [debit_total] > 0)");
                t.HasCheckConstraint(
                    "CK_journal_entries_line_count",
                    "[posted_at] IS NULL OR [line_count] >= 2");
                t.HasCheckConstraint(
                    "CK_journal_entries_currency_iso",
                    "[currency] LIKE '[A-Z][A-Z][A-Z]'");
                // §7.1: bank_reference and provider_reference are assigned by the
                // bank and the provider. Copying our own reference into them
                // manufactures a correlation instead of recording one.
                t.HasCheckConstraint(
                    "CK_journal_entries_bank_ref_not_internal",
                    "[bank_reference] IS NULL OR [external_reference] IS NULL "
                    + "OR [bank_reference] <> [external_reference]");
                t.HasCheckConstraint(
                    "CK_journal_entries_provider_ref_not_internal",
                    "[provider_reference] IS NULL OR [external_reference] IS NULL "
                    + "OR [provider_reference] <> [external_reference]");
            });

            e.HasKey(x => x.EntryPk);
            e.Property(x => x.EntryPk).HasColumnName("entry_pk").UseIdentityColumn();
            e.Property(x => x.EntryReference).HasColumnName("entry_reference")
                .HasMaxLength(140).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.EntryType).HasColumnName("entry_type").HasMaxLength(32).IsRequired();
            e.Property(x => x.Currency).HasColumnName("currency")
                .HasColumnType("char(3)").IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.DebitTotal).HasColumnName("debit_total").HasPrecision(38, 2);
            e.Property(x => x.CreditTotal).HasColumnName("credit_total").HasPrecision(38, 2);
            e.Property(x => x.LineCount).HasColumnName("line_count").HasDefaultValue(0);
            e.Property(x => x.OccurredAt).HasColumnName("occurred_at").IsRequired();
            e.Property(x => x.PostedAt).HasColumnName("posted_at");
            e.Property(x => x.Narrative).HasColumnName("narrative").HasMaxLength(512);

            e.Property(x => x.KoreId).HasColumnName("kore_id")
                .HasMaxLength(64).UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.Uetr).HasColumnName("uetr")
                .HasMaxLength(36).UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.CorrelationId).HasColumnName("correlation_id")
                .HasMaxLength(64).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.ExternalReference).HasColumnName("external_reference")
                .HasMaxLength(140).UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.BankReference).HasColumnName("bank_reference")
                .HasMaxLength(140).UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.ProviderReference).HasColumnName("provider_reference")
                .HasMaxLength(140).UseCollation(KoreNetCollations.CaseSensitive);

            e.HasIndex(x => x.EntryReference).IsUnique().HasDatabaseName("UX_journal_entries_reference");
            e.HasIndex(x => x.CorrelationId).HasDatabaseName("IX_journal_entries_correlation");
            e.HasIndex(x => x.Uetr).HasDatabaseName("IX_journal_entries_uetr")
                .HasFilter("[uetr] IS NOT NULL");
            e.HasIndex(x => x.PostedAt).HasDatabaseName("IX_journal_entries_unposted")
                .HasFilter("[posted_at] IS NULL");
        });

        b.Entity<JournalLine>(e =>
        {
            e.ToTable("journal_lines", "ledger", t =>
            {
                t.HasCheckConstraint(
                    "CK_journal_lines_direction",
                    "[direction] IN ('DEBIT','CREDIT')");
                // Direction carries the sign, so a negative amount would silently
                // invert a posting.
                t.HasCheckConstraint("CK_journal_lines_amount_positive", "[amount] > 0");
                t.HasCheckConstraint(
                    "CK_journal_lines_currency_iso",
                    "[currency] LIKE '[A-Z][A-Z][A-Z]'");
            });

            e.HasKey(x => x.LinePk);
            e.Property(x => x.LinePk).HasColumnName("line_pk").UseIdentityColumn();
            e.Property(x => x.EntryPk).HasColumnName("entry_pk").IsRequired();
            e.Property(x => x.AccountPk).HasColumnName("account_pk").IsRequired();
            e.Property(x => x.Direction).HasColumnName("direction")
                .HasMaxLength(6).IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.Amount).HasColumnName("amount").HasPrecision(38, 2).IsRequired();
            e.Property(x => x.Currency).HasColumnName("currency")
                .HasColumnType("char(3)").IsRequired().UseCollation(KoreNetCollations.CaseSensitive);
            e.Property(x => x.LineNumber).HasColumnName("line_number").IsRequired();
            e.Property(x => x.Narrative).HasColumnName("narrative").HasMaxLength(512);

            e.HasOne(x => x.Entry).WithMany(x => x.Lines)
                .HasForeignKey(x => x.EntryPk).OnDelete(DeleteBehavior.Cascade);
            // Accounts are never deleted out from under a posting.
            e.HasOne(x => x.Account).WithMany(x => x.Lines)
                .HasForeignKey(x => x.AccountPk).OnDelete(DeleteBehavior.Restrict);

            e.HasIndex(x => new { x.EntryPk, x.LineNumber })
                .IsUnique().HasDatabaseName("UX_journal_lines_entry_line");
            e.HasIndex(x => x.AccountPk).HasDatabaseName("IX_journal_lines_account");
        });
    }
}

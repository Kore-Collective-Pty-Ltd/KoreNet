using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;
using KoreNet.Data.Entities;

namespace KoreNet.Data.Configuration
{
    /// <summary>
    /// Entity Framework configuration for LedgerEntryEntity.
    /// </summary>
    public class LedgerEntryConfiguration(bool isSqlServer) : IEntityTypeConfiguration<LedgerEntryEntity>
    {
        public void Configure(EntityTypeBuilder<LedgerEntryEntity> builder)
        {
            builder.ToTable("LedgerEntries", "ledger");

            builder.HasKey(e => e.Id);

            builder.Property(e => e.Id)
                .HasDefaultValueSql((isSqlServer ? "NEWID()" : "gen_random_uuid()"));

            builder.HasIndex(e => e.EntryId)
                .IsUnique();

            builder.HasIndex(e => e.AuditHash)
                .IsUnique();

            builder.HasIndex(e => e.JournalId);
            builder.HasIndex(e => e.EntryType);
            builder.HasIndex(e => e.EntryStatus);
            builder.HasIndex(e => e.DebitAccountId);
            builder.HasIndex(e => e.CreditAccountId);
            builder.HasIndex(e => e.TransactionId);
            builder.HasIndex(e => e.KoreId);
            builder.HasIndex(e => e.Uetr);
            builder.HasIndex(e => e.EntryDate);
            builder.HasIndex(e => e.ValueDate);
            builder.HasIndex(e => e.SettlementDate);
            builder.HasIndex(e => e.CurrencyCode);
            builder.HasIndex(e => e.ComplianceStatus);
            builder.HasIndex(e => e.GenesisAnchorId);
            builder.HasIndex(e => e.CreatedAt);
            builder.HasIndex(e => e.PostedAt);
            builder.HasIndex(e => e.PreviousEntryHash);

            builder.Property(e => e.EntryStatus)
                .HasDefaultValue("PENDING");

            builder.Property(e => e.ComplianceStatus)
                .HasDefaultValue("PENDING");

            builder.Property(e => e.BaseCurrencyCode)
                .HasDefaultValue("USD");

            builder.Property(e => e.CreatedAt)
                .HasDefaultValueSql(isSqlServer ? "SYSUTCDATETIME()" : "now()");

            builder.Property(e => e.Amount)
                .HasPrecision(38, 8);

            builder.Property(e => e.ExchangeRate)
                .HasPrecision(18, 8);

            builder.Property(e => e.BaseAmount)
                .HasPrecision(38, 8);

            builder.HasOne(e => e.GenesisAnchor)
                .WithMany()
                .HasForeignKey(e => e.GenesisAnchorId)
                .OnDelete(DeleteBehavior.Restrict);
        }
    }
}

using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;
using KoreNet.Data.Entities;

namespace KoreNet.Data.Configuration
{
    /// <summary>
    /// Entity Framework configuration for AccountBalanceEntity.
    /// </summary>
    public class AccountBalanceConfiguration(bool isSqlServer) : IEntityTypeConfiguration<AccountBalanceEntity>
    {
        public void Configure(EntityTypeBuilder<AccountBalanceEntity> builder)
        {
            builder.ToTable("AccountBalances", "ledger");

            builder.HasKey(e => e.Id);

            builder.Property(e => e.Id)
                .HasDefaultValueSql((isSqlServer ? "NEWID()" : "gen_random_uuid()"));

            builder.HasIndex(e => e.BalanceHash)
                .IsUnique();

            builder.HasIndex(e => new { e.AccountId, e.BalanceDate, e.SnapshotType })
                .IsUnique();

            builder.HasIndex(e => e.AccountId);
            builder.HasIndex(e => e.BalanceDate);
            builder.HasIndex(e => e.CurrencyCode);
            builder.HasIndex(e => e.SnapshotType);
            builder.HasIndex(e => e.LastEntryId);
            builder.HasIndex(e => e.CreatedAt);
            builder.HasIndex(e => e.PreviousBalanceHash);

            builder.Property(e => e.AvailableBalance)
                .HasPrecision(38, 8)
                .HasDefaultValue(0);

            builder.Property(e => e.PendingBalance)
                .HasPrecision(38, 8)
                .HasDefaultValue(0);

            builder.Property(e => e.HoldBalance)
                .HasPrecision(38, 8)
                .HasDefaultValue(0);

            builder.Property(e => e.LedgerBalance)
                .HasPrecision(38, 8)
                .HasDefaultValue(0);

            builder.Property(e => e.SnapshotType)
                .HasDefaultValue("REALTIME");

            builder.Property(e => e.CreatedAt)
                .HasDefaultValueSql(isSqlServer ? "SYSUTCDATETIME()" : "now()");

            builder.Property(e => e.BalanceTimestamp)
                .HasDefaultValueSql(isSqlServer ? "SYSUTCDATETIME()" : "now()");
        }
    }
}

using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;
using KoreNet.Data.Entities;

namespace KoreNet.Data.Configuration
{
    /// <summary>
    /// Entity Framework configuration for LedgerAccountEntity.
    /// </summary>
    public class LedgerAccountConfiguration(bool isSqlServer) : IEntityTypeConfiguration<LedgerAccountEntity>
    {
        public void Configure(EntityTypeBuilder<LedgerAccountEntity> builder)
        {
            builder.ToTable("LedgerAccounts", "ledger");

            builder.HasKey(e => e.Id);

            builder.Property(e => e.Id)
                .HasDefaultValueSql((isSqlServer ? "NEWID()" : "gen_random_uuid()"));

            builder.HasIndex(e => e.AccountId)
                .IsUnique();

            builder.HasIndex(e => e.AccountType);
            builder.HasIndex(e => e.AccountClass);
            builder.HasIndex(e => e.OwnerId);
            builder.HasIndex(e => e.VaultId);
            builder.HasIndex(e => e.KoreId);
            builder.HasIndex(e => e.CurrencyCode);
            builder.HasIndex(e => e.KycStatus);
            builder.HasIndex(e => e.AmlStatus);
            builder.HasIndex(e => e.CreatedAt);

            builder.Property(e => e.AccountStatus)
                .HasDefaultValue("ACTIVE");

            builder.Property(e => e.KycStatus)
                .HasDefaultValue("PENDING");

            builder.Property(e => e.AmlStatus)
                .HasDefaultValue("PENDING");

            builder.Property(e => e.CreatedAt)
                .HasDefaultValueSql(isSqlServer ? "SYSUTCDATETIME()" : "now()");

            builder.Property(e => e.CreditLimit)
                .HasPrecision(38, 8);

            builder.Property(e => e.DebitLimit)
                .HasPrecision(38, 8);

            builder.Property(e => e.DailyLimit)
                .HasPrecision(38, 8);
        }
    }
}

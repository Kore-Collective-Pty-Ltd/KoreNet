using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;
using KoreNet.Data.Entities;

namespace KoreNet.Data.Configuration
{
    /// <summary>
    /// Entity Framework configuration for LiquidityStateEntity.
    /// </summary>
    public class LiquidityStateConfiguration(bool isSqlServer) : IEntityTypeConfiguration<LiquidityStateEntity>
    {
        public void Configure(EntityTypeBuilder<LiquidityStateEntity> builder)
        {
            builder.ToTable("LiquidityStates", "ledger");

            builder.HasKey(e => e.Id);

            builder.Property(e => e.Id)
                .HasDefaultValueSql((isSqlServer ? "NEWID()" : "gen_random_uuid()"));

            builder.HasIndex(e => e.StateId)
                .IsUnique();

            builder.HasIndex(e => e.StateHash)
                .IsUnique();

            builder.HasIndex(e => e.PoolId);
            builder.HasIndex(e => e.PoolType);
            builder.HasIndex(e => e.CurrencyCode);
            builder.HasIndex(e => e.LiquidityStatus);
            builder.HasIndex(e => e.StateDate);
            builder.HasIndex(e => e.SourceVaultId);
            builder.HasIndex(e => e.SourceAccountId);
            builder.HasIndex(e => e.CreatedAt);
            builder.HasIndex(e => e.PreviousStateHash);

            builder.Property(e => e.TotalLiquidity)
                .HasPrecision(38, 8)
                .HasDefaultValue(0);

            builder.Property(e => e.AvailableLiquidity)
                .HasPrecision(38, 8)
                .HasDefaultValue(0);

            builder.Property(e => e.ReservedLiquidity)
                .HasPrecision(38, 8)
                .HasDefaultValue(0);

            builder.Property(e => e.PendingInflow)
                .HasPrecision(38, 8)
                .HasDefaultValue(0);

            builder.Property(e => e.PendingOutflow)
                .HasPrecision(38, 8)
                .HasDefaultValue(0);

            builder.Property(e => e.MinimumThreshold)
                .HasPrecision(38, 8);

            builder.Property(e => e.MaximumThreshold)
                .HasPrecision(38, 8);

            builder.Property(e => e.AlertThreshold)
                .HasPrecision(38, 8);

            builder.Property(e => e.LiquidityStatus)
                .HasDefaultValue("NORMAL");

            builder.Property(e => e.CreatedAt)
                .HasDefaultValueSql(isSqlServer ? "SYSUTCDATETIME()" : "now()");

            builder.Property(e => e.StateTimestamp)
                .HasDefaultValueSql(isSqlServer ? "SYSUTCDATETIME()" : "now()");
        }
    }
}

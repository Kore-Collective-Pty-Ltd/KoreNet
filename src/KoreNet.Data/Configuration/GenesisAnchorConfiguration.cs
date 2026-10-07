using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;
using KoreNet.Data.Entities;

namespace KoreNet.Data.Configuration
{
    /// <summary>
    /// Entity Framework configuration for GenesisAnchorEntity.
    /// </summary>
    public class GenesisAnchorConfiguration(bool isSqlServer) : IEntityTypeConfiguration<GenesisAnchorEntity>
    {
        public void Configure(EntityTypeBuilder<GenesisAnchorEntity> builder)
        {
            builder.ToTable("GenesisAnchors", "ledger");

            builder.HasKey(e => e.Id);

            builder.Property(e => e.Id)
                .HasDefaultValueSql((isSqlServer ? "NEWID()" : "gen_random_uuid()"));

            builder.HasIndex(e => e.AnchorId)
                .IsUnique();

            builder.HasIndex(e => e.AnchorHash)
                .IsUnique();

            builder.HasIndex(e => e.GenesisTimestamp);
            builder.HasIndex(e => e.AnchorType);
            builder.HasIndex(e => e.VaultId);
            builder.HasIndex(e => e.KoreId);
            builder.HasIndex(e => e.TransactionId);
            builder.HasIndex(e => e.BlockchainTxHash);
            builder.HasIndex(e => e.GenesisSequence);
            builder.HasIndex(e => e.CreatedAt);
            builder.HasIndex(e => e.PreviousAnchorHash);

            builder.Property(e => e.CreatedAt)
                .HasDefaultValueSql(isSqlServer ? "SYSUTCDATETIME()" : "now()");

            builder.Property(e => e.GenesisTimestamp)
                .HasDefaultValueSql(isSqlServer ? "SYSUTCDATETIME()" : "now()");

            builder.Property(e => e.GenesisBlock)
                .HasDefaultValue(0);

            builder.Property(e => e.SignatureAlgorithm)
                .HasDefaultValue("SHA256");

            builder.Property(e => e.BlockchainConfirmations)
                .HasDefaultValue(0);
        }
    }
}

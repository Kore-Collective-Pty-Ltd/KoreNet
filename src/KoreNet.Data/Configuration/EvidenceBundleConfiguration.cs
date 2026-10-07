using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;
using KoreNet.Data.Entities;

namespace KoreNet.Data.Configuration
{
    /// <summary>
    /// Entity Framework configuration for EvidenceBundleEntity.
    /// </summary>
    public class EvidenceBundleConfiguration(bool isSqlServer) : IEntityTypeConfiguration<EvidenceBundleEntity>
    {
        public void Configure(EntityTypeBuilder<EvidenceBundleEntity> builder)
        {
            builder.ToTable("EvidenceBundles", "ledger");

            builder.HasKey(e => e.Id);

            builder.Property(e => e.Id)
                .HasDefaultValueSql((isSqlServer ? "NEWID()" : "gen_random_uuid()"));

            builder.HasIndex(e => e.BundleId)
                .IsUnique();

            builder.HasIndex(e => e.ContentHash)
                .IsUnique();

            builder.HasIndex(e => e.BundleType);
            builder.HasIndex(e => e.BundleStatus);
            builder.HasIndex(e => e.StorageType);
            builder.HasIndex(e => e.KoreId);
            builder.HasIndex(e => e.TransactionId);
            builder.HasIndex(e => e.VaultId);
            builder.HasIndex(e => e.Uetr);
            builder.HasIndex(e => e.RetentionExpiryDate);
            builder.HasIndex(e => e.ComplianceStatus);
            builder.HasIndex(e => e.GenesisAnchorId);
            builder.HasIndex(e => e.CreatedAt);
            builder.HasIndex(e => e.VerifiedAt);

            builder.Property(e => e.BundleStatus)
                .HasDefaultValue("PENDING");

            builder.Property(e => e.IsEncrypted)
                .HasDefaultValue(true);

            builder.Property(e => e.FileCount)
                .HasDefaultValue(1);

            builder.Property(e => e.RetentionPeriodDays)
                .HasDefaultValue(2555); // 7 years

            builder.Property(e => e.ComplianceStatus)
                .HasDefaultValue("ACTIVE");

            builder.Property(e => e.CreatedAt)
                .HasDefaultValueSql(isSqlServer ? "SYSUTCDATETIME()" : "now()");

            builder.HasOne(e => e.GenesisAnchor)
                .WithMany()
                .HasForeignKey(e => e.GenesisAnchorId)
                .OnDelete(DeleteBehavior.Restrict);
        }
    }
}

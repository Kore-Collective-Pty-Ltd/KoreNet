using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;
using KoreNet.Data.Entities;

namespace KoreNet.Data.Configuration
{
    /// <summary>
    /// Entity Framework configuration for GlobalBankStructureEntity.
    /// </summary>
    public class GlobalBankStructureConfiguration(bool isSqlServer) : IEntityTypeConfiguration<GlobalBankStructureEntity>
    {
        public void Configure(EntityTypeBuilder<GlobalBankStructureEntity> builder)
        {
            builder.ToTable("GlobalBankStructures", "ledger");

            builder.HasKey(e => e.Id);

            builder.Property(e => e.Id)
                .HasDefaultValueSql((isSqlServer ? "NEWID()" : "gen_random_uuid()"));

            builder.HasIndex(e => e.InstitutionId);
            builder.HasIndex(e => e.SwiftBic);
            builder.HasIndex(e => e.EntityId).IsUnique();
            builder.HasIndex(e => e.EntityType);
            builder.HasIndex(e => e.EntityCategory);
            builder.HasIndex(e => e.EntityStatus);
            builder.HasIndex(e => e.Country);
            builder.HasIndex(e => e.PrimaryCurrency);
            builder.HasIndex(e => e.DeploymentId);
            builder.HasIndex(e => e.MergeId);
            builder.HasIndex(e => e.CreatedAt);

            // Composite index for institution + category queries
            builder.HasIndex(e => new { e.InstitutionId, e.EntityCategory });

            builder.Property(e => e.EntityStatus)
                .HasDefaultValue("ACTIVE");

            builder.Property(e => e.CreatedAt)
                .HasDefaultValueSql(isSqlServer ? "SYSUTCDATETIME()" : "now()");

            // Use PostgreSQL xmin system column for optimistic concurrency
            if (isSqlServer)
            {
                // CLR uint cannot map to SQL Server rowversion; keep xmin pg-only
                // and give the SQL Server model a native rowversion shadow column.
                builder.Ignore(e => e.RowVersion);
                builder.Property<byte[]>("SqlRowVersion")
                    .HasColumnName("RowVersion")
                    .IsRowVersion();
            }
            else
            {
                builder.Property(e => e.RowVersion)
                    .IsRowVersion();
            }
        }
    }
}

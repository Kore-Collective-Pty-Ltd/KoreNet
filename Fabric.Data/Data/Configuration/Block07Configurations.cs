using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;

namespace Fabric.Data.Data.Configuration;

/// <summary>Block07 final-extinguishment ledger — migrated from Block07.Module's private schema into the shared Fabric store.</summary>
public class ExtinguishmentRecordConfiguration : IEntityTypeConfiguration<ExtinguishmentRecord>
{
    public void Configure(EntityTypeBuilder<ExtinguishmentRecord> entity)
    {
        entity.ToTable("extinguishments", "block07");
        entity.HasKey(e => e.RecordId);
        entity.Property(e => e.RecordId).ValueGeneratedNever();
        entity.Property(e => e.ExtinguishedAmount).HasPrecision(38, 18);
        entity.HasIndex(e => e.ObligationId);
        entity.HasIndex(e => e.ExtinguishedAt);
        entity.HasIndex(e => e.AuditHash);
    }
}

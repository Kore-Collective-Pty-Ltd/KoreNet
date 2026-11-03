using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;

namespace Fabric.Data.Data.Configuration;

/// <summary>EternalDragon schema — migrated from EternalDragon.Module's private schema into the shared Fabric store.</summary>
public class ChronicleEntryConfiguration : IEntityTypeConfiguration<ChronicleEntry>
{
    public void Configure(EntityTypeBuilder<ChronicleEntry> entity)
    {
        entity.ToTable("Chronicles");
        entity.HasKey(x => x.EntryId);
        entity.HasIndex(x => x.CorrelationId);
        entity.HasIndex(x => x.EntryType);
        entity.HasIndex(x => x.RecordedAt);
        // PostgreSQL: ("SupersededBy" IS NULL) STORED — T-SQL equivalent, PERSISTED.
        entity.Property(x => x.IsActive).HasComputedColumnSql("([SupersededBy] IS NULL)", stored: true);
    }
}

public class DoctrineDocumentConfiguration : IEntityTypeConfiguration<DoctrineDocument>
{
    public void Configure(EntityTypeBuilder<DoctrineDocument> entity)
    {
        entity.ToTable("Doctrines");
        entity.HasKey(x => x.DoctrineId);
        entity.HasIndex(x => new { x.DoctrineKey, x.Version }).IsUnique();
        entity.HasIndex(x => x.Status);
        entity.Ignore(x => x.IsActive);
    }
}

public class ContinuityCustodianConfiguration : IEntityTypeConfiguration<ContinuityCustodian>
{
    public void Configure(EntityTypeBuilder<ContinuityCustodian> entity)
    {
        entity.ToTable("Custodians");
        entity.HasKey(x => x.CustodianId);
        entity.HasIndex(x => x.Role);
        entity.Ignore(x => x.IsActive);
    }
}

using Fabric.Data.Entities;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;

namespace Fabric.Data.Data.Configuration;

/// <summary>
/// Composite-key configuration for the IFICH and KMA durable stores.
/// Their entities carry no [Key] attribute because the primary keys are
/// multi-column; discovered automatically by ApplyConfigurationsFromAssembly.
/// </summary>
public sealed class IfichStateEntryConfiguration : IEntityTypeConfiguration<IfichStateEntryEntity>
{
    public void Configure(EntityTypeBuilder<IfichStateEntryEntity> entity)
    {
        entity.HasKey(e => new { e.StoreName, e.EntryKey });
    }
}

public sealed class IfichStateIndexConfiguration : IEntityTypeConfiguration<IfichStateIndexEntity>
{
    public void Configure(EntityTypeBuilder<IfichStateIndexEntity> entity)
    {
        entity.HasKey(e => new { e.StoreName, e.IndexName, e.IndexValue, e.EntryKey });
        entity.HasIndex(e => new { e.StoreName, e.IndexName, e.IndexValue })
            .HasDatabaseName("IX_IfichStateIndexes_Lookup");
    }
}

public sealed class KmaUserBalanceConfiguration : IEntityTypeConfiguration<KmaUserBalanceEntity>
{
    public void Configure(EntityTypeBuilder<KmaUserBalanceEntity> entity)
    {
        entity.HasKey(e => new { e.KoreId, e.Currency });
    }
}

public sealed class KmaPullAggregateConfiguration : IEntityTypeConfiguration<KmaPullAggregateEntity>
{
    public void Configure(EntityTypeBuilder<KmaPullAggregateEntity> entity)
    {
        entity.HasKey(e => new { e.SourceType, e.SourceId, e.Currency });
    }
}

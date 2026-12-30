using Fabric.Data.Entities;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;

namespace Fabric.Data.Data.Configuration;

/// <summary>
/// AtomicSwap persistence mapping. One row per swap attempt keyed by SwapId;
/// Status/CreatedAtUtc index supports the active-swap listing query.
/// </summary>
public class AtomicSwapRecordEntityConfiguration : IEntityTypeConfiguration<AtomicSwapRecordEntity>
{
    public void Configure(EntityTypeBuilder<AtomicSwapRecordEntity> entity)
    {
        entity.ToTable("AtomicSwapRecords", "dbo");
        entity.HasKey(e => e.SwapId);
        entity.Property(e => e.GiveAmount).HasPrecision(38, 18);
        entity.HasIndex(e => new { e.Status, e.CreatedAtUtc });
        entity.HasIndex(e => e.CorrelationId);
    }
}

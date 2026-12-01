using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;

namespace Fabric.Data.Data.Configuration;

/// <summary>FX schema — migrated from FX.Module's private schema into the shared Fabric store.</summary>
public class FXQuoteEntityConfiguration : IEntityTypeConfiguration<FXQuoteEntity>
{
    public void Configure(EntityTypeBuilder<FXQuoteEntity> entity)
    {
        entity.ToTable("quotes", "fx");
        entity.HasKey(e => e.QuoteId);
        entity.Property(e => e.QuoteId).ValueGeneratedNever();
        entity.Property(e => e.FromAmount).HasPrecision(38, 18);
        entity.Property(e => e.ToAmount).HasPrecision(38, 18);
        entity.Property(e => e.Rate).HasPrecision(38, 18);
        entity.HasIndex(e => e.ValidUntil);
    }
}

public class FXOrderEntityConfiguration : IEntityTypeConfiguration<FXOrderEntity>
{
    public void Configure(EntityTypeBuilder<FXOrderEntity> entity)
    {
        entity.ToTable("orders", "fx");
        entity.HasKey(e => e.OrderId);
        entity.Property(e => e.OrderId).ValueGeneratedNever();
        entity.Property(e => e.Amount).HasPrecision(38, 18);
        entity.Property(e => e.Rate).HasPrecision(38, 18);
        entity.Property(e => e.TargetRate).HasPrecision(38, 18);
        entity.HasIndex(e => e.Status);
        entity.HasIndex(e => e.BaseCurrency);
        entity.HasIndex(e => e.CreatedAt);
    }
}

public class FXHedgeEntityConfiguration : IEntityTypeConfiguration<FXHedgeEntity>
{
    public void Configure(EntityTypeBuilder<FXHedgeEntity> entity)
    {
        entity.ToTable("hedges", "fx");
        entity.HasKey(e => e.HedgeId);
        entity.Property(e => e.HedgeId).ValueGeneratedNever();
        entity.Property(e => e.Amount).HasPrecision(38, 18);
        entity.Property(e => e.Rate).HasPrecision(38, 18);
        entity.Property(e => e.UnrealizedPnL).HasPrecision(38, 18);
        entity.HasIndex(e => e.Status);
    }
}

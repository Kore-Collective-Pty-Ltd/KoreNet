using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;

namespace Fabric.Data.Data.Configuration;

/// <summary>
/// PaymentFinality schema — migrated from PaymentFinality.Module's private
/// PostgreSQL "finality" schema into the shared Fabric store. Table/column
/// names are annotation-mapped on the entities (snake_case preserved); this
/// class carries only the fluent settings attributes cannot express:
/// decimal precision, JSON column types (jsonb → nvarchar(max)) and the
/// cascade relationships back to the payment_finality parent.
/// </summary>
public class PaymentFinalityEntityConfiguration : IEntityTypeConfiguration<PaymentFinalityEntity>
{
    public void Configure(EntityTypeBuilder<PaymentFinalityEntity> entity)
    {
        entity.Property(e => e.Amount).HasPrecision(38, 4);
        entity.Property(e => e.MetadataJson).HasColumnType("nvarchar(max)");
    }
}

public class PaymentFinalityTransitionEntityConfiguration : IEntityTypeConfiguration<PaymentFinalityTransitionEntity>
{
    public void Configure(EntityTypeBuilder<PaymentFinalityTransitionEntity> entity)
    {
        entity.Property(e => e.EvidenceJson).HasColumnType("nvarchar(max)");
        entity.HasOne(e => e.PaymentFinality)
            .WithMany()
            .HasForeignKey(e => e.PaymentFinalityId)
            .OnDelete(DeleteBehavior.Cascade);
    }
}

public class BookingInstructionEntityConfiguration : IEntityTypeConfiguration<BookingInstructionEntity>
{
    public void Configure(EntityTypeBuilder<BookingInstructionEntity> entity)
    {
        entity.Property(e => e.Amount).HasPrecision(38, 4);
        entity.Property(e => e.MetadataJson).HasColumnType("nvarchar(max)");
        entity.HasOne(e => e.PaymentFinality)
            .WithMany()
            .HasForeignKey(e => e.PaymentFinalityId)
            .OnDelete(DeleteBehavior.Cascade);
    }
}

public class FinalityReconciliationRecordEntityConfiguration : IEntityTypeConfiguration<ReconciliationRecordEntity>
{
    public void Configure(EntityTypeBuilder<ReconciliationRecordEntity> entity)
    {
        entity.Property(e => e.NostroBalance).HasPrecision(38, 4);
        entity.Property(e => e.GLBalance).HasPrecision(38, 4);
        entity.Property(e => e.SubledgerBalance).HasPrecision(38, 4);
        entity.Property(e => e.SubledgerSum).HasPrecision(38, 4);
        entity.Property(e => e.NostroGLDifference).HasPrecision(38, 4);
        entity.Property(e => e.GLSubledgerDifference).HasPrecision(38, 4);
        entity.Property(e => e.MetadataJson).HasColumnType("nvarchar(max)");
        entity.HasOne(e => e.PaymentFinality)
            .WithMany()
            .HasForeignKey(e => e.PaymentFinalityId)
            .OnDelete(DeleteBehavior.Cascade);
    }
}

public class FinalitySentinelAlertEntityConfiguration : IEntityTypeConfiguration<FinalitySentinelAlertEntity>
{
    public void Configure(EntityTypeBuilder<FinalitySentinelAlertEntity> entity)
    {
        entity.Property(e => e.MetadataJson).HasColumnType("nvarchar(max)");
        entity.HasOne(e => e.PaymentFinality)
            .WithMany()
            .HasForeignKey(e => e.PaymentFinalityId)
            .OnDelete(DeleteBehavior.Cascade);
    }
}

using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;

namespace Fabric.Data.Data.Configuration;

/// <summary>Escrow schema — migrated from Escrow.Module's private schema into the shared Fabric store.</summary>
public class EscrowEntityConfiguration : IEntityTypeConfiguration<EscrowEntity>
{
    public void Configure(EntityTypeBuilder<EscrowEntity> entity)
    {
        entity.ToTable("escrows", "escrow");
        entity.HasKey(e => e.EscrowId);
        entity.Property(e => e.EscrowId).ValueGeneratedNever();
        entity.Property(e => e.Amount).HasPrecision(38, 18);
        entity.Property(e => e.FundedAmount).HasPrecision(38, 18);
        entity.HasIndex(e => e.PayerId);
        entity.HasIndex(e => e.PayeeId);
        entity.HasIndex(e => e.Status);
        entity.HasIndex(e => e.CreatedAt);
    }
}

public class ConditionEntityConfiguration : IEntityTypeConfiguration<ConditionEntity>
{
    public void Configure(EntityTypeBuilder<ConditionEntity> entity)
    {
        entity.ToTable("conditions", "escrow");
        entity.HasKey(e => e.ConditionId);
        entity.Property(e => e.ConditionId).ValueGeneratedNever();
        entity.HasIndex(e => e.EscrowId);
    }
}

public class SignatureEntityConfiguration : IEntityTypeConfiguration<SignatureEntity>
{
    public void Configure(EntityTypeBuilder<SignatureEntity> entity)
    {
        entity.ToTable("signatures", "escrow");
        entity.HasKey(e => e.SignatureId);
        entity.Property(e => e.SignatureId).ValueGeneratedNever();
        entity.HasIndex(e => e.EscrowId);
    }
}

public class DisputeEntityConfiguration : IEntityTypeConfiguration<DisputeEntity>
{
    public void Configure(EntityTypeBuilder<DisputeEntity> entity)
    {
        entity.ToTable("disputes", "escrow");
        entity.HasKey(e => e.DisputeId);
        entity.Property(e => e.DisputeId).ValueGeneratedNever();
        entity.HasIndex(e => e.EscrowId);
    }
}

public class AnchorEntityConfiguration : IEntityTypeConfiguration<AnchorEntity>
{
    public void Configure(EntityTypeBuilder<AnchorEntity> entity)
    {
        entity.ToTable("anchors", "escrow");
        entity.HasKey(e => e.AnchorId);
        entity.Property(e => e.AnchorId).ValueGeneratedNever();
        entity.HasIndex(e => e.EscrowId);
    }
}

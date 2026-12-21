using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;

namespace Fabric.Data.Data.Configuration;

/// <summary>FastPass schema — migrated from FastPass.Module's private schema into the shared Fabric store.</summary>
public class SettlementInstructionConfiguration : IEntityTypeConfiguration<SettlementInstruction>
{
    public void Configure(EntityTypeBuilder<SettlementInstruction> entity)
    {
        entity.ToTable("Instructions");
        entity.HasKey(x => x.InstructionId);
        entity.HasIndex(x => x.CorrelationId).IsUnique();
        entity.HasIndex(x => x.State);
        entity.HasIndex(x => x.DebtorSovereignId);
        entity.HasIndex(x => x.CreditSovereignId);
        entity.HasIndex(x => x.SubmittedAt);
        entity.Property(x => x.Amount).HasPrecision(28, 8);
        entity.HasMany(x => x.TransitLog).WithOne().HasForeignKey(t => t.InstructionId);
        entity.Ignore(x => x.IsFinal);
    }
}

public class TransitEnvelopeConfiguration : IEntityTypeConfiguration<TransitEnvelope>
{
    public void Configure(EntityTypeBuilder<TransitEnvelope> entity)
    {
        entity.ToTable("TransitLog");
        entity.HasKey(x => x.EnvelopeId);
        entity.HasIndex(x => x.InstructionId);
        entity.HasIndex(x => x.TransitionedAt);
    }
}

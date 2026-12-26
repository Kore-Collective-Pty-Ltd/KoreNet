using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;

namespace Fabric.Data.Data.Configuration;

/// <summary>EternalGateway schema — migrated from EternalGateway.Module's private schema into the shared Fabric store.</summary>
public class SovereignTreatyConfiguration : IEntityTypeConfiguration<SovereignTreaty>
{
    public void Configure(EntityTypeBuilder<SovereignTreaty> entity)
    {
        entity.ToTable("Treaties", "dbo");
        entity.HasKey(x => x.TreatyId);
        entity.HasIndex(x => new { x.ParticipantASovereignId, x.ParticipantBSovereignId, x.Status });
        entity.HasMany(x => x.Signatures).WithOne().HasForeignKey(s => s.TreatyId);
        entity.Ignore(x => x.IsActive);
    }
}

public class TreatySignatureConfiguration : IEntityTypeConfiguration<TreatySignature>
{
    public void Configure(EntityTypeBuilder<TreatySignature> entity)
    {
        entity.ToTable("TreatySignatures", "dbo");
        entity.HasKey(x => x.SignatureId);
        entity.HasIndex(x => x.TreatyId);
    }
}

public class SovereignParticipantConfiguration : IEntityTypeConfiguration<SovereignParticipant>
{
    public void Configure(EntityTypeBuilder<SovereignParticipant> entity)
    {
        entity.ToTable("Participants", "dbo");
        entity.HasKey(x => x.ParticipantId);
        entity.HasIndex(x => x.SovereignId).IsUnique();
        entity.HasIndex(x => x.Jurisdiction);
        entity.Ignore(x => x.IsActive);
    }
}

public class SovereignProductEntitlementConfiguration : IEntityTypeConfiguration<SovereignProductEntitlement>
{
    public void Configure(EntityTypeBuilder<SovereignProductEntitlement> entity)
    {
        entity.ToTable("ProductEntitlements");
        entity.HasKey(x => x.EntitlementId);
        entity.HasIndex(x => new { x.PersonSovereignId, x.ProductCode, x.ProductSovereignId });
        entity.HasIndex(x => new { x.ProductCode, x.Status });
        entity.Ignore(x => x.IsActive);
    }
}

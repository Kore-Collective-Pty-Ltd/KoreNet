using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;

namespace Fabric.Data.Data.Configuration;

/// <summary>BRYAN schema — migrated from BRYAN.Module's private store into the shared Fabric store.</summary>
public class BryanRiskScoreEntityConfiguration : IEntityTypeConfiguration<BryanRiskScoreEntity>
{
    public void Configure(EntityTypeBuilder<BryanRiskScoreEntity> entity)
    {
        entity.ToTable("bryan_risk_scores");
        entity.HasKey(x => x.Id);
        entity.HasIndex(x => x.EntityId);
        entity.HasIndex(x => x.CorrelationId);
        entity.Property(x => x.Score).HasPrecision(5, 2);
        // PostgreSQL jsonb → SQL Server: JSON document stored as nvarchar(max).
        entity.Property(x => x.RiskFactorsJson).HasColumnType("nvarchar(max)");
    }
}

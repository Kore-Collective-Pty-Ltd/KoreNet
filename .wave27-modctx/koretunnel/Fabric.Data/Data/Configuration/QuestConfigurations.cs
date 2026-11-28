using Fabric.Data.Entities;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;

namespace Fabric.Data.Data.Configuration;

/// <summary>
/// QUEST training attestation projection — durable store for the KoreChain-anchored
/// training attestations consumed by Quest.Module's EF attestation store.
/// Composite key (CandidateOperatorId, ScenarioId): re-certification overwrites.
/// </summary>
public class QuestTrainingAttestationEntityConfiguration : IEntityTypeConfiguration<QuestTrainingAttestationEntity>
{
    public void Configure(EntityTypeBuilder<QuestTrainingAttestationEntity> entity)
    {
        entity.ToTable("QuestTrainingAttestations");
        entity.HasKey(e => new { e.CandidateOperatorId, e.ScenarioId });
        entity.Property(e => e.CandidateOperatorId).HasMaxLength(256);
        entity.Property(e => e.ScenarioId).HasMaxLength(128);
        entity.Property(e => e.ShadowCampaignId).HasMaxLength(128);
        entity.Property(e => e.Result).HasMaxLength(32);
        entity.Property(e => e.FailureReason).HasMaxLength(2000);
        entity.Property(e => e.Signature).HasMaxLength(256);
        entity.HasIndex(e => e.ShadowCampaignId);
        entity.HasIndex(e => e.ValidUntilUtc);
    }
}

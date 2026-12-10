using Fabric.Data.Data;
using Microsoft.EntityFrameworkCore;
using Sentinel.Inbound.Module.Data.Entities;

namespace Sentinel.Inbound.Module.Data;

/// <summary>
/// Backward-compatibility shim. The Sentinel persistence model has been folded
/// into the shared <see cref="FabricDbContext"/> (SQL Server, schema "sentinel").
/// Keeps the legacy DbSet names so out-of-scope consumers continue to compile;
/// new code should inject <see cref="FabricDbContext"/>.
/// </summary>
[Obsolete("Use Fabric.Data.Data.FabricDbContext via AddFabricData().")]
public class SentinelInboundDbContext : FabricDbContext
{
    public SentinelInboundDbContext(DbContextOptions<SentinelInboundDbContext> options)
        : base(options)
    {
    }

    public DbSet<SentinelInboundIncidentEntity> Incidents => Set<SentinelInboundIncidentEntity>();
    public DbSet<SentinelInboundTransitionEntity> Transitions => Set<SentinelInboundTransitionEntity>();
    public DbSet<SentinelInboundEvidenceEntity> Evidence => Set<SentinelInboundEvidenceEntity>();
    public DbSet<SentinelInboundNarrativeEntity> Narratives => Set<SentinelInboundNarrativeEntity>();
    public DbSet<SentinelNarrativeChangeEntity> NarrativeChanges => Set<SentinelNarrativeChangeEntity>();
    public DbSet<SentinelInboundEscalationEntity> Escalations => Set<SentinelInboundEscalationEntity>();
    public DbSet<SentinelBankLedgerInferenceEntity> LedgerInferences => Set<SentinelBankLedgerInferenceEntity>();
    public DbSet<SentinelRegulatorBriefingEntity> RegulatorBriefings => Set<SentinelRegulatorBriefingEntity>();
    public DbSet<SentinelSubmissionEntity> Submissions => Set<SentinelSubmissionEntity>();
    public DbSet<SentinelInboundSignalEntity> Signals => Set<SentinelInboundSignalEntity>();
    public DbSet<SentinelShadowModeStateEntity> ShadowModeStates => Set<SentinelShadowModeStateEntity>();
    public DbSet<SentinelShadowModeDetectionEntity> ShadowModeDetections => Set<SentinelShadowModeDetectionEntity>();
    public DbSet<SentinelLiveFireStateEntity> LiveFireStates => Set<SentinelLiveFireStateEntity>();
    public DbSet<SentinelLiveFireActionEntity> LiveFireActions => Set<SentinelLiveFireActionEntity>();
}

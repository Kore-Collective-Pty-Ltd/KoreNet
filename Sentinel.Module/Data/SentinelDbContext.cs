using Fabric.Data.Data;
using Microsoft.EntityFrameworkCore;
using Sentinel.Module.Entities;

namespace Sentinel.Module.Data;

/// <summary>
/// Backward-compatibility shim. The Sentinel persistence model has been folded
/// into the shared <see cref="FabricDbContext"/> (SQL Server, schema "sentinel").
/// Keeps the legacy DbSet names so out-of-scope consumers (test projects)
/// continue to compile; new code should inject <see cref="FabricDbContext"/>.
/// </summary>
[Obsolete("Use Fabric.Data.Data.FabricDbContext via AddFabricData().")]
public class SentinelDbContext : FabricDbContext
{
    public SentinelDbContext(DbContextOptions<SentinelDbContext> options)
        : base(options)
    {
    }

    public DbSet<SentinelTransaction> Transactions => Set<SentinelTransaction>();
    public new DbSet<TransactionStateTransition> StateTransitions => Set<TransactionStateTransition>();
    public DbSet<ExternalObservation> ExternalObservations => Set<ExternalObservation>();
    public new DbSet<SentinelEvent> SentinelEvents => Set<SentinelEvent>();
    public DbSet<ExpectedEvidence> ExpectedEvidences => Set<ExpectedEvidence>();
    public DbSet<EscalationTask> EscalationTasks => Set<EscalationTask>();
    public DbSet<IncidentPack> IncidentPacks => Set<IncidentPack>();
    public DbSet<DivergenceRecord> DivergenceRecords => Set<DivergenceRecord>();
    public DbSet<PatternTracker> PatternTrackers => Set<PatternTracker>();
}

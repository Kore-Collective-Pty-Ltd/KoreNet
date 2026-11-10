using Fabric.Data.Data;
using Microsoft.EntityFrameworkCore;
using Sentinel.LedgerFinality.Entities;

namespace Sentinel.LedgerFinality.Data;

/// <summary>
/// Backward-compatibility shim. The ledger-finality persistence model has been
/// folded into the shared <see cref="FabricDbContext"/> (SQL Server, schema
/// "sentinel" — was "ledger_finality"). Keeps the legacy DbSet names so
/// out-of-scope consumers continue to compile; new code should inject
/// <see cref="FabricDbContext"/>.
/// </summary>
[Obsolete("Use Fabric.Data.Data.FabricDbContext via AddFabricData().")]
public class LedgerFinalityDbContext : FabricDbContext
{
    public LedgerFinalityDbContext(DbContextOptions<LedgerFinalityDbContext> options)
        : base(options)
    {
    }

    protected override void OnConfiguring(DbContextOptionsBuilder optionsBuilder)
    {
        base.OnConfiguring(optionsBuilder);
        optionsBuilder.ConfigureWarnings(w =>
            w.Ignore(Microsoft.EntityFrameworkCore.Diagnostics.RelationalEventId.PendingModelChangesWarning));
    }

    public DbSet<LedgerFinalityTransaction> Transactions => Set<LedgerFinalityTransaction>();
    public new DbSet<LedgerStateTransition> StateTransitions => Set<LedgerStateTransition>();
    public DbSet<PostingAttestation> PostingAttestations => Set<PostingAttestation>();
    public DbSet<HardSlaClockEntry> HardSlaClockEntries => Set<HardSlaClockEntry>();
    public DbSet<RegulatorBundle> RegulatorBundles => Set<RegulatorBundle>();
    public DbSet<NarrativeLock> NarrativeLocks => Set<NarrativeLock>();
    public DbSet<ReplaySettlementRecord> ReplaySettlementRecords => Set<ReplaySettlementRecord>();
    public DbSet<SpendabilityTest> SpendabilityTests => Set<SpendabilityTest>();
    public DbSet<PatternTracker> PatternTrackers => Set<PatternTracker>();
    public DbSet<PatternExposureReport> PatternExposureReports => Set<PatternExposureReport>();
    public DbSet<LedgerViolationEvent> ViolationEvents => Set<LedgerViolationEvent>();
    public DbSet<SentinelAutoActionLog> AutoActionLogs => Set<SentinelAutoActionLog>();
}

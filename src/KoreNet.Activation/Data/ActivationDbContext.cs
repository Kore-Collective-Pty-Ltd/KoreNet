using Common.Fabric.Genesis;
using Microsoft.EntityFrameworkCore;
using KoreNet.Common.Persistence;

namespace KoreNet.Activation.Data;

/// <summary>
/// Activation service DbContext — maps the Common.Fabric.Genesis entity
/// surface (activation_records, genesis_anchors, genesis_audit_logs and the
/// sentinel/forensics entities) into the posting_core schema that
/// korenet-posting owns and reads for its epoch admissibility gate.
///
/// Root-cause fix: the shared repositories in Common.Fabric.Genesis inject a
/// bare Microsoft.EntityFrameworkCore.DbContext, but this host only registered
/// the module-scoped GenesisDbContext, so every /api/Activation/* endpoint
/// threw InvalidOperationException (HTTP 500). Mirrors the Posting service
/// registration that fixed the same bug class there.
/// </summary>
public class ActivationDbContext : DbContext
{
    public ActivationDbContext(DbContextOptions<ActivationDbContext> options) : base(options) { }

    public DbSet<ActivationRecordEntity> ActivationRecords => Set<ActivationRecordEntity>();
    public DbSet<GenesisAnchorEntity> GenesisAnchors => Set<GenesisAnchorEntity>();
    public DbSet<GenesisAuditLogEntity> GenesisAuditLogs => Set<GenesisAuditLogEntity>();
    public DbSet<VaultPostingEntity> VaultPostings => Set<VaultPostingEntity>();
    public DbSet<VaultBalanceSnapshotEntity> VaultBalanceSnapshots => Set<VaultBalanceSnapshotEntity>();

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        base.OnModelCreating(modelBuilder);

        // Same mapping as PostingDbContext — GenesisServiceExtensions resolves
        // Set<VaultPostingEntity>/Set<VaultBalanceSnapshotEntity> lazily on the
        // bare DbContext, so they must exist in this model too.
        modelBuilder.Entity<VaultPostingEntity>(e =>
        {
            e.ToTable("vault_postings", "posting_core");
            e.HasIndex(x => new { x.VaultId, x.EpochId, x.PostedAtUtc });
            e.HasIndex(x => x.TransactionId);
        });

        modelBuilder.Entity<VaultBalanceSnapshotEntity>(e =>
        {
            e.ToTable("vault_balance_snapshots", "posting_core");
            e.HasIndex(x => new { x.VaultId, x.EpochId }).IsUnique();
        });

        // Every Common.Fabric.Genesis repository injects a bare DbContext and
        // calls Set<T>() lazily — map the full Genesis entity surface so any
        // resolved repository works. Entities carry [Table]/[Key]/[Column]
        // annotations; HasDefaultSchema places them alongside the posting tables.
        modelBuilder.HasDefaultSchema("posting_core");
        foreach (var entityType in GenesisEntityTypes)
        {
            modelBuilder.Entity(entityType);
        }
    }

    private static readonly Type[] GenesisEntityTypes =
    [
        typeof(GenesisAnchorEntity),
        typeof(GenesisAuditLogEntity),
        typeof(ActivationRecordEntity),
        typeof(SentinelObserverAlertEntity),
        typeof(LedgerMappingEntity),
        typeof(PostingInstructionEntity),
        typeof(LiquidityStateEntity),
        typeof(BankVaultMirrorEntity),
        typeof(DriftDetectionEntity),
        typeof(SentinelActiveTriggerEntity),
        typeof(ForensicLedgerEntity),
        typeof(EvidenceBundleEntity),
        typeof(SentinelForensicTriggerEntity),
    ];
}

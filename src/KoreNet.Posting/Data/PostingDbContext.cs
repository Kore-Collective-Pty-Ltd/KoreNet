using Common.Fabric.Genesis;
using Microsoft.EntityFrameworkCore;
using KoreNet.Common.Persistence;

namespace KoreNet.Posting.Data;

/// <summary>
/// Posting service DbContext — maps the Common.Fabric.Genesis vault posting
/// entities (vault_postings, vault_balance_snapshots) used by the posting
/// engine repositories.
///
/// Root-cause fix: the shared repositories in Common.Fabric.Genesis inject a
/// bare Microsoft.EntityFrameworkCore.DbContext, but no host registered one,
/// so every posting endpoint threw InvalidOperationException (HTTP 500).
/// This context is registered in Program.cs and IVaultPostingRepository is
/// overridden to the SqlServer-backed implementation below.
/// </summary>
public class PostingDbContext : DbContext
{
    public PostingDbContext(DbContextOptions<PostingDbContext> options) : base(options) { }

    public DbSet<VaultPostingEntity> VaultPostings => Set<VaultPostingEntity>();
    public DbSet<VaultBalanceSnapshotEntity> VaultBalanceSnapshots => Set<VaultBalanceSnapshotEntity>();

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        base.OnModelCreating(modelBuilder);

        // decimal(28,8) -> decimal(28,8) is valid on SqlServer; normalize anyway.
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
        // annotations; HasDefaultSchema places them alongside the vault tables.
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

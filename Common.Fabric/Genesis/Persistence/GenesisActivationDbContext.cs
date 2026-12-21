using Microsoft.EntityFrameworkCore;

namespace Common.Fabric.Genesis.Persistence
{
    /// <summary>
    /// DbContext for the Common.Fabric Genesis persistence entities
    /// (activation_records, vault_postings, vault_balance_snapshots, ...).
    /// The Genesis repositories in GenesisServiceExtensions resolve a base
    /// <see cref="DbContext"/>; hosts forward that registration to this context.
    /// Entity TypeName attributes were authored for Postgres (jsonb/text) — they
    /// are normalised to nvarchar(max) when targeting SQL Server.
    /// </summary>
    public class GenesisActivationDbContext : DbContext
    {
        public GenesisActivationDbContext(DbContextOptions<GenesisActivationDbContext> options)
            : base(options)
        {
        }

        protected override void OnModelCreating(ModelBuilder modelBuilder)
        {
            base.OnModelCreating(modelBuilder);

            // The Genesis entity tables are provisioned in the posting_core
            // schema (see posting_core.__EFMigrationsHistory / GenesisEntitySurface).
            modelBuilder.HasDefaultSchema("posting_core");

            modelBuilder.Entity<GenesisAnchorEntity>();
            modelBuilder.Entity<GenesisAuditLogEntity>();
            modelBuilder.Entity<ActivationRecordEntity>();
            modelBuilder.Entity<VaultPostingEntity>();
            modelBuilder.Entity<VaultBalanceSnapshotEntity>();
            modelBuilder.Entity<SentinelObserverAlertEntity>();
            modelBuilder.Entity<LedgerMappingEntity>();
            modelBuilder.Entity<PostingInstructionEntity>();
            modelBuilder.Entity<LiquidityStateEntity>();
            modelBuilder.Entity<BankVaultMirrorEntity>();
            modelBuilder.Entity<DriftDetectionEntity>();
            modelBuilder.Entity<SentinelActiveTriggerEntity>();
            modelBuilder.Entity<ForensicLedgerEntity>();
            modelBuilder.Entity<EvidenceBundleEntity>();
            modelBuilder.Entity<SentinelForensicTriggerEntity>();

            if (Database.IsSqlServer())
            {
                foreach (var entityType in modelBuilder.Model.GetEntityTypes())
                foreach (var property in entityType.GetProperties())
                {
                    if (property.GetColumnType() is "jsonb" or "text")
                        property.SetColumnType("nvarchar(max)");
                }
            }
        }
    }
}

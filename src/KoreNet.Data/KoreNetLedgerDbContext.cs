using Microsoft.EntityFrameworkCore;
using KoreNet.Data.Entities;
using KoreNet.Data.Configuration;

namespace KoreNet.Data
{
    /// <summary>
    /// Entity Framework Core DbContext for KoreNet Authoritative Ledger Data Model.
    /// Provides access to bank-grade financial infrastructure with immutable audit trails.
    /// </summary>
    public class KoreNetLedgerDbContext : DbContext
    {
        public KoreNetLedgerDbContext(DbContextOptions<KoreNetLedgerDbContext> options)
            : base(options)
        {
        }

        /// <summary>
        /// Genesis anchors - APPEND-ONLY, IMMUTABLE.
        /// No UPDATE or DELETE operations permitted.
        /// </summary>
        public DbSet<GenesisAnchorEntity> GenesisAnchors { get; set; } = null!;

        /// <summary>
        /// Master account registry for all ledger accounts.
        /// </summary>
        public DbSet<LedgerAccountEntity> LedgerAccounts { get; set; } = null!;

        /// <summary>
        /// Double-entry bookkeeping ledger entries.
        /// </summary>
        public DbSet<LedgerEntryEntity> LedgerEntries { get; set; } = null!;

        /// <summary>
        /// Real-time account balance tracking with point-in-time snapshots.
        /// </summary>
        public DbSet<AccountBalanceEntity> AccountBalances { get; set; } = null!;

        /// <summary>
        /// Liquidity positions across the system.
        /// </summary>
        public DbSet<LiquidityStateEntity> LiquidityStates { get; set; } = null!;

        /// <summary>
        /// Forensic events - APPEND-ONLY, IMMUTABLE.
        /// No UPDATE or DELETE operations permitted.
        /// </summary>
        public DbSet<ForensicEventEntity> ForensicEvents { get; set; } = null!;

        /// <summary>
        /// Evidence bundle metadata (actual files stored externally).
        /// </summary>
        public DbSet<EvidenceBundleEntity> EvidenceBundles { get; set; } = null!;

        /// <summary>
        /// Global bank structures — tracks all deployed banking entities
        /// (accounts, nostros, vaults, corridors, credit lines, liquidity pools, etc.)
        /// for every bank in the BIC directory.
        /// </summary>
        public DbSet<GlobalBankStructureEntity> GlobalBankStructures { get; set; } = null!;

        protected override void OnModelCreating(ModelBuilder modelBuilder)
        {
            base.OnModelCreating(modelBuilder);

            // Apply entity configurations
            modelBuilder.ApplyConfiguration(new GenesisAnchorConfiguration(Database.IsSqlServer()));
            modelBuilder.ApplyConfiguration(new LedgerAccountConfiguration(Database.IsSqlServer()));
            modelBuilder.ApplyConfiguration(new LedgerEntryConfiguration(Database.IsSqlServer()));
            modelBuilder.ApplyConfiguration(new AccountBalanceConfiguration(Database.IsSqlServer()));
            modelBuilder.ApplyConfiguration(new LiquidityStateConfiguration(Database.IsSqlServer()));
            modelBuilder.ApplyConfiguration(new ForensicEventConfiguration(Database.IsSqlServer()));
            modelBuilder.ApplyConfiguration(new EvidenceBundleConfiguration(Database.IsSqlServer()));
            modelBuilder.ApplyConfiguration(new GlobalBankStructureConfiguration(Database.IsSqlServer()));

            ConfigurePostgresConcurrency<LedgerAccountEntity>(modelBuilder);
            ConfigurePostgresConcurrency<LedgerEntryEntity>(modelBuilder);
            ConfigurePostgresConcurrency<AccountBalanceEntity>(modelBuilder);
            ConfigurePostgresConcurrency<LiquidityStateEntity>(modelBuilder);
            ConfigurePostgresConcurrency<EvidenceBundleEntity>(modelBuilder);
        }

        private void ConfigurePostgresConcurrency<TEntity>(ModelBuilder modelBuilder) where TEntity : class
        {
            var entity = modelBuilder.Entity<TEntity>();
            if (Database.IsSqlServer())
            {
                // SQL Server: native rowversion for optimistic concurrency.
                // PostgresVersion/xmin is a Postgres MVCC concept and does not exist here.
                entity.Property<byte[]>("RowVersion").IsRowVersion();
                entity.Ignore("PostgresVersion");
                return;
            }
            entity.Property<byte[]>("RowVersion")
                .HasColumnType("bytea")
                .ValueGeneratedNever()
                .IsConcurrencyToken(false);
            entity.Property<uint>("PostgresVersion")
                .HasColumnName("xmin")
                .IsRowVersion();
        }

        /// <summary>
        /// Override SaveChanges to enforce immutability on append-only tables.
        /// This provides application-level protection in addition to database triggers.
        /// </summary>
        public override int SaveChanges()
        {
            EnforceImmutability();
            return base.SaveChanges();
        }

        /// <summary>
        /// Override SaveChangesAsync to enforce immutability on append-only tables.
        /// This provides application-level protection in addition to database triggers.
        /// </summary>
        public override Task<int> SaveChangesAsync(CancellationToken cancellationToken = default)
        {
            EnforceImmutability();
            return base.SaveChangesAsync(cancellationToken);
        }

        /// <summary>
        /// Enforces immutability rules for append-only tables.
        /// Throws InvalidOperationException if UPDATE or DELETE is attempted on immutable entities.
        /// </summary>
        private void EnforceImmutability()
        {
            var entries = ChangeTracker.Entries();

            foreach (var entry in entries)
            {
                // Check GenesisAnchors - APPEND-ONLY
                if (entry.Entity is GenesisAnchorEntity)
                {
                    if (entry.State == EntityState.Modified)
                    {
                        throw new InvalidOperationException(
                            "IMMUTABILITY VIOLATION: GenesisAnchors table is append-only. UPDATE operations are not permitted.");
                    }
                    if (entry.State == EntityState.Deleted)
                    {
                        throw new InvalidOperationException(
                            "IMMUTABILITY VIOLATION: GenesisAnchors table is append-only. DELETE operations are not permitted.");
                    }
                }

                // Check ForensicEvents - APPEND-ONLY
                if (entry.Entity is ForensicEventEntity)
                {
                    if (entry.State == EntityState.Modified)
                    {
                        throw new InvalidOperationException(
                            "IMMUTABILITY VIOLATION: ForensicEvents table is append-only. UPDATE operations are not permitted.");
                    }
                    if (entry.State == EntityState.Deleted)
                    {
                        throw new InvalidOperationException(
                            "IMMUTABILITY VIOLATION: ForensicEvents table is append-only. DELETE operations are not permitted.");
                    }
                }
            }
        }
    }
}

using Microsoft.EntityFrameworkCore;

namespace Common.Fabric.LedgerLayers.Persistence
{
    /// <summary>
    /// DbContext for the SLT/DLT/BEL ledger-layer durable state. Lives in the
    /// ledger_layers schema of the host's KoreNet SQL database — the same store
    /// family as posting_core. Until this existed the layers kept everything in
    /// process memory, so every pod restart silently reset the chains.
    /// </summary>
    public class LedgerLayerDbContext : DbContext
    {
        public LedgerLayerDbContext(DbContextOptions<LedgerLayerDbContext> options)
            : base(options)
        {
        }

        public DbSet<LedgerLayerEntryRow> Entries => Set<LedgerLayerEntryRow>();
        public DbSet<LedgerLayerBalanceRow> Balances => Set<LedgerLayerBalanceRow>();
        public DbSet<LedgerLayerBlockRow> Blocks => Set<LedgerLayerBlockRow>();
        public DbSet<LedgerLayerAnchorRow> Anchors => Set<LedgerLayerAnchorRow>();
        public DbSet<LedgerLayerContractRow> Contracts => Set<LedgerLayerContractRow>();
        public DbSet<LedgerLayerHeadRow> Heads => Set<LedgerLayerHeadRow>();

        protected override void OnModelCreating(ModelBuilder modelBuilder)
        {
            base.OnModelCreating(modelBuilder);

            modelBuilder.HasDefaultSchema("ledger_layers");

            modelBuilder.Entity<LedgerLayerEntryRow>(e =>
            {
                e.ToTable("ledger_layer_entries");
                e.HasKey(x => x.Id);
                e.HasIndex(x => x.EntryId).IsUnique();
                e.HasIndex(x => new { x.Layer, x.TransactionId });
                e.HasIndex(x => new { x.Layer, x.AccountId });
                e.Property(x => x.Amount).HasPrecision(38, 8);
                e.Property(x => x.MetadataJson).HasColumnType("nvarchar(max)");
            });

            modelBuilder.Entity<LedgerLayerBalanceRow>(e =>
            {
                e.ToTable("ledger_layer_balances");
                e.HasKey(x => x.Id);
                e.HasIndex(x => new { x.Layer, x.AccountId, x.Currency }).IsUnique();
                e.Property(x => x.Balance).HasPrecision(38, 8);
            });

            modelBuilder.Entity<LedgerLayerBlockRow>(e =>
            {
                e.ToTable("ledger_layer_blocks");
                e.HasKey(x => x.Id);
                e.HasIndex(x => x.BlockKey).IsUnique();
                e.HasIndex(x => new { x.Layer, x.BlockNumber });
                e.Property(x => x.EntriesJson).HasColumnType("nvarchar(max)");
            });

            modelBuilder.Entity<LedgerLayerAnchorRow>(e =>
            {
                e.ToTable("ledger_layer_anchors");
                e.HasKey(x => x.Id);
                e.HasIndex(x => new { x.Layer, x.TransactionId }).IsUnique();
                e.Property(x => x.CrossChainJson).HasColumnType("nvarchar(max)");
            });

            modelBuilder.Entity<LedgerLayerContractRow>(e =>
            {
                e.ToTable("ledger_layer_contracts");
                e.HasKey(x => x.Id);
                e.HasIndex(x => new { x.Layer, x.ContractAddress }).IsUnique();
                e.Property(x => x.ParametersJson).HasColumnType("nvarchar(max)");
            });

            modelBuilder.Entity<LedgerLayerHeadRow>(e =>
            {
                e.ToTable("ledger_layer_heads");
                e.HasKey(x => x.Id);
                e.HasIndex(x => x.Layer).IsUnique();
            });
        }
    }
}

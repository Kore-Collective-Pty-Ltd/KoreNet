using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Data
{
    public partial class FabricDbContext
    {
        // ── JPM Ledger Oracle domain (migrated from kore-jpm-ledger-oracle's
        // private PostgreSQL schema) — schema "jpm_ledger". Entity types are
        // Jpm-prefixed to avoid collisions (see Data/Models/JpmLedgerOracleEntities.cs).
        public DbSet<JpmLedgerEntryEntity> JpmLedgerEntries { get; set; }
        public DbSet<JpmAPOStateEntity> JpmAPOStates { get; set; }
        public DbSet<JpmReconciliationRecordEntity> JpmReconciliationRecords { get; set; }
        public DbSet<JpmBalanceSnapshotEntity> JpmBalanceSnapshots { get; set; }
    }
}

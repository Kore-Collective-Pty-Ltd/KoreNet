using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Data
{
    public partial class FabricDbContext
    {
        // ── KoreCardOrchestrator domain (migrated from KoreCardOrchestrator.Module
        //    private Postgres schema) ─────────────────────────────────────────
        // DbSet names are CardOrchestrator-prefixed to avoid collisions with the
        // existing CardRecords / CardTransactions sets on this shared context.
        public DbSet<CardOrchestratorCardEntity> CardOrchestratorCards { get; set; }
        public DbSet<CardOrchestratorCardTransactionEntity> CardOrchestratorCardTransactions { get; set; }
    }
}

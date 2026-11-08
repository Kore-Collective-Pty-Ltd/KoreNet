using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Data
{
    public partial class FabricDbContext
    {
        // ── KoreReconcile domain (migrated from KoreReconcile.Data private schema) ──
        // DbSet names are Reconcile-prefixed to avoid collisions with other module
        // domains converging on the shared context.
        public DbSet<ReconcileTransactionEntity> ReconcileTransactions { get; set; }
        public DbSet<ReconcileLegEntity> ReconcileLegs { get; set; }
        public DbSet<ReconcileEvidenceEntity> ReconcileEvidence { get; set; }
        public DbSet<ReconcilePollRunEntity> ReconcilePollRuns { get; set; }
        public DbSet<ReconcileIncidentEntity> ReconcileIncidents { get; set; }
        public DbSet<ReconcileIncidentHistoryEntity> ReconcileIncidentHistory { get; set; }
        public DbSet<DuplicateGuardEntity> ReconcileDuplicateGuards { get; set; }
        public DbSet<CorridorConfigurationEntity> ReconcileCorridorConfigurations { get; set; }
    }
}

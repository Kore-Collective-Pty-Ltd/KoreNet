using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Data
{
    public partial class FabricDbContext
    {
        // ── ALIE domain (migrated from ALIE.Module private schema) ──────────
        // DbSet names are Alie-prefixed to avoid collisions with other module
        // domains converging on the shared context.
        public DbSet<LiquiditySignalEntity> AlieSignals { get; set; }
        public DbSet<LiquidityStrategyEntity> AlieStrategies { get; set; }
        public DbSet<LiquidityDecisionEntity> AlieDecisions { get; set; }
        public DbSet<LiquidityActionEntity> AlieActions { get; set; }
        public DbSet<LiquidityReportEntity> AlieReports { get; set; }
        public DbSet<AlieReportSubscriptionEntity> AlieSubscriptions { get; set; }
        public DbSet<LiquidityObjectiveEntity> AlieObjectives { get; set; }
    }
}

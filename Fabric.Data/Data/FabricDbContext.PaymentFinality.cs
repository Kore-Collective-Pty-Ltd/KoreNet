using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Data
{
    public partial class FabricDbContext
    {
        // ── PaymentFinality domain (migrated from PaymentFinality.Module's
        // private "finality" schema). DbSets are Finality-prefixed where the
        // generic names would collide with other folded domains.
        public DbSet<PaymentFinalityEntity> PaymentFinalities { get; set; }
        public DbSet<PaymentFinalityTransitionEntity> PaymentFinalityTransitions { get; set; }
        public DbSet<BookingInstructionEntity> BookingInstructions { get; set; }
        public DbSet<ReconciliationRecordEntity> FinalityReconciliationRecords { get; set; }
        public DbSet<FinalitySentinelAlertEntity> FinalitySentinelAlerts { get; set; }
    }
}

using KoreNet.SAPaymentVisibility.Module.Models;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Data
{
    public partial class FabricDbContext
    {
        // ── SA Payment Visibility domain (migrated from the module's private
        // "sa_visibility" PostgreSQL schema). DbSet names match the original
        // SAPaymentVisibilityDbContext members so the module's facade context
        // (which derives from FabricDbContext) exposes the identical API surface.
        public DbSet<SAPaymentVisibilityEntry> VisibilityEntries { get; set; }
        public DbSet<SAPaymentStateTransition> StateTransitions { get; set; }
        public DbSet<SAPaymentAuditRecord> AuditRecords { get; set; }
        public DbSet<SamosReconciliationRecord> SamosReconciliations { get; set; }
        public DbSet<SuspenseDetectionRecord> SuspenseDetections { get; set; }
    }
}

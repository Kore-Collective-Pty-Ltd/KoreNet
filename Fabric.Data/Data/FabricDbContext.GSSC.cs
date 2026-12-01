using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Data
{
    public partial class FabricDbContext
    {
        // ── GSSC domain (migrated from GSSC.Module private schema) ────────────
        public DbSet<SystemicSignal> GsscSystemicSignals { get; set; }
        public DbSet<SystemicIndex> GsscSystemicIndices { get; set; }
        public DbSet<SystemicMode> GsscSystemicModes { get; set; }
        public DbSet<SystemicDecision> GsscSystemicDecisions { get; set; }
        public DbSet<SystemicDirective> GsscSystemicDirectives { get; set; }
        public DbSet<SystemicIncident> GsscSystemicIncidents { get; set; }
        public DbSet<SystemicEvidencePacket> GsscSystemicEvidencePackets { get; set; }
        public DbSet<GsscStabilityReportRecord> GsscStabilityReports { get; set; }
        public DbSet<GsscReportSubscriptionRecord> GsscReportSubscriptions { get; set; }
    }
}

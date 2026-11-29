using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Data
{
    public partial class FabricDbContext
    {
        // ── Watchdog domain (migrated from Watchdog.Module private schema) ───
        // DbSet names are Watchdog-prefixed to avoid collisions with other module
        // domains converging on the shared context.
        public DbSet<WatchdogServiceMetricsEntity> WatchdogServiceMetrics { get; set; }
        public DbSet<WatchdogHealthCheckHistoryEntity> WatchdogHealthCheckHistory { get; set; }
        public DbSet<WatchdogSystemHealthSnapshotEntity> WatchdogSystemHealthSnapshots { get; set; }
    }
}

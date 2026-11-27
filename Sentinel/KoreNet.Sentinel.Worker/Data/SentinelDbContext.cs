using Fabric.Data.Data;
using KoreNet.Sentinel.Worker.Models;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.Sentinel.Worker.Data;

/// <summary>
/// Backward-compatibility shim. The Visibility Watchdog persistence model has
/// been folded into the shared <see cref="FabricDbContext"/> (SQL Server,
/// schema "sentinel"). Keeps the legacy DbSet names so out-of-scope consumers
/// continue to compile; new code should inject <see cref="FabricDbContext"/>.
/// </summary>
[Obsolete("Use Fabric.Data.Data.FabricDbContext via AddFabricData().")]
public class SentinelDbContext : FabricDbContext
{
    public SentinelDbContext(DbContextOptions<SentinelDbContext> options)
        : base(options)
    {
    }

    public DbSet<PaymentVisibilityState> PaymentVisibilityStates => Set<PaymentVisibilityState>();
    public DbSet<EscalationEventLog> EscalationEventLogs => Set<EscalationEventLog>();
}

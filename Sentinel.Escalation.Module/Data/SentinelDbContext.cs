using Fabric.Data.Data;
using Microsoft.EntityFrameworkCore;
using Sentinel.Escalation.Module.Data.Entities;

namespace Sentinel.Escalation.Module.Data;

/// <summary>
/// Backward-compatibility shim. The Sentinel persistence model has been folded
/// into the shared <see cref="FabricDbContext"/> (SQL Server, schema "sentinel").
/// Keeps the legacy DbSet names so out-of-scope consumers continue to compile;
/// new code should inject <see cref="FabricDbContext"/>.
/// </summary>
[Obsolete("Use Fabric.Data.Data.FabricDbContext via AddFabricData().")]
public class SentinelDbContext : FabricDbContext
{
    public SentinelDbContext(DbContextOptions<SentinelDbContext> options)
        : base(options)
    {
    }

    public DbSet<SentinelCaseEntity> Cases => Set<SentinelCaseEntity>();
    public DbSet<SentinelEscalationEventEntity> Events => Set<SentinelEscalationEventEntity>();
    public DbSet<SentinelTimerEntity> Timers => Set<SentinelTimerEntity>();
}

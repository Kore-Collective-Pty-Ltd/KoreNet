using KoreNet.Persistence.SqlServer.Abstractions;
using KoreNet.Persistence.SqlServer.Configuration;
using KoreNet.Persistence.SqlServer.Conventions;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.Persistence.SqlServer.Tests.TestSupport;

/// <summary>
/// DbContext exercising the substrate surface: outbox + idempotency mappings,
/// tenant aggregate, append-only ledger entries.
/// </summary>
public sealed class SubstrateDbContext(DbContextOptions<SubstrateDbContext> options) : DbContext(options)
{
    public DbSet<TestWidget> Widgets => Set<TestWidget>();
    public DbSet<TestLedgerEntry> LedgerEntries => Set<TestLedgerEntry>();
    public DbSet<OutboxMessage> OutboxMessages => Set<OutboxMessage>();
    public DbSet<IdempotencyRecord> IdempotencyRecords => Set<IdempotencyRecord>();

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        modelBuilder.ApplyConfiguration(new OutboxMessageConfiguration());
        modelBuilder.ApplyConfiguration(new IdempotencyRecordConfiguration());
    }
}

/// <summary>Applies <see cref="SqlServerNamingConvention.ApplySqlServerNaming"/>.</summary>
public sealed class SnakeConventionDbContext(DbContextOptions<SnakeConventionDbContext> options)
    : DbContext(options)
{
    public DbSet<CustomerOrder> CustomerOrders => Set<CustomerOrder>();

    protected override void OnModelCreating(ModelBuilder modelBuilder)
        => modelBuilder.ApplySqlServerNaming();
}

/// <summary>Applies the parity alias <see cref="SqlServerNamingConvention.ApplySnakeCaseNaming"/>.</summary>
public sealed class SnakeAliasDbContext(DbContextOptions<SnakeAliasDbContext> options)
    : DbContext(options)
{
    public DbSet<CustomerOrder> CustomerOrders => Set<CustomerOrder>();

    protected override void OnModelCreating(ModelBuilder modelBuilder)
        => modelBuilder.ApplySnakeCaseNaming();
}

/// <summary>Derives from <see cref="SqlServerDbContextBase"/> — naming + tenant filter built in.</summary>
public sealed class BaseDerivedDbContext(
    DbContextOptions<BaseDerivedDbContext> options,
    ITenantContext? tenantContext = null)
    : SqlServerDbContextBase(options, tenantContext)
{
    public DbSet<CustomerOrder> CustomerOrders => Set<CustomerOrder>();
    public DbSet<ScopedOrder> ScopedOrders => Set<ScopedOrder>();
}

/// <summary>Minimal context used purely for DI registration assertions.</summary>
public sealed class DiTestDbContext(DbContextOptions<DiTestDbContext> options) : DbContext(options);

/// <summary>Minimal context used purely for health-check assertions.</summary>
public sealed class HealthCheckDbContext(DbContextOptions<HealthCheckDbContext> options) : DbContext(options);

/// <summary>Static tenant context stub for SqlServerDbContextBase query-filter tests.</summary>
public sealed class StaticTenantContext(Guid? tenantId) : ITenantContext
{
    public Guid? TenantId { get; } = tenantId;
}

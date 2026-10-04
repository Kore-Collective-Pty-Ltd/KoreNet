using KoreNet.Persistence.SqlServer.Conventions;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.Persistence.SqlServer;

/// <summary>
/// Base <see cref="DbContext"/> for the MSSQL substrate. Applies the SqlServer
/// naming convention (physical names remain snake_case for schema parity with
/// the existing estate and the raw SQL used by the KRPT stores) and the global
/// tenant query filter for every <see cref="ITenantScoped"/> entity.
/// Mirror of KoreNet.Persistence.Postgres PostgresDbContextBase.
/// </summary>
public abstract class SqlServerDbContextBase : DbContext
{
    private readonly ITenantContext? _tenantContext;

    protected SqlServerDbContextBase(DbContextOptions options, ITenantContext? tenantContext = null)
        : base(options)
    {
        _tenantContext = tenantContext;
    }

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        base.OnModelCreating(modelBuilder);
        modelBuilder.ApplySqlServerNaming();
        ApplyGlobalTenantFilter(modelBuilder);
    }

    private void ApplyGlobalTenantFilter(ModelBuilder modelBuilder)
    {
        if (_tenantContext is null) return;

        foreach (var entityType in modelBuilder.Model.GetEntityTypes())
        {
            if (typeof(ITenantScoped).IsAssignableFrom(entityType.ClrType))
            {
                var method = typeof(SqlServerDbContextBase)
                    .GetMethod(nameof(SetTenantFilter), System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Instance)!
                    .MakeGenericMethod(entityType.ClrType);
                method.Invoke(this, [modelBuilder]);
            }
        }
    }

    private void SetTenantFilter<TEntity>(ModelBuilder modelBuilder) where TEntity : class, ITenantScoped
    {
        modelBuilder.Entity<TEntity>().HasQueryFilter(e => _tenantContext!.TenantId == null || e.TenantId == _tenantContext.TenantId);
    }
}

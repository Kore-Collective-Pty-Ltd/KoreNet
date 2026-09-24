using KoreNet.Persistence.Postgres.Conventions;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.Persistence.Postgres;

public abstract class PostgresDbContextBase : DbContext
{
    private readonly ITenantContext? _tenantContext;

    protected PostgresDbContextBase(DbContextOptions options, ITenantContext? tenantContext = null)
        : base(options)
    {
        _tenantContext = tenantContext;
    }

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        base.OnModelCreating(modelBuilder);
        modelBuilder.ApplySnakeCaseNaming();
        ApplyGlobalTenantFilter(modelBuilder);
    }

    private void ApplyGlobalTenantFilter(ModelBuilder modelBuilder)
    {
        if (_tenantContext is null) return;

        foreach (var entityType in modelBuilder.Model.GetEntityTypes())
        {
            if (typeof(ITenantScoped).IsAssignableFrom(entityType.ClrType))
            {
                var method = typeof(PostgresDbContextBase)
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

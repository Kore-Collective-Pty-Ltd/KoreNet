using KoreNet.Persistence.SqlServer.Abstractions;
using KoreNet.Persistence.SqlServer.MultiTenancy;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Diagnostics;
// The Interceptors namespace declares its own setter-shaped IAuditableEntity /
// IAppendOnlyEntity (AuditStampingInterceptor.cs). Unqualified names resolve to
// the same-namespace types, which Abstractions entities do NOT implement —
// stamping and immutability checks would silently never fire. Pin the
// Abstractions contracts explicitly.
using IAppendOnlyEntity = KoreNet.Persistence.SqlServer.Abstractions.IAppendOnlyEntity;
using IAuditableEntity = KoreNet.Persistence.SqlServer.Abstractions.IAuditableEntity;
using ITenantEntity = KoreNet.Persistence.SqlServer.Abstractions.ITenantEntity;

namespace KoreNet.Persistence.SqlServer.Interceptors;

/// <summary>
/// Stamps audit fields (created/updated at+by), assigns the ambient tenant to
/// new tenant entities, and enforces append-only immutability. Mirror of the
/// Postgres AuditInterceptor — provider-agnostic by design.
/// </summary>
public sealed class AuditInterceptor : SaveChangesInterceptor
{
    private readonly ITenantContextAccessor _tenantContext;

    public AuditInterceptor(ITenantContextAccessor tenantContext)
    {
        _tenantContext = tenantContext;
    }

    public override InterceptionResult<int> SavingChanges(
        DbContextEventData eventData,
        InterceptionResult<int> result)
    {
        ApplyAuditFields(eventData.Context);
        return base.SavingChanges(eventData, result);
    }

    public override ValueTask<InterceptionResult<int>> SavingChangesAsync(
        DbContextEventData eventData,
        InterceptionResult<int> result,
        CancellationToken cancellationToken = default)
    {
        ApplyAuditFields(eventData.Context);
        return base.SavingChangesAsync(eventData, result, cancellationToken);
    }

    private void ApplyAuditFields(DbContext? context)
    {
        if (context is null) return;

        var actor = _tenantContext.CurrentActor ?? "system";
        var tenantId = _tenantContext.CurrentTenantId;
        var now = DateTime.UtcNow;

        foreach (var entry in context.ChangeTracker.Entries())
        {
            if (entry.Entity is Abstractions.IAuditableEntity)
            {
                switch (entry.State)
                {
                    case EntityState.Added:
                        entry.Property(nameof(Abstractions.IAuditableEntity.CreatedAt)).CurrentValue = now;
                        entry.Property(nameof(Abstractions.IAuditableEntity.CreatedBy)).CurrentValue = actor;
                        break;
                    case EntityState.Modified:
                        entry.Property(nameof(Abstractions.IAuditableEntity.UpdatedAt)).CurrentValue = now;
                        entry.Property(nameof(Abstractions.IAuditableEntity.UpdatedBy)).CurrentValue = actor;
                        entry.Property(nameof(Abstractions.IAuditableEntity.CreatedAt)).IsModified = false;
                        entry.Property(nameof(Abstractions.IAuditableEntity.CreatedBy)).IsModified = false;
                        break;
                }
            }

            if (entry.Entity is Abstractions.ITenantEntity && entry.State == EntityState.Added && tenantId.HasValue)
            {
                entry.Property(nameof(Abstractions.ITenantEntity.TenantId)).CurrentValue = tenantId.Value;
            }

            if (entry.Entity is Abstractions.IAppendOnlyEntity && entry.State is EntityState.Modified or EntityState.Deleted)
            {
                throw new InvalidOperationException(
                    $"IMMUTABILITY VIOLATION: {entry.Entity.GetType().Name} is append-only. " +
                    $"{entry.State} operations are not permitted.");
            }
        }
    }
}

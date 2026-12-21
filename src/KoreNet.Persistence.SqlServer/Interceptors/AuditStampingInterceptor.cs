using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Diagnostics;

namespace KoreNet.Persistence.SqlServer.Interceptors;

/// <summary>
/// Setter-shaped audit contract for entities managed by
/// <see cref="AuditStampingInterceptor"/>. Mirrors the root Postgres copy;
/// distinct from the read-only Abstractions.IAuditableEntity which
/// AuditInterceptor stamps via the change tracker.
/// </summary>
public interface IAuditableEntity
{
    DateTime CreatedAt { get; set; }
    DateTime UpdatedAt { get; set; }
    string? CreatedBy { get; set; }
    string? UpdatedBy { get; set; }
}

public interface IAppendOnlyEntity
{
    DateTime CreatedAt { get; set; }
    string? CreatedBy { get; set; }
}

/// <summary>
/// Property-setter audit stamping interceptor (root Postgres copy parity).
/// Enforces append-only immutability by throwing on Modified/Deleted.
/// </summary>
public class AuditStampingInterceptor : SaveChangesInterceptor
{
    private readonly Func<string?> _currentUserProvider;

    public AuditStampingInterceptor(Func<string?>? currentUserProvider = null)
    {
        _currentUserProvider = currentUserProvider ?? (() => "system");
    }

    public override InterceptionResult<int> SavingChanges(
        DbContextEventData eventData,
        InterceptionResult<int> result)
    {
        StampEntities(eventData.Context);
        return base.SavingChanges(eventData, result);
    }

    public override ValueTask<InterceptionResult<int>> SavingChangesAsync(
        DbContextEventData eventData,
        InterceptionResult<int> result,
        CancellationToken cancellationToken = default)
    {
        StampEntities(eventData.Context);
        return base.SavingChangesAsync(eventData, result, cancellationToken);
    }

    private void StampEntities(DbContext? context)
    {
        if (context is null)
            return;

        var now = DateTime.UtcNow;
        var currentUser = _currentUserProvider();

        foreach (var entry in context.ChangeTracker.Entries())
        {
            if (entry.Entity is IAppendOnlyEntity appendOnly)
            {
                switch (entry.State)
                {
                    case EntityState.Added:
                        appendOnly.CreatedAt = now;
                        appendOnly.CreatedBy = currentUser;
                        break;
                    case EntityState.Modified:
                        throw new InvalidOperationException(
                            $"IMMUTABILITY VIOLATION: {entry.Entity.GetType().Name} is append-only. UPDATE operations are not permitted.");
                    case EntityState.Deleted:
                        throw new InvalidOperationException(
                            $"IMMUTABILITY VIOLATION: {entry.Entity.GetType().Name} is append-only. DELETE operations are not permitted.");
                }

                continue;
            }

            if (entry.Entity is IAuditableEntity auditable)
            {
                switch (entry.State)
                {
                    case EntityState.Added:
                        auditable.CreatedAt = now;
                        auditable.CreatedBy = currentUser;
                        auditable.UpdatedAt = now;
                        auditable.UpdatedBy = currentUser;
                        break;
                    case EntityState.Modified:
                        auditable.UpdatedAt = now;
                        auditable.UpdatedBy = currentUser;
                        break;
                }
            }
        }
    }
}

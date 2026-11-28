namespace KoreNet.Persistence.SqlServer.MultiTenancy;

/// <summary>
/// Ambient tenant/actor accessor. Identical contract to the Postgres layer so
/// consumers and the AuditInterceptor retarget unchanged.
/// </summary>
public interface ITenantContextAccessor
{
    Guid? CurrentTenantId { get; }
    string? CurrentActor { get; }
}

public sealed class TenantContextAccessor : ITenantContextAccessor
{
    private static readonly AsyncLocal<TenantContext?> _currentContext = new();

    public Guid? CurrentTenantId => _currentContext.Value?.TenantId;
    public string? CurrentActor => _currentContext.Value?.Actor;

    public static IDisposable SetContext(Guid tenantId, string actor)
    {
        var previous = _currentContext.Value;
        _currentContext.Value = new TenantContext(tenantId, actor);
        return new TenantContextScope(previous);
    }

    private sealed record TenantContext(Guid TenantId, string Actor);

    private sealed class TenantContextScope : IDisposable
    {
        private readonly TenantContext? _previous;
        public TenantContextScope(TenantContext? previous) => _previous = previous;
        public void Dispose() => _currentContext.Value = _previous;
    }
}

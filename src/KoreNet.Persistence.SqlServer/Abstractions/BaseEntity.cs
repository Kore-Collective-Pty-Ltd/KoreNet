namespace KoreNet.Persistence.SqlServer.Abstractions;

/// <summary>
/// Tenant-scoped, audited aggregate base with domain-event accumulation.
/// Mirror of KoreNet.Persistence.Postgres.Abstractions.BaseEntity — identical
/// semantics so consumer entities port with only a namespace change.
/// </summary>
public abstract class BaseEntity : ITenantEntity, IAuditableEntity, IHasDomainEvents
{
    public Guid Id { get; protected set; } = Guid.CreateVersion7();
    public Guid TenantId { get; protected set; }
    public DateTime CreatedAt { get; protected set; } = DateTime.UtcNow;
    public string CreatedBy { get; protected set; } = string.Empty;
    public DateTime? UpdatedAt { get; protected set; }
    public string? UpdatedBy { get; protected set; }

    private readonly List<IDomainEvent> _domainEvents = new();
    public IReadOnlyCollection<IDomainEvent> DomainEvents => _domainEvents.AsReadOnly();

    public void ClearDomainEvents() => _domainEvents.Clear();

    protected void RaiseDomainEvent(IDomainEvent domainEvent) => _domainEvents.Add(domainEvent);

    public void SetTenant(Guid tenantId) => TenantId = tenantId;

    public void SetAudit(string actor, DateTime? timestamp = null)
    {
        if (string.IsNullOrEmpty(CreatedBy))
        {
            CreatedBy = actor;
            CreatedAt = timestamp ?? DateTime.UtcNow;
        }
        else
        {
            UpdatedBy = actor;
            UpdatedAt = timestamp ?? DateTime.UtcNow;
        }
    }
}

/// <summary>Append-only ledger/audit entity base; mutation is rejected by AuditInterceptor.</summary>
public abstract class AppendOnlyEntity : ITenantEntity, IAppendOnlyEntity
{
    public Guid Id { get; protected set; } = Guid.CreateVersion7();
    public Guid TenantId { get; protected set; }
    public DateTime CreatedAt { get; protected set; } = DateTime.UtcNow;
    public string CreatedBy { get; protected set; } = string.Empty;

    public void SetTenant(Guid tenantId) => TenantId = tenantId;
    public void SetCreatedBy(string actor) => CreatedBy = actor;
}

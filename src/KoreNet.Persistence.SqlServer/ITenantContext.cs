namespace KoreNet.Persistence.SqlServer;

/// <summary>
/// Ambient tenant context consumed by <see cref="SqlServerDbContextBase"/> when
/// applying the global tenant query filter. Mirrors the root
/// KoreNet.Persistence.Postgres contract.
/// </summary>
public interface ITenantContext
{
    Guid? TenantId { get; }
}

/// <summary>Marker for entities that carry a mandatory tenant discriminator.</summary>
public interface ITenantScoped
{
    Guid TenantId { get; set; }
}

/// <summary>Setter-shaped audit contract for <c>AuditStampingInterceptor</c>.</summary>
public interface IAudited
{
    DateTime CreatedAtUtc { get; set; }
    DateTime UpdatedAtUtc { get; set; }
    string? CreatedBy { get; set; }
    string? UpdatedBy { get; set; }
}

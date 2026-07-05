namespace KoreNet.Persistence.Postgres;

public interface ITenantContext
{
    Guid? TenantId { get; }
}

public interface ITenantScoped
{
    Guid TenantId { get; set; }
}

public interface IAudited
{
    DateTime CreatedAtUtc { get; set; }
    DateTime UpdatedAtUtc { get; set; }
    string? CreatedBy { get; set; }
    string? UpdatedBy { get; set; }
}

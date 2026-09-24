namespace KoreNet.Persistence.Postgres.Abstractions;

public interface ITenantEntity
{
    Guid TenantId { get; }
}

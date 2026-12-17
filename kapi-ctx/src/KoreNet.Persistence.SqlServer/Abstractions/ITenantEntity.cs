namespace KoreNet.Persistence.SqlServer.Abstractions;

public interface ITenantEntity
{
    Guid TenantId { get; }
}

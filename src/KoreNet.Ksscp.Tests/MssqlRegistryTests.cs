using KoreNet.Ksscp.Events;
using KoreNet.Ksscp.Persistence;
using KoreNet.Ksscp.Registry;
using Xunit;

namespace KoreNet.Ksscp.Tests;

public class MssqlRegistryTests
{
    [Fact]
    public void Sql_factory_fails_closed_without_configuration()
    {
        Assert.Throws<ArgumentException>(() => new MssqlKsscpRegistryFactory("", Guid.NewGuid()));
        Assert.Throws<ArgumentException>(() => new MssqlKsscpRegistryFactory("offline-only", Guid.Empty));
    }

    [Fact]
    public void Sql_factory_selects_explicit_sql_registry()
    {
        var factory = new MssqlKsscpRegistryFactory("offline-only", Guid.NewGuid());
        Assert.IsType<MssqlKsscpRegistry<TenantRecord>>(factory.Create<TenantRecord>("tenant", new InMemoryKsscpEventSink()));
    }

    [Fact]
    public async Task Invalid_sql_write_never_opens_connection()
    {
        var registry = new MssqlKsscpRegistry<TenantRecord>("tenant", "offline-only", Guid.NewGuid(), new InMemoryKsscpEventSink());
        await Assert.ThrowsAsync<ArgumentException>(() => registry.PutVersionedAsync("original", new TenantRecord
        {
            TenantId = "original-tenant", InstitutionId = "original-institution"
        }, -1, "operation", "correlation"));
    }
}
using KoreNet.Ksscp.Events;
using KoreNet.Ksscp.Registry;

namespace KoreNet.Ksscp.Persistence;

/// <summary>
/// Factory for registry instances — hosts choose the backing store at startup;
/// every service consumes the same <see cref="IKsscpRegistry{T}"/> contract.
/// </summary>
public interface IKsscpRegistryFactory
{
    IKsscpRegistry<T> Create<T>(string name, IKsscpEventSink events, string? eventType = null);
}

/// <summary>Default — in-memory registries (tests, dev hosts).</summary>
public sealed class InMemoryKsscpRegistryFactory : IKsscpRegistryFactory
{
    public IKsscpRegistry<T> Create<T>(string name, IKsscpEventSink events, string? eventType = null)
        => new InMemoryKsscpRegistry<T>(name, events, eventType);
}

/// <summary>Node-local durable persistence — one JSON snapshot file per registry.</summary>
public sealed class JsonFileKsscpRegistryFactory : IKsscpRegistryFactory
{
    private readonly string _directory;
    public JsonFileKsscpRegistryFactory(string directory) => _directory = directory;
    public IKsscpRegistry<T> Create<T>(string name, IKsscpEventSink events, string? eventType = null)
        => new JsonFileKsscpRegistry<T>(name, _directory, events, eventType);
}

/// <summary>Fleet persistence — shared Postgres registry table.</summary>
public sealed class PostgresKsscpRegistryFactory : IKsscpRegistryFactory
{
    private readonly string _connectionString;
    public PostgresKsscpRegistryFactory(string connectionString) => _connectionString = connectionString;
    public IKsscpRegistry<T> Create<T>(string name, IKsscpEventSink events, string? eventType = null)
        => new PostgresKsscpRegistry<T>(name, _connectionString, events, eventType);
}

public sealed class MssqlKsscpRegistryFactory : IKsscpRegistryFactory
{
    private readonly string _connectionString;
    private readonly Guid _tenantId;

    public MssqlKsscpRegistryFactory(string connectionString, Guid tenantId)
    {
        if (string.IsNullOrWhiteSpace(connectionString) || tenantId == Guid.Empty)
            throw new ArgumentException("KSSCP MSSQL configuration and tenant are required.");
        _connectionString = connectionString;
        _tenantId = tenantId;
    }

    public IKsscpRegistry<T> Create<T>(string name, IKsscpEventSink events, string? eventType = null)
        => new MssqlKsscpRegistry<T>(name, _connectionString, _tenantId, events, eventType);
}

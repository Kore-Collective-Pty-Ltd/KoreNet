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

public static class KsscpRegistryStoreConfiguration
{
    public static IKsscpRegistryFactory Create(Func<string, string?> setting, bool development = false)
    {
        ArgumentNullException.ThrowIfNull(setting);
        string Required(string name)
        {
            var value = setting(name);
            if (string.IsNullOrWhiteSpace(value))
                throw new InvalidOperationException($"KSSCP registry storage requires {name}.");
            return value;
        }

        var provider = (setting("KSSCP_REGISTRY_STORE") ?? "sqlserver").Trim().ToLowerInvariant();
        switch (provider)
        {
            case "sql":
            case "mssql":
            case "sqlserver":
            case "azuresql":
                var connection = Required("KSSCP_SQL_WRITER_CONNECTION_STRING");
                if (!Guid.TryParse(Required("KSSCP_SQL_TENANT_ID"), out var tenant) || tenant == Guid.Empty)
                    throw new InvalidOperationException("KSSCP SQL registry requires a valid tenant identifier.");
                return new MssqlKsscpRegistryFactory(connection, tenant);
            case "memory" when development:
                return new InMemoryKsscpRegistryFactory();
            case "memory":
                throw new InvalidOperationException("KSSCP memory registry is restricted to explicitly configured development hosts.");
            case "jsonfile":
                var directory = Required("KSSCP_REGISTRY_PATH");
                if (!Path.IsPathFullyQualified(directory))
                    throw new InvalidOperationException("KSSCP file registry requires an explicit absolute durable-storage path.");
                return new JsonFileKsscpRegistryFactory(directory);
            case "postgres":
                return new PostgresKsscpRegistryFactory(Required("KSSCP_PG_CONNECTION"));
            case "cosmos":
                return new CosmosKsscpRegistryFactory(
                    new Microsoft.Azure.Cosmos.CosmosClient(Required("KSSCP_COSMOS_CONNECTION")),
                    Required("KSSCP_COSMOS_DATABASE"), Required("KSSCP_COSMOS_CONTAINER"));
            default:
                throw new InvalidOperationException("KSSCP registry storage provider is unsupported; no fallback is permitted.");
        }
    }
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

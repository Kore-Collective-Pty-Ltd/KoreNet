using System.Net;
using System.Text.Json;
using KoreNet.Ksscp.Events;
using KoreNet.Ksscp.Registry;
using Microsoft.Azure.Cosmos;

namespace KoreNet.Ksscp.Persistence;

/// <summary>
/// Cosmos-backed <see cref="IKsscpRegistry{T}"/>. One container partitioned on
/// <c>/registry</c>; each record is an item <c>{ id, registry, payload }</c> —
/// typed and generic registries share the same document shape.
/// </summary>
public sealed class CosmosKsscpRegistry<T> : IKsscpRegistry<T>
{
    private static readonly JsonSerializerOptions Json = KsscpJson.Options;

    private readonly CosmosClient _client;
    private readonly string _databaseId;
    private readonly string _containerId;
    private readonly IKsscpEventSink _events;
    private readonly string _eventType;
    private Container? _container;

    public string Name { get; }

    public CosmosKsscpRegistry(
        string name, CosmosClient client, string databaseId, string containerId,
        IKsscpEventSink events, string? eventType = null)
    {
        Name = name;
        _client = client;
        _databaseId = databaseId;
        _containerId = containerId;
        _events = events;
        _eventType = eventType ?? $"KRPT.REGISTRY.{name.ToUpperInvariant()}_CHANGED";
    }

    private sealed record Doc
    {
        public required string id { get; init; }
        public required string registry { get; init; }
        public required JsonElement payload { get; init; }
    }

    private async Task<Container> ContainerAsync(CancellationToken ct)
    {
        if (_container is not null)
            return _container;
        var db = await _client.CreateDatabaseIfNotExistsAsync(_databaseId, cancellationToken: ct);
        var container = await db.Database.CreateContainerIfNotExistsAsync(
            _containerId, "/registry", cancellationToken: ct);
        _container = container.Container;
        return _container;
    }

    public async Task<T?> GetAsync(string id, CancellationToken ct = default)
    {
        var container = await ContainerAsync(ct);
        try
        {
            var resp = await container.ReadItemAsync<Doc>(id, new PartitionKey(Name), cancellationToken: ct);
            return resp.Resource.payload.Deserialize<T>(Json);
        }
        catch (CosmosException ex) when (ex.StatusCode == HttpStatusCode.NotFound)
        {
            return default;
        }
    }

    public async Task<IReadOnlyList<T>> ListAsync(CancellationToken ct = default)
    {
        var container = await ContainerAsync(ct);
        var query = new QueryDefinition("SELECT c.payload FROM c WHERE c.registry = @r")
            .WithParameter("@r", Name);
        var results = new List<T>();
        using var iter = container.GetItemQueryIterator<Doc>(query,
            requestOptions: new QueryRequestOptions { PartitionKey = new PartitionKey(Name) });
        while (iter.HasMoreResults)
        {
            foreach (var doc in await iter.ReadNextAsync(ct))
            {
                var item = doc.payload.Deserialize<T>(Json);
                if (item is not null)
                    results.Add(item);
            }
        }
        return results;
    }

    public async Task PutAsync(string id, T record, string correlationId, CancellationToken ct = default)
    {
        var container = await ContainerAsync(ct);
        var doc = new Doc
        {
            id = id,
            registry = Name,
            payload = JsonSerializer.SerializeToElement(record, Json)
        };
        await container.UpsertItemAsync(doc, new PartitionKey(Name), cancellationToken: ct);

        await _events.EmitAsync(new KsscpEvent
        {
            EventType = _eventType,
            CorrelationId = correlationId,
            TimestampUtc = DateTimeOffset.UtcNow,
            Attributes = new Dictionary<string, string> { ["registry"] = Name, ["recordId"] = id }
        }, ct);
    }
}

/// <summary>Fleet persistence via Cosmos DB — same factory contract.</summary>
public sealed class CosmosKsscpRegistryFactory : IKsscpRegistryFactory
{
    private readonly CosmosClient _client;
    private readonly string _databaseId;
    private readonly string _containerId;

    public CosmosKsscpRegistryFactory(CosmosClient client, string databaseId, string containerId = "ksscp_registry")
    {
        _client = client;
        _databaseId = databaseId;
        _containerId = containerId;
    }

    public IKsscpRegistry<T> Create<T>(string name, IKsscpEventSink events, string? eventType = null)
        => new CosmosKsscpRegistry<T>(name, _client, _databaseId, _containerId, events, eventType);
}

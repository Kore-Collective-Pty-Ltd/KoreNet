using System.Collections.Concurrent;
using Azure;
using Azure.Data.Tables;
using Azure.Identity;

namespace KoreMessages.Api.Services;

public sealed record ReplayAcceptance(bool Conflict, string? ExistingEnvelopeId);

public interface IMessageReplayStore
{
    Task<ReplayAcceptance> AcceptAsync(
        string idempotencyKey,
        string canonicalHash,
        string envelopeId,
        CancellationToken cancellationToken = default);

    Task AssertReadyAsync(CancellationToken cancellationToken = default);
}

public interface IMessageReplayTable
{
    Task AddAsync(TableEntity entity, CancellationToken cancellationToken);
    Task<TableEntity> GetAsync(string partitionKey, string rowKey, CancellationToken cancellationToken);
    Task AssertReadyAsync(string partitionKey, CancellationToken cancellationToken);
}

public sealed class AzureMessageReplayTable : IMessageReplayTable
{
    private readonly TableClient _tableClient;

    public AzureMessageReplayTable(TableClient tableClient) => _tableClient = tableClient;

    public async Task AddAsync(TableEntity entity, CancellationToken cancellationToken) =>
        await _tableClient.AddEntityAsync(entity, cancellationToken);

    public async Task<TableEntity> GetAsync(
        string partitionKey,
        string rowKey,
        CancellationToken cancellationToken) =>
        (await _tableClient.GetEntityAsync<TableEntity>(
            partitionKey, rowKey, cancellationToken: cancellationToken)).Value;

    public async Task AssertReadyAsync(string partitionKey, CancellationToken cancellationToken)
    {
        await foreach (var _ in _tableClient.QueryAsync<TableEntity>(
            filter: $"PartitionKey eq '{partitionKey}'",
            maxPerPage: 1,
            cancellationToken: cancellationToken))
        {
            break;
        }
    }
}

public sealed class AzureTableMessageReplayStore : IMessageReplayStore
{
    private const string PartitionKey = "signed-ingest-v1";
    private readonly IMessageReplayTable _table;

    public AzureTableMessageReplayStore(IMessageReplayTable table) => _table = table;

    public async Task<ReplayAcceptance> AcceptAsync(
        string idempotencyKey,
        string canonicalHash,
        string envelopeId,
        CancellationToken cancellationToken = default)
    {
        var rowKey = Convert.ToHexStringLower(System.Security.Cryptography.SHA256.HashData(
            System.Text.Encoding.UTF8.GetBytes(idempotencyKey)));
        var entity = new TableEntity(PartitionKey, rowKey)
        {
            ["CanonicalHash"] = canonicalHash,
            ["EnvelopeId"] = envelopeId,
            ["RecordedAtUtc"] = DateTimeOffset.UtcNow
        };
        try
        {
            await _table.AddAsync(entity, cancellationToken);
            return new ReplayAcceptance(false, null);
        }
        catch (RequestFailedException exception) when (exception.Status == 409)
        {
            var existing = await _table.GetAsync(PartitionKey, rowKey, cancellationToken);
            var existingHash = existing.GetString("CanonicalHash");
            var existingEnvelopeId = existing.GetString("EnvelopeId");
            if (string.IsNullOrWhiteSpace(existingHash) || string.IsNullOrWhiteSpace(existingEnvelopeId))
                throw new InvalidOperationException("Stored message replay record is malformed");
            return new ReplayAcceptance(
                !string.Equals(existingHash, canonicalHash, StringComparison.Ordinal),
                existingEnvelopeId);
        }
    }

    public Task AssertReadyAsync(CancellationToken cancellationToken = default) =>
        _table.AssertReadyAsync(PartitionKey, cancellationToken);

    public static AzureTableMessageReplayStore FromConfiguration(IConfiguration configuration)
    {
        var endpoint = configuration["KoreMessages:ReplayTableEndpoint"];
        var tableName = configuration["KoreMessages:ReplayTableName"];
        if (!Uri.TryCreate(endpoint, UriKind.Absolute, out var endpointUri) || endpointUri.Scheme != Uri.UriSchemeHttps ||
            !endpointUri.Host.EndsWith(".table.core.windows.net", StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException("KoreMessages:ReplayTableEndpoint must be an Azure Table HTTPS endpoint");
        if (string.IsNullOrWhiteSpace(tableName) || !System.Text.RegularExpressions.Regex.IsMatch(tableName, "^[A-Za-z][A-Za-z0-9]{2,62}$"))
            throw new InvalidOperationException("KoreMessages:ReplayTableName is invalid");
        return new AzureTableMessageReplayStore(new AzureMessageReplayTable(
            new TableClient(endpointUri, tableName, new DefaultAzureCredential())));
    }
}

public sealed class DevelopmentMessageReplayStore : IMessageReplayStore
{
    private const int MaximumEntries = 100_000;
    private readonly ConcurrentDictionary<string, (string Hash, string EnvelopeId)> _entries = new(StringComparer.Ordinal);
    private readonly object _gate = new();

    public Task<ReplayAcceptance> AcceptAsync(
        string idempotencyKey,
        string canonicalHash,
        string envelopeId,
        CancellationToken cancellationToken = default)
    {
        lock (_gate)
        {
            if (_entries.TryGetValue(idempotencyKey, out var existing))
                return Task.FromResult(new ReplayAcceptance(existing.Hash != canonicalHash, existing.EnvelopeId));
            if (_entries.Count >= MaximumEntries)
                throw new InvalidOperationException("Message idempotency capacity reached");
            _entries[idempotencyKey] = (canonicalHash, envelopeId);
            return Task.FromResult(new ReplayAcceptance(false, null));
        }
    }

    public Task AssertReadyAsync(CancellationToken cancellationToken = default) => Task.CompletedTask;
}
namespace KoreNet.Ops.Domain.Services;

using System.Collections.Concurrent;
using KoreNet.Ops.Domain.Interfaces;

public sealed class InMemoryConnectorTelemetryStore : IConnectorTelemetryStore
{
    private readonly ConcurrentDictionary<string, List<ConnectorExecutionRecord>> _records = new();

    public Task RecordExecutionAsync(ConnectorExecutionRecord record, CancellationToken ct = default)
    {
        var list = _records.GetOrAdd(record.ConnectorId, _ => new List<ConnectorExecutionRecord>());
        lock (list)
        {
            list.Add(record);
        }
        return Task.CompletedTask;
    }

    public Task<IReadOnlyList<ConnectorExecutionRecord>> GetRecordsInWindowAsync(
        string connectorId,
        DateTimeOffset windowStart,
        DateTimeOffset windowEnd,
        CancellationToken ct = default)
    {
        if (!_records.TryGetValue(connectorId, out var list))
        {
            return Task.FromResult<IReadOnlyList<ConnectorExecutionRecord>>(Array.Empty<ConnectorExecutionRecord>());
        }

        lock (list)
        {
            var filtered = list
                .Where(r => r.Timestamp >= windowStart && r.Timestamp <= windowEnd)
                .ToList();
            return Task.FromResult<IReadOnlyList<ConnectorExecutionRecord>>(filtered);
        }
    }
}

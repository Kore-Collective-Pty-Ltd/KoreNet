namespace KoreNet.Ops.Domain.Services;

using System.Collections.Concurrent;
using KoreNet.Ops.Domain.Interfaces;

public sealed class InMemoryConnectorTelemetryStore : IConnectorTelemetryStore
{
    private readonly ConcurrentDictionary<string, List<ConnectorExecutionRecord>> _records = new();

    /// <summary>
    /// Maximum retention period for records. Records older than this are evicted on write.
    /// Set to 25 hours to cover both the 24-hour certification window and the 240-minute scoring window.
    /// </summary>
    private static readonly TimeSpan MaxRetention = TimeSpan.FromHours(25);

    public Task RecordExecutionAsync(ConnectorExecutionRecord record, CancellationToken ct = default)
    {
        var list = _records.GetOrAdd(record.ConnectorId, _ => new List<ConnectorExecutionRecord>());
        lock (list)
        {
            list.Add(record);

            // Evict records older than the maximum retention window to prevent unbounded growth
            var cutoff = DateTimeOffset.UtcNow - MaxRetention;
            list.RemoveAll(r => r.Timestamp < cutoff);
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

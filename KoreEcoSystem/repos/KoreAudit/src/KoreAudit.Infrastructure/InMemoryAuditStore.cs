using System.Collections.Concurrent;
using KoreAudit.Core.Interfaces;
using KoreAudit.Core.Models;
using KoreAudit.Core.Services;
using Microsoft.Extensions.Logging;

namespace KoreAudit.Infrastructure;

public sealed class InMemoryAuditStore : IAuditStore
{
    private readonly ConcurrentDictionary<string, List<AuditEntry>> _streams = new();
    private readonly ConcurrentDictionary<string, AuditEntry> _entries = new();
    private readonly HashChainService _hashChain;

    public InMemoryAuditStore(HashChainService hashChain) => _hashChain = hashChain;

    public Task<AuditEntry> AppendAsync(string streamId, string eventType, string payload,
        string payloadHash, string lickSignature, string lickKeyId, string? correlationId, CancellationToken ct = default)
    {
        var stream = _streams.GetOrAdd(streamId, _ => new List<AuditEntry>());
        lock (stream)
        {
            var seq = stream.Count;
            var prevHash = seq > 0 ? stream[seq - 1].EntryHash : "genesis";
            var entryHash = _hashChain.ComputeEntryHash(payloadHash, prevHash, seq, streamId);

            var entry = new AuditEntry
            {
                EventId = Guid.NewGuid().ToString("N"),
                StreamId = streamId,
                EventType = eventType,
                Payload = payload,
                PayloadHash = payloadHash,
                LickSignature = lickSignature,
                LickKeyId = lickKeyId,
                SequenceNumber = seq,
                PreviousHash = prevHash,
                EntryHash = entryHash,
                CorrelationId = correlationId
            };

            stream.Add(entry);
            _entries[entry.EventId] = entry;
            return Task.FromResult(entry);
        }
    }

    public Task<AuditEntry?> GetEntryAsync(string eventId, CancellationToken ct = default)
    {
        _entries.TryGetValue(eventId, out var entry);
        return Task.FromResult(entry);
    }

    public Task<IReadOnlyList<AuditEntry>> GetStreamAsync(string streamId, CancellationToken ct = default)
    {
        if (!_streams.TryGetValue(streamId, out var stream))
            return Task.FromResult<IReadOnlyList<AuditEntry>>(new List<AuditEntry>());
        lock (stream)
        {
            return Task.FromResult<IReadOnlyList<AuditEntry>>(stream.ToList());
        }
    }
}

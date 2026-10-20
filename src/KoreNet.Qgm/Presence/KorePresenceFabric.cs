using System.Collections.Concurrent;
using KoreNet.Ksscp.Events;
using KoreNet.Qgm.Domain;
using KoreNet.Qgm.Events;

namespace KoreNet.Qgm.Presence;

/// <summary>
/// Spec §12 — where a KoreID is currently represented and through what. Supports
/// node, workload, institutional, transaction, session and tenant presence.
/// Presence transitions emit events; losing heartbeat degrades, never deletes.
/// </summary>
public interface IKorePresenceFabric
{
    Task<PresenceRecord> ReportPresenceAsync(
        string koreId, PresenceKind kind, PresenceState state, string correlationId,
        string? nodeId = null, string? tenantId = null, string? workloadId = null,
        string? endpoint = null, string? institutionalProxy = null, string? evidenceRef = null,
        CancellationToken ct = default);
    Task<PresenceRecord> HeartbeatAsync(string koreId, PresenceKind kind, string correlationId, CancellationToken ct = default);
    Task<IReadOnlyList<PresenceRecord>> PresenceForAsync(string koreId, CancellationToken ct = default);
    Task<PresenceRecord?> CurrentAsync(string koreId, PresenceKind kind, CancellationToken ct = default);
    /// <summary>Mark representations without heartbeat inside <paramref name="maxAge"/> as Offline.</summary>
    Task<IReadOnlyList<PresenceRecord>> SweepStaleAsync(TimeSpan maxAge, string correlationId, CancellationToken ct = default);
}

public sealed class KorePresenceFabric : IKorePresenceFabric
{
    private readonly IKsscpEventSink _events;
    private readonly ConcurrentDictionary<(string, PresenceKind), PresenceRecord> _presence = new();

    public KorePresenceFabric(IKsscpEventSink events) => _events = events;

    public async Task<PresenceRecord> ReportPresenceAsync(
        string koreId, PresenceKind kind, PresenceState state, string correlationId,
        string? nodeId = null, string? tenantId = null, string? workloadId = null,
        string? endpoint = null, string? institutionalProxy = null, string? evidenceRef = null,
        CancellationToken ct = default)
    {
        var now = DateTimeOffset.UtcNow;
        var record = new PresenceRecord
        {
            KoreId = koreId,
            Kind = kind,
            State = state,
            NodeId = nodeId,
            TenantId = tenantId,
            WorkloadId = workloadId,
            Endpoint = endpoint,
            InstitutionalProxy = institutionalProxy,
            RecordedAt = now,
            LastHeartbeatAt = now,
            EvidenceRef = evidenceRef
        };
        var existed = _presence.TryGetValue((koreId, kind), out var prior);
        _presence[(koreId, kind)] = record;

        var evt = !existed ? QgmKrptEvents.PresenceDetected
            : state is PresenceState.Offline or PresenceState.Revoked ? QgmKrptEvents.PresenceLost
            : QgmKrptEvents.PresenceChanged;
        await Emit(evt, correlationId,
            ("koreId", koreId), ("kind", kind.ToString()), ("state", state.ToString()));
        return record;
    }

    public async Task<PresenceRecord> HeartbeatAsync(string koreId, PresenceKind kind, string correlationId, CancellationToken ct = default)
    {
        if (!_presence.TryGetValue((koreId, kind), out var prior))
            // Fail closed: heartbeat for an unregistered presence registers it as
            // REGISTERED rather than silently inventing an ACTIVE one.
            return await ReportPresenceAsync(koreId, kind, PresenceState.Registered, correlationId, ct: ct);

        var updated = prior with { LastHeartbeatAt = DateTimeOffset.UtcNow };
        _presence[(koreId, kind)] = updated;
        return updated;
    }

    public Task<IReadOnlyList<PresenceRecord>> PresenceForAsync(string koreId, CancellationToken ct = default)
        => Task.FromResult<IReadOnlyList<PresenceRecord>>(
            _presence.Values.Where(p => p.KoreId == koreId).ToArray());

    public Task<PresenceRecord?> CurrentAsync(string koreId, PresenceKind kind, CancellationToken ct = default)
        => Task.FromResult(_presence.TryGetValue((koreId, kind), out var p) ? p : null);

    public async Task<IReadOnlyList<PresenceRecord>> SweepStaleAsync(TimeSpan maxAge, string correlationId, CancellationToken ct = default)
    {
        var now = DateTimeOffset.UtcNow;
        var swept = new List<PresenceRecord>();
        foreach (var (key, p) in _presence)
        {
            if (p.LastHeartbeatAt is { } hb && now - hb > maxAge
                && p.State is PresenceState.Active or PresenceState.Present or PresenceState.Available)
            {
                var updated = p with { State = PresenceState.Offline, RecordedAt = now };
                _presence[key] = updated;
                swept.Add(updated);
                await Emit(QgmKrptEvents.PresenceLost, correlationId,
                    ("koreId", p.KoreId), ("kind", p.Kind.ToString()), ("reason", "stale-heartbeat"));
            }
        }
        return swept;
    }

    private ValueTask Emit(string type, string correlationId, params (string Key, string Value)[] attrs)
        => _events.EmitAsync(new KsscpEvent
        {
            EventType = type,
            CorrelationId = correlationId,
            TimestampUtc = DateTimeOffset.UtcNow,
            Attributes = attrs.ToDictionary(a => a.Key, a => a.Value)
        });
}

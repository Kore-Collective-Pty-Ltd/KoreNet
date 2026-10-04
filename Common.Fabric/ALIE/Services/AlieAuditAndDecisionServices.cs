using System.Collections.Concurrent;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Google.Protobuf;
using Google.Protobuf.WellKnownTypes;
using Grpc.Core;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Common.Fabric.ALIE.Interfaces;
using Common.Fabric.ALIE.Proto.V1;
using Common.Fabric.Persistence;
using KoreNet.Common.Persistence;
using AlieErrorCodes = Common.Fabric.ALIE.Models.AlieErrorCodes;

namespace Common.Fabric.ALIE.Services;

/// <summary>
/// Append-only audit trail. Each entry carries the hash of the previous one, so a removed or
/// altered entry breaks the chain and is detectable.
/// </summary>
public sealed class AlieAuditService : IAlieAuditService
{
    private const string StateKey = "alie.audit.v1";
    private static readonly JsonSerializerOptions StateJsonOptions = new(JsonSerializerDefaults.Web);

    private readonly ILogger<AlieAuditService> _logger;
    private readonly PostgresJsonStateStore? _stateStore;
    private readonly List<AuditTrailEntry> _entries = new();
    private readonly SemaphoreSlim _gate = new(1, 1);
    private string _lastHash = string.Empty;
    private bool _loaded;

    public AlieAuditService(ILogger<AlieAuditService> logger, IConfiguration configuration)
    {
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
        _stateStore = PostgresJsonStateStore.TryCreate(configuration);
    }

    public async Task<AuditTrailEntry> RecordAsync(
        string entityType, string entityId, string action, string actor,
        IDictionary<string, string>? details = null, CancellationToken ct = default)
    {
        AlieGuard.Required(entityType, "EntityType");
        AlieGuard.Required(entityId, "EntityId");
        AlieGuard.Required(action, "Action");

        await EnsureLoadedAsync(ct);
        await _gate.WaitAsync(ct);
        try
        {
            var detail = new Struct();
            if (details is not null)
                foreach (var kv in details) detail.Fields[kv.Key] = Value.ForString(kv.Value);

            var entry = new AuditTrailEntry
            {
                EntryId = $"AUD-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}",
                EntityType = entityType,
                EntityId = entityId,
                Action = action,
                Actor = string.IsNullOrWhiteSpace(actor) ? "unknown" : actor,
                Timestamp = Timestamp.FromDateTime(DateTime.UtcNow),
                Details = detail
            };
            entry.Hash = ComputeHash(entry, _lastHash);

            _entries.Add(entry);
            _lastHash = entry.Hash;
            await PersistAsync(ct);
            return entry.Clone();
        }
        finally { _gate.Release(); }
    }

    public async Task<AuditTrailResponse> QueryAuditTrailAsync(QueryAuditTrailRequest request, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(request);
        await EnsureLoadedAsync(ct);

        IEnumerable<AuditTrailEntry> query = _entries;
        if (!string.IsNullOrWhiteSpace(request.EntityType))
            query = query.Where(e => string.Equals(e.EntityType, request.EntityType, StringComparison.Ordinal));
        if (!string.IsNullOrWhiteSpace(request.EntityId))
            query = query.Where(e => string.Equals(e.EntityId, request.EntityId, StringComparison.Ordinal));
        if (request.Since is not null)
            query = query.Where(e => e.Timestamp is not null && e.Timestamp.ToDateTime() >= request.Since.ToDateTime());
        if (request.Until is not null)
            query = query.Where(e => e.Timestamp is not null && e.Timestamp.ToDateTime() <= request.Until.ToDateTime());

        var ordered = query.ToList();
        var (page, next) = AlieGuard.Page(ordered, request.PageToken, request.PageSize);

        var response = new AuditTrailResponse();
        response.Items.AddRange(page.Select(e => e.Clone()));
        if (next is not null) response.NextPageToken = next;
        return response;
    }

    private static string ComputeHash(AuditTrailEntry entry, string previousHash)
    {
        var detail = entry.Details is null ? "{}" : JsonFormatter.Default.Format(entry.Details);
        var payload = string.Join('|', previousHash, entry.EntryId, entry.EntityType, entry.EntityId,
            entry.Action, entry.Actor, entry.Timestamp?.ToDateTime().ToString("O") ?? string.Empty, detail);
        return Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(payload))).ToLowerInvariant();
    }

    private async Task EnsureLoadedAsync(CancellationToken ct)
    {
        if (_loaded || _stateStore is null) return;
        await _gate.WaitAsync(ct);
        try
        {
            if (_loaded) return;
            var snapshot = await _stateStore.LoadAsync<AlieAuditSnapshot>(StateKey, StateJsonOptions, ct);
            if (snapshot is not null)
            {
                foreach (var json in snapshot.Entries)
                    _entries.Add(AuditTrailEntry.Parser.ParseJson(json));
                _lastHash = _entries.Count > 0 ? _entries[^1].Hash : string.Empty;
            }
            _loaded = true;
        }
        finally { _gate.Release(); }
    }

    private async Task PersistAsync(CancellationToken ct)
    {
        if (_stateStore is null) return;
        await _stateStore.SaveAsync(StateKey, new AlieAuditSnapshot
        {
            Entries = _entries.Select(e => JsonFormatter.Default.Format(e)).ToList()
        }, StateJsonOptions, ct);
    }
}

public sealed class AlieAuditSnapshot
{
    public List<string> Entries { get; set; } = new();
}

/// <summary>Decision records. The proto exposes read only; the engine records them internally.</summary>
public sealed class AlieDecisionService : IAlieDecisionService
{
    private const string StateKey = "alie.decisions.v1";
    private static readonly JsonSerializerOptions StateJsonOptions = new(JsonSerializerDefaults.Web);

    private readonly IAlieAuditService _audit;
    private readonly IAlieEventService _events;
    private readonly PostgresJsonStateStore? _stateStore;
    private readonly ConcurrentDictionary<string, Decision> _decisions = new(StringComparer.Ordinal);
    private readonly SemaphoreSlim _gate = new(1, 1);
    private bool _loaded;

    public AlieDecisionService(IAlieAuditService audit, IAlieEventService events, IConfiguration configuration)
    {
        _audit = audit ?? throw new ArgumentNullException(nameof(audit));
        _events = events ?? throw new ArgumentNullException(nameof(events));
        _stateStore = PostgresJsonStateStore.TryCreate(configuration);
    }

    public async Task<Decision> RecordDecisionAsync(Decision decision, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(decision);
        AlieGuard.Required(decision.ObjectiveId, "ObjectiveId");
        await EnsureLoadedAsync(ct);

        if (string.IsNullOrWhiteSpace(decision.DecisionId))
            decision.DecisionId = $"DEC-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}";
        decision.Timestamp ??= Timestamp.FromDateTime(DateTime.UtcNow);

        _decisions[decision.DecisionId] = decision;
        await PersistAsync(ct);

        await _audit.RecordAsync("decision", decision.DecisionId, "recorded", "alie-engine", new Dictionary<string, string>
        {
            ["objective_id"] = decision.ObjectiveId,
            ["action"] = decision.Action,
            ["market_condition"] = decision.MarketCondition.ToString()
        }, ct);

        var data = new Struct();
        data.Fields["decision_id"] = Value.ForString(decision.DecisionId);
        data.Fields["objective_id"] = Value.ForString(decision.ObjectiveId);
        data.Fields["action"] = Value.ForString(decision.Action);
        data.Fields["rationale"] = Value.ForString(decision.Rationale);
        data.Fields["market_condition"] = Value.ForString(decision.MarketCondition.ToString());

        await _events.PublishAsync(new CloudEventEnvelope
        {
            Specversion = "1.0",
            Id = Guid.NewGuid().ToString(),
            Type = "alie.decision.made.v1",
            Source = "https://alie.korenet.cloud",
            Subject = decision.ObjectiveId,
            Time = Timestamp.FromDateTime(DateTime.UtcNow),
            Datacontenttype = "application/json",
            Data = data,
            CorrelationId = decision.DecisionId,
            Partitionkey = decision.ObjectiveId
        }, ct);

        return decision.Clone();
    }

    public async Task<Decision?> GetDecisionAsync(GetDecisionRequest request, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(request);
        await EnsureLoadedAsync(ct);
        return _decisions.TryGetValue(request.DecisionId, out var decision) ? decision.Clone() : null;
    }

    public async Task<DecisionListResponse> ListDecisionsAsync(ListDecisionsRequest request, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(request);
        await EnsureLoadedAsync(ct);

        var query = _decisions.Values.AsEnumerable();
        if (!string.IsNullOrWhiteSpace(request.ObjectiveId))
            query = query.Where(d => string.Equals(d.ObjectiveId, request.ObjectiveId, StringComparison.Ordinal));
        if (request.Since is not null)
            query = query.Where(d => d.Timestamp is not null && d.Timestamp.ToDateTime() >= request.Since.ToDateTime());
        if (request.Until is not null)
            query = query.Where(d => d.Timestamp is not null && d.Timestamp.ToDateTime() <= request.Until.ToDateTime());

        var ordered = query.OrderBy(d => d.Timestamp?.ToDateTime() ?? DateTime.MinValue)
                           .ThenBy(d => d.DecisionId, StringComparer.Ordinal).ToList();
        var (page, next) = AlieGuard.Page(ordered, request.PageToken, request.PageSize);

        var response = new DecisionListResponse();
        response.Items.AddRange(page.Select(d => d.Clone()));
        if (next is not null) response.NextPageToken = next;
        return response;
    }

    private async Task EnsureLoadedAsync(CancellationToken ct)
    {
        if (_loaded || _stateStore is null) return;
        await _gate.WaitAsync(ct);
        try
        {
            if (_loaded) return;
            var snapshot = await _stateStore.LoadAsync<AlieDecisionSnapshot>(StateKey, StateJsonOptions, ct);
            if (snapshot is not null)
                foreach (var json in snapshot.Decisions)
                {
                    var decision = Decision.Parser.ParseJson(json);
                    _decisions[decision.DecisionId] = decision;
                }
            _loaded = true;
        }
        finally { _gate.Release(); }
    }

    private async Task PersistAsync(CancellationToken ct)
    {
        if (_stateStore is null) return;
        await _stateStore.SaveAsync(StateKey, new AlieDecisionSnapshot
        {
            Decisions = _decisions.Values.Select(d => JsonFormatter.Default.Format(d)).ToList()
        }, StateJsonOptions, ct);
    }
}

public sealed class AlieDecisionSnapshot
{
    public List<string> Decisions { get; set; } = new();
}

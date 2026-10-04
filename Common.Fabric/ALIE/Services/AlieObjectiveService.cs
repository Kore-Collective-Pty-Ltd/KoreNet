using System.Collections.Concurrent;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Google.Protobuf;
using Google.Protobuf.WellKnownTypes;
using Grpc.Core;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using Common.Fabric.ALIE.Interfaces;
using Common.Fabric.ALIE.Proto.V1;
using Common.Fabric.Audit;
using Common.Fabric.Persistence;
using KoreNet.Common.Persistence;
using AlieErrorCodes = Common.Fabric.ALIE.Models.AlieErrorCodes;

namespace Common.Fabric.ALIE.Services;

/// <summary>
/// Objective lifecycle per alie-spec/governance/state_machines.md:
/// DRAFT -> ACTIVE, ACTIVE &lt;-&gt; SUSPENDED, either -> ARCHIVED (terminal).
/// Updates are allowed only in ACTIVE or SUSPENDED and each one increments version.
/// Archival is refused while the objective has a non-terminal execution (ALIE-4224).
/// </summary>
public sealed class AlieObjectiveService : IAlieObjectiveService
{
    private const string StateKey = "alie.objectives.v1";
    private static readonly JsonSerializerOptions StateJsonOptions = new(JsonSerializerDefaults.Web);

    private readonly ILogger<AlieObjectiveService> _logger;
    private readonly IServiceScopeFactory _scopeFactory;
    private readonly IAlieAuditService _audit;
    private readonly IAlieEventService _events;
    private readonly IAlieExecutionService _executions;
    private readonly PostgresJsonStateStore? _stateStore;

    private readonly ConcurrentDictionary<string, Objective> _objectives = new(StringComparer.Ordinal);
    private readonly ConcurrentDictionary<string, string> _byIdempotencyKey = new(StringComparer.Ordinal);
    private readonly SemaphoreSlim _gate = new(1, 1);
    private bool _loaded;

    public AlieObjectiveService(
        ILogger<AlieObjectiveService> logger,
        IServiceScopeFactory scopeFactory,
        IAlieAuditService audit,
        IAlieEventService events,
        IAlieExecutionService executions,
        IConfiguration configuration)
    {
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
        _scopeFactory = scopeFactory ?? throw new ArgumentNullException(nameof(scopeFactory));
        _audit = audit ?? throw new ArgumentNullException(nameof(audit));
        _events = events ?? throw new ArgumentNullException(nameof(events));
        _executions = executions ?? throw new ArgumentNullException(nameof(executions));
        _stateStore = PostgresJsonStateStore.TryCreate(configuration);
    }

    private async Task AuditAsync(string action, object data)
    {
        using var scope = _scopeFactory.CreateScope();
        await scope.ServiceProvider.GetRequiredService<IAuditTrail>().LogAsync(action, data);
    }

    public async Task<Objective> CreateObjectiveAsync(CreateObjectiveRequest request, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(request);
        AlieGuard.IdempotencyKey(request.IdempotencyKey);
        AlieGuard.Required(request.Entity, "Entity");
        AlieGuard.Required(request.Currency, "Currency");

        await EnsureLoadedAsync(ct);

        if (_byIdempotencyKey.TryGetValue(request.IdempotencyKey, out var existingId) &&
            _objectives.TryGetValue(existingId, out var existing))
            return existing.Clone();

        var now = Timestamp.FromDateTime(DateTime.UtcNow);
        var objective = new Objective
        {
            ObjectiveId = $"OBJ-{request.Entity.ToUpperInvariant()}-{request.Currency.ToUpperInvariant()}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}",
            Entity = request.Entity,
            Currency = request.Currency,
            Version = 1,
            Status = ObjectiveStatus.Draft,
            Config = request.Config,
            CreatedAt = now,
            UpdatedAt = now
        };
        objective.ConfigHash = ComputeConfigHash(objective.Config);

        _objectives[objective.ObjectiveId] = objective;
        _byIdempotencyKey[request.IdempotencyKey] = objective.ObjectiveId;
        await PersistAsync(ct);
        await RecordAsync(objective, "created", ct);
        return objective.Clone();
    }

    public async Task<Objective?> GetObjectiveAsync(GetObjectiveRequest request, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(request);
        await EnsureLoadedAsync(ct);
        return _objectives.TryGetValue(request.ObjectiveId, out var objective) ? objective.Clone() : null;
    }

    public async Task<Objective> UpdateObjectiveAsync(UpdateObjectiveRequest request, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(request);
        AlieGuard.IdempotencyKey(request.IdempotencyKey);
        await EnsureLoadedAsync(ct);

        var objective = Find(request.ObjectiveId);

        if (objective.Status is not (ObjectiveStatus.Active or ObjectiveStatus.Suspended))
            throw AlieGuard.Rpc(StatusCode.FailedPrecondition, AlieErrorCodes.IllegalStateTransition,
                $"Objective is {objective.Status}; updates are allowed only in ACTIVE or SUSPENDED.");

        if (request.ExpectedVersion != objective.Version)
            throw AlieGuard.Rpc(StatusCode.Aborted, AlieErrorCodes.VersionConflict,
                $"expected_version {request.ExpectedVersion} does not match current version {objective.Version}.");

        objective.Config = request.Config;
        objective.ConfigHash = ComputeConfigHash(objective.Config);
        objective.Version += 1;
        objective.UpdatedAt = Timestamp.FromDateTime(DateTime.UtcNow);

        await PersistAsync(ct);
        await RecordAsync(objective, "updated", ct);
        return objective.Clone();
    }

    public async Task<Objective> ArchiveObjectiveAsync(ArchiveObjectiveRequest request, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(request);
        AlieGuard.IdempotencyKey(request.IdempotencyKey);
        await EnsureLoadedAsync(ct);

        var objective = Find(request.ObjectiveId);
        if (objective.Status == ObjectiveStatus.Archived)
            return objective.Clone();

        if (await _executions.HasNonTerminalExecutionsAsync(objective.ObjectiveId, ct))
            throw AlieGuard.Rpc(StatusCode.FailedPrecondition, AlieErrorCodes.ObjectiveHasActiveExecutions,
                "Objective has executions that are not in a terminal state and cannot be archived.");

        objective.Status = ObjectiveStatus.Archived;
        objective.UpdatedAt = Timestamp.FromDateTime(DateTime.UtcNow);
        await PersistAsync(ct);
        await RecordAsync(objective, "archived", ct);
        return objective.Clone();
    }

    public async Task<ObjectiveListResponse> ListObjectivesAsync(ListObjectivesRequest request, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(request);
        await EnsureLoadedAsync(ct);

        var query = _objectives.Values.AsEnumerable();
        if (!string.IsNullOrWhiteSpace(request.Entity))
            query = query.Where(o => string.Equals(o.Entity, request.Entity, StringComparison.Ordinal));
        if (!string.IsNullOrWhiteSpace(request.Currency))
            query = query.Where(o => string.Equals(o.Currency, request.Currency, StringComparison.Ordinal));

        var ordered = query.OrderBy(o => o.ObjectiveId, StringComparer.Ordinal).ToList();
        var (page, next) = AlieGuard.Page(ordered, request.PageToken, request.PageSize);

        var response = new ObjectiveListResponse();
        response.Items.AddRange(page.Select(o => o.Clone()));
        if (next is not null) response.NextPageToken = next;
        return response;
    }

    public async Task<Objective> TransitionStatusAsync(string objectiveId, ObjectiveStatus target, string actor, CancellationToken ct = default)
    {
        await EnsureLoadedAsync(ct);
        var objective = Find(objectiveId);

        if (!IsLegalTransition(objective.Status, target))
            throw AlieGuard.Rpc(StatusCode.FailedPrecondition, AlieErrorCodes.IllegalStateTransition,
                $"{objective.Status} -> {target} is not a legal objective transition.");

        objective.Status = target;
        objective.UpdatedAt = Timestamp.FromDateTime(DateTime.UtcNow);
        await PersistAsync(ct);
        await AuditAsync("Alie.Objective.StatusChanged", new { objectiveId, status = target.ToString(), actor });
        await RecordAsync(objective, target.ToString().ToLowerInvariant(), ct);
        return objective.Clone();
    }

    private static bool IsLegalTransition(ObjectiveStatus from, ObjectiveStatus to) => (from, to) switch
    {
        (ObjectiveStatus.Draft, ObjectiveStatus.Active) => true,
        (ObjectiveStatus.Active, ObjectiveStatus.Suspended) => true,
        (ObjectiveStatus.Suspended, ObjectiveStatus.Active) => true,
        (ObjectiveStatus.Active, ObjectiveStatus.Archived) => true,
        (ObjectiveStatus.Suspended, ObjectiveStatus.Archived) => true,
        (ObjectiveStatus.Draft, ObjectiveStatus.Archived) => true,
        _ => false
    };

    private Objective Find(string objectiveId) =>
        _objectives.TryGetValue(objectiveId ?? string.Empty, out var objective)
            ? objective
            : throw AlieGuard.Rpc(StatusCode.NotFound, AlieErrorCodes.NotFound, $"Objective '{objectiveId}' not found.");

    private async Task RecordAsync(Objective objective, string action, CancellationToken ct)
    {
        await _audit.RecordAsync("objective", objective.ObjectiveId, action, "alie", new Dictionary<string, string>
        {
            ["version"] = objective.Version.ToString(),
            ["status"] = objective.Status.ToString(),
            ["config_hash"] = objective.ConfigHash
        }, ct);

        var data = new Struct();
        data.Fields["objective_id"] = Value.ForString(objective.ObjectiveId);
        data.Fields["version"] = Value.ForNumber(objective.Version);
        data.Fields["status"] = Value.ForString(objective.Status.ToString());
        data.Fields["config_hash"] = Value.ForString(objective.ConfigHash);

        await _events.PublishAsync(new CloudEventEnvelope
        {
            Specversion = "1.0",
            Id = Guid.NewGuid().ToString(),
            Type = $"alie.objective.{action}.v1",
            Source = "https://alie.korenet.cloud",
            Subject = objective.ObjectiveId,
            Time = Timestamp.FromDateTime(DateTime.UtcNow),
            Datacontenttype = "application/json",
            Data = data,
            CorrelationId = objective.ObjectiveId,
            Partitionkey = objective.ObjectiveId
        }, ct);
    }

    /// <summary>Hash of the canonical JSON so a config change is detectable without storing a diff.</summary>
    private static string ComputeConfigHash(Struct? config)
    {
        var json = config is null ? "{}" : JsonFormatter.Default.Format(config);
        return Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(json))).ToLowerInvariant();
    }

    private async Task EnsureLoadedAsync(CancellationToken ct)
    {
        if (_loaded || _stateStore is null) return;
        await _gate.WaitAsync(ct);
        try
        {
            if (_loaded) return;
            var snapshot = await _stateStore.LoadAsync<AlieObjectiveSnapshot>(StateKey, StateJsonOptions, ct);
            if (snapshot is not null)
            {
                foreach (var stored in snapshot.Objectives)
                {
                    var objective = Objective.Parser.ParseJson(stored.ObjectiveJson);
                    _objectives[objective.ObjectiveId] = objective;
                    if (!string.IsNullOrWhiteSpace(stored.IdempotencyKey))
                        _byIdempotencyKey[stored.IdempotencyKey] = objective.ObjectiveId;
                }
            }
            _loaded = true;
        }
        finally { _gate.Release(); }
    }

    private async Task PersistAsync(CancellationToken ct)
    {
        if (_stateStore is null) return;
        var keys = _byIdempotencyKey.ToDictionary(kv => kv.Value, kv => kv.Key, StringComparer.Ordinal);
        await _stateStore.SaveAsync(StateKey, new AlieObjectiveSnapshot
        {
            Objectives = _objectives.Values.Select(o => new AlieStoredObjective
            {
                IdempotencyKey = keys.TryGetValue(o.ObjectiveId, out var k) ? k : string.Empty,
                ObjectiveJson = JsonFormatter.Default.Format(o)
            }).ToList()
        }, StateJsonOptions, ct);
    }
}

public sealed class AlieObjectiveSnapshot
{
    public List<AlieStoredObjective> Objectives { get; set; } = new();
}

public sealed class AlieStoredObjective
{
    public string IdempotencyKey { get; set; } = string.Empty;
    public string ObjectiveJson { get; set; } = string.Empty;
}

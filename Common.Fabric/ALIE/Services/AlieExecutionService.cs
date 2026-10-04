using System.Collections.Concurrent;
using System.Text.Json;
using Google.Protobuf.WellKnownTypes;
using Grpc.Core;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using Common.Fabric.ALIE.Interfaces;
using Common.Fabric.ALIE.Proto.V1;
using Common.Fabric.ALIE.Venues;
using Common.Fabric.Audit;
using Common.Fabric.Persistence;
using KoreNet.Common.Persistence;
using AlieErrorCodes = Common.Fabric.ALIE.Models.AlieErrorCodes;
using AlieOperationKind = Common.Fabric.ALIE.Models.AlieOperationKind;

namespace Common.Fabric.ALIE.Services;

/// <summary>
/// Execution lifecycle per alie-spec/governance/state_machines.md:
/// PENDING_PEP -> AUTHORIZED -> SUBMITTED -> PARTIALLY_FILLED/FILLED, with REJECTED, CANCELLED and
/// FAILED as terminal outcomes.
///
/// A submission is refused without a live PEP attestation that matches the order (ALIE-4222/4223),
/// and refused again at the venue when no session is connected. An execution that cannot reach the
/// venue stays AUTHORIZED; it is never reported as SUBMITTED or filled.
/// </summary>
public sealed class AlieExecutionService : IAlieExecutionService
{
    private const string StateKey = "alie.executions.v1";
    private static readonly JsonSerializerOptions StateJsonOptions = new(JsonSerializerDefaults.Web);

    private static readonly ExecutionStatus[] TerminalStatuses =
    {
        ExecutionStatus.Filled,
        ExecutionStatus.Rejected,
        ExecutionStatus.Cancelled,
        ExecutionStatus.Failed
    };

    private readonly ILogger<AlieExecutionService> _logger;
    private readonly IServiceScopeFactory _scopeFactory;
    private readonly IAliePepService _pepService;
    private readonly IAlieVenueRegistry _venues;
    private readonly IAlieEventService _events;
    private readonly IAlieTelemetryService _telemetry;
    private readonly PostgresJsonStateStore? _stateStore;

    private readonly ConcurrentDictionary<string, Execution> _executions = new(StringComparer.Ordinal);
    private readonly ConcurrentDictionary<string, string> _byIdempotencyKey = new(StringComparer.Ordinal);
    private readonly SemaphoreSlim _stateGate = new(1, 1);
    private bool _stateLoaded;

    public AlieExecutionService(
        ILogger<AlieExecutionService> logger,
        IServiceScopeFactory scopeFactory,
        IAliePepService pepService,
        IAlieVenueRegistry venues,
        IAlieEventService events,
        IAlieTelemetryService telemetry,
        IConfiguration configuration)
    {
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
        _scopeFactory = scopeFactory ?? throw new ArgumentNullException(nameof(scopeFactory));
        _pepService = pepService ?? throw new ArgumentNullException(nameof(pepService));
        _venues = venues ?? throw new ArgumentNullException(nameof(venues));
        _events = events ?? throw new ArgumentNullException(nameof(events));
        _telemetry = telemetry ?? throw new ArgumentNullException(nameof(telemetry));
        _stateStore = PostgresJsonStateStore.TryCreate(configuration);
    }

    private async Task AuditAsync(string action, object data)
    {
        using var scope = _scopeFactory.CreateScope();
        await scope.ServiceProvider.GetRequiredService<IAuditTrail>().LogAsync(action, data);
    }

    public async Task<Execution> SubmitExecutionAsync(SubmitExecutionRequest request, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(request);
        ValidateIdempotencyKey(request.IdempotencyKey);
        Require(request.ObjectiveId, "ObjectiveId");
        Require(request.DecisionId, "DecisionId");
        Require(request.Instrument, "Instrument");
        Require(request.Venue, "Venue");
        if (request.Notional <= 0)
            throw Rpc(StatusCode.InvalidArgument, AlieErrorCodes.ForbiddenByPolicy, "Notional must be greater than zero.");

        await EnsureStateLoadedAsync(ct);

        // Idempotent replay returns the original rather than placing a second order.
        if (_byIdempotencyKey.TryGetValue(request.IdempotencyKey, out var existingId) &&
            _executions.TryGetValue(existingId, out var existing))
            return existing.Clone();

        if (string.IsNullOrWhiteSpace(request.PepAttestationToken))
            throw Rpc(StatusCode.FailedPrecondition, AlieErrorCodes.AttestationRequired,
                "Execution submitted without pep_attestation_token.");

        var attestation = await _pepService.ValidateAttestationAsync(request.PepAttestationToken, request.ObjectiveId, ct);
        if (attestation is null)
            throw Rpc(StatusCode.PermissionDenied, AlieErrorCodes.InvalidAttestation,
                "PEP attestation is unknown, expired, or issued for a different objective.");

        // The attestation authorises one specific order; anything else needs re-authorisation.
        if (!string.Equals(attestation.Instrument, request.Instrument, StringComparison.Ordinal) ||
            !string.Equals(attestation.Venue, request.Venue, StringComparison.Ordinal) ||
            Math.Abs(attestation.Notional - request.Notional) > 0.0000001d)
            throw Rpc(StatusCode.PermissionDenied, AlieErrorCodes.InvalidAttestation,
                "PEP attestation does not match the submitted instrument, venue and notional.");

        // Checked separately so the message names the actual problem: the credit limit the PEP
        // applied was the attested counterparty's, so filling against a different one would book
        // exposure nobody authorised. An empty request value means "as attested".
        var submittedCounterparty = request.ExecutingCounterparty?.Trim() ?? string.Empty;
        if (submittedCounterparty.Length > 0 &&
            !string.Equals(attestation.ExecutingCounterparty, submittedCounterparty, StringComparison.Ordinal))
            throw Rpc(StatusCode.PermissionDenied, AlieErrorCodes.InvalidAttestation,
                $"PEP attestation was minted against executing counterparty '{attestation.ExecutingCounterparty}', but submission names '{submittedCounterparty}'.");

        if (attestation.RequiresHumanApproval)
            throw Rpc(StatusCode.FailedPrecondition, AlieErrorCodes.ForbiddenByPolicy,
                "PEP returned a require_human_approval obligation; the approval must be recorded before submission.");

        var venue = _venues.Resolve(request.Venue)
            ?? throw Rpc(StatusCode.FailedPrecondition, AlieErrorCodes.ForbiddenByPolicy,
                $"Venue '{request.Venue}' is not registered. Register the venue before routing to it.");

        var started = DateTime.UtcNow;
        var now = Timestamp.FromDateTime(started);
        var execution = new Execution
        {
            ExecutionId = $"EXE-{started:yyyyMMdd}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}",
            ObjectiveId = request.ObjectiveId,
            DecisionId = request.DecisionId,
            Status = ExecutionStatus.Authorized,
            Instrument = request.Instrument,
            Venue = request.Venue,
            ExecutingCounterparty = attestation.ExecutingCounterparty,
            Side = request.Side,
            Notional = request.Notional,
            PepAttestationToken = request.PepAttestationToken,
            CreatedAt = now,
            UpdatedAt = now
        };

        _executions[execution.ExecutionId] = execution;
        _byIdempotencyKey[request.IdempotencyKey] = execution.ExecutionId;
        await PersistAsync(ct);

        await AuditAsync("Alie.Execution.Authorized", new
        {
            executionId = execution.ExecutionId,
            objectiveId = execution.ObjectiveId,
            decisionId = execution.DecisionId,
            instrument = execution.Instrument,
            venue = execution.Venue,
            side = execution.Side.ToString(),
            notional = execution.Notional,
            idempotencyKey = request.IdempotencyKey
        });
        await PublishExecutionEventAsync(execution, ExecutionStatus.PendingPep, ct);

        try
        {
            var ack = await venue.SubmitOrderAsync(new AlieVenueOrder
            {
                ExecutionId = execution.ExecutionId,
                ObjectiveId = execution.ObjectiveId,
                DecisionId = execution.DecisionId,
                Instrument = execution.Instrument,
                Side = execution.Side.ToString(),
                Notional = execution.Notional,
                TimeInForce = request.TimeInForce.ToString(),
                ExecutingCounterparty = execution.ExecutingCounterparty,
                ClientOrderId = execution.ExecutionId
            }, ct);

            var previous = execution.Status;
            if (!ack.Accepted)
            {
                execution.Status = ExecutionStatus.Rejected;
            }
            else
            {
                execution.Status = ack.FilledNotional <= 0 ? ExecutionStatus.Submitted
                    : ack.FilledNotional >= execution.Notional ? ExecutionStatus.Filled
                    : ExecutionStatus.PartiallyFilled;
                execution.FilledNotional = ack.FilledNotional;
                execution.AveragePrice = ack.AveragePrice;
            }

            execution.UpdatedAt = Timestamp.FromDateTime(DateTime.UtcNow);
            await PersistAsync(ct);
            await PublishExecutionEventAsync(execution, previous, ct);
            _telemetry.RecordOperation(AlieOperationKind.Execution, (DateTime.UtcNow - started).TotalMilliseconds, ack.Accepted);
            return execution.Clone();
        }
        catch (AlieVenueNotConnectedException ex)
        {
            // Authorised and recorded, but never sent. Leaving it AUTHORIZED is the honest state --
            // marking it FAILED would assert a venue outcome that never happened.
            _logger.LogError(ex, "Execution {ExecutionId} authorized but not routed: {Reason}", execution.ExecutionId, ex.Message);
            await AuditAsync("Alie.Execution.VenueUnavailable", new
            {
                executionId = execution.ExecutionId,
                venue = execution.Venue,
                reason = ex.Message
            });
            _telemetry.RecordOperation(AlieOperationKind.Execution, (DateTime.UtcNow - started).TotalMilliseconds, false);
            throw Rpc(StatusCode.FailedPrecondition, AlieErrorCodes.ForbiddenByPolicy,
                $"Execution {execution.ExecutionId} is authorized but was not sent: {ex.Message}");
        }
    }

    public async Task<Execution?> GetExecutionAsync(GetExecutionRequest request, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(request);
        await EnsureStateLoadedAsync(ct);
        return _executions.TryGetValue(request.ExecutionId, out var execution) ? execution.Clone() : null;
    }

    public async Task<Execution> CancelExecutionAsync(CancelExecutionRequest request, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(request);
        ValidateIdempotencyKey(request.IdempotencyKey);
        await EnsureStateLoadedAsync(ct);

        if (!_executions.TryGetValue(request.ExecutionId, out var execution))
            throw Rpc(StatusCode.NotFound, AlieErrorCodes.NotFound, $"Execution '{request.ExecutionId}' not found.");

        if (TerminalStatuses.Contains(execution.Status))
            throw Rpc(StatusCode.FailedPrecondition, AlieErrorCodes.IllegalStateTransition,
                $"Execution is {execution.Status} and cannot be cancelled.");

        // Only an order that reached the venue needs cancelling there.
        if (execution.Status is ExecutionStatus.Submitted or ExecutionStatus.PartiallyFilled)
        {
            var venue = _venues.Resolve(execution.Venue)
                ?? throw Rpc(StatusCode.FailedPrecondition, AlieErrorCodes.ForbiddenByPolicy,
                    $"Venue '{execution.Venue}' is not registered; cannot cancel at the venue.");
            try
            {
                await venue.CancelOrderAsync(execution.ExecutionId, ct);
            }
            catch (AlieVenueNotConnectedException ex)
            {
                throw Rpc(StatusCode.FailedPrecondition, AlieErrorCodes.ForbiddenByPolicy,
                    $"Execution {execution.ExecutionId} could not be cancelled at the venue: {ex.Message}");
            }
        }

        var previous = execution.Status;
        execution.Status = ExecutionStatus.Cancelled;
        execution.UpdatedAt = Timestamp.FromDateTime(DateTime.UtcNow);
        await PersistAsync(ct);
        await AuditAsync("Alie.Execution.Cancelled", new
        {
            executionId = execution.ExecutionId,
            previousStatus = previous.ToString(),
            idempotencyKey = request.IdempotencyKey
        });
        await PublishExecutionEventAsync(execution, previous, ct);
        return execution.Clone();
    }

    public async Task<ExecutionListResponse> ListExecutionsAsync(ListExecutionsRequest request, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(request);
        await EnsureStateLoadedAsync(ct);

        var query = _executions.Values.AsEnumerable();
        if (!string.IsNullOrWhiteSpace(request.ObjectiveId))
            query = query.Where(e => string.Equals(e.ObjectiveId, request.ObjectiveId, StringComparison.Ordinal));
        if (request.StatusFilter != ExecutionStatus.Unspecified)
            query = query.Where(e => e.Status == request.StatusFilter);

        var ordered = query.OrderBy(e => e.CreatedAt).ThenBy(e => e.ExecutionId, StringComparer.Ordinal).ToList();
        var pageSize = request.PageSize > 0 ? Math.Min(request.PageSize, 500) : 100;
        var offset = ParsePageToken(request.PageToken);

        var page = ordered.Skip(offset).Take(pageSize).Select(e => e.Clone()).ToList();
        var response = new ExecutionListResponse();
        response.Items.AddRange(page);
        if (offset + page.Count < ordered.Count)
            response.NextPageToken = (offset + page.Count).ToString();
        return response;
    }

    public async Task<bool> HasNonTerminalExecutionsAsync(string objectiveId, CancellationToken ct = default)
    {
        await EnsureStateLoadedAsync(ct);
        return _executions.Values.Any(e =>
            string.Equals(e.ObjectiveId, objectiveId, StringComparison.Ordinal) &&
            !TerminalStatuses.Contains(e.Status));
    }

    private async Task PublishExecutionEventAsync(Execution execution, ExecutionStatus previousStatus, CancellationToken ct)
    {
        var data = new Struct();
        data.Fields["execution_id"] = Value.ForString(execution.ExecutionId);
        data.Fields["objective_id"] = Value.ForString(execution.ObjectiveId);
        data.Fields["decision_id"] = Value.ForString(execution.DecisionId);
        data.Fields["status"] = Value.ForString(execution.Status.ToString());
        data.Fields["previous_status"] = Value.ForString(previousStatus.ToString());
        data.Fields["instrument"] = Value.ForString(execution.Instrument);
        data.Fields["venue"] = Value.ForString(execution.Venue);
        data.Fields["side"] = Value.ForString(execution.Side.ToString());
        data.Fields["notional"] = Value.ForNumber(execution.Notional);
        data.Fields["filled_notional"] = Value.ForNumber(execution.FilledNotional);
        data.Fields["average_price"] = Value.ForNumber(execution.AveragePrice);

        await _events.PublishAsync(new CloudEventEnvelope
        {
            Specversion = "1.0",
            Id = Guid.NewGuid().ToString(),
            Type = "alie.execution.updated.v1",
            Source = "https://alie.korenet.cloud",
            Subject = execution.ObjectiveId,
            Time = Timestamp.FromDateTime(DateTime.UtcNow),
            Datacontenttype = "application/json",
            Data = data,
            CorrelationId = execution.ExecutionId,
            Partitionkey = execution.ObjectiveId
        }, ct);
    }

    private async Task EnsureStateLoadedAsync(CancellationToken ct)
    {
        if (_stateLoaded || _stateStore is null) return;
        await _stateGate.WaitAsync(ct);
        try
        {
            if (_stateLoaded) return;
            var snapshot = await _stateStore.LoadAsync<AlieExecutionSnapshot>(StateKey, StateJsonOptions, ct);
            if (snapshot is not null)
            {
                foreach (var stored in snapshot.Executions)
                {
                    var execution = Execution.Parser.ParseJson(stored.ExecutionJson);
                    _executions[execution.ExecutionId] = execution;
                    if (!string.IsNullOrWhiteSpace(stored.IdempotencyKey))
                        _byIdempotencyKey[stored.IdempotencyKey] = execution.ExecutionId;
                }
            }
            _stateLoaded = true;
        }
        finally
        {
            _stateGate.Release();
        }
    }

    private async Task PersistAsync(CancellationToken ct)
    {
        if (_stateStore is null) return;
        var keysByExecution = _byIdempotencyKey.ToDictionary(kv => kv.Value, kv => kv.Key, StringComparer.Ordinal);
        var snapshot = new AlieExecutionSnapshot
        {
            Executions = _executions.Values.Select(e => new AlieStoredExecution
            {
                IdempotencyKey = keysByExecution.TryGetValue(e.ExecutionId, out var key) ? key : string.Empty,
                ExecutionJson = Google.Protobuf.JsonFormatter.Default.Format(e)
            }).ToList()
        };
        await _stateStore.SaveAsync(StateKey, snapshot, StateJsonOptions, ct);
    }

    private static int ParsePageToken(string? token) =>
        string.IsNullOrWhiteSpace(token) ? 0
        : int.TryParse(token, out var offset) && offset >= 0 ? offset
        : throw Rpc(StatusCode.InvalidArgument, "ALIE-4005", "Invalid page token.");

    private static void ValidateIdempotencyKey(string key)
    {
        if (string.IsNullOrWhiteSpace(key))
            throw Rpc(StatusCode.InvalidArgument, AlieErrorCodes.MissingIdempotencyKey, "IdempotencyKey is required.");
        if (key.Length is < 16 or > 128)
            throw Rpc(StatusCode.InvalidArgument, AlieErrorCodes.InvalidIdempotencyKeyFormat, "IdempotencyKey must be 16-128 characters.");
    }

    private static void Require(string value, string field)
    {
        if (string.IsNullOrWhiteSpace(value))
            throw Rpc(StatusCode.InvalidArgument, AlieErrorCodes.ForbiddenByPolicy, $"{field} is required.");
    }

    private static RpcException Rpc(StatusCode code, string alieCode, string message) =>
        new(new Status(code, $"{alieCode}: {message}"));
}

public sealed class AlieExecutionSnapshot
{
    public List<AlieStoredExecution> Executions { get; set; } = new();
}

public sealed class AlieStoredExecution
{
    public string IdempotencyKey { get; set; } = string.Empty;
    public string ExecutionJson { get; set; } = string.Empty;
}

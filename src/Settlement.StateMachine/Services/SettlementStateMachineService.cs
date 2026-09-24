using KoreNet.Common.Eventing;
using KoreNet.Settlement.StateMachine.Models;
using Microsoft.Extensions.Logging;

namespace KoreNet.Settlement.StateMachine.Services;

/// <summary>
/// Drives settlement from Created -> Settled, handling all transitions and publishing
/// SettlementStateChanged events.  Any transition failure publishes an ErrorEvent.
/// </summary>
public sealed class SettlementStateMachineService
{
    private readonly ISettlementRepository _repo;
    private readonly IEventPublisher _publisher;
    private readonly ILogger<SettlementStateMachineService> _log;

    // Allowed transitions
    private static readonly Dictionary<SettlementState, SettlementState[]> Allowed = new()
    {
        [SettlementState.Created]           = [SettlementState.Routed,            SettlementState.Failed],
        [SettlementState.Routed]            = [SettlementState.Reserved,          SettlementState.Failed],
        [SettlementState.Reserved]          = [SettlementState.Executing,         SettlementState.Failed],
        [SettlementState.Executing]         = [SettlementState.AwaitingFinality,  SettlementState.Failed],
        [SettlementState.AwaitingFinality]  = [SettlementState.Settled,           SettlementState.Failed],
        [SettlementState.Settled]           = [],
        [SettlementState.Failed]            = [],
    };

    public SettlementStateMachineService(
        ISettlementRepository repo,
        IEventPublisher publisher,
        ILogger<SettlementStateMachineService> log)
    {
        _repo      = repo;
        _publisher = publisher;
        _log       = log;
    }

    public async Task<SettlementRecord> TransitionAsync(
        string settlementId,
        SettlementState targetState,
        string? reason = null,
        string? failureCode = null,
        CancellationToken ct = default)
    {
        var record = await _repo.GetAsync(settlementId, ct)
            ?? throw new KeyNotFoundException($"Settlement {settlementId} not found");

        if (!Allowed.TryGetValue(record.State, out var allowed) || !allowed.Contains(targetState))
        {
            var msg = $"Invalid transition {record.State} -> {targetState} for {settlementId}";
            _log.LogError(msg);
            var err = new ErrorEvent
            {
                ErrorCode     = ErrorCodes.UnhandledException,
                Message       = msg,
                Component     = "Settlement.StateMachine",
                CorrelationId = record.CorrelationId
            };
            await _publisher.PublishErrorAsync(err, ServiceBusTopics.SettlementErrors, ct);
            throw new InvalidOperationException(msg);
        }

        var transition = new StateTransition
        {
            From      = record.State,
            To        = targetState,
            Reason    = reason
        };
        record.Transitions.Add(transition);
        record.State     = targetState;
        record.UpdatedAt = DateTimeOffset.UtcNow;

        if (targetState == SettlementState.Failed)
        {
            record.FailureCode    = failureCode ?? ErrorCodes.UnhandledException;
            record.FailureMessage = reason;
        }

        await _repo.SaveAsync(record, ct);

        // Publish canonical state-change event
        var envelope = EventEnvelope.Create(
            "settlement.state.changed",
            new { record.Id, transition.From, transition.To, record.CorrelationId, transition.Reason },
            correlationId: record.CorrelationId);
        await _publisher.PublishAsync(envelope, ServiceBusTopics.SettlementErrors, ct);

        // If failed, publish error event too
        if (targetState == SettlementState.Failed)
        {
            var errEvent = new ErrorEvent
            {
                ErrorCode     = record.FailureCode!,
                Message       = record.FailureMessage ?? "Settlement failed",
                Component     = "Settlement.StateMachine",
                Severity      = ErrorSeverity.Error,
                TxId          = record.TxIntentId,
                RouteDecisionId = record.RouteDecisionId,
                CorrelationId = record.CorrelationId
            };
            await _publisher.PublishErrorAsync(errEvent, ServiceBusTopics.SettlementErrors, ct);
        }

        _log.LogInformation(
            "Settlement {Id}: {From} -> {To}. Reason={Reason}",
            settlementId, transition.From, targetState, reason);

        return record;
    }

    public async Task<SettlementRecord> CreateAsync(
        string txIntentId, string routeDecisionId, string? correlationId, CancellationToken ct = default)
    {
        var record = new SettlementRecord
        {
            Id              = $"SET-{Guid.NewGuid():N}",
            TxIntentId      = txIntentId,
            RouteDecisionId = routeDecisionId,
            CorrelationId   = correlationId,
            State           = SettlementState.Created
        };
        await _repo.SaveAsync(record, ct);

        var env = EventEnvelope.Create(
            "settlement.created", record, correlationId: correlationId);
        await _publisher.PublishAsync(env, ServiceBusTopics.SettlementErrors, ct);

        return record;
    }
}

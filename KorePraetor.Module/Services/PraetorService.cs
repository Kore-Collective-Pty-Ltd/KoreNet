using Common.Fabric.Messaging;
using ControlPlaneEvents;
using ControlPlaneEvents.Models;
using ControlPlaneEvents.Publisher;
using FleetToolsClient;
using FleetToolsClient.Models;
using KorePraetor.Module.Models;
using Microsoft.Extensions.Logging;

namespace KorePraetor.Module.Services;

/// <summary>
/// KorePraetor service — Human Authority Boundary and Duress Governance.
/// All state changes are fail-closed, LICK-signed, and emitted to the control plane.
/// </summary>
public sealed class PraetorService : IPraetorService
{
    private readonly IMessageBus _bus;
    private readonly IControlPlaneEventPublisher _cpEvents;
    private readonly IFleetToolsClient _fleet;
    private readonly ILogger<PraetorService> _logger;

    // In-memory state (in production: backed by distributed cache / Sentinel store).
    private DuressState _currentState = DuressState.NORMAL;
    private DateTimeOffset? _lastTransitionAt;
    private string? _lastActor;
    private string? _lastCorrelationId;
    private bool _sentinelHaltActive;
    private readonly object _stateLock = new();

    public PraetorService(
        IMessageBus bus,
        IControlPlaneEventPublisher cpEvents,
        IFleetToolsClient fleet,
        ILogger<PraetorService> logger)
    {
        _bus = bus;
        _cpEvents = cpEvents;
        _fleet = fleet;
        _logger = logger;
    }

    public async Task<AuthorityEnvelope> ValidateAuthorityEnvelopeAsync(
        AuthorityEnvelope envelope, CancellationToken ct = default)
    {
        _logger.LogInformation(
            "Praetor: validating authority envelope envelopeId={EnvelopeId} actor={Actor} correlationId={CorrelationId}",
            envelope.EnvelopeId, envelope.Actor, envelope.CorrelationId);

        // Fail closed: envelope must not be expired.
        if (DateTimeOffset.UtcNow > envelope.ExpiresAt)
        {
            await PublishAndRaiseAsync(
                ControlPlaneEventTypes.AuthorityEnvelopeRejected,
                envelope.CorrelationId, "EXPIRED", envelope, ct);
            throw new InvalidOperationException(
                $"Authority envelope {envelope.EnvelopeId} has expired at {envelope.ExpiresAt:O}.");
        }

        // Fail closed: LICK signature must be present.
        if (string.IsNullOrWhiteSpace(envelope.LickSignatureB64))
        {
            await PublishAndRaiseAsync(
                ControlPlaneEventTypes.AuthorityEnvelopeRejected,
                envelope.CorrelationId, "UNSIGNED", envelope, ct);
            throw new InvalidOperationException(
                $"Authority envelope {envelope.EnvelopeId} has no LICK signature.");
        }

        // Fail closed: at least one evidence reference required.
        if (envelope.EvidenceRefs.Count == 0)
        {
            await PublishAndRaiseAsync(
                ControlPlaneEventTypes.AuthorityEnvelopeRejected,
                envelope.CorrelationId, "NO_EVIDENCE", envelope, ct);
            throw new InvalidOperationException(
                $"Authority envelope {envelope.EnvelopeId} has no evidence references.");
        }

        // Emit validated event.
        await _cpEvents.PublishAsync(
            ControlPlaneEventTypes.AuthorityEnvelopeValidated,
            envelope.CorrelationId,
            "KorePraetor",
            "INFO",
            new { envelope.EnvelopeId, envelope.Actor },
            envelope.EvidenceRefs,
            ct).ConfigureAwait(false);

        return envelope with { IsValidated = true };
    }

    public async Task<PraetorStatus> SignalDuressAsync(DuressSignalRequest request, CancellationToken ct = default)
    {
        _logger.LogWarning(
            "Praetor: duress signal received targetState={TargetState} actor={Actor} correlationId={CorrelationId}",
            request.TargetState, request.Actor, request.CorrelationId);

        // Validate the authority envelope first — fail closed.
        await ValidateAuthorityEnvelopeAsync(request.AuthorityEnvelope, ct).ConfigureAwait(false);

        DuressState previousState;
        lock (_stateLock)
        {
            previousState = _currentState;

            // Fail closed: transition must be permitted by state machine.
            if (!DuressStateTransitions.CanTransition(_currentState, request.TargetState))
            {
                var msg = $"Praetor: invalid duress transition {_currentState} → {request.TargetState}.";
                _logger.LogError("{Message}", msg);
                throw new InvalidOperationException(msg);
            }

            _currentState = request.TargetState;
            _lastTransitionAt = DateTimeOffset.UtcNow;
            _lastActor = request.Actor;
            _lastCorrelationId = request.CorrelationId;
            _sentinelHaltActive = request.TargetState is DuressState.SEIZED or DuressState.INCAPACITATED;
        }

        // Emit control-plane event for every duress transition.
        await _cpEvents.PublishAsync(
            ControlPlaneEventTypes.DuressSignalReceived,
            request.CorrelationId,
            "KorePraetor",
            request.TargetState is DuressState.SEIZED or DuressState.INCAPACITATED ? "CRITICAL" : "HIGH",
            new { From = previousState, To = request.TargetState, request.Actor, request.Reason },
            request.AuthorityEnvelope.EvidenceRefs,
            ct).ConfigureAwait(false);

        // If entering a halt-level state, emit HALT_ISSUED.
        if (request.TargetState is DuressState.SEIZED or DuressState.INCAPACITATED)
        {
            await _cpEvents.PublishAsync(
                ControlPlaneEventTypes.HaltIssued,
                request.CorrelationId,
                "KorePraetor",
                "CRITICAL",
                new { Reason = $"Praetor duress: {request.TargetState}", request.Actor },
                request.AuthorityEnvelope.EvidenceRefs,
                ct).ConfigureAwait(false);

            // Route escalation to infrastructure agent via Fleet Tools.
            try
            {
                var agent = await _fleet.SelectAgentForTopicAsync(FleetAgentTopics.InfrastructureAgent, ct)
                    .ConfigureAwait(false);
                if (agent is not null)
                {
                    await _fleet.RouteTaskAsync(new RouteTaskRequest
                    {
                        AgentId = agent.AgentId,
                        SenderAgentId = "korenet-praetor",
                        CorrelationId = request.CorrelationId,
                        TaskType = "PRAETOR_HALT",
                        Payload = new { State = request.TargetState, request.Actor }
                    }, ct).ConfigureAwait(false);
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Praetor: fleet escalation failed for correlationId={CorrelationId}",
                    request.CorrelationId);
                // Do not re-throw — the state change is already committed.
            }
        }

        return await GetStatusAsync(ct).ConfigureAwait(false);
    }

    public Task<PraetorStatus> GetStatusAsync(CancellationToken ct = default)
    {
        DuressState state;
        DateTimeOffset? lastAt;
        string? lastActor;
        string? correlationId;
        bool haltActive;

        lock (_stateLock)
        {
            state = _currentState;
            lastAt = _lastTransitionAt;
            lastActor = _lastActor;
            correlationId = _lastCorrelationId;
            haltActive = _sentinelHaltActive;
        }

        return Task.FromResult(new PraetorStatus
        {
            CurrentState = state,
            LastTransitionAt = lastAt,
            LastActor = lastActor,
            AllowedTransitions = DuressStateTransitions.AllowedTransitionsFrom(state).ToList(),
            SentinelHaltActive = haltActive,
            CorrelationId = correlationId
        });
    }

    private async Task PublishAndRaiseAsync(
        string eventType, string correlationId, string reason,
        AuthorityEnvelope envelope, CancellationToken ct)
    {
        await _fleet.PublishErrorAsync(new PublishErrorRequest
        {
            CorrelationId = correlationId,
            Severity = "HIGH",
            Topic = "korenet-infrastructure-errors",
            Source = "KorePraetor",
            AgentId = "korenet-praetor",
            SenderAgentId = "korenet-praetor",
            Error = new ErrorPayload
            {
                Code = eventType,
                Message = $"Authority envelope rejected: {reason}",
                Category = "compliance"
            },
            Context = new { envelope.EnvelopeId, Reason = reason }
        }, ct).ConfigureAwait(false);

        await _cpEvents.PublishAsync(
            eventType, correlationId, "KorePraetor", "HIGH",
            new { Reason = reason, envelope.EnvelopeId },
            ct: ct).ConfigureAwait(false);
    }
}

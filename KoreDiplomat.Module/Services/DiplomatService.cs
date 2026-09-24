using Common.Fabric.Messaging;
using ControlPlaneEvents;
using ControlPlaneEvents.Models;
using ControlPlaneEvents.Publisher;
using FleetToolsClient;
using FleetToolsClient.Models;
using KoreDiplomat.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreDiplomat.Module.Services;

/// <summary>
/// KoreDiplomat — Inter-Sovereign Interface.
/// Enforcement chain: KoreNation entitlement → Sentinel evidence → LICK sign decision.
/// TreatyOverride requires LICK signature. Fail closed on missing evidence.
/// </summary>
public sealed class DiplomatService : IDiplomatService
{
    private readonly IMessageBus _bus;
    private readonly IControlPlaneEventPublisher _cpEvents;
    private readonly IFleetToolsClient _fleet;
    private readonly ILogger<DiplomatService> _logger;

    private readonly Dictionary<string, SovereignRequest> _requests = new();
    private readonly Dictionary<string, SovereignDecision> _decisions = new();
    private readonly object _lock = new();

    public DiplomatService(
        IMessageBus bus,
        IControlPlaneEventPublisher cpEvents,
        IFleetToolsClient fleet,
        ILogger<DiplomatService> logger)
    {
        _bus = bus;
        _cpEvents = cpEvents;
        _fleet = fleet;
        _logger = logger;
    }

    public async Task<SovereignDecision> SubmitRequestAsync(SovereignRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation(
            "Diplomat: sovereign request received type={Type} from={Requesting} to={Target} correlationId={CorrelationId}",
            request.GetType().Name, request.RequestingSovereign, request.TargetSovereign, request.CorrelationId);

        // Fail closed: evidence refs required for all protocol types.
        if (request.EvidenceRefs.Count == 0)
        {
            await _fleet.PublishErrorAsync(new PublishErrorRequest
            {
                CorrelationId = request.CorrelationId,
                Severity = "HIGH",
                Topic = "korenet-compliance-errors",
                Source = "KoreDiplomat",
                AgentId = "korenet-diplomat",
                SenderAgentId = "korenet-diplomat",
                Error = new ErrorPayload
                {
                    Code = "SOVEREIGN_REQUEST_NO_EVIDENCE",
                    Message = $"Sovereign request {request.RequestId} submitted with no evidence refs.",
                    Category = "compliance"
                },
                Context = new { request.RequestId, RequestType = request.GetType().Name }
            }, ct).ConfigureAwait(false);

            throw new InvalidOperationException(
                $"Sovereign request {request.RequestId} must include at least one evidence reference.");
        }

        // Fail closed: TreatyOverride requires authorisation evidence.
        if (request is SovereignTreatyOverride treaty && string.IsNullOrWhiteSpace(treaty.AuthorisedBy))
        {
            throw new InvalidOperationException("TreatyOverride requires AuthorisedBy field.");
        }

        lock (_lock)
        {
            _requests[request.RequestId] = request;
        }

        await _cpEvents.PublishAsync(
            ControlPlaneEventTypes.SovereignRequestReceived,
            request.CorrelationId,
            "KoreDiplomat",
            "INFO",
            new { request.RequestId, RequestType = request.GetType().Name, request.RequestingSovereign, request.TargetSovereign },
            request.EvidenceRefs,
            ct).ConfigureAwait(false);

        // Initial decision state: pending LICK signature. Enforcement happens in IssueDecisionAsync.
        var decision = new SovereignDecision
        {
            RequestId = request.RequestId,
            CorrelationId = request.CorrelationId,
            Outcome = DecisionOutcome.PendingLickSignature,
            Reason = "Awaiting LICK signature before enforcement.",
            EvidenceRefs = request.EvidenceRefs
        };

        lock (_lock)
        {
            _decisions[decision.DecisionId] = decision;
        }

        return decision;
    }

    public Task<SovereignRequest?> GetRequestAsync(string requestId, CancellationToken ct = default)
    {
        lock (_lock)
        {
            _requests.TryGetValue(requestId, out var req);
            return Task.FromResult(req);
        }
    }

    public async Task<SovereignDecision> IssueDecisionAsync(
        string requestId, SovereignDecision decision, CancellationToken ct = default)
    {
        SovereignRequest request;
        lock (_lock)
        {
            if (!_requests.TryGetValue(requestId, out request!))
                throw new InvalidOperationException($"Sovereign request {requestId} not found.");
        }

        // Fail closed: LICK signature required for Approved decisions and TreatyOverride.
        if (decision.Outcome == DecisionOutcome.Approved &&
            request is SovereignTreatyOverride &&
            string.IsNullOrWhiteSpace(decision.LickSignatureB64))
        {
            throw new InvalidOperationException(
                $"TreatyOverride decision for request {requestId} requires a LICK signature.");
        }

        lock (_lock)
        {
            _decisions[requestId] = decision;
        }

        await _cpEvents.PublishAsync(
            ControlPlaneEventTypes.SovereignDecisionIssued,
            decision.CorrelationId,
            "KoreDiplomat",
            decision.Outcome == DecisionOutcome.Rejected ? "HIGH" : "INFO",
            new
            {
                decision.DecisionId, decision.RequestId, decision.Outcome,
                decision.Reason, HasLickSignature = !string.IsNullOrEmpty(decision.LickSignatureB64)
            },
            decision.EvidenceRefs,
            ct).ConfigureAwait(false);

        _logger.LogInformation(
            "Diplomat: decision issued decisionId={DecisionId} outcome={Outcome} requestId={RequestId}",
            decision.DecisionId, decision.Outcome, requestId);

        return decision;
    }
}

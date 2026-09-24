namespace KoreNet.Correspondent.Workers;

using KoreNet.Correspondent.Domain.Enums;
using KoreNet.Correspondent.Domain.Events;
using KoreNet.Correspondent.Domain.Interfaces;
using KoreNet.Correspondent.Domain.Models;
using KoreNet.Correspondent.Infrastructure.Services;

public sealed class ExecutionGateWorker
{
    private readonly ICorrespondentRepository _repo;
    private readonly IEventPublisher _publisher;
    private readonly ExecutionGateService _gateService;

    public ExecutionGateWorker(ICorrespondentRepository repo, IEventPublisher publisher, ExecutionGateService gateService)
    {
        _repo = repo;
        _publisher = publisher;
        _gateService = gateService;
    }

    public async Task ProcessAsync(ExecutionRequest request, VisibilityState visibility, bool amlPassing, bool sanctionsPassing, bool regulatoryLock, CancellationToken ct = default)
    {
        var corridorScore = await _repo.GetLatestCorridorScoreAsync(request.CorridorId, ct);
        var connectorCert = await _repo.GetLatestCertificationAsync(request.ConnectorId, ct);
        var rollup = await _repo.GetLatestRollupAsync(request.CorridorId, ct);

        var cScore = corridorScore?.TotalScore ?? 0;
        var connScore = (double)(connectorCert?.TotalScore ?? 0);
        var rSla = rollup?.AvgSlaPerformance ?? 0;

        var state = _gateService.Evaluate(
            request.ConnectorId,
            visibility,
            cScore,
            connScore,
            rSla,
            amlPassing,
            sanctionsPassing,
            regulatoryLock);

        await _repo.SaveExecutionStateAsync(state, ct);

        var decision = new ExecutionDecision
        {
            ExecutionRequestId = request.Id,
            Approved = state.ExecutionEnabled,
            Reason = state.ExecutionEnabled ? "ALL_CHECKS_PASSED" : state.DenialReason,
            CorridorScore = cScore,
            ConnectorScore = connScore,
            RollingSla = rSla,
            VisibilityState = visibility.ToString()
        };

        await _repo.SaveExecutionDecisionAsync(decision, ct);

        await _publisher.PublishAsync(new KoreNetEvent
        {
            EventType = EventTypes.ExecutionDecision,
            Subject = EventTypes.ExecutionDecision,
            Payload = new { decision.ExecutionRequestId, decision.Approved, decision.Reason, decision.DecidedUtc }
        }, ct);

        await _publisher.PublishAsync(new KoreNetEvent
        {
            EventType = EventTypes.ConnectorExecutionGateUpdated,
            Subject = EventTypes.ConnectorExecutionGateUpdated,
            Payload = new { state.ConnectorId, state.ExecutionEnabled, state.CurrentVisibility, state.UpdatedUtc }
        }, ct);
    }
}

namespace KoreNet.Correspondent.Workers;

using KoreNet.Correspondent.Domain.Events;
using KoreNet.Correspondent.Domain.Interfaces;
using KoreNet.Correspondent.Domain.Models;

public sealed class SentinelWorker
{
    private readonly ICorrespondentRepository _repo;
    private readonly IEventPublisher _publisher;

    public SentinelWorker(ICorrespondentRepository repo, IEventPublisher publisher)
    {
        _repo = repo;
        _publisher = publisher;
    }

    public async Task OnBreachDetectedAsync(string connectorId, string reason, CancellationToken ct = default)
    {
        var current = await _repo.GetExecutionStateAsync(connectorId, ct);

        var disabled = new ConnectorExecutionState
        {
            ConnectorId = connectorId,
            ExecutionEnabled = false,
            CurrentVisibility = current?.CurrentVisibility ?? Domain.Enums.VisibilityState.NOT_VISIBLE,
            CorridorScore = current?.CorridorScore ?? 0,
            ConnectorScore = current?.ConnectorScore ?? 0,
            RollingSla = current?.RollingSla ?? 0,
            AmlPassing = current?.AmlPassing ?? false,
            SanctionsPassing = current?.SanctionsPassing ?? false,
            RegulatoryLock = true,
            DenialReason = $"SENTINEL_DISABLED:{reason}"
        };

        await _repo.SaveExecutionStateAsync(disabled, ct);

        await _publisher.PublishAsync(new KoreNetEvent
        {
            EventType = EventTypes.SentinelExecutionDisabled,
            Subject = EventTypes.SentinelExecutionDisabled,
            Payload = new { connectorId, reason, disabled.UpdatedUtc }
        }, ct);
    }

    public async Task OnDegradationDetectedAsync(string connectorId, string metric, double value, double threshold, CancellationToken ct = default)
    {
        var reason = $"DEGRADATION:{metric}={value}<{threshold}";
        await OnBreachDetectedAsync(connectorId, reason, ct);

        await _publisher.PublishAsync(new KoreNetEvent
        {
            EventType = EventTypes.SentinelEscalation,
            Subject = EventTypes.SentinelEscalation,
            Payload = new { connectorId, metric, value, threshold, EscalatedUtc = DateTimeOffset.UtcNow }
        }, ct);
    }
}

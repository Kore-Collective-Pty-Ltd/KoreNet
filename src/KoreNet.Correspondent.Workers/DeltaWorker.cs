namespace KoreNet.Correspondent.Workers;

using KoreNet.Correspondent.Domain.Events;
using KoreNet.Correspondent.Domain.Interfaces;
using KoreNet.Correspondent.Domain.Models;
using KoreNet.Correspondent.Infrastructure.Services;

public sealed class DeltaWorker
{
    private readonly ICorrespondentRepository _repo;
    private readonly IEventPublisher _publisher;

    public DeltaWorker(ICorrespondentRepository repo, IEventPublisher publisher)
    {
        _repo = repo;
        _publisher = publisher;
    }

    public async Task ProcessAsync(MirrorStatement statement, decimal internalBalanceEstimate, decimal breachThreshold, CancellationToken ct = default)
    {
        var delta = DeltaCalculationService.Calculate(
            statement.GliId,
            internalBalanceEstimate,
            statement.ClosingBalance,
            breachThreshold);

        await _repo.SaveDeltaAsync(delta, ct);

        await _publisher.PublishAsync(new KoreNetEvent
        {
            EventType = EventTypes.LedgerDeltaCalculated,
            Subject = EventTypes.LedgerDeltaCalculated,
            Payload = new { delta.GliId, delta.Delta, delta.Breached, delta.CalculatedUtc }
        }, ct);
    }
}

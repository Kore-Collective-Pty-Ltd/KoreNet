namespace KoreNet.Correspondent.Workers;

using KoreNet.Correspondent.Domain.Events;
using KoreNet.Correspondent.Domain.Interfaces;
using KoreNet.Correspondent.Domain.Models;
using KoreNet.Correspondent.Infrastructure.Services;

public sealed class AlieRoutingWorker
{
    private readonly ICorrespondentRepository _repo;
    private readonly IEventPublisher _publisher;
    private readonly AlieRoutingService _routingService;

    public AlieRoutingWorker(ICorrespondentRepository repo, IEventPublisher publisher, AlieRoutingService routingService)
    {
        _repo = repo;
        _publisher = publisher;
        _routingService = routingService;
    }

    public async Task ProcessAsync(AlieRouteRequest request, CancellationToken ct = default)
    {
        var corridors = await _repo.GetCorridorsAsync(request.SourceCountry, request.DestinationCountry, ct);
        var candidates = new List<(Guid CorridorId, double Score, double LatencyMs)>();

        foreach (var corridor in corridors)
        {
            var score = await _repo.GetLatestCorridorScoreAsync(corridor.Id, ct);
            if (score is not null)
            {
                candidates.Add((corridor.Id, score.TotalScore, score.LatencyMs));
            }
        }

        var result = _routingService.Route(request, candidates);
        await _repo.SaveRouteResultAsync(result, ct);

        if (result.Routed)
        {
            await _publisher.PublishAsync(new KoreNetEvent
            {
                EventType = EventTypes.AlieRouteSelected,
                Subject = EventTypes.AlieRouteSelected,
                Payload = new { result.RequestId, result.SelectedCorridorId, result.CorridorScore, result.ResolvedUtc }
            }, ct);
        }
        else
        {
            await _publisher.PublishAsync(new KoreNetEvent
            {
                EventType = EventTypes.SentinelEscalation,
                Subject = EventTypes.SentinelEscalation,
                Payload = new { result.RequestId, Reason = result.DenialReason, result.ResolvedUtc }
            }, ct);
        }
    }
}

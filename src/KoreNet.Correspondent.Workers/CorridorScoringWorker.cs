namespace KoreNet.Correspondent.Workers;

using KoreNet.Correspondent.Domain.Events;
using KoreNet.Correspondent.Domain.Interfaces;
using KoreNet.Correspondent.Domain.Models;
using KoreNet.Correspondent.Infrastructure.Services;

public sealed class CorridorScoringWorker
{
    private readonly ICorrespondentRepository _repo;
    private readonly IEventPublisher _publisher;

    public CorridorScoringWorker(ICorrespondentRepository repo, IEventPublisher publisher)
    {
        _repo = repo;
        _publisher = publisher;
    }

    public async Task ProcessAsync(CorridorScoreInputs inputs, CancellationToken ct = default)
    {
        var rollup = await _repo.GetLatestRollupAsync(inputs.CorridorId, ct);
        CorridorScoreInputs effectiveInputs;
        if (rollup is not null && rollup.SampleCount > 0)
        {
            effectiveInputs = new CorridorScoreInputs
            {
                CorridorId = inputs.CorridorId,
                SlaPerformance = rollup.AvgSlaPerformance,
                RejectionRate = rollup.AvgRejectionRate,
                LatencyMs = rollup.AvgLatencyMs,
                RegulatoryVolatility = rollup.AvgRegulatoryVolatility
            };
        }
        else
        {
            effectiveInputs = inputs;
        }

        var result = CorridorScoringService.Score(effectiveInputs);
        await _repo.SaveCorridorScoreAsync(result, ct);

        await _publisher.PublishAsync(new KoreNetEvent
        {
            EventType = EventTypes.CorridorScored,
            Subject = EventTypes.CorridorScored,
            Payload = new { result.CorridorId, result.TotalScore, result.ScoredUtc }
        }, ct);
    }
}

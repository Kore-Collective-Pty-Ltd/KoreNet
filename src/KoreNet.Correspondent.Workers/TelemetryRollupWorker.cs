namespace KoreNet.Correspondent.Workers;

using KoreNet.Correspondent.Domain.Events;
using KoreNet.Correspondent.Domain.Interfaces;
using KoreNet.Correspondent.Domain.Models;
using KoreNet.Correspondent.Infrastructure.Services;

public sealed class TelemetryRollupWorker
{
    private readonly ICorrespondentRepository _repo;
    private readonly IEventPublisher _publisher;
    private readonly int _rollingWindowHours;

    public TelemetryRollupWorker(ICorrespondentRepository repo, IEventPublisher publisher, int rollingWindowHours = 24)
    {
        _repo = repo;
        _publisher = publisher;
        _rollingWindowHours = rollingWindowHours;
    }

    public async Task ProcessAsync(CorridorTelemetry telemetry, CancellationToken ct = default)
    {
        await _repo.SaveTelemetryAsync(telemetry, ct);

        var windowEnd = DateTimeOffset.UtcNow;
        var windowStart = windowEnd.AddHours(-_rollingWindowHours);
        var telemetries = await _repo.GetTelemetryWindowAsync(telemetry.CorridorId, windowStart, windowEnd, ct);

        var rollup = TelemetryRollupService.Aggregate(telemetry.CorridorId, telemetries, _rollingWindowHours);
        await _repo.SaveRollupAsync(rollup, ct);

        await _publisher.PublishAsync(new KoreNetEvent
        {
            EventType = EventTypes.CorridorTelemetryRolled,
            Subject = EventTypes.CorridorTelemetryRolled,
            Payload = new { rollup.CorridorId, rollup.AvgSlaPerformance, rollup.SampleCount, rollup.RolledUtc }
        }, ct);
    }
}

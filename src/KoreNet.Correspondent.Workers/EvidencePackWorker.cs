namespace KoreNet.Correspondent.Workers;

using KoreNet.Correspondent.Domain.Events;
using KoreNet.Correspondent.Domain.Interfaces;
using KoreNet.Correspondent.Infrastructure.Services;

public sealed class EvidencePackWorker
{
    private readonly IEventPublisher _publisher;
    private readonly EvidencePackService _evidenceService;

    public EvidencePackWorker(IEventPublisher publisher, EvidencePackService evidenceService)
    {
        _publisher = publisher;
        _evidenceService = evidenceService;
    }

    public async Task ProcessAsync(Guid requestId, string gliId, CancellationToken ct = default)
    {
        var pack = await _evidenceService.GenerateAsync(requestId, gliId, ct);

        await _publisher.PublishAsync(new KoreNetEvent
        {
            EventType = EventTypes.EvidencePackGenerated,
            Subject = EventTypes.EvidencePackGenerated,
            Payload = new { pack.RequestId, pack.FilePath, pack.TransactionCount, pack.GeneratedUtc }
        }, ct);
    }
}

namespace KoreNet.Correspondent.Workers;

using KoreNet.Correspondent.Domain.Events;
using KoreNet.Correspondent.Domain.Interfaces;
using KoreNet.Correspondent.Domain.Models;
using KoreNet.Correspondent.Infrastructure.Services;

public sealed class ConnectorCertificationWorker
{
    private readonly ICorrespondentRepository _repo;
    private readonly IEventPublisher _publisher;

    public ConnectorCertificationWorker(ICorrespondentRepository repo, IEventPublisher publisher)
    {
        _repo = repo;
        _publisher = publisher;
    }

    public async Task ProcessAsync(ConnectorEvaluationInput input, CancellationToken ct = default)
    {
        var cert = ConnectorCertificationService.Evaluate(input);
        await _repo.SaveCertificationAsync(cert, ct);

        await _publisher.PublishAsync(new KoreNetEvent
        {
            EventType = EventTypes.ConnectorEvaluated,
            Subject = EventTypes.ConnectorEvaluated,
            Payload = new { cert.ConnectorId, cert.TotalScore, Status = cert.Status.ToString(), cert.EvaluatedUtc }
        }, ct);
    }
}

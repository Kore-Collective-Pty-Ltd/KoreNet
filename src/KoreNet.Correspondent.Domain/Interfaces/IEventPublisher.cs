namespace KoreNet.Correspondent.Domain.Interfaces;

using KoreNet.Correspondent.Domain.Events;

public interface IEventPublisher
{
    Task PublishAsync(KoreNetEvent evt, CancellationToken ct = default);
}

namespace KoreNet.Common.Eventing;

public interface IEventPublisher
{
    /// <summary>Publish an arbitrary event envelope to the correct topic.</summary>
    Task PublishAsync(EventEnvelope envelope, string topicName, CancellationToken ct = default);

    /// <summary>Publish a structured error to the matching error topic and route to Teams.</summary>
    Task PublishErrorAsync(ErrorEvent error, string topicName, CancellationToken ct = default);
}

using Microsoft.Extensions.Diagnostics.HealthChecks;
using Microsoft.Extensions.Logging;

namespace KoreNet.Sentinel.Worker.Services;

public sealed class ReceiverReadinessCheck(ILogger<ReceiverReadinessCheck> logger) : IHealthCheck
{
    private sealed record Receiver(
        Func<bool> IsRunning,
        Func<CancellationToken, Task> Peek,
        Func<object, CancellationToken, Task> PublishError);

    private Receiver? _receiver;

    public void Attach(Func<bool> isRunning, Func<CancellationToken, Task> peek,
        Func<object, CancellationToken, Task> publishError)
    {
        ArgumentNullException.ThrowIfNull(isRunning);
        ArgumentNullException.ThrowIfNull(peek);
        ArgumentNullException.ThrowIfNull(publishError);
        Volatile.Write(ref _receiver, new Receiver(isRunning, peek, publishError));
    }

    public void Detach() => Volatile.Write(ref _receiver, null);

    public async Task<HealthCheckResult> CheckHealthAsync(
        HealthCheckContext context, CancellationToken cancellationToken = default)
    {
        var receiver = Volatile.Read(ref _receiver);
        if (receiver is null || !receiver.IsRunning())
            return HealthCheckResult.Unhealthy("RECEIVER_NOT_RUNNING");

        string? failure = null;
        using var timeout = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken);
        timeout.CancelAfter(TimeSpan.FromSeconds(3));
        try
        {
            await receiver.Peek(timeout.Token).WaitAsync(timeout.Token);
        }
        catch (Exception)
        {
            failure = "RECEIVER_DEPENDENCY_UNAVAILABLE";
        }

        if (failure is not null)
        {
            var correlationId = Guid.NewGuid().ToString();
            var evidence = new
            {
                correlationId, causationId = correlationId, timestampUtc = DateTimeOffset.UtcNow,
                source = "sentinel-worker-readiness", severity = "HIGH",
                eventType = "sentinel.worker.readiness.failed", code = failure,
            };
            logger.LogError("{ReadinessFailure}", System.Text.Json.JsonSerializer.Serialize(evidence));
            using var publicationTimeout = new CancellationTokenSource(TimeSpan.FromSeconds(3));
            await receiver.PublishError(evidence, publicationTimeout.Token).WaitAsync(publicationTimeout.Token);
            return HealthCheckResult.Unhealthy(failure);
        }

        return ReferenceEquals(receiver, Volatile.Read(ref _receiver)) && receiver.IsRunning()
            ? HealthCheckResult.Healthy("Receiver running; non-destructive dependency peek succeeded")
            : HealthCheckResult.Unhealthy("RECEIVER_NOT_RUNNING");
    }
}
using KoreNet.API.Messaging;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

/// <summary>
/// The emergency family publishes the nine platform circuit breakers plus the host failsafe and
/// emergency stop. These sinks previously reached only `korenet-infrastructure-errors`, so
/// Sentinel — which consumes `sentinel-events` — could not see a single one of them.
/// </summary>
public sealed class KrptEmergencySinkRoutingTests
{
    private sealed class Publisher : IEventPublisher
    {
        public List<string> Topics { get; } = [];
        public Func<string, Task>? OnPublish { get; init; }

        public Task PublishAsync(string topic, object payload,
            System.Collections.Generic.IReadOnlyDictionary<string, object> applicationProperties,
            CancellationToken ct = default) => PublishAsync(topic, payload, ct);
        public Task PublishAsync(string topic, object payload, CancellationToken ct = default)
        {
            ct.ThrowIfCancellationRequested();
            Topics.Add(topic);
            return OnPublish?.Invoke(topic) ?? Task.CompletedTask;
        }

        public Task<bool> HealthAsync(CancellationToken ct = default) => Task.FromResult(true);
    }

    private const string Sentinel = "sentinel-events";
    private const string Errors = "korenet-infrastructure-errors";

    private static KrptEmergencyAudit Emergency(string eventType) => new(
        eventType, "corr-1", "cause-1", KrptEmergencyGlobalPauseHandler.Id, "tenant-1",
        "actor-1", "PAUSE-1", DateTimeOffset.UnixEpoch, "EMERGENCY_PAUSE_OBSERVED");

    private static KrptSystemEmergencyStopAudit Stop(string eventType) => new(
        eventType, "corr-1", "cause-1", KrptSystemEmergencyStopHandler.Id, "tenant-1",
        "STOP-1", DateTimeOffset.UnixEpoch, "EMERGENCY_STOP_OBSERVED");

    private static KrptSystemFailsafeAudit Failsafe(string eventType) => new(
        eventType, "corr-1", "cause-1", KrptSystemFailsafeHandler.Id, "tenant-1",
        "FAILSAFE-1", DateTimeOffset.UnixEpoch, "FAILSAFE_ENGAGEMENT_OBSERVED");

    public static TheoryData<string> BothOutcomes() =>
        new() { "krpt.emergency.global_pause.completed", "krpt.emergency.global_pause.refused" };

    /// <summary>
    /// Refusals reach Sentinel too. An emergency pause reported with no attributable actor is
    /// precisely the anomaly Sentinel exists to catch, so routing it only to the ops error topic
    /// would rebuild the blind spot for the cases that matter most.
    /// </summary>
    [Theory]
    [MemberData(nameof(BothOutcomes))]
    public async Task An_emergency_pause_reaches_sentinel_and_the_error_topic(string eventType)
    {
        var publisher = new Publisher();

        await new KrptEmergencyAuditSink(publisher).PublishAsync(Emergency(eventType), default);

        Assert.Contains(Sentinel, publisher.Topics);
        Assert.Contains(Errors, publisher.Topics);
    }

    [Theory]
    [InlineData("krpt.system.emergency_stop.completed")]
    [InlineData("krpt.system.emergency_stop.refused")]
    public async Task An_emergency_stop_reaches_sentinel_and_the_error_topic(string eventType)
    {
        var publisher = new Publisher();

        await new KrptSystemEmergencyStopAuditSink(publisher).PublishAsync(Stop(eventType), default);

        Assert.Contains(Sentinel, publisher.Topics);
        Assert.Contains(Errors, publisher.Topics);
    }

    [Theory]
    [InlineData("krpt.system.failsafe.completed")]
    [InlineData("krpt.system.failsafe.refused")]
    public async Task A_failsafe_reaches_sentinel_and_the_error_topic(string eventType)
    {
        var publisher = new Publisher();

        await new KrptSystemFailsafeAuditSink(publisher).PublishAsync(Failsafe(eventType), default);

        Assert.Contains(Sentinel, publisher.Topics);
        Assert.Contains(Errors, publisher.Topics);
    }

    /// <summary>
    /// A partial delivery is not a delivery. If the ops topic accepts the event but Sentinel does
    /// not, the caller must hear about it rather than infer from a silent return that both saw it.
    /// </summary>
    [Fact]
    public async Task A_failure_on_either_topic_is_surfaced_rather_than_partially_swallowed()
    {
        foreach (var failing in new[] { Sentinel, Errors })
        {
            var publisher = new Publisher
            {
                OnPublish = topic => topic == failing
                    ? throw new InvalidOperationException("bus down")
                    : Task.CompletedTask,
            };

            await Assert.ThrowsAsync<InvalidOperationException>(() =>
                new KrptEmergencyAuditSink(publisher)
                    .PublishAsync(Emergency("krpt.emergency.global_pause.completed"), default));
        }
    }

    [Fact]
    public async Task Caller_cancellation_is_surfaced_as_cancellation()
    {
        using var cancelled = new CancellationTokenSource();
        await cancelled.CancelAsync();

        await Assert.ThrowsAnyAsync<OperationCanceledException>(() =>
            new KrptEmergencyAuditSink(new Publisher())
                .PublishAsync(Emergency("krpt.emergency.global_pause.completed"), cancelled.Token));
    }
}

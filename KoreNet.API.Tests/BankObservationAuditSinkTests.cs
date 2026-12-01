using System.Reflection;
using System.Text.Json;
using KoreNet.API.Messaging;
using KoreReconcile.Services.Connectors;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using MSTeamsNotification.Module.Services;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class BankObservationAuditSinkTests
{
    [Fact]
    public async Task NormalRoutingPublishesStartedAndRetrievedOnlyToSentinel()
    {
        foreach (var lifecycle in new[] { BankObservationLifecycle.Started, BankObservationLifecycle.Retrieved })
        {
            var harness = new Harness();
            var audit = Audit(lifecycle);
            await harness.Sink.WriteAsync(audit, CancellationToken.None);
            var publication = Assert.Single(harness.Publisher.Publications);
            Assert.Equal("sentinel-events", publication.Topic);
            Assert.Equal(audit.EventType, publication.Payload.GetProperty("eventType").GetString());
            Assert.False(publication.Payload.GetProperty("loggingFailed").GetBoolean());
            Assert.True(publication.Token.CanBeCanceled);
            Assert.Empty(harness.Teams.Alerts);
            Assert.Single(harness.Logger.Messages);
        }
    }

    [Fact]
    public async Task FailureTopicAndTeamsAreMandatoryForRejectedCancelledAndLoggingFailed()
    {
        foreach (var audit in new[]
        {
            Audit(BankObservationLifecycle.Rejected),
            Audit(BankObservationLifecycle.Cancelled),
            Audit(BankObservationLifecycle.Started) with { LoggingFailed = true },
        })
        {
            var harness = new Harness();
            if (audit.LoggingFailed)
                AssertSanitized(await Assert.ThrowsAsync<InvalidOperationException>(() =>
                    harness.Sink.WriteAsync(audit, CancellationToken.None)));
            else
                await harness.Sink.WriteAsync(audit, CancellationToken.None);
            Assert.All(harness.Publisher.Publications, publication => Assert.Equal("korenet-infrastructure-errors", publication.Topic));
            Assert.Equal("HIGH", harness.Publisher.Publications[0].Payload.GetProperty("severity").GetString());
            var alert = Assert.Single(harness.Teams.Alerts);
            Assert.Equal("test-channel", alert.ChannelId);
            Assert.Equal("BANK_OBSERVATION", alert.AlertType);
        }
    }

    [Fact]
    public async Task TeamsConfigIsMandatoryEvenForRoutineEvents()
    {
        foreach (var channel in new string?[] { null, "", " " })
        {
            var harness = new Harness(channel);
            AssertSanitized(await Assert.ThrowsAsync<InvalidOperationException>(() =>
                harness.Sink.WriteAsync(Audit(), CancellationToken.None)));
            var publication = Assert.Single(harness.Publisher.Publications);
            Assert.Equal("korenet-infrastructure-errors", publication.Topic);
            Assert.Equal("TEAMS_CHANNEL_UNCONFIGURED", publication.Payload.GetProperty("failure").GetString());
            AssertPublicationFailed(harness);
            Assert.Empty(harness.Teams.Alerts);
        }
    }

    [Fact]
    public async Task LoggerFailureStillAttemptsBusAndTeamsAndFailsClosed()
    {
        var harness = new Harness();
        harness.Logger.Fail = true;
        AssertSanitized(await Assert.ThrowsAsync<InvalidOperationException>(() =>
            harness.Sink.WriteAsync(Audit(), CancellationToken.None)));
        Assert.Equal(2, harness.Publisher.Publications.Count);
        Assert.All(harness.Publisher.Publications, publication =>
        {
            Assert.Equal("korenet-infrastructure-errors", publication.Topic);
            Assert.True(publication.Payload.GetProperty("loggingFailed").GetBoolean());
        });
        Assert.Single(harness.Teams.Alerts);
        AssertPublicationFailed(harness);
    }

    [Fact]
    public async Task BusFailureStillAttemptsTeamsAndPublicationFailedBeforeThrowing()
    {
        foreach (var error in new Exception[] { new InvalidOperationException("provider-secret"), new OperationCanceledException("provider-secret") })
        {
            var harness = new Harness();
            harness.Publisher.Handler = _ => Task.FromException(error);
            AssertSanitized(await Assert.ThrowsAsync<InvalidOperationException>(() =>
                harness.Sink.WriteAsync(Audit(), CancellationToken.None)));
            Assert.Equal(2, harness.Publisher.Publications.Count);
            Assert.Single(harness.Teams.Alerts);
            AssertPublicationFailed(harness);
        }
    }

    [Fact]
    public async Task TeamsFalsePublishesFailureAndDoesNotReportSuccess()
    {
        var harness = new Harness();
        harness.Teams.Handler = _ => Task.FromResult(false);
        AssertSanitized(await Assert.ThrowsAsync<InvalidOperationException>(() =>
            harness.Sink.WriteAsync(Audit(BankObservationLifecycle.Rejected), CancellationToken.None)));
        Assert.Single(harness.Teams.Alerts);
        AssertPublicationFailed(harness);
        Assert.Equal("TEAMS_NOTIFICATION_FAILED", harness.Publisher.Publications[^1].Payload.GetProperty("failure").GetString());
    }

    [Fact]
    public async Task TeamsExceptionIsSanitizedAndReported()
    {
        foreach (var error in new Exception[] { new InvalidOperationException("provider-secret"), new OperationCanceledException("provider-secret") })
        {
            var harness = new Harness();
            harness.Teams.Handler = _ => Task.FromException<bool>(error);
            AssertSanitized(await Assert.ThrowsAsync<InvalidOperationException>(() =>
                harness.Sink.WriteAsync(Audit(BankObservationLifecycle.Rejected), CancellationToken.None)));
            Assert.Single(harness.Teams.Alerts);
            AssertPublicationFailed(harness);
        }
    }

    [Fact]
    public async Task ExpiredInitialBusDeadlineUsesFreshFailureTokenAndStillAttemptsTeams()
    {
        var harness = new Harness();
        var initialPending = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
        var initialToken = CancellationToken.None;
        var fallbackToken = CancellationToken.None;
        var fallbackTokenCancelled = true;
        harness.Publisher.Handler = token =>
        {
            if (harness.Publisher.Publications.Count == 1)
            {
                initialToken = token;
                return initialPending.Task;
            }
            fallbackToken = token;
            fallbackTokenCancelled = token.IsCancellationRequested;
            return Task.CompletedTask;
        };
        try
        {
            var error = await Assert.ThrowsAsync<InvalidOperationException>(() =>
                harness.Sink.WriteAsync(Audit(), CancellationToken.None).WaitAsync(TimeSpan.FromSeconds(7)));
            AssertSanitized(error);
            Assert.Equal("Bank observation audit deadline exceeded.", error.Message);
            Assert.True(initialToken.IsCancellationRequested);
            Assert.True(fallbackToken.CanBeCanceled);
            Assert.NotEqual(initialToken, fallbackToken);
            Assert.False(fallbackTokenCancelled);
            Assert.Equal(2, harness.Publisher.Publications.Count);
            AssertPublicationFailed(harness);
            Assert.Equal("AUDIT_DEADLINE_EXCEEDED", harness.Publisher.Publications[^1].Payload.GetProperty("failure").GetString());
            Assert.Single(harness.Teams.Alerts);
        }
        finally
        {
            initialPending.TrySetResult(true);
        }
    }

    [Fact]
    public async Task CancellationAndDeadlineBoundUncooperativeBusAndTeams()
    {
        using var alreadyCancelled = new CancellationTokenSource();
        alreadyCancelled.Cancel();
        var untouched = new Harness();
        AssertSanitized(await Assert.ThrowsAsync<OperationCanceledException>(() =>
            untouched.Sink.WriteAsync(Audit(), alreadyCancelled.Token)));
        Assert.Empty(untouched.Publisher.Publications);
        Assert.Empty(untouched.Teams.Alerts);

        foreach (var blockTeams in new[] { false, true })
        {
            foreach (var cancelCaller in new[] { true, false })
            {
                var harness = new Harness();
                using var caller = new CancellationTokenSource();
                var entered = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
                var pending = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
                var fallbackTokenCancelled = true;
                harness.Publisher.Handler = token =>
                {
                    if (harness.Publisher.Publications.Count > 1)
                        fallbackTokenCancelled = token.IsCancellationRequested;
                    if (blockTeams) return Task.CompletedTask;
                    entered.TrySetResult(true);
                    return pending.Task;
                };
                if (blockTeams)
                    harness.Teams.Handler = _ => { entered.TrySetResult(true); return pending.Task; };
                var work = harness.Sink.WriteAsync(Audit(BankObservationLifecycle.Rejected), caller.Token);
                try
                {
                    await entered.Task.WaitAsync(TimeSpan.FromSeconds(2));
                    if (cancelCaller)
                    {
                        caller.Cancel();
                        var error = await Assert.ThrowsAsync<OperationCanceledException>(() => work.WaitAsync(TimeSpan.FromSeconds(7)));
                        AssertSanitized(error);
                        Assert.Equal(caller.Token, error.CancellationToken);
                    }
                    else
                    {
                        var error = await Assert.ThrowsAsync<InvalidOperationException>(() => work.WaitAsync(TimeSpan.FromSeconds(12)));
                        AssertSanitized(error);
                        Assert.Equal("Bank observation audit deadline exceeded.", error.Message);
                    }
                    AssertPublicationFailed(harness);
                    Assert.False(fallbackTokenCancelled);
                    Assert.True(harness.Publisher.Publications[^1].Token.CanBeCanceled);
                    Assert.NotEqual(harness.Publisher.Publications[0].Token, harness.Publisher.Publications[^1].Token);
                    Assert.Equal(!blockTeams, harness.Publisher.Publications[^1].Token.IsCancellationRequested);
                    Assert.Equal(2, harness.Publisher.Publications.Count);
                    Assert.Single(harness.Teams.Alerts);
                }
                finally
                {
                    pending.TrySetResult(true);
                }
            }
        }
    }

    [Fact]
    public async Task RedactionWhitelistsPayloadAndExcludesContextAndProviderSecrets()
    {
        var harness = new Harness();
        harness.Teams.Handler = _ => throw new InvalidOperationException("provider-secret tenant-sensitive bank-sensitive");
        AssertSanitized(await Assert.ThrowsAsync<InvalidOperationException>(() =>
            harness.Sink.WriteAsync(Audit(BankObservationLifecycle.Rejected), CancellationToken.None)));
        var expected = new[] { "eventType", "correlationId", "causationId", "timestampUtc", "source", "severity", "operation", "failure", "loggingFailed" };
        Assert.All(harness.Publisher.Publications, publication =>
            Assert.Equal(expected.OrderBy(name => name), publication.Payload.EnumerateObject().Select(property => property.Name).OrderBy(name => name)));
        var output = JsonSerializer.Serialize(harness.Publisher.Publications.Select(publication => publication.Payload)) +
            JsonSerializer.Serialize(harness.Teams.Alerts) + string.Join(" ", harness.Logger.Messages);
        foreach (var forbidden in new[] { "tenant-sensitive", "entity-sensitive", "bank-sensitive", "provider-secret", "triggerId", "UETR", "amount", "evidence" })
            Assert.DoesNotContain(forbidden, output, StringComparison.OrdinalIgnoreCase);
    }

    [Fact]
    public async Task CorrelationAndCausationArePreservedAcrossAllDeliveryPaths()
    {
        var harness = new Harness();
        var audit = Audit(BankObservationLifecycle.Rejected);
        harness.Teams.Handler = _ => Task.FromResult(false);
        await Assert.ThrowsAsync<InvalidOperationException>(() => harness.Sink.WriteAsync(audit, CancellationToken.None));
        Assert.All(harness.Publisher.Publications, publication =>
        {
            Assert.Equal(audit.Context.CorrelationId, publication.Payload.GetProperty("correlationId").GetString());
            Assert.Equal(audit.Context.CausationId, publication.Payload.GetProperty("causationId").GetString());
            Assert.Equal(audit.Source, publication.Payload.GetProperty("source").GetString());
            Assert.Equal("Ack", publication.Payload.GetProperty("operation").GetString());
        });
        Assert.Equal(audit.TimestampUtc, harness.Publisher.Publications[0].Payload.GetProperty("timestampUtc").GetDateTimeOffset());
        var alert = Assert.Single(harness.Teams.Alerts);
        Assert.Equal(audit.Context.CorrelationId, alert.AdditionalInfo!["correlationId"]);
        Assert.Equal(audit.Context.CausationId, alert.AdditionalInfo["causationId"]);
    }

    private static BankObservationAuditEvent Audit(BankObservationLifecycle lifecycle = BankObservationLifecycle.Started) =>
        new(new BankObservationContext("tenant-sensitive", "entity-sensitive", "correlation-test", "causation-test",
            "bank-sensitive", BankObservationOperation.Ack, DateTimeOffset.Parse("2026-09-13T00:00:00Z")),
            lifecycle, DateTimeOffset.Parse("2026-09-13T00:00:01Z"),
            lifecycle == BankObservationLifecycle.Rejected ? BankObservationFailure.RetrievalFailed :
            lifecycle == BankObservationLifecycle.Cancelled ? BankObservationFailure.Cancelled : null);

    private static void AssertSanitized(Exception error)
    {
        Assert.Null(error.InnerException);
        Assert.DoesNotContain("provider-secret", error.ToString(), StringComparison.Ordinal);
    }

    private static void AssertPublicationFailed(Harness harness)
    {
        var publication = harness.Publisher.Publications[^1];
        Assert.Equal("korenet-infrastructure-errors", publication.Topic);
        Assert.Equal("bank.observation.publication.failed", publication.Payload.GetProperty("eventType").GetString());
    }

    private sealed class Harness
    {
        public RecordingPublisher Publisher { get; } = new();
        public RecordingLogger Logger { get; } = new();
        public TeamsProxy Teams { get; }
        public BankObservationAuditSink Sink { get; }

        public Harness(string? channel = "test-channel")
        {
            var service = DispatchProxy.Create<ITeamsNotificationService, TeamsProxy>();
            Teams = (TeamsProxy)service;
            var configuration = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["BankObservations:TeamsChannelId"] = channel,
            }).Build();
            Sink = new BankObservationAuditSink(Publisher, service, configuration, Logger);
        }
    }

    private sealed class RecordingPublisher : IEventPublisher
    {
        public List<(string Topic, JsonElement Payload, CancellationToken Token)> Publications { get; } = new();
        public Func<CancellationToken, Task> Handler { get; set; } = _ => Task.CompletedTask;

        public Task PublishAsync(string topic, object payload,
            System.Collections.Generic.IReadOnlyDictionary<string, object> applicationProperties,
            CancellationToken ct = default) => PublishAsync(topic, payload, ct);
        public Task PublishAsync(string topic, object payload, CancellationToken ct = default)
        {
            Publications.Add((topic, JsonSerializer.SerializeToElement(payload), ct));
            return Handler(ct);
        }

        public Task<bool> HealthAsync(CancellationToken ct = default) => Task.FromResult(true);
    }

    private sealed class RecordingLogger : ILogger<BankObservationAuditSink>
    {
        public List<string> Messages { get; } = new();
        public bool Fail { get; set; }
        public IDisposable? BeginScope<TState>(TState state) where TState : notnull => null;
        public bool IsEnabled(LogLevel logLevel) => true;

        public void Log<TState>(LogLevel logLevel, EventId eventId, TState state, Exception? exception,
            Func<TState, Exception?, string> formatter)
        {
            if (Fail) throw new InvalidOperationException("provider-secret");
            Messages.Add(formatter(state, exception));
        }
    }

    public class TeamsProxy : DispatchProxy
    {
        public List<TeamsAlert> Alerts { get; } = new();
        public Func<TeamsAlert, Task<bool>> Handler { get; set; } = _ => Task.FromResult(true);

        protected override object? Invoke(MethodInfo? targetMethod, object?[]? args)
        {
            if (targetMethod?.Name != nameof(ITeamsNotificationService.SendAlertAsync))
                throw new NotSupportedException();
            var alert = (TeamsAlert)args![0]!;
            Alerts.Add(alert);
            return Handler(alert);
        }
    }
}
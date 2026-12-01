using System.Text.Json;
using System.Text.Json.Nodes;
using System.Reflection;
using System.Security.Claims;
using KoreNet.API.Controllers;
using KoreNet.API.Messaging;
using KoreNet.Common.Krpt;
using KoreReconcile.Core.Validation;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Logging.Abstractions;
using MSTeamsNotification.Module.Services;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptUetrMatchedHandlerTests
{
    private const string Uetr = "123e4567-e89b-42d3-a456-426614174000";
    private static readonly DateTimeOffset Timestamp = new(2026, 9, 11, 0, 0, 0, TimeSpan.Zero);

    private sealed class Sink : IKrptUetrAuditSink
    {
        public List<KrptUetrAudit> Events { get; } = [];
        public List<KrptUetrAudit> Attempts { get; } = [];
        public int? FailOnCall { get; set; }
        public Action? OnPublish { get; set; }
        public Task? Pending { get; set; }
        public Task PublishAsync(KrptUetrAudit audit, CancellationToken ct)
        {
            ct.ThrowIfCancellationRequested();
            Attempts.Add(audit);
            if (Attempts.Count == FailOnCall) throw new IOException("Private audit delivery details");
            Events.Add(audit);
            OnPublish?.Invoke();
            return Events.Count == 1 ? Pending ?? Task.CompletedTask : Task.CompletedTask;
        }
    }

    private sealed class RecordingLogger : ILogger<KrptUetrMatchedHandler>
    {
        public List<string> Entries { get; } = [];
        public bool Throw { get; set; }
        public int? ThrowOnCall { get; set; }
        private int _calls;
        public IDisposable? BeginScope<TState>(TState state) where TState : notnull => null;
        public bool IsEnabled(LogLevel level) => true;
        public void Log<TState>(LogLevel level, EventId eventId, TState state, Exception? exception, Func<TState, Exception?, string> formatter)
        {
            if (Throw || ++_calls == ThrowOnCall) throw new InvalidOperationException("Private logger details");
            Entries.Add(formatter(state, exception));
        }
    }

    private static KrptUetrComparisonEvidence Evidence(string observed = Uetr) => new(
        new(Uetr, "source-record-1", "internal", "tenant-a", "transaction-1", Timestamp.AddMinutes(-1)),
        new(observed, "source-record-2", "statement", "tenant-a", "transaction-1", Timestamp.AddSeconds(-1)));

    private static KrptEnvelope Envelope() => KrptConformanceTests.EnvelopeFor(
        KrptConformanceTests.LoadRegistry().Get(KrptUetrMatchedHandler.Id), KrptExecutionMode.Validate) with
    {
        OrganizationId = "tenant-a", EntityId = "transaction-1", CreatedAt = Timestamp,
        EvidenceReferences = ["source-record-1", "source-record-2"], CausationId = "request-cause",
        AuditClassification = "FINANCIAL", DataClassification = "RESTRICTED",
    };

    [Fact]
    public async Task Canonical_dispatch_matches_supplied_identifiers_without_claiming_settlement()
    {
        var evidence = Evidence("  " + Uetr.ToUpperInvariant() + "  ");
        var sink = new Sink();
        var log = new RecordingLogger();
        var handler = new KrptUetrMatchedHandler(evidence, sink, log);
        var dispatcher = new KrptDispatcher(KrptConformanceTests.LoadRegistry(), [handler]);
        var envelope = Envelope();
        var result = await dispatcher.DispatchAsync(envelope);
        Assert.True(result.Executed);
        Assert.Equal(KrptRefusalReason.None, result.Refusal);
        using var detail = JsonDocument.Parse(result.Detail!);
        Assert.True(detail.RootElement.GetProperty("matched").GetBoolean());
        Assert.False(detail.RootElement.GetProperty("settlementVerified").GetBoolean());
        Assert.Equal("caller-supplied-unverified", detail.RootElement.GetProperty("provenance").GetString());
        Assert.Equal("  " + Uetr.ToUpperInvariant() + "  ", evidence.Observed.Value);
        Assert.Equal(2, sink.Events.Count);
        Assert.All(sink.Events, audit => Assert.Equal(envelope.CorrelationId, audit.CorrelationId));
        Assert.Equal("IDENTIFIERS_MATCH", sink.Events[^1].Status);
        Assert.DoesNotContain(Uetr, result.Detail!, StringComparison.OrdinalIgnoreCase);
        Assert.All(log.Entries, entry => Assert.DoesNotContain(Uetr, entry, StringComparison.OrdinalIgnoreCase));
        Assert.DoesNotContain("source-record", JsonSerializer.Serialize(sink.Events));
    }

    [Fact]
    public async Task Cancellation_after_start_emits_failure_without_claiming_match()
    {
        using var cancellation = new CancellationTokenSource();
        var sink = new Sink { OnPublish = cancellation.Cancel };
        var envelope = Envelope();
        var handler = new KrptUetrMatchedHandler(Evidence(), sink, NullLogger<KrptUetrMatchedHandler>.Instance);
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => handler.HandleAsync(envelope, cancellation.Token));
        Assert.Equal(new[] { "krpt.uetr.started", "krpt.uetr.failed" }, sink.Events.Select(audit => audit.EventType));
        Assert.Equal("CANCELLED", sink.Events[^1].Status);
        Assert.Equal(envelope.CorrelationId, sink.Events[^1].CorrelationId);
    }

    [Theory]
    [InlineData("123e4567-e89b-42d3-a456-426614174001", "ValueMismatch")]
    [InlineData("123e4567-e89b-42d3-a456-42661417400", "ObservedTruncated")]
    [InlineData("not-a-uuid", "ObservedInvalid")]
    public async Task Nonmatching_or_malformed_observations_never_report_matched(string observed, string mismatch)
    {
        var sink = new Sink();
        var log = new RecordingLogger();
        var result = await new KrptUetrMatchedHandler(Evidence(observed), sink, log).HandleAsync(Envelope());
        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.EvidenceMismatch, result.Refusal);
        Assert.Contains(mismatch, result.Detail!);
        Assert.Equal("krpt.uetr.failed", sink.Events[^1].EventType);
        Assert.All(log.Entries, entry => Assert.DoesNotContain(observed, entry));
    }

    [Theory]
    [InlineData("tenant")]
    [InlineData("entity")]
    [InlineData("duplicate")]
    [InlineData("future")]
    [InlineData("timezone")]
    [InlineData("source")]
    public async Task Inconsistent_or_incomplete_evidence_is_refused(string defect)
    {
        var evidence = Evidence();
        evidence = evidence with { Observed = defect switch
        {
            "tenant" => evidence.Observed with { OrganizationId = "tenant-b" },
            "entity" => evidence.Observed with { EntityId = "other-transaction" },
            "duplicate" => evidence.Observed with { EvidenceReference = evidence.Canonical.EvidenceReference },
            "future" => evidence.Observed with { ObservedAtUtc = Timestamp.AddMinutes(1) },
            "timezone" => evidence.Observed with { ObservedAtUtc = Timestamp.ToOffset(TimeSpan.FromHours(2)) },
            _ => evidence.Observed with { SourceSystem = "" },
        } };
        var sink = new Sink();
        var result = await new KrptUetrMatchedHandler(evidence, sink, new RecordingLogger()).HandleAsync(Envelope());
        Assert.False(result.Executed);
        Assert.Equal("INVALID_EVIDENCE", sink.Events[^1].Status);
    }

    [Theory]
    [InlineData(1)]
    [InlineData(2)]
    public async Task Audit_failure_never_returns_a_success(int failedCall)
    {
        var sink = new Sink { FailOnCall = failedCall };
        var failure = await Assert.ThrowsAsync<InvalidOperationException>(() => new KrptUetrMatchedHandler(Evidence(), sink, new RecordingLogger()).HandleAsync(Envelope()));
        Assert.DoesNotContain("Private", failure.ToString());
        Assert.Null(failure.InnerException);
    }

    [Theory]
    [InlineData(false, 1)]
    [InlineData(true, 1)]
    [InlineData(false, 2)]
    [InlineData(true, 2)]
    public async Task Throwing_logger_still_attempts_redacted_failure_audit(bool unmatched, int failedCall)
    {
        var sink = new Sink();
        var logger = new RecordingLogger { ThrowOnCall = failedCall };
        IKrptTriggerHandler handler = unmatched
            ? new KrptUetrUnmatchedHandler(Evidence(), sink, logger)
            : new KrptUetrMatchedHandler(Evidence(), sink, logger);
        var envelope = Envelope() with { TriggerId = handler.TriggerId, Kind = unmatched ? KrptKind.Alert : KrptKind.Event };

        var failure = await Assert.ThrowsAsync<InvalidOperationException>(() => handler.HandleAsync(envelope));

        Assert.Equal("krpt.uetr.started", sink.Events[0].EventType);
        Assert.Equal(failedCall + 1, sink.Events.Count);
        var audit = sink.Events[^1];
        Assert.Equal("krpt.uetr.failed", audit.EventType);
        Assert.Equal("LOGGING_FAILED", audit.Status);
        Assert.Equal(handler.TriggerId, audit.TriggerId);
        Assert.DoesNotContain("Private", failure.ToString());
        Assert.DoesNotContain(Uetr, JsonSerializer.Serialize(sink.Events));
        Assert.Null(failure.InnerException);
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task Logger_failure_event_is_attempted_even_when_original_publication_fails(bool unmatched)
    {
        var sink = new Sink { FailOnCall = 1 };
        var logger = new RecordingLogger { Throw = true };
        IKrptTriggerHandler handler = unmatched
            ? new KrptUetrUnmatchedHandler(Evidence(), sink, logger)
            : new KrptUetrMatchedHandler(Evidence(), sink, logger);
        var envelope = Envelope() with { TriggerId = handler.TriggerId, Kind = unmatched ? KrptKind.Alert : KrptKind.Event };

        var failure = await Assert.ThrowsAsync<InvalidOperationException>(() => handler.HandleAsync(envelope));

        Assert.Equal(2, sink.Attempts.Count);
        Assert.Equal("LOGGING_FAILED", Assert.Single(sink.Events).Status);
        Assert.DoesNotContain("Private", failure.ToString());
        Assert.Null(failure.InnerException);
    }

    [Theory]
    [InlineData(false, false)]
    [InlineData(true, false)]
    [InlineData(false, true)]
    [InlineData(true, true)]
    public async Task Pending_audit_cancellation_preserves_token_when_terminal_logger_or_sink_throws(bool unmatched, bool terminalSinkFails)
    {
        using var cancellation = new CancellationTokenSource();
        var pending = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        var logger = new RecordingLogger();
        var sink = new Sink { Pending = pending.Task, FailOnCall = terminalSinkFails ? 2 : null };
        sink.OnPublish = () => { logger.Throw = true; cancellation.Cancel(); };
        IKrptTriggerHandler handler = unmatched
            ? new KrptUetrUnmatchedHandler(Evidence(), sink, logger)
            : new KrptUetrMatchedHandler(Evidence(), sink, logger);
        var envelope = Envelope() with { TriggerId = handler.TriggerId, Kind = unmatched ? KrptKind.Alert : KrptKind.Event };
        try
        {
            var failure = await Assert.ThrowsAnyAsync<OperationCanceledException>(() =>
                handler.HandleAsync(envelope, cancellation.Token).WaitAsync(KrptTestTimeouts.HarnessGuard));
            Assert.Equal(cancellation.Token, failure.CancellationToken);
            Assert.DoesNotContain("Private", failure.ToString());
            Assert.DoesNotContain(sink.Events, audit => audit.EventType == "krpt.uetr.completed");
            if (!terminalSinkFails) Assert.Equal("LOGGING_FAILED", sink.Events[^1].Status);
        }
        finally
        {
            pending.TrySetResult();
        }
    }

    [Fact]
    public async Task Observe_is_not_executed_and_live_mode_is_refused()
    {
        var sink = new Sink();
        var dispatcher = new KrptDispatcher(KrptConformanceTests.LoadRegistry(), [new KrptUetrMatchedHandler(Evidence(), sink, new RecordingLogger())]);
        Assert.Equal(KrptRefusalReason.ObserveMode, (await dispatcher.DispatchAsync(Envelope() with { ExecutionMode = KrptExecutionMode.Observe })).Refusal);
        Assert.Empty(sink.Events);
        var result = await dispatcher.DispatchAsync(Envelope() with { ExecutionMode = KrptExecutionMode.LiveExecution });
        Assert.False(result.Executed);
        Assert.Equal("UNSUPPORTED_MODE", Assert.Single(sink.Events).Status);
    }

    [Fact]
    public async Task Cancellation_prevents_observation_and_audit()
    {
        var sink = new Sink();
        using var cancellation = new CancellationTokenSource();
        cancellation.Cancel();
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => new KrptUetrMatchedHandler(Evidence(), sink, new RecordingLogger()).HandleAsync(Envelope(), cancellation.Token));
        Assert.Empty(sink.Events);
    }

    [Theory]
    [InlineData("123e4567-e89b-42d3-a456-426614174001", true)]
    [InlineData(Uetr, false)]
    [InlineData("123e4567-e89b-42d3-a456-42661417400", false)]
    [InlineData("malformed", false)]
    public async Task Unmatched_requires_two_valid_unequal_identifiers(string observed, bool supported)
    {
        var sink = new Sink();
        var registry = KrptConformanceTests.LoadRegistry();
        var envelope = Envelope() with { TriggerId = KrptUetrUnmatchedHandler.Id, Kind = KrptKind.Alert };
        var dispatcher = new KrptDispatcher(registry, [new KrptUetrUnmatchedHandler(Evidence(observed), sink, new RecordingLogger())]);
        var result = await dispatcher.DispatchAsync(envelope);
        Assert.Equal(supported, result.Executed);
        Assert.Equal(supported ? KrptRefusalReason.None : KrptRefusalReason.EvidenceMismatch, result.Refusal);
        Assert.All(sink.Events, audit => Assert.Equal(KrptUetrUnmatchedHandler.Id, audit.TriggerId));
        using var detail = JsonDocument.Parse(result.Detail!);
        Assert.Equal(supported, detail.RootElement.GetProperty("assertionSupported").GetBoolean());
        Assert.False(detail.RootElement.GetProperty("settlementVerified").GetBoolean());
    }
}

public sealed class KrptUetrRuntimeTests
{
    private sealed class Publisher : IEventPublisher
    {
        public bool Fail { get; set; }
        public Task? Pending { get; set; }
        public Action? OnPublish { get; set; }
        public List<(string Topic, object Payload)> Events { get; } = [];
        public Task PublishAsync(string topic, object payload,
            System.Collections.Generic.IReadOnlyDictionary<string, object> applicationProperties,
            CancellationToken ct = default) => PublishAsync(topic, payload, ct);
        public Task PublishAsync(string topic, object payload, CancellationToken ct = default)
        {
            Events.Add((topic, payload));
            OnPublish?.Invoke();
            if (Fail) throw new IOException("Private transport details");
            return Events.Count == 1 ? Pending ?? Task.CompletedTask : Task.CompletedTask;
        }
        public Task<bool> HealthAsync(CancellationToken ct = default) => Task.FromResult(!Fail);
    }

    private static KrptUetrComparisonEvidence Evidence(bool match = true) => new(
        new("123e4567-e89b-42d3-a456-426614174000", "record-a", "internal", "tenant-a", "entity-a", DateTimeOffset.UtcNow.AddMinutes(-2)),
        new(match ? "123e4567-e89b-42d3-a456-426614174000" : "123e4567-e89b-42d3-a456-426614174001",
            "record-b", "statement", "tenant-a", "entity-a", DateTimeOffset.UtcNow.AddMinutes(-1)));

    private static KrptUetrAuditSink AuditSink(Publisher publisher, ITeamsNotificationService teams, string? channel = "ops",
        ILogger<KrptUetrAuditSink>? logger = null) =>
        new(publisher, teams, new ConfigurationBuilder().AddInMemoryCollection(
            new Dictionary<string, string?> { ["Krpt:Uetr:TeamsChannelId"] = channel }).Build(), logger ?? NullLogger<KrptUetrAuditSink>.Instance);

    private static KrptUetrController Controller(IKrptUetrAuditSink sink, string[] tenants, bool authenticated = true,
        KrptTriggerRegistry? registry = null) =>
        new(registry ?? KrptConformanceTests.LoadRegistry(), sink, NullLogger<KrptUetrMatchedHandler>.Instance)
        {
            ControllerContext = new ControllerContext { HttpContext = new DefaultHttpContext
            {
                TraceIdentifier = "request-trace",
                User = new ClaimsPrincipal(new ClaimsIdentity(tenants.Select(tenant => new Claim("tenant", tenant)), authenticated ? "test" : null)),
            } },
        };

    private sealed class ThrowingLogger(LogLevel levelToThrow) : ILogger<KrptUetrAuditSink>
    {
        public IDisposable? BeginScope<TState>(TState state) where TState : notnull => null;
        public bool IsEnabled(LogLevel level) => true;
        public void Log<TState>(LogLevel level, EventId eventId, TState state, Exception? exception, Func<TState, Exception?, string> formatter)
        {
            if (level == levelToThrow) throw new IOException("Private logger details");
        }
    }

    public class ControlledTeamsProxy : KrptHealthRuntimeTests.TeamsProxy
    {
        public TaskCompletionSource Entered { get; } = new(TaskCreationOptions.RunContinuationsAsynchronously);
        public Task<bool>? Pending { get; set; }
        public Action? OnSend { get; set; }
        public bool Throw { get; set; }
        protected override object? Invoke(MethodInfo? targetMethod, object?[]? args)
        {
            var result = base.Invoke(targetMethod, args);
            Entered.TrySetResult();
            OnSend?.Invoke();
            if (Throw) throw new OperationCanceledException("Private Teams details");
            return Alerts.Count == 1 ? Pending ?? result : result;
        }
    }

    private static KrptTriggerRegistry ChangedRegistry(bool unmatched, string field)
    {
        var registry = KrptConformanceTests.LoadRegistry();
        var spec = registry.Get(unmatched ? KrptUetrUnmatchedHandler.Id : KrptUetrMatchedHandler.Id);
        var trigger = new JsonObject
        {
            ["id"] = spec.Id, ["kind"] = spec.Kind.ToString(), ["risk"] = spec.Risk.ToString(),
            ["authorization"] = spec.Authorization.ToString(), ["mode"] = spec.Mode.ToString(),
            ["boundary"] = spec.Boundary.ToString(), ["auditClassification"] = spec.AuditClassification,
            ["dataClassification"] = spec.DataClassification,
        };
        var domain = new JsonObject { ["id"] = spec.Domain, ["triggers"] = new JsonArray(trigger) };
        var root = new JsonObject { ["schemaVersion"] = registry.SchemaVersion, ["domains"] = new JsonArray(domain) };
        switch (field)
        {
            case "version": root["schemaVersion"] = "2.0.0"; break;
            case "domain": domain["id"] = "OTHER"; break;
            case "external": domain["requiresExternalAuthority"] = true; break;
            case "missing": trigger["id"] = "KRPT.UETR.CREATED"; break;
            case "kind": trigger[field] = unmatched ? "EVENT" : "ALERT"; break;
            case "risk": trigger[field] = "LOW"; break;
            case "authorization": trigger[field] = "OPERATOR"; break;
            case "mode": trigger[field] = "OBSERVE"; break;
            case "boundary": trigger[field] = "EXTERNAL_VERIFIED_FACT"; break;
            case "auditClassification": trigger[field] = "OPERATIONAL"; break;
            case "dataClassification": trigger[field] = "PUBLIC"; break;
            case "runbookId": trigger[field] = "RB-CHANGED"; break;
            case "approvalPolicyKey": trigger[field] = "changed-policy"; break;
            case "rbacRoles": trigger[field] = new JsonArray("changed-role"); break;
            default: throw new ArgumentOutOfRangeException(nameof(field));
        }
        return KrptTriggerRegistry.Load(root.ToJsonString());
    }

    public static IEnumerable<object[]> ChangedCatalogFields()
    {
        foreach (var unmatched in new[] { false, true })
        foreach (var field in new[] { "version", "domain", "external", "missing", "kind", "risk", "authorization", "mode",
            "boundary", "auditClassification", "dataClassification", "runbookId", "approvalPolicyKey", "rbacRoles" })
            yield return [unmatched, field];
    }

    [Theory]
    [MemberData(nameof(ChangedCatalogFields))]
    public async Task Fixed_routes_reject_changed_catalog_contract(bool unmatched, string field)
    {
        var publisher = new Publisher();
        var teams = DispatchProxy.Create<ITeamsNotificationService, KrptHealthRuntimeTests.TeamsProxy>();
        var controller = Controller(AuditSink(publisher, teams), ["tenant-a"], registry: ChangedRegistry(unmatched, field));

        var response = unmatched ? await controller.Unmatched(Evidence(false), default) : await controller.Match(Evidence(), default);

        Assert.Equal(503, Assert.IsType<ObjectResult>(response.Result).StatusCode);
        var audit = JsonSerializer.Serialize(Assert.Single(publisher.Events).Payload);
        Assert.Contains("CATALOG_CONTRACT_CHANGED", audit);
        Assert.Contains(unmatched ? KrptUetrUnmatchedHandler.Id : KrptUetrMatchedHandler.Id, audit);
        Assert.DoesNotContain("krpt.uetr.started", audit);
        Assert.Single(((KrptHealthRuntimeTests.TeamsProxy)(object)teams).Alerts);
    }

    [Theory]
    [InlineData(false, false)]
    [InlineData(true, false)]
    [InlineData(false, true)]
    [InlineData(true, true)]
    public async Task Direct_rejection_cancels_pending_Teams_and_attempts_terminal_audit(bool unmatched, bool catalogRejection)
    {
        using var cancellation = new CancellationTokenSource();
        var pending = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
        var publisher = new Publisher();
        var teams = DispatchProxy.Create<ITeamsNotificationService, ControlledTeamsProxy>();
        var proxy = (ControlledTeamsProxy)(object)teams;
        proxy.Pending = pending.Task;
        var controller = Controller(AuditSink(publisher, teams), [catalogRejection ? "tenant-a" : "tenant-b"],
            registry: catalogRejection ? ChangedRegistry(unmatched, "risk") : null);
        var operation = unmatched ? controller.Unmatched(Evidence(false), cancellation.Token) : controller.Match(Evidence(), cancellation.Token);
        try
        {
            await proxy.Entered.Task.WaitAsync(KrptTestTimeouts.HarnessGuard);
            cancellation.Cancel();
            var failure = await Assert.ThrowsAnyAsync<OperationCanceledException>(() => operation.WaitAsync(KrptTestTimeouts.HarnessGuard));
            Assert.Equal(cancellation.Token, failure.CancellationToken);
            Assert.False(pending.Task.IsCompleted);
            Assert.Contains(catalogRejection ? "CATALOG_CONTRACT_CHANGED" : "TENANT_BINDING_REJECTED", JsonSerializer.Serialize(publisher.Events[0].Payload));
            Assert.Contains("CANCELLED", JsonSerializer.Serialize(publisher.Events[^1].Payload));
            Assert.Equal(2, proxy.Alerts.Count);
            Assert.DoesNotContain("Private", failure.ToString());
        }
        finally
        {
            pending.TrySetResult(true);
        }
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task Throwing_sink_loggers_cannot_suppress_bus_Teams_or_redacted_failure(bool errorLogger)
    {
        var publisher = new Publisher { Fail = errorLogger };
        var teams = DispatchProxy.Create<ITeamsNotificationService, KrptHealthRuntimeTests.TeamsProxy>();
        var sink = AuditSink(publisher, teams, logger: new ThrowingLogger(errorLogger ? LogLevel.Error : LogLevel.Information));
        var audit = new KrptUetrAudit("krpt.uetr.started", "trace", "cause", DateTimeOffset.UtcNow, KrptUetrMatchedHandler.Id, "VALIDATING_SUPPLIED_EVIDENCE");

        var failure = await Assert.ThrowsAsync<InvalidOperationException>(() => sink.PublishAsync(audit, default));

        Assert.Equal("sentinel-events", publisher.Events[0].Topic);
        Assert.Equal("korenet-infrastructure-errors", publisher.Events[^1].Topic);
        Assert.Contains("LOGGING_FAILED", JsonSerializer.Serialize(publisher.Events[^1].Payload));
        Assert.Single(((KrptHealthRuntimeTests.TeamsProxy)(object)teams).Alerts);
        Assert.DoesNotContain("Private", failure.ToString());
        Assert.DoesNotContain("Private", JsonSerializer.Serialize(publisher.Events));
        Assert.Null(failure.InnerException);
    }

    [Fact]
    public async Task Logger_failure_is_published_before_pending_Teams_and_cancellation_stays_terminal()
    {
        using var cancellation = new CancellationTokenSource();
        var pending = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
        var publisher = new Publisher();
        var teams = DispatchProxy.Create<ITeamsNotificationService, ControlledTeamsProxy>();
        var proxy = (ControlledTeamsProxy)(object)teams;
        proxy.Pending = pending.Task;
        var sink = AuditSink(publisher, teams, logger: new ThrowingLogger(LogLevel.Information));
        var audit = new KrptUetrAudit("krpt.uetr.failed", "trace", "cause", DateTimeOffset.UtcNow, KrptUetrUnmatchedHandler.Id, "ValueMismatch");
        var operation = sink.PublishAsync(audit, cancellation.Token);
        try
        {
            await proxy.Entered.Task.WaitAsync(KrptTestTimeouts.HarnessGuard);
            Assert.Contains("LOGGING_FAILED", JsonSerializer.Serialize(publisher.Events[^1].Payload));
            Assert.False(pending.Task.IsCompleted);
            cancellation.Cancel();
            var failure = await Assert.ThrowsAnyAsync<OperationCanceledException>(() => operation.WaitAsync(KrptTestTimeouts.HarnessGuard));
            Assert.Equal(cancellation.Token, failure.CancellationToken);
            Assert.DoesNotContain("Private", failure.ToString());
        }
        finally
        {
            pending.TrySetResult(true);
        }
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task Completed_transport_still_checks_caller_cancellation(bool teamsCompletion)
    {
        using var cancellation = new CancellationTokenSource();
        var publisher = new Publisher();
        var teams = DispatchProxy.Create<ITeamsNotificationService, ControlledTeamsProxy>();
        var proxy = (ControlledTeamsProxy)(object)teams;
        if (teamsCompletion) proxy.OnSend = cancellation.Cancel;
        else publisher.OnPublish = cancellation.Cancel;
        var audit = new KrptUetrAudit("krpt.uetr.failed", "trace", "cause", DateTimeOffset.UtcNow, KrptUetrUnmatchedHandler.Id, "ValueMismatch");

        var failure = await Assert.ThrowsAnyAsync<OperationCanceledException>(() => AuditSink(publisher, teams).PublishAsync(audit, cancellation.Token));

        Assert.Equal(cancellation.Token, failure.CancellationToken);
        Assert.Single(publisher.Events);
        Assert.Equal(teamsCompletion ? 1 : 0, proxy.Alerts.Count);
    }

    [Fact]
    public async Task Pending_bus_wait_is_bounded_by_caller_cancellation()
    {
        using var cancellation = new CancellationTokenSource();
        var pending = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        var publisher = new Publisher { Pending = pending.Task, OnPublish = cancellation.Cancel };
        var teams = DispatchProxy.Create<ITeamsNotificationService, KrptHealthRuntimeTests.TeamsProxy>();
        var audit = new KrptUetrAudit("krpt.uetr.failed", "trace", "cause", DateTimeOffset.UtcNow, KrptUetrMatchedHandler.Id, "INVALID_EVIDENCE");
        try
        {
            var failure = await Assert.ThrowsAnyAsync<OperationCanceledException>(() =>
                AuditSink(publisher, teams).PublishAsync(audit, cancellation.Token).WaitAsync(KrptTestTimeouts.HarnessGuard));
            Assert.Equal(cancellation.Token, failure.CancellationToken);
            Assert.False(pending.Task.IsCompleted);
        }
        finally
        {
            pending.TrySetResult();
        }
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task Raw_transport_exceptions_including_noncaller_cancellation_are_sanitized(bool missingChannel)
    {
        var publisher = new Publisher { Fail = missingChannel };
        var teams = DispatchProxy.Create<ITeamsNotificationService, ControlledTeamsProxy>();
        ((ControlledTeamsProxy)(object)teams).Throw = true;
        var audit = new KrptUetrAudit("krpt.uetr.failed", "trace", "cause", DateTimeOffset.UtcNow, KrptUetrMatchedHandler.Id, "INVALID_EVIDENCE");

        var failure = await Assert.ThrowsAsync<InvalidOperationException>(() =>
            AuditSink(publisher, teams, missingChannel ? null : "ops").PublishAsync(audit, default));

        Assert.DoesNotContain("Private", failure.ToString());
        Assert.Null(failure.InnerException);
        Assert.Equal("korenet-infrastructure-errors", publisher.Events[^1].Topic);
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task Fixed_endpoint_compares_and_routes_mismatches_without_exposing_values(bool matched)
    {
        var publisher = new Publisher();
        var teams = DispatchProxy.Create<ITeamsNotificationService, KrptHealthRuntimeTests.TeamsProxy>();
        var evidence = Evidence(matched);
        var response = await Controller(AuditSink(publisher, teams), ["tenant-a"]).Match(evidence, default);
        var objectResult = Assert.IsAssignableFrom<ObjectResult>(response.Result);
        Assert.Equal(matched ? 200 : 422, objectResult.StatusCode);
        var result = Assert.IsType<KrptDispatchResult>(objectResult.Value);
        Assert.Equal(KrptUetrMatchedHandler.Id, result.TriggerId);
        Assert.Equal(matched, result.Executed);
        Assert.Equal(matched ? "sentinel-events" : "korenet-payment-errors", publisher.Events[^1].Topic);
        Assert.Equal(matched ? 0 : 1, ((KrptHealthRuntimeTests.TeamsProxy)(object)teams).Alerts.Count);
        Assert.DoesNotContain(evidence.Canonical.Value, JsonSerializer.Serialize(publisher.Events));
        Assert.DoesNotContain("record-a", result.Detail!);
    }

    [Theory]
    [InlineData("")]
    [InlineData("tenant-b")]
    [InlineData("tenant-a,tenant-b")]
    [InlineData("tenant-a,tenant-a")]
    public async Task Missing_conflicting_or_mismatched_tenant_is_forbidden_and_audited(string claimValues)
    {
        var publisher = new Publisher();
        var teams = DispatchProxy.Create<ITeamsNotificationService, KrptHealthRuntimeTests.TeamsProxy>();
        var response = await Controller(AuditSink(publisher, teams), claimValues.Split(',')).Match(Evidence(), default);
        Assert.IsType<ForbidResult>(response.Result);
        Assert.Equal("korenet-payment-errors", Assert.Single(publisher.Events).Topic);
        Assert.Single(((KrptHealthRuntimeTests.TeamsProxy)(object)teams).Alerts);
    }

    [Fact]
    public async Task Unauthenticated_identity_cannot_supply_tenant_and_endpoint_retains_policy()
    {
        var publisher = new Publisher();
        var teams = DispatchProxy.Create<ITeamsNotificationService, KrptHealthRuntimeTests.TeamsProxy>();
        var response = await Controller(AuditSink(publisher, teams), ["tenant-a"], false).Match(Evidence(), default);
        Assert.IsType<ForbidResult>(response.Result);
        Assert.Equal("ZeroTrust", typeof(KrptUetrController).GetCustomAttribute<AuthorizeAttribute>()!.Policy);
        Assert.Null(typeof(KrptUetrController).GetCustomAttribute<AllowAnonymousAttribute>());
        Assert.NotNull(typeof(KrptUetrController).GetMethod("Match")!.GetCustomAttribute<RequestSizeLimitAttribute>());
    }

    [Theory]
    [InlineData(true, true)]
    [InlineData(false, false)]
    public async Task Audit_or_Teams_failure_never_reports_success_and_attempts_error_routing(bool busFailure, bool teamsSuccess)
    {
        var publisher = new Publisher { Fail = busFailure };
        var teams = DispatchProxy.Create<ITeamsNotificationService, KrptHealthRuntimeTests.TeamsProxy>();
        ((KrptHealthRuntimeTests.TeamsProxy)(object)teams).Delivered = teamsSuccess;
        var failure = await Assert.ThrowsAsync<InvalidOperationException>(() =>
            Controller(AuditSink(publisher, teams), ["tenant-a"]).Match(Evidence(false), default));
        Assert.DoesNotContain("Private", failure.ToString());
        Assert.Equal("korenet-infrastructure-errors", publisher.Events[^1].Topic);
        Assert.Single(((KrptHealthRuntimeTests.TeamsProxy)(object)teams).Alerts);
    }

    [Fact]
    public async Task Missing_channel_fails_closed_and_emits_configuration_error()
    {
        var publisher = new Publisher();
        var teams = DispatchProxy.Create<ITeamsNotificationService, KrptHealthRuntimeTests.TeamsProxy>();
        await Assert.ThrowsAsync<InvalidOperationException>(() => Controller(AuditSink(publisher, teams, null), ["tenant-a"]).Match(Evidence(), default));
        Assert.Equal("korenet-infrastructure-errors", Assert.Single(publisher.Events).Topic);
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task Fixed_unmatched_route_does_not_accept_a_matched_pair(bool matchingPair)
    {
        var publisher = new Publisher();
        var teams = DispatchProxy.Create<ITeamsNotificationService, KrptHealthRuntimeTests.TeamsProxy>();
        var response = await Controller(AuditSink(publisher, teams), ["tenant-a"]).Unmatched(Evidence(matchingPair), default);
        var objectResult = Assert.IsAssignableFrom<ObjectResult>(response.Result);
        Assert.Equal(matchingPair ? 422 : 200, objectResult.StatusCode);
        var result = Assert.IsType<KrptDispatchResult>(objectResult.Value);
        Assert.Equal(KrptUetrUnmatchedHandler.Id, result.TriggerId);
        Assert.Equal(!matchingPair, result.Executed);
        Assert.Equal("korenet-payment-errors", publisher.Events[^1].Topic);
        Assert.Single(((KrptHealthRuntimeTests.TeamsProxy)(object)teams).Alerts);
    }
}
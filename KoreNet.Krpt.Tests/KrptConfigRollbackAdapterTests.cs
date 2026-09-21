using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using KoreNet.Common.Krpt;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptConfigRollbackAdapterTests
{
    private static readonly DateTimeOffset Now = new(2026, 9, 14, 12, 0, 0, TimeSpan.Zero);

    [Theory]
    [InlineData("authorization", "SERVICE")]
    [InlineData("risk", "LOW")]
    [InlineData("boundary", "AUTHORIZED_ACTION")]
    [InlineData("runbookId", "RB-UNAPPROVED-001")]
    [InlineData("approvalPolicyKey", "unapproved-policy")]
    public async Task ChangedCatalogAuthorityCannotAuthorizeAHistoryRead(string field, string value)
    {
        var trigger = new Dictionary<string, object>
        {
            ["id"] = KrptConfigRollbackAdapter.Id, ["kind"] = "COMMAND", ["risk"] = "HIGH",
            ["authorization"] = "OPERATOR", ["mode"] = "OBSERVE", ["boundary"] = "INTERNAL_TRUTH",
            ["auditClassification"] = "OPERATIONAL", ["dataClassification"] = "INTERNAL",
        };
        trigger[field] = value;
        var registry = KrptTriggerRegistry.Load(JsonSerializer.Serialize(new
        {
            schemaVersion = "1.0.0", domains = new[] { new { id = "SYSTEM", triggers = new[] { trigger } } },
        }));
        var spec = registry.Get(KrptConfigRollbackAdapter.Id);
        var source = new HistorySource(History());
        var adapter = new KrptConfigRollbackAdapter(registry, source, new AuditSink(),
            NullLogger<KrptConfigRollbackAdapter>.Instance, TimeSpan.FromMinutes(2), TimeSpan.FromSeconds(1), new TestClock());
        var result = await adapter.DeclareAsync(Envelope() with
        {
            Authorization = spec.Authorization, Risk = spec.Risk, Boundary = spec.Boundary,
        }, Request());
        Assert.Equal("CATALOG_CONTRACT_CHANGED", result.Status);
        Assert.False(result.TargetValidated);
        Assert.Equal(0, source.Reads);
    }

    [Fact]
    public async Task RealHistoricalObjectIsDeclaredWithoutRollbackOrApproval()
    {
        var result = await Adapter(new HistorySource(History()), new AuditSink()).DeclareAsync(Envelope(), Request());
        Assert.True(result.TargetValidated);
        Assert.False(result.RollbackExecuted);
        Assert.False(result.ApprovalSatisfied);
        Assert.True(result.ContentWouldChange);
        Assert.Equal(3, result.CurrentVersion);
        Assert.Equal(1, result.TargetVersion);
        Assert.Equal(4, result.AppendedVersion);
        Assert.Equal(KrptExecutionMode.Observe, result.DeclaredMode);
        Assert.Null(result.RunbookId);
        Assert.Equal("TARGET_VALIDATED_EXECUTION_NOT_AUTHORIZED", result.Status);
    }

    [Fact]
    public async Task MissingTargetCannotBecomeValidatedOrZeroVersion()
    {
        var result = await Adapter(new HistorySource(History() with { Target = null }), new AuditSink())
            .DeclareAsync(Envelope(), Request());
        Assert.False(result.TargetValidated);
        Assert.Null(result.TargetVersion);
        Assert.Null(result.AppendedVersion);
        Assert.Null(result.TargetContentSha256);
        Assert.Equal("TARGET_VERSION_UNAVAILABLE", result.Status);
    }

    [Theory]
    [InlineData("tenant")]
    [InlineData("entity")]
    [InlineData("type")]
    [InlineData("actor")]
    [InlineData("source")]
    [InlineData("event")]
    [InlineData("correlation")]
    [InlineData("reference")]
    public async Task HistoryMustBindToAuthorizedHostContext(string field)
    {
        var history = field switch
        {
            "tenant" => History() with { OrganizationId = "other" },
            "entity" => History() with { EntityId = "other" },
            "type" => History() with { ConfigType = "routing_logic" },
            "actor" => History() with { ActorId = "other" },
            "source" => History() with { SourceSystem = "other" },
            "event" => History() with { SourceEventId = "other" },
            "correlation" => History() with { CorrelationId = "other" },
            _ => History() with { EvidenceReference = "other" },
        };
        var result = await Adapter(new HistorySource(history), new AuditSink()).DeclareAsync(Envelope(), Request());
        Assert.Equal("HISTORY_BINDING_MISMATCH", result.Status);
        Assert.False(result.TargetValidated);
        Assert.Null(result.TargetVersion);
    }

    [Theory]
    [InlineData("{invalid")]
    [InlineData("null")]
    [InlineData("[]")]
    [InlineData("42")]
    [InlineData("{\"threshold\":1,\"threshold\":2}")]
    [InlineData("{\"nested\":[{\"threshold\":1,\"threshold\":2}]}")]
    public async Task MalformedOrAmbiguousHistoricalJsonCannotProduceADeclaration(string config)
    {
        var history = History() with { Target = History().Target! with { ConfigData = config } };
        var result = await Adapter(new HistorySource(history), new AuditSink()).DeclareAsync(Envelope(), Request());
        Assert.Equal("INVALID_CONFIG_DATA", result.Status);
        Assert.False(result.TargetValidated);
    }

    [Fact]
    public async Task OversizedHistoricalJsonIsRejected()
    {
        var history = History() with { Target = History().Target! with
        {
            ConfigData = "{\"data\":\"" + new string('a', KrptConfigRollbackAdapter.MaximumConfigBytes) + "\"}",
        } };
        var result = await Adapter(new HistorySource(history), new AuditSink()).DeclareAsync(Envelope(), Request());
        Assert.Equal("INVALID_CONFIG_DATA", result.Status);
    }

    [Theory]
    [InlineData(-121)]
    [InlineData(1)]
    public async Task StaleOrFutureReadCannotValidateTarget(int seconds)
    {
        var source = new HistorySource(History() with { CapturedAt = Now.AddSeconds(seconds) });
        var result = await Adapter(source, new AuditSink()).DeclareAsync(Envelope(), Request());
        Assert.Equal("STALE_HISTORY", result.Status);
    }

    [Theory]
    [InlineData("trigger")]
    [InlineData("version")]
    [InlineData("domain")]
    [InlineData("risk")]
    [InlineData("authorization")]
    [InlineData("boundary")]
    [InlineData("kind")]
    [InlineData("classification")]
    public async Task CatalogMetadataTamperingDoesNotReadHistory(string field)
    {
        var envelope = field switch
        {
            "trigger" => Envelope() with { TriggerId = "KRPT.VERSION.ROLLBACK" },
            "version" => Envelope() with { Version = "99.0.0" },
            "domain" => Envelope() with { Domain = "OTHER" },
            "risk" => Envelope() with { Risk = KrptRisk.Low },
            "authorization" => Envelope() with { Authorization = KrptAuthorization.None },
            "boundary" => Envelope() with { Boundary = KrptBoundary.AuthorizedAction },
            "kind" => Envelope() with { Kind = KrptKind.Event },
            _ => Envelope() with { AuditClassification = "OTHER" },
        };
        var source = new HistorySource(History());
        var result = await Adapter(source, new AuditSink()).DeclareAsync(envelope, Request());
        Assert.Equal("CATALOG_METADATA_MISMATCH", result.Status);
        Assert.Equal(0, source.Reads);
    }

    [Theory]
    [InlineData(KrptExecutionMode.Validate)]
    [InlineData(KrptExecutionMode.Propose)]
    [InlineData(KrptExecutionMode.ControlledExecution)]
    [InlineData(KrptExecutionMode.LiveExecution)]
    public async Task CallerCannotPromoteObserveMode(KrptExecutionMode mode)
    {
        var source = new HistorySource(History());
        var result = await Adapter(source, new AuditSink())
            .DeclareAsync(Envelope() with { ExecutionMode = mode }, Request());
        Assert.Equal("UNSUPPORTED_MODE", result.Status);
        Assert.Equal(0, source.Reads);
    }

    [Theory]
    [InlineData("actor")]
    [InlineData("source")]
    [InlineData("entity")]
    [InlineData("evidence")]
    [InlineData("idempotency")]
    [InlineData("outcome")]
    public async Task MissingOrUnboundHostContextDoesNotReadHistory(string field)
    {
        var envelope = field switch
        {
            "actor" => Envelope() with { ActorId = null },
            "source" => Envelope() with { SourceSystem = null },
            "entity" => Envelope() with { EntityId = "other" },
            "evidence" => Envelope() with { EvidenceReferences = [] },
            "idempotency" => Envelope() with { IdempotencyKey = "" },
            _ => Envelope() with { Outcome = KrptOutcome.Succeeded },
        };
        var source = new HistorySource(History());
        Assert.Equal("INVALID_HOST_CONTEXT", (await Adapter(source, new AuditSink()).DeclareAsync(envelope, Request())).Status);
        Assert.Equal(0, source.Reads);
    }

    [Fact]
    public async Task ExpiredRequestDoesNotReadHistory()
    {
        var source = new HistorySource(History());
        Assert.Equal("STALE_REQUEST", (await Adapter(source, new AuditSink())
            .DeclareAsync(Envelope() with { CreatedAt = Now.AddMinutes(-3) }, Request())).Status);
        Assert.Equal(0, source.Reads);
    }

    [Theory]
    [InlineData(0, "reason", "sla_rules", "INVALID_REQUEST")]
    [InlineData(-1, "reason", "sla_rules", "INVALID_REQUEST")]
    [InlineData(1, "", "sla_rules", "INVALID_REQUEST")]
    [InlineData(1, "reason", "unknown", "UNSUPPORTED_CONFIG_TYPE")]
    public async Task InvalidRequestIsRejectedBeforeReading(int version, string reason, string type, string expected)
    {
        var source = new HistorySource(History());
        var request = Request() with { TargetVersion = version, Reason = reason, ConfigType = type };
        Assert.Equal(expected, (await Adapter(source, new AuditSink()).DeclareAsync(Envelope(), request)).Status);
        Assert.Equal(0, source.Reads);
    }

    [Fact]
    public async Task MissingHistoryIsUnknownNotSuccess()
    {
        var result = await Adapter(new HistorySource(null), new AuditSink()).DeclareAsync(Envelope(), Request());
        Assert.Equal("HISTORY_UNAVAILABLE", result.Status);
        Assert.Null(result.ContentWouldChange);
    }

    [Fact]
    public async Task ExhaustedVersionCounterCannotProduceAWrappedAppendVersion()
    {
        var history = History() with { Current = History().Current! with { Version = int.MaxValue } };
        var result = await Adapter(new HistorySource(history), new AuditSink()).DeclareAsync(Envelope(), Request());
        Assert.Equal("VERSION_EXHAUSTED", result.Status);
        Assert.Null(result.AppendedVersion);
        Assert.False(result.TargetValidated);
    }

    [Theory]
    [InlineData(1008, true)]
    [InlineData(1009, false)]
    public async Task RollbackReasonMustFitTheExistingVersionedChangeReasonColumn(int length, bool valid)
    {
        var source = new HistorySource(History());
        var result = await Adapter(source, new AuditSink()).DeclareAsync(Envelope(), Request() with { Reason = new string('r', length) });
        Assert.Equal(valid, result.TargetValidated);
        Assert.Equal(valid ? 1 : 0, source.Reads);
    }

    [Fact]
    public async Task MissingCurrentVersionIsNotZero()
    {
        var result = await Adapter(new HistorySource(History() with { Current = null }), new AuditSink())
            .DeclareAsync(Envelope(), Request());
        Assert.Equal("CURRENT_VERSION_UNAVAILABLE", result.Status);
        Assert.Null(result.CurrentVersion);
    }

    [Theory]
    [InlineData("wrong-target")]
    [InlineData("future-target")]
    [InlineData("future-current")]
    [InlineData("missing-time")]
    public async Task InconsistentVersionEvidenceIsRejected(string defect)
    {
        var history = defect switch
        {
            "wrong-target" => History() with { Target = History().Target! with { Version = 2 } },
            "future-target" => History() with { Target = History().Target! with { CreatedAt = Now.AddSeconds(1) } },
            "future-current" => History() with { Current = History().Current! with { CreatedAt = Now.AddSeconds(1) } },
            _ => History() with { Target = History().Target! with { CreatedAt = default } },
        };
        Assert.Equal("INVALID_HISTORY", (await Adapter(new HistorySource(history), new AuditSink())
            .DeclareAsync(Envelope(), Request())).Status);
    }

    [Fact]
    public async Task HashesBindExactOriginalBytesAndReasonWithoutExposingConfig()
    {
        var history = History() with { Target = History().Target! with { ConfigData = "{ \"threshold\": 10.00 }" } };
        var sink = new AuditSink();
        var adapter = Adapter(new HistorySource(history), sink);
        var first = await adapter.DeclareAsync(Envelope(), Request());
        var second = await adapter.DeclareAsync(Envelope(), Request() with { Reason = "another reason" });
        var expected = Convert.ToHexStringLower(SHA256.HashData(Encoding.UTF8.GetBytes(history.Target!.ConfigData)));
        Assert.Equal(expected, first.TargetContentSha256);
        Assert.NotEqual(first.ParametersSha256, second.ParametersSha256);
        Assert.DoesNotContain("threshold", JsonSerializer.Serialize(first));
        Assert.DoesNotContain("another reason", JsonSerializer.Serialize(sink.Audits));
        Assert.All(sink.Audits, audit =>
        {
            Assert.Equal(Envelope().CorrelationId, audit.CorrelationId);
            Assert.Equal(Envelope().CausationId, audit.CausationId);
            Assert.Equal(Envelope().OrganizationId, audit.OrganizationId);
            Assert.Equal(Now, audit.TimestampUtc);
        });
    }

    [Fact]
    public async Task SameVersionDeclarationDoesNotPretendToChangeContent()
    {
        var history = History() with { Target = History().Current };
        var result = await Adapter(new HistorySource(history), new AuditSink())
            .DeclareAsync(Envelope(), Request() with { TargetVersion = 3 });
        Assert.True(result.TargetValidated);
        Assert.False(result.ContentWouldChange);
        Assert.False(result.RollbackExecuted);
        Assert.Equal(4, result.AppendedVersion);
    }

    [Fact]
    public async Task ConcurrentRepeatsAndNewAdapterRemainNonMutatingAndDeterministic()
    {
        var adapter = Adapter(new HistorySource(History()), new AuditSink());
        var results = await Task.WhenAll(Enumerable.Range(0, 8).Select(_ => adapter.DeclareAsync(Envelope(), Request())));
        var recreated = await Adapter(new HistorySource(History()), new AuditSink()).DeclareAsync(Envelope(), Request());
        Assert.All(results, result => Assert.Equal(recreated, result));
        Assert.All(results, result => Assert.False(result.RollbackExecuted));
    }

    [Fact]
    public async Task AuthorizationFailureIsReportedAndNeverRetried()
    {
        var source = new HistorySource(History()) { Failure = new UnauthorizedAccessException("isolated denial") };
        var sink = new AuditSink();
        await Assert.ThrowsAsync<UnauthorizedAccessException>(() => Adapter(source, sink).DeclareAsync(Envelope(), Request()));
        Assert.Equal(1, source.Reads);
        Assert.Equal("NOT_AUTHORIZED", Assert.Single(sink.Audits).Status);
    }

    [Fact]
    public async Task ReadFailureIsReportedWithoutRetryOrTargetAssertion()
    {
        var source = new HistorySource(History()) { Failure = new IOException("isolated read failure") };
        var sink = new AuditSink();
        await Assert.ThrowsAsync<IOException>(() => Adapter(source, sink).DeclareAsync(Envelope(), Request()));
        Assert.Equal(1, source.Reads);
        Assert.Equal("EVALUATION_FAILED", Assert.Single(sink.Audits).Status);
    }

    [Fact]
    public async Task CancellationDoesNotReadOrDeclare()
    {
        using var cancellation = new CancellationTokenSource();
        cancellation.Cancel();
        var source = new HistorySource(History());
        var sink = new AuditSink();
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => Adapter(source, sink)
            .DeclareAsync(Envelope(), Request(), cancellation.Token));
        Assert.Equal(0, source.Reads);
        Assert.Empty(sink.Audits);
    }

    [Fact]
    public async Task UnresponsiveReadIsBoundedAndReportedWithoutRetry()
    {
        var source = new HistorySource(History()) { Hang = true };
        var sink = new AuditSink();
        var adapter = new KrptConfigRollbackAdapter(KrptConformanceTests.LoadRegistry(), source, sink,
            NullLogger<KrptConfigRollbackAdapter>.Instance, TimeSpan.FromMinutes(2), TimeSpan.FromMilliseconds(100), new TestClock());
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => adapter.DeclareAsync(Envelope(), Request()));
        Assert.Equal(1, source.Reads);
        Assert.Equal("TIMED_OUT", Assert.Single(sink.Audits).Status);
    }

    [Fact]
    public async Task AuditFailureCannotBecomeSuccessAndBothFailuresRemainVisible()
    {
        var sink = new AuditSink { Fail = true };
        var exception = await Assert.ThrowsAsync<AggregateException>(() => Adapter(new HistorySource(History()), sink)
            .DeclareAsync(Envelope(), Request()));
        Assert.Equal(2, exception.InnerExceptions.Count);
        Assert.All(exception.InnerExceptions, failure => Assert.IsType<IOException>(failure));
    }

    [Fact]
    public async Task LoggerFailureStillReachesAuditAndCannotBecomeSuccess()
    {
        var sink = new AuditSink();
        var adapter = new KrptConfigRollbackAdapter(KrptConformanceTests.LoadRegistry(), new HistorySource(History()), sink,
            new ThrowingLogger(), TimeSpan.FromMinutes(2), TimeSpan.FromSeconds(1), new TestClock());
        await Assert.ThrowsAsync<AggregateException>(() => adapter.DeclareAsync(Envelope(), Request()));
        Assert.NotEmpty(sink.Audits);
        Assert.All(sink.Audits, audit => Assert.Equal("LOGGING_FAILED", audit.Status));
    }

    private static KrptConfigRollbackRequest Request() => new("test-entity", "sla_rules", 1, "isolated test");

    private static KrptEnvelope Envelope()
    {
        var registry = KrptConformanceTests.LoadRegistry();
        var spec = registry.Get(KrptConfigRollbackAdapter.Id);
        return new KrptEnvelope
        {
            TriggerId = spec.Id, Domain = spec.Domain, Kind = spec.Kind, Risk = spec.Risk,
            Authorization = spec.Authorization, ExecutionMode = spec.Mode, Boundary = spec.Boundary,
            AuditClassification = spec.AuditClassification, DataClassification = spec.DataClassification,
            Version = registry.SchemaVersion, KrptId = "test-message", CorrelationId = "test-correlation",
            CausationId = "test-cause", SourceSystem = "EntityGovernanceService", SourceEventId = "test-event",
            OrganizationId = "test-tenant", ActorId = "test-operator", EntityId = "test-entity",
            IdempotencyKey = "test-idempotency", CreatedAt = Now, EvidenceReferences = ["test-history-read"],
        };
    }

    private static KrptConfigRollbackHistory History() => new("test-tenant", "test-entity", "sla_rules",
        "test-operator", "EntityGovernanceService", "test-event", "test-correlation", "test-history-read", Now,
        new(3, "{\"threshold\":30}", Now.AddDays(-1)), new(1, "{\"threshold\":10}", Now.AddDays(-3)));

    private static KrptConfigRollbackAdapter Adapter(HistorySource source, AuditSink sink) =>
        new(KrptConformanceTests.LoadRegistry(), source, sink, NullLogger<KrptConfigRollbackAdapter>.Instance,
            TimeSpan.FromMinutes(2), TimeSpan.FromSeconds(1), new TestClock());

    private sealed class TestClock : TimeProvider
    {
        public override DateTimeOffset GetUtcNow() => Now;
    }

    private sealed class HistorySource(KrptConfigRollbackHistory? history) : IKrptConfigRollbackHistorySource
    {
        public int Reads { get; private set; }
        public Exception? Failure { get; init; }
        public bool Hang { get; init; }
        public Task<KrptConfigRollbackHistory?> ReadAuthorizedAsync(KrptEnvelope context,
            KrptConfigRollbackRequest request, CancellationToken ct)
        {
            ct.ThrowIfCancellationRequested();
            Reads++;
            if (Failure is not null) throw Failure;
            if (Hang) return new TaskCompletionSource<KrptConfigRollbackHistory?>().Task;
            return Task.FromResult(history);
        }
    }

    private sealed class AuditSink : IKrptConfigRollbackAuditSink
    {
        public List<KrptConfigRollbackAudit> Audits { get; } = [];
        public bool Fail { get; init; }
        public Task PublishAsync(KrptConfigRollbackAudit audit, CancellationToken ct)
        {
            ct.ThrowIfCancellationRequested();
            if (Fail) throw new IOException("isolated audit failure");
            Audits.Add(audit);
            return Task.CompletedTask;
        }
    }

    private sealed class ThrowingLogger : ILogger<KrptConfigRollbackAdapter>
    {
        public IDisposable? BeginScope<TState>(TState state) where TState : notnull => null;
        public bool IsEnabled(LogLevel logLevel) => true;
        public void Log<TState>(LogLevel logLevel, EventId eventId, TState state, Exception? exception,
            Func<TState, Exception?, string> formatter) => throw new IOException("isolated logger failure");
    }
}
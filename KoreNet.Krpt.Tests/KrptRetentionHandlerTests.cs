using System.Text.Json;
using KoreNet.Common.Krpt;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptRetentionHandlerTests
{
    private static readonly DateTimeOffset Start = new(2026, 9, 1, 0, 0, 0, TimeSpan.Zero);
    private static readonly DateTimeOffset Evaluation = Start.AddDays(1);

    private static KrptRetentionEvidence Evidence() => new(
        new("private-tenant", "private-entity", "private-policy", Start, Evaluation, 86400, false, false),
        "private-record", "private-source");

    private static KrptEnvelope Envelope() => KrptConformanceTests.EnvelopeFor(
        KrptConformanceTests.LoadRegistry().Get(KrptRetentionHandler.Id), KrptExecutionMode.Validate) with
    {
        OrganizationId = "private-tenant", EntityId = "private-entity", SourceSystem = "private-source",
        EvidenceReferences = ["private-record"], PolicyReferences = ["private-policy"],
        CreatedAt = Evaluation, Boundary = KrptBoundary.InternalTruth, CausationId = "cause-1",
        AuditClassification = "REGULATED", DataClassification = "RESTRICTED",
    };

    private static KrptRetentionHandler Handler(KrptRetentionEvidence evidence, IKrptRetentionAuditSink sink) =>
        new(evidence, sink, NullLogger<KrptRetentionHandler>.Instance);

    private sealed class AuditSink : IKrptRetentionAuditSink
    {
        public List<KrptRetentionAudit> Events { get; } = [];
        public Func<KrptRetentionAudit, CancellationToken, Task>? OnPublish { get; init; }
        public Task PublishAsync(KrptRetentionAudit audit, CancellationToken ct)
        {
            ct.ThrowIfCancellationRequested();
            Events.Add(audit);
            return OnPublish?.Invoke(audit, ct) ?? Task.CompletedTask;
        }
    }

    private sealed class RecordingLogger : ILogger<KrptRetentionHandler>
    {
        public bool ThrowOnLog { get; init; }
        public List<string> Messages { get; } = [];
        public IDisposable? BeginScope<TState>(TState state) where TState : notnull => null;
        public bool IsEnabled(LogLevel logLevel) => true;
        public void Log<TState>(LogLevel logLevel, EventId eventId, TState state,
            Exception? exception, Func<TState, Exception?, string> formatter)
        {
            if (ThrowOnLog) throw new IOException("private-logger-secret");
            Assert.Null(exception);
            Messages.Add(formatter(state, exception));
        }
    }

    [Fact]
    public async Task Logger_failure_still_publishes_redacted_failure_and_never_returns_success()
    {
        var sink = new AuditSink();
        var handler = new KrptRetentionHandler(Evidence(), sink, new RecordingLogger { ThrowOnLog = true });
        var error = await Assert.ThrowsAsync<InvalidOperationException>(() => handler.HandleAsync(Envelope()));
        Assert.Equal("Retention audit delivery failed.", error.Message);
        Assert.DoesNotContain("private-logger-secret", error.ToString());
        Assert.Null(error.InnerException);
        var audit = Assert.Single(sink.Events);
        Assert.Equal("krpt.retention.failed", audit.EventType);
        Assert.Equal("LOGGING_FAILED", audit.Status);
        Assert.Equal("MEDIUM", audit.Severity);
        Assert.Null(audit.Detail);
    }

    [Theory]
    [InlineData(86400, false, false, "ELIGIBLE_UNDER_SUPPLIED_INPUTS", "RETENTION_EXPIRED", true)]
    [InlineData(86401, false, false, "INELIGIBLE", "RETENTION_NOT_EXPIRED", false)]
    [InlineData(0, false, false, "ELIGIBLE_UNDER_SUPPLIED_INPUTS", "RETENTION_EXPIRED", true)]
    [InlineData(0, true, false, "INELIGIBLE", "LEGAL_HOLD", false)]
    [InlineData(0, false, true, "INELIGIBLE", "IMMUTABLE_EVIDENCE", false)]
    [InlineData(0, true, true, "INELIGIBLE", "LEGAL_HOLD", false)]
    public async Task Canonical_dispatch_assesses_without_deletion_authority(long duration, bool hold,
        bool immutable, string status, string reason, bool eligible)
    {
        var evidence = Evidence();
        evidence = evidence with { Input = evidence.Input with
        {
            RetentionDurationSeconds = duration, LegalHold = hold, ImmutableEvidence = immutable,
        } };
        var original = evidence.Input;
        var sink = new AuditSink();
        var logger = new RecordingLogger();
        var handler = new KrptRetentionHandler(evidence, sink, logger);
        var envelope = Envelope();
        var result = await new KrptDispatcher(KrptConformanceTests.LoadRegistry(), [handler])
            .DispatchAsync(envelope);
        Assert.True(result.Executed);
        Assert.Equal(KrptRefusalReason.None, result.Refusal);
        Assert.Equal(KrptRetentionHandler.Id, result.TriggerId);
        Assert.Equal(envelope.CorrelationId, result.CorrelationId);
        using var document = JsonDocument.Parse(result.Detail!);
        var detail = document.RootElement;
        Assert.Equal(status, detail.GetProperty("status").GetString());
        Assert.Equal(reason, detail.GetProperty("reason").GetString());
        Assert.Equal(eligible, detail.GetProperty("eligibleUnderSuppliedInputs").GetBoolean());
        Assert.Equal(SuppliedRetentionAssessment.Evaluate(original).Status, status);
        foreach (var flag in new[] { "sourceAuthenticityVerified", "sourceCompletenessVerified",
            "policyTrustVerified", "policyAdoptionVerified", "policyApplicabilityVerified",
            "tenantBindingVerified", "evaluationTimeVerified", "legalHoldVerified",
            "immutableEvidenceVerified", "fullAuthority", "deletionAuthorized", "deletionPerformed" })
            Assert.False(detail.GetProperty(flag).GetBoolean());
        Assert.False(detail.TryGetProperty("Input", out _));
        Assert.False(detail.TryGetProperty("input", out _));
        Assert.False(detail.TryGetProperty("expiryUtc", out _));
        Assert.Same(original, evidence.Input);
        Assert.Equal(2, sink.Events.Count);
        Assert.Equal("krpt.retention.started", sink.Events[0].EventType);
        Assert.Equal("krpt.retention.completed", sink.Events[1].EventType);
        Assert.Equal(result.Detail, sink.Events[1].Detail);
        Assert.All(sink.Events, audit =>
        {
            Assert.Equal(envelope.CorrelationId, audit.CorrelationId);
            Assert.Equal(envelope.CausationId, audit.CausationId);
            Assert.Equal(envelope.KrptId, audit.KrptId);
            Assert.Equal(handler.TriggerId, audit.TriggerId);
            Assert.Equal(TimeSpan.Zero, audit.TimestampUtc.Offset);
            Assert.Equal("krpt.retention", audit.Source);
        });
        var output = JsonSerializer.Serialize(sink.Events) + string.Join("", logger.Messages) + result.Detail;
        Assert.DoesNotContain("private-", output);
        Assert.DoesNotContain("2026-09-01", output);
        Assert.Equal(2, logger.Messages.Count);
    }

    [Fact]
    public async Task Invalid_context_metadata_and_reference_bindings_refuse()
    {
        var envelope = Envelope();
        KrptEnvelope[] invalid =
        [
            envelope with { TriggerId = "KRPT.DATA.ARCHIVE" }, envelope with { Domain = "OTHER" },
            envelope with { Kind = KrptKind.Command }, envelope with { Risk = KrptRisk.High },
            envelope with { Authorization = KrptAuthorization.Operator },
            envelope with { Boundary = KrptBoundary.ExternalUnverifiedClaim },
            envelope with { Boundary = KrptBoundary.ExternalVerifiedFact },
            envelope with { AuditClassification = null }, envelope with { AuditClassification = "PUBLIC" },
            envelope with { DataClassification = null }, envelope with { DataClassification = "IMMUTABLE_EVIDENCE" },
            envelope with { Version = "" }, envelope with { IdempotencyKey = "" },
            envelope with { CorrelationId = "bad\nsecret" }, envelope with { KrptId = "\ud800" },
            envelope with { CausationId = " " }, envelope with { OrganizationId = "other" },
            envelope with { EntityId = "other" }, envelope with { SourceSystem = "other" },
            envelope with { SourceSystem = null }, envelope with { CreatedAt = default },
            envelope with { CreatedAt = Evaluation.AddTicks(-1) },
            envelope with { CreatedAt = Evaluation.ToOffset(TimeSpan.FromHours(1)) },
            envelope with { EvidenceReferences = [] }, envelope with { PolicyReferences = [] },
            envelope with { EvidenceReferences = null! }, envelope with { PolicyReferences = null! },
            envelope with { EvidenceReferences = ["other"] }, envelope with { PolicyReferences = ["other"] },
            envelope with { EvidenceReferences = ["private-record", "private-record"] },
            envelope with { PolicyReferences = ["private-policy", "private-policy"] },
        ];
        foreach (var candidate in invalid)
        {
            var sink = new AuditSink();
            var result = await Handler(Evidence(), sink).HandleAsync(candidate);
            Assert.False(result.Executed);
            Assert.Equal(KrptRefusalReason.EvidenceMismatch, result.Refusal);
            Assert.Equal("krpt.retention.refused", Assert.Single(sink.Events).EventType);
            Assert.DoesNotContain("secret", JsonSerializer.Serialize(sink.Events));
        }
    }

    [Fact]
    public async Task Invalid_or_indeterminate_primitive_inputs_refuse()
    {
        var evidence = Evidence();
        var input = evidence.Input;
        SuppliedRetentionInput[] invalid =
        [
            input with { TenantId = "other" }, input with { EntityId = "other" },
            input with { PolicyReference = "other" }, input with { StartUtc = null },
            input with { StartUtc = Evaluation.AddTicks(1) },
            input with { StartUtc = Start.ToOffset(TimeSpan.FromHours(1)) },
            input with { EvaluationUtc = null }, input with { EvaluationUtc = default(DateTimeOffset) },
            input with { EvaluationUtc = Evaluation.AddTicks(1) },
            input with { EvaluationUtc = Evaluation.ToOffset(TimeSpan.FromHours(1)) },
            input with { RetentionDurationSeconds = null }, input with { RetentionDurationSeconds = -1 },
            input with { RetentionDurationSeconds = long.MaxValue },
            input with { RetentionDurationSeconds = SuppliedRetentionAssessment.MaximumRetentionDurationSeconds },
            input with { LegalHold = null }, input with { ImmutableEvidence = null },
            input with { LegalHold = true, ImmutableEvidence = null },
        ];
        foreach (var candidate in invalid)
        {
            var sink = new AuditSink();
            var result = await Handler(evidence with { Input = candidate }, sink).HandleAsync(Envelope());
            Assert.False(result.Executed);
            Assert.Equal(KrptRefusalReason.EvidenceMismatch, result.Refusal);
            Assert.Equal("krpt.retention.refused", sink.Events[^1].EventType);
            Assert.DoesNotContain("private-", JsonSerializer.Serialize(sink.Events) + result.Detail);
        }
    }

    [Fact]
    public async Task Missing_or_malformed_wrapped_evidence_refuses()
    {
        var evidence = Evidence();
        KrptRetentionEvidence[] invalid =
        [
            evidence with { Input = null! }, evidence with { SourceSystem = "" },
            evidence with { SourceSystem = "private-source " }, evidence with { EvidenceReference = "\udc00" },
            evidence with { EvidenceReference = new string('x', 513) },
            evidence with { EvidenceReference = "private-policy" },
        ];
        foreach (var candidate in invalid)
        {
            var sink = new AuditSink();
            Assert.False((await Handler(candidate, sink).HandleAsync(Envelope())).Executed);
            Assert.Equal("INVALID_EVIDENCE", Assert.Single(sink.Events).Status);
        }
    }

    [Theory]
    [InlineData(KrptExecutionMode.Observe)]
    [InlineData(KrptExecutionMode.Mirror)]
    [InlineData(KrptExecutionMode.Reconcile)]
    [InlineData(KrptExecutionMode.Propose)]
    [InlineData(KrptExecutionMode.ApprovalRequired)]
    [InlineData(KrptExecutionMode.ControlledExecution)]
    [InlineData(KrptExecutionMode.LiveExecution)]
    [InlineData(KrptExecutionMode.EmergencyStop)]
    [InlineData((KrptExecutionMode)999)]
    public async Task Every_other_mode_refuses(KrptExecutionMode mode)
    {
        var sink = new AuditSink();
        var result = await Handler(Evidence(), sink).HandleAsync(Envelope() with { ExecutionMode = mode });
        Assert.False(result.Executed);
        Assert.Equal(mode == KrptExecutionMode.Observe ? KrptRefusalReason.ObserveMode :
            KrptRefusalReason.NotAuthorized, result.Refusal);
        Assert.Equal("UNSUPPORTED_MODE", Assert.Single(sink.Events).Status);
    }

    [Theory]
    [InlineData("started")]
    [InlineData("completed")]
    [InlineData("refused")]
    public async Task Audit_failure_never_returns_success_and_is_sanitized(string suffix)
    {
        var sink = new AuditSink { OnPublish = (audit, _) => audit.EventType.EndsWith(suffix, StringComparison.Ordinal)
            ? Task.FromException(new IOException("private-transport-secret")) : Task.CompletedTask };
        var envelope = suffix == "refused" ? Envelope() with { EntityId = "other" } : Envelope();
        var error = await Assert.ThrowsAsync<InvalidOperationException>(() => Handler(Evidence(), sink).HandleAsync(envelope));
        Assert.Equal("Retention audit delivery failed.", error.Message);
        Assert.Null(error.InnerException);
        Assert.DoesNotContain("private-transport-secret", error.ToString());
    }

    [Fact]
    public async Task Cancellation_uses_independent_terminal_audit_token()
    {
        using var cancellation = new CancellationTokenSource();
        cancellation.Cancel();
        var sink = new AuditSink { OnPublish = (audit, token) =>
        {
            Assert.Equal("krpt.retention.cancelled", audit.EventType);
            Assert.True(token.CanBeCanceled);
            Assert.False(token.IsCancellationRequested);
            Assert.NotEqual(cancellation.Token, token);
            return Task.CompletedTask;
        } };
        var error = await Assert.ThrowsAsync<OperationCanceledException>(() =>
            Handler(Evidence(), sink).HandleAsync(Envelope(), cancellation.Token));
        Assert.Equal(cancellation.Token, error.CancellationToken);
        Assert.Single(sink.Events);
    }

    [Theory]
    [InlineData("started")]
    [InlineData("completed")]
    public async Task Cancellation_during_audit_does_not_return_Ran(string suffix)
    {
        using var cancellation = new CancellationTokenSource();
        var sink = new AuditSink { OnPublish = (audit, _) =>
        {
            if (audit.EventType.EndsWith(suffix, StringComparison.Ordinal)) cancellation.Cancel();
            return Task.CompletedTask;
        } };
        await Assert.ThrowsAsync<OperationCanceledException>(() =>
            Handler(Evidence(), sink).HandleAsync(Envelope(), cancellation.Token));
        Assert.Equal("krpt.retention.cancelled", sink.Events[^1].EventType);
    }

    [Fact]
    public async Task Uncooperative_cancellation_audit_is_bounded_to_five_seconds()
    {
        using var cancellation = new CancellationTokenSource();
        cancellation.Cancel();
        var pending = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        CancellationToken terminalToken = default;
        var sink = new AuditSink { OnPublish = (_, token) => { terminalToken = token; return pending.Task; } };
        try
        {
            var error = await Assert.ThrowsAsync<OperationCanceledException>(() =>
                Handler(Evidence(), sink).HandleAsync(Envelope(), cancellation.Token).WaitAsync(KrptTestTimeouts.HarnessGuard));
            Assert.Equal("Retention cancellation audit delivery timed out.", error.Message);
            Assert.True(terminalToken.IsCancellationRequested);
            Assert.Null(error.InnerException);
        }
        finally
        {
            pending.TrySetResult();
        }
    }

    [Fact]
    public async Task Cancellation_audit_failure_is_sanitized_and_fail_closed()
    {
        using var cancellation = new CancellationTokenSource();
        cancellation.Cancel();
        var sink = new AuditSink { OnPublish = (_, _) => Task.FromException(new Exception("private-secret")) };
        var error = await Assert.ThrowsAsync<InvalidOperationException>(() =>
            Handler(Evidence(), sink).HandleAsync(Envelope(), cancellation.Token));
        Assert.Equal("Retention audit delivery failed.", error.Message);
        Assert.Null(error.InnerException);
    }

    [Theory]
    [InlineData("2.0.0")]
    [InlineData("1.0.0-extra")]
    public async Task Unsupported_contract_version_refuses_before_assessment(string version)
    {
        var sink = new AuditSink();
        var result = await Handler(Evidence(), sink).HandleAsync(Envelope() with { Version = version });
        Assert.False(result.Executed);
        Assert.Equal("INVALID_ENVELOPE", Assert.Single(sink.Events).Status);
    }

    [Fact]
    public async Task Dependencies_and_envelope_are_required()
    {
        Assert.Throws<ArgumentNullException>(() => new KrptRetentionHandler(null!, new AuditSink(), NullLogger<KrptRetentionHandler>.Instance));
        Assert.Throws<ArgumentNullException>(() => new KrptRetentionHandler(Evidence(), null!, NullLogger<KrptRetentionHandler>.Instance));
        Assert.Throws<ArgumentNullException>(() => new KrptRetentionHandler(Evidence(), new AuditSink(), null!));
        await Assert.ThrowsAsync<ArgumentNullException>(() => Handler(Evidence(), new AuditSink()).HandleAsync(null!));
    }
}
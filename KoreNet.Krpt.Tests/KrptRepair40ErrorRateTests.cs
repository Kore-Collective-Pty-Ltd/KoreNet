using System.Globalization;
using System.Numerics;
using System.Text.Json;
using KoreNet.Common.Krpt;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptRepair40ErrorRateTests
{
    private static readonly DateTimeOffset Start = new(2026, 9, 1, 0, 0, 0, TimeSpan.Zero);
    private static readonly DateTimeOffset End = Start.AddDays(1);

    private sealed class AuditSink : IKrptErrorRateAuditSink
    {
        public List<KrptErrorRateAudit> Events { get; } = [];
        public List<KrptErrorRateAudit> Attempts { get; } = [];
        public List<CancellationToken> Tokens { get; } = [];
        public Func<KrptErrorRateAudit, CancellationToken, Task>? OnPublish { get; init; }
        public async Task PublishAsync(KrptErrorRateAudit audit, CancellationToken ct)
        {
            ct.ThrowIfCancellationRequested();
            Attempts.Add(audit);
            Tokens.Add(ct);
            if (OnPublish is not null) await OnPublish(audit, ct);
            Events.Add(audit);
        }
    }

    private sealed class RecordingLogger : ILogger<KrptErrorRateHandler>
    {
        public List<string> Messages { get; } = [];
        public Action? OnLog { get; init; }
        public IDisposable? BeginScope<TState>(TState state) where TState : notnull => null;
        public bool IsEnabled(LogLevel logLevel) => true;
        public void Log<TState>(LogLevel logLevel, EventId eventId, TState state,
            Exception? exception, Func<TState, Exception?, string> formatter)
        {
            OnLog?.Invoke();
            Messages.Add(formatter(state, exception));
        }
    }

    private static KrptErrorRateEvidence Evidence() => new(
        new("policy:1", "policy-store", "org", "service", "metrics-store", "HTTP_5XX", 0.01m, Start, End),
        new("observation:1", "metrics-store", "org", "service", "HTTP_5XX", 100, 2, Start, End, End, true));

    private static KrptEnvelope Envelope() => KrptConformanceTests.EnvelopeFor(
        KrptConformanceTests.LoadRegistry().Get(KrptErrorRateHandler.Id), KrptExecutionMode.Validate) with
    {
        OrganizationId = "org", EntityId = "service", CreatedAt = End,
        EvidenceReferences = ["observation:1"], PolicyReferences = ["policy:1"],
        Boundary = KrptBoundary.InternalTruth, CausationId = "source-event",
    };

    private static KrptErrorRateHandler Handler(KrptErrorRateEvidence evidence, AuditSink sink) =>
        new(evidence, sink, NullLogger<KrptErrorRateHandler>.Instance);

    [Theory]
    [InlineData("0.01", 100, 2, true)]
    [InlineData("0.01", 100, 1, false)]
    [InlineData("0.01", 100, 0, false)]
    [InlineData("0", 100, 0, false)]
    [InlineData("0", 100, 1, true)]
    [InlineData("1", 100, 100, false)]
    [InlineData("0.3333333333333333333333333333", 3, 1, true)]
    [InlineData("0.3333333333333333333333333334", 3, 1, false)]
    [InlineData("0.0000000000000000000000000001", long.MaxValue, 1, true)]
    [InlineData("0.9999999999999999999999999999", long.MaxValue, long.MaxValue - 1, false)]
    [InlineData("0.9999999999999999999999999999", long.MaxValue, long.MaxValue, true)]
    [InlineData("0.5", long.MaxValue, long.MaxValue / 2, false)]
    [InlineData("0.5", long.MaxValue, long.MaxValue / 2 + 1, true)]
    [InlineData("0.5000", long.MaxValue - 1, (long.MaxValue - 1) / 2, false)]
    [InlineData("1.0000000000000000000000000000", long.MaxValue, long.MaxValue, false)]
    [InlineData("0.0000000000000000000000000000", long.MaxValue, 0, false)]
    [InlineData("0.0000000000000000000000000000", long.MaxValue, 1, true)]
    [InlineData("0.5000000000000000000000000000", long.MaxValue, long.MaxValue / 2, false)]
    [InlineData("0.5000000000000000000000000000", long.MaxValue, long.MaxValue / 2 + 1, true)]
    [InlineData("0.0000000000000000001084202172", long.MaxValue, 1, true)]
    [InlineData("0.0000000000000000001084202173", long.MaxValue, 1, false)]
    public async Task Exact_fraction_assertion_through_dispatcher(string threshold, long total, long errors, bool breach)
    {
        var evidence = Evidence();
        evidence = evidence with
        {
            Policy = evidence.Policy with { Threshold = decimal.Parse(threshold, CultureInfo.InvariantCulture) },
            Observation = evidence.Observation with { TotalEvents = total, ErrorEvents = errors },
        };
        var sink = new AuditSink();
        var envelope = Envelope();
        var dispatcher = new KrptDispatcher(KrptConformanceTests.LoadRegistry(), [Handler(evidence, sink)]);
        var result = await dispatcher.DispatchAsync(envelope);
        Assert.Equal(breach, result.Executed);
        using var json = JsonDocument.Parse(result.Detail!);
        var detail = json.RootElement;
        Assert.Equal(breach, detail.GetProperty("breached").GetBoolean());
        Assert.Equal(breach, detail.GetProperty("assertionSupported").GetBoolean());
        Assert.Equal("caller-supplied-unverified", detail.GetProperty("provenance").GetString());
        foreach (var flag in new[] { "sourceAuthenticityVerified", "policyAuthorityVerified", "windowCompletenessVerified", "errorClassificationVerified" })
            Assert.False(detail.GetProperty(flag).GetBoolean());
        var scale = threshold.Contains('.') ? threshold.Length - threshold.IndexOf('.') - 1 : 0;
        var numerator = BigInteger.Parse(threshold.Replace(".", "", StringComparison.Ordinal), CultureInfo.InvariantCulture);
        var denominator = BigInteger.Pow(10, scale);
        var allowed = BigInteger.DivRem(total * numerator, denominator, out _);
        Assert.Equal(breach, new BigInteger(errors) > allowed);
        Assert.Equal(total, detail.GetProperty("totalEvents").GetInt64());
        Assert.Equal(errors, detail.GetProperty("errorEvents").GetInt64());
        Assert.Equal(evidence.Policy.Threshold, detail.GetProperty("threshold").GetDecimal());
        Assert.Equal(numerator.ToString(CultureInfo.InvariantCulture), detail.GetProperty("thresholdNumerator").GetString());
        Assert.Equal(denominator.ToString(CultureInfo.InvariantCulture), detail.GetProperty("thresholdDenominator").GetString());
        Assert.Equal((errors * denominator).ToString(CultureInfo.InvariantCulture), detail.GetProperty("observedProduct").GetString());
        Assert.Equal((total * numerator).ToString(CultureInfo.InvariantCulture), detail.GetProperty("thresholdProduct").GetString());
        Assert.Equal(2, sink.Events.Count);
        Assert.Equal(result.Detail, sink.Events[^1].Detail);
        Assert.Equal(breach ? "BREACH_SUPPORTED" : "ASSERTION_CONTRADICTED", sink.Events[^1].Status);
        Assert.All(sink.Events, audit =>
        {
            Assert.Equal(envelope.CorrelationId, audit.CorrelationId);
            Assert.Equal(envelope.CausationId, audit.CausationId);
            Assert.Equal(envelope.KrptId, audit.KrptId);
            Assert.Equal(KrptErrorRateHandler.Id, audit.TriggerId);
            Assert.Equal(TimeSpan.Zero, audit.TimestampUtc.Offset);
        });
    }

    [Fact]
    public async Task Invalid_inputs_are_refused_before_calculation()
    {
        var evidence = Evidence();
        var policy = evidence.Policy;
        var observation = evidence.Observation;
        KrptErrorRateEvidence[] invalid =
        [
            evidence with { Policy = null! }, evidence with { Observation = null! },
            evidence with { Policy = policy with { Threshold = null } },
            evidence with { Policy = policy with { Threshold = -0.01m } },
            evidence with { Policy = policy with { Threshold = 1.01m } },
            evidence with { Policy = policy with { OrganizationId = "other" } },
            evidence with { Policy = policy with { EntityId = "other" } },
            evidence with { Policy = policy with { SourceSystem = " " } },
            evidence with { Policy = policy with { ObservationSourceSystem = "other" } },
            evidence with { Policy = policy with { ErrorClassification = "http_5xx" } },
            evidence with { Policy = policy with { ErrorClassification = "" } },
            evidence with { Policy = policy with { ErrorClassification = new string('x', 513) } },
            evidence with { Policy = policy with { EvidenceReference = "other" } },
            evidence with { Policy = policy with { WindowStartUtc = End } },
            evidence with { Policy = policy with { WindowStartUtc = default } },
            evidence with { Policy = policy with { WindowEndUtc = End.ToOffset(TimeSpan.FromHours(1)) } },
            evidence with { Observation = observation with { TotalEvents = null } },
            evidence with { Observation = observation with { TotalEvents = 0 } },
            evidence with { Observation = observation with { TotalEvents = long.MinValue } },
            evidence with { Observation = observation with { ErrorEvents = null } },
            evidence with { Observation = observation with { ErrorEvents = -1 } },
            evidence with { Observation = observation with { ErrorEvents = 101 } },
            evidence with { Observation = observation with { ErrorEvents = long.MaxValue, TotalEvents = long.MaxValue - 1 } },
            evidence with { Observation = observation with { CompleteWindow = null } },
            evidence with { Observation = observation with { CompleteWindow = false } },
            evidence with { Observation = observation with { ErrorClassification = "other" } },
            evidence with { Observation = observation with { SourceSystem = "other" } },
            evidence with { Observation = observation with { OrganizationId = "other" } },
            evidence with { Observation = observation with { EntityId = "other" } },
            evidence with { Observation = observation with { EvidenceReference = "other" } },
            evidence with { Observation = observation with { WindowStartUtc = Start.AddTicks(1) } },
            evidence with { Observation = observation with { WindowEndUtc = End.AddTicks(1) } },
            evidence with { Observation = observation with { CapturedAtUtc = End.AddTicks(-1) } },
            evidence with { Observation = observation with { CapturedAtUtc = End.AddTicks(1) } },
            evidence with { Observation = observation with { CapturedAtUtc = default } },
            evidence with { Observation = observation with { CapturedAtUtc = End.ToOffset(TimeSpan.FromHours(1)) } },
        ];
        foreach (var item in invalid)
        {
            var sink = new AuditSink();
            var result = await Handler(item, sink).HandleAsync(Envelope());
            Assert.False(result.Executed);
            Assert.Equal(KrptRefusalReason.EvidenceMismatch, result.Refusal);
            Assert.Equal("INVALID_EVIDENCE", result.Detail);
            Assert.Null(Assert.Single(sink.Events).Detail);
        }
    }

    [Fact]
    public async Task Envelope_bindings_and_unverified_boundary_are_required()
    {
        var envelope = Envelope();
        KrptEnvelope[] invalid =
        [
            envelope with { TriggerId = "other" }, envelope with { Domain = "other" },
            envelope with { Kind = KrptKind.Command }, envelope with { CorrelationId = "" },
            envelope with { KrptId = "" }, envelope with { OrganizationId = null },
            envelope with { EntityId = null }, envelope with { CreatedAt = default },
            envelope with { EvidenceReferences = null! }, envelope with { PolicyReferences = null! },
            envelope with { EvidenceReferences = [] }, envelope with { PolicyReferences = [] },
            envelope with { EvidenceReferences = ["observation:1", "observation:1"] },
            envelope with { PolicyReferences = ["policy:1", "policy:1"] },
            envelope with { Boundary = KrptBoundary.ExternalVerifiedFact },
        ];
        foreach (var item in invalid)
        {
            var sink = new AuditSink();
            Assert.False((await Handler(Evidence(), sink).HandleAsync(item)).Executed);
            Assert.Single(sink.Events);
        }
    }

    [Fact]
    public async Task Nonvalidate_modes_refuse_and_catalog_default_remains_observe()
    {
        Assert.Equal(KrptExecutionMode.Observe, KrptConformanceTests.LoadRegistry().Get(KrptErrorRateHandler.Id).Mode);
        foreach (var mode in Enum.GetValues<KrptExecutionMode>().Append((KrptExecutionMode)999))
        {
            if (mode == KrptExecutionMode.Validate) continue;
            var sink = new AuditSink();
            Assert.False((await Handler(Evidence(), sink).HandleAsync(Envelope() with { ExecutionMode = mode })).Executed);
            Assert.Equal("UNSUPPORTED_MODE", Assert.Single(sink.Events).Status);
        }
    }

    [Theory]
    [InlineData("started")]
    [InlineData("completed")]
    [InlineData("failed")]
    [InlineData("refused")]
    public async Task Audit_failure_cannot_return_success(string suffix)
    {
        var evidence = Evidence();
        if (suffix == "failed") evidence = evidence with { Observation = evidence.Observation with { ErrorEvents = 0 } };
        var envelope = suffix == "refused" ? Envelope() with { KrptId = "" } : Envelope();
        var sink = new AuditSink { OnPublish = (audit, _) => audit.EventType.EndsWith(suffix, StringComparison.Ordinal)
            ? Task.FromException(new IOException("private-sink", new Exception("private-inner"))) : Task.CompletedTask };
        var error = await Assert.ThrowsAsync<IOException>(() => Handler(evidence, sink).HandleAsync(envelope));
        Assert.Equal("Error-rate audit delivery failed.", error.Message);
        Assert.Null(error.InnerException);
        Assert.DoesNotContain("private-", error.ToString() + JsonSerializer.Serialize(sink.Attempts));
        Assert.Equal(suffix is "started" or "refused" ? 0 : 1, sink.Events.Count);
        Assert.All(sink.Events, audit => Assert.Equal("VALIDATING_SUPPLIED_EVIDENCE", audit.Status));
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task Cancellation_is_audited_with_independent_cancellable_token(bool preCancelled)
    {
        using var caller = new CancellationTokenSource();
        if (preCancelled) caller.Cancel();
        var sink = new AuditSink
        {
            OnPublish = (audit, token) =>
            {
                if (audit.Status == "CANCELLED")
                {
                    Assert.True(caller.IsCancellationRequested);
                    Assert.True(token.CanBeCanceled);
                    Assert.False(token.IsCancellationRequested);
                    Assert.NotEqual(caller.Token, token);
                }
                else caller.Cancel();
                return Task.CompletedTask;
            },
        };
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => Handler(Evidence(), sink).HandleAsync(Envelope(), caller.Token));
        Assert.Equal("CANCELLED", sink.Events[^1].Status);
        Assert.DoesNotContain(sink.Events, audit => audit.Status == "BREACH_SUPPORTED");
    }

    [Fact]
    public async Task Cancellation_audit_is_bounded_even_when_sink_ignores_token()
    {
        var pending = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
        var sink = new AuditSink { OnPublish = (_, _) => pending.Task };
        try
        {
            var operation = Handler(Evidence(), sink).HandleAsync(Envelope(), new CancellationToken(true));
            var exception = await Assert.ThrowsAnyAsync<OperationCanceledException>(() => operation.WaitAsync(KrptTestTimeouts.HarnessGuard));
            Assert.Contains("audit delivery timed out", exception.Message);
        }
        finally { pending.TrySetResult(true); }
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task Cancellation_audit_failure_is_sanitized_and_preserves_redacted_context(bool timesOut)
    {
        const string sensitive = "private\ncontext";
        var envelope = Envelope() with { CorrelationId = sensitive, KrptId = sensitive, CausationId = sensitive };
        var attempts = new List<KrptErrorRateAudit>();
        var logger = new RecordingLogger();
        var sink = new AuditSink
        {
            OnPublish = (audit, token) =>
            {
                attempts.Add(audit);
                Assert.True(token.CanBeCanceled);
                Assert.False(token.IsCancellationRequested);
                return Task.FromException(timesOut ? new TimeoutException(sensitive) : new IOException(sensitive));
            },
        };
        var error = await Record.ExceptionAsync(() =>
            new KrptErrorRateHandler(Evidence(), sink, logger).HandleAsync(envelope, new CancellationToken(true)));
        Assert.NotNull(error);
        if (timesOut) Assert.IsType<TimeoutException>(error);
        else Assert.IsType<IOException>(error);
        Assert.Null(error.InnerException);
        Assert.DoesNotContain(sensitive, error.ToString());
        var attempted = Assert.Single(attempts);
        Assert.Equal("krpt.error_rate.cancelled", attempted.EventType);
        Assert.Equal("CANCELLED", attempted.Status);
        Assert.Equal("invalid", attempted.CorrelationId);
        Assert.Equal("invalid", attempted.KrptId);
        Assert.Null(attempted.CausationId);
        Assert.Null(attempted.Detail);
        Assert.Equal(JsonSerializer.Serialize(attempted), Assert.Single(logger.Messages));
        Assert.Empty(sink.Events);
    }

    [Fact]
    public async Task Sensitive_labels_are_not_echoed()
    {
        const string sensitive = "private-label";
        var evidence = Evidence();
        evidence = evidence with
        {
            Policy = evidence.Policy with { ErrorClassification = sensitive, SourceSystem = sensitive },
            Observation = evidence.Observation with { ErrorClassification = sensitive },
        };
        var logger = new RecordingLogger();
        var sink = new AuditSink();
        var result = await new KrptErrorRateHandler(evidence, sink, logger).HandleAsync(Envelope());
        Assert.True(result.Executed);
        Assert.DoesNotContain(sensitive, JsonSerializer.Serialize(result));
        Assert.DoesNotContain(sensitive, JsonSerializer.Serialize(sink.Events));
        Assert.All(logger.Messages, message => Assert.DoesNotContain(sensitive, message));
    }

    [Fact]
    public async Task Malformed_metadata_is_refused_and_redacted_in_audit_and_logs()
    {
        string?[] malformed = [null, "", " ", "private\nmetadata", "private\0metadata",
            new string('x', 513), "private\uD800", "private\uDC00", "private\uD800x"];
        foreach (var value in malformed)
        {
            foreach (var field in new[] { "correlation", "krpt", "causation" })
            {
                if (field == "causation" && value is null) continue;
                var original = Envelope();
                var envelope = field switch
                {
                    "correlation" => original with { CorrelationId = value! },
                    "krpt" => original with { KrptId = value! },
                    _ => original with { CausationId = value },
                };
                var sink = new AuditSink();
                var logger = new RecordingLogger();
                var result = await new KrptErrorRateHandler(Evidence(), sink, logger).HandleAsync(envelope);
                Assert.False(result.Executed);
                Assert.Equal("INVALID_ENVELOPE", result.Detail);
                var audit = Assert.Single(sink.Events);
                Assert.Equal(field == "correlation" ? "invalid" : original.CorrelationId, audit.CorrelationId);
                Assert.Equal(field == "krpt" ? "invalid" : original.KrptId, audit.KrptId);
                Assert.Equal(field == "causation" ? null : original.CausationId, audit.CausationId);
                Assert.Equal(JsonSerializer.Serialize(audit), Assert.Single(logger.Messages));
                Assert.Null(audit.Detail);
            }
        }
    }

    [Theory]
    [InlineData(null)]
    [InlineData("source-\uD83D\uDE00")]
    public async Task External_unverified_claim_accepts_valid_unicode_and_optional_causation(string? causation)
    {
        var envelope = Envelope() with
        {
            Boundary = KrptBoundary.ExternalUnverifiedClaim,
            CorrelationId = new string('x', 510) + "\uD83D\uDE00",
            KrptId = "krpt-\uD83D\uDE00", CausationId = causation,
        };
        var sink = new AuditSink();
        var result = await Handler(Evidence(), sink).HandleAsync(envelope);
        Assert.True(result.Executed);
        Assert.All(sink.Events, audit =>
        {
            Assert.Equal(envelope.CorrelationId, audit.CorrelationId);
            Assert.Equal(envelope.KrptId, audit.KrptId);
            Assert.Equal(causation, audit.CausationId);
        });
        using var detail = JsonDocument.Parse(result.Detail!);
        Assert.False(detail.RootElement.GetProperty("sourceAuthenticityVerified").GetBoolean());
        Assert.False(detail.RootElement.GetProperty("policyAuthorityVerified").GetBoolean());
    }

    [Theory]
    [InlineData("organization")]
    [InlineData("entity")]
    [InlineData("source")]
    [InlineData("classification")]
    [InlineData("policy-reference")]
    [InlineData("observation-reference")]
    public async Task Matching_malformed_evidence_context_is_refused_without_echoing_values(string field)
    {
        string?[] malformed = [null, "", " ", "private\ncontext", "private\0context",
            new string('x', 513), "private\uD800", "private\uDC00", "private\uD800x"];
        foreach (var value in malformed)
        {
            var evidence = Evidence();
            var policy = evidence.Policy;
            var observation = evidence.Observation;
            var envelope = Envelope();
            switch (field)
            {
                case "organization":
                    policy = policy with { OrganizationId = value! };
                    observation = observation with { OrganizationId = value! };
                    envelope = envelope with { OrganizationId = value };
                    break;
                case "entity":
                    policy = policy with { EntityId = value! };
                    observation = observation with { EntityId = value! };
                    envelope = envelope with { EntityId = value };
                    break;
                case "source":
                    policy = policy with { ObservationSourceSystem = value! };
                    observation = observation with { SourceSystem = value! };
                    break;
                case "classification":
                    policy = policy with { ErrorClassification = value! };
                    observation = observation with { ErrorClassification = value! };
                    break;
                case "policy-reference":
                    policy = policy with { EvidenceReference = value! };
                    envelope = envelope with { PolicyReferences = [value!] };
                    break;
                case "observation-reference":
                    observation = observation with { EvidenceReference = value! };
                    envelope = envelope with { EvidenceReferences = [value!] };
                    break;
            }
            var sink = new AuditSink();
            var logger = new RecordingLogger();
            var result = await new KrptErrorRateHandler(new(policy, observation), sink, logger).HandleAsync(envelope);
            Assert.False(result.Executed);
            Assert.Equal(KrptRefusalReason.EvidenceMismatch, result.Refusal);
            Assert.Equal("INVALID_EVIDENCE", result.Detail);
            var audit = Assert.Single(sink.Events);
            Assert.Equal("krpt.error_rate.refused", audit.EventType);
            Assert.Equal("INVALID_EVIDENCE", audit.Status);
            Assert.Equal(envelope.CorrelationId, audit.CorrelationId);
            Assert.Equal(envelope.KrptId, audit.KrptId);
            Assert.Equal(envelope.CausationId, audit.CausationId);
            Assert.Null(audit.Detail);
            Assert.Equal(JsonSerializer.Serialize(audit), Assert.Single(logger.Messages));
            Assert.DoesNotContain("private", JsonSerializer.Serialize(result));
            Assert.DoesNotContain("private", Assert.Single(logger.Messages));
        }
    }

    [Fact]
    public async Task External_unverified_claim_preserves_false_trust_flags_and_strict_fraction()
    {
        var evidence = Evidence();
        evidence = evidence with
        {
            Policy = evidence.Policy with { Threshold = 0.3333333333333333333333333333m },
            Observation = evidence.Observation with { TotalEvents = 3, ErrorEvents = 1 },
        };
        var envelope = Envelope() with { Boundary = KrptBoundary.ExternalUnverifiedClaim };
        var sink = new AuditSink();
        var result = await Handler(evidence, sink).HandleAsync(envelope).WaitAsync(KrptTestTimeouts.HarnessGuard);
        Assert.True(result.Executed);
        using var json = JsonDocument.Parse(result.Detail!);
        var detail = json.RootElement;
        Assert.Equal("caller-supplied-unverified", detail.GetProperty("provenance").GetString());
        foreach (var flag in new[] { "sourceAuthenticityVerified", "policyAuthorityVerified", "windowCompletenessVerified", "errorClassificationVerified" })
            Assert.False(detail.GetProperty(flag).GetBoolean());
        Assert.Equal(3, detail.GetProperty("totalEvents").GetInt64());
        Assert.Equal(1, detail.GetProperty("errorEvents").GetInt64());
        Assert.True(detail.GetProperty("breached").GetBoolean());
        Assert.True(detail.GetProperty("assertionSupported").GetBoolean());
        var numerator = BigInteger.Parse("3333333333333333333333333333", CultureInfo.InvariantCulture);
        var denominator = BigInteger.Pow(10, 28);
        Assert.Equal(numerator.ToString(CultureInfo.InvariantCulture), detail.GetProperty("thresholdNumerator").GetString());
        Assert.Equal(denominator.ToString(CultureInfo.InvariantCulture), detail.GetProperty("thresholdDenominator").GetString());
        Assert.Equal(denominator.ToString(CultureInfo.InvariantCulture), detail.GetProperty("observedProduct").GetString());
        Assert.Equal((3 * numerator).ToString(CultureInfo.InvariantCulture), detail.GetProperty("thresholdProduct").GetString());
        Assert.Equal(BigInteger.One, denominator - 3 * numerator);
        Assert.Equal(2, sink.Events.Count);
        Assert.Equal("BREACH_SUPPORTED", sink.Events[^1].Status);
        Assert.Equal(result.Detail, sink.Events[^1].Detail);
    }

    [Fact]
    public async Task Risk_and_authorization_must_match_catalog()
    {
        var envelope = Envelope();
        Assert.Equal(KrptRisk.Medium, envelope.Risk);
        Assert.Equal(KrptAuthorization.Service, envelope.Authorization);
        foreach (var risk in Enum.GetValues<KrptRisk>().Append((KrptRisk)999))
        {
            if (risk == KrptRisk.Medium) continue;
            var sink = new AuditSink();
            Assert.False((await Handler(Evidence(), sink).HandleAsync(envelope with { Risk = risk })).Executed);
            Assert.Equal("INVALID_ENVELOPE", Assert.Single(sink.Events).Status);
        }
        foreach (var authorization in Enum.GetValues<KrptAuthorization>().Append((KrptAuthorization)999))
        {
            if (authorization == KrptAuthorization.Service) continue;
            var sink = new AuditSink();
            Assert.False((await Handler(Evidence(), sink).HandleAsync(envelope with { Authorization = authorization })).Executed);
            Assert.Equal("INVALID_ENVELOPE", Assert.Single(sink.Events).Status);
        }
    }

    [Theory]
    [InlineData("started")]
    [InlineData("completed")]
    [InlineData("failed")]
    [InlineData("refused")]
    public async Task Normal_audit_wait_honors_caller_even_when_sink_ignores_token(string suffix)
    {
        using var caller = new CancellationTokenSource();
        var entered = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
        var pending = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
        var sink = new AuditSink
        {
            OnPublish = (audit, _) =>
            {
                if (!audit.EventType.EndsWith(suffix, StringComparison.Ordinal)) return Task.CompletedTask;
                entered.TrySetResult(true);
                return pending.Task;
            },
        };
        var evidence = Evidence();
        if (suffix == "failed") evidence = evidence with { Observation = evidence.Observation with { ErrorEvents = 0 } };
        var envelope = suffix == "refused" ? Envelope() with { KrptId = "" } : Envelope();
        try
        {
            var operation = Handler(evidence, sink).HandleAsync(envelope, caller.Token);
            await entered.Task.WaitAsync(KrptTestTimeouts.HarnessGuard);
            caller.Cancel();
            var error = await Assert.ThrowsAnyAsync<OperationCanceledException>(() => operation.WaitAsync(KrptTestTimeouts.HarnessGuard));
            Assert.Equal(caller.Token, error.CancellationToken);
            Assert.Null(error.InnerException);
            Assert.False(pending.Task.IsCompleted);
            Assert.NotEqual(caller.Token, sink.Tokens[^1]);
            Assert.True(sink.Tokens[^1].CanBeCanceled);
            Assert.False(sink.Tokens[^1].IsCancellationRequested);
            Assert.Equal("CANCELLED", sink.Events[^1].Status);
            Assert.DoesNotContain(sink.Events, audit => audit.EventType.EndsWith(suffix, StringComparison.Ordinal));
        }
        finally { pending.TrySetResult(true); }
    }

    [Fact]
    public async Task Cancellation_during_logging_prevents_normal_publish()
    {
        using var caller = new CancellationTokenSource();
        var logger = new RecordingLogger { OnLog = caller.Cancel };
        var sink = new AuditSink();
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() =>
            new KrptErrorRateHandler(Evidence(), sink, logger).HandleAsync(Envelope(), caller.Token));
        Assert.Equal("CANCELLED", Assert.Single(sink.Events).Status);
    }

    [Fact]
    public async Task Terminal_sink_cancellation_is_fresh_sanitized_and_bound_to_caller_token()
    {
        using var caller = new CancellationTokenSource();
        var raw = new OperationCanceledException("private-sink", new IOException("private-inner"));
        var sink = new AuditSink
        {
            OnPublish = (audit, _) =>
            {
                if (audit.Status == "CANCELLED") return Task.FromException(raw);
                caller.Cancel();
                return Task.CompletedTask;
            },
        };
        var error = await Assert.ThrowsAsync<OperationCanceledException>(() =>
            Handler(Evidence(), sink).HandleAsync(Envelope(), caller.Token));
        Assert.NotSame(raw, error);
        Assert.Equal(caller.Token, error.CancellationToken);
        Assert.Null(error.InnerException);
        Assert.DoesNotContain("private-", error.ToString() + JsonSerializer.Serialize(sink.Attempts));
        Assert.Equal("CANCELLED", sink.Attempts[^1].Status);
        Assert.NotEqual(caller.Token, sink.Tokens[^1]);
        Assert.False(sink.Tokens[^1].IsCancellationRequested);
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task Provider_and_logger_errors_are_sanitized_without_inner_exceptions(bool loggerFails)
    {
        const string sensitive = "private-provider-token\nraw-error";
        Exception[] failures = [new IOException(sensitive), new TimeoutException(sensitive),
            new OperationCanceledException(sensitive), new InvalidOperationException(sensitive),
            new ArgumentException(sensitive)];
        foreach (var failure in failures)
        {
            var sink = new AuditSink { OnPublish = (_, _) => loggerFails ? Task.CompletedTask : Task.FromException(failure) };
            var logger = new RecordingLogger { OnLog = () => { if (loggerFails) throw failure; } };
            var error = await Record.ExceptionAsync(() => new KrptErrorRateHandler(Evidence(), sink, logger).HandleAsync(Envelope()));
            Assert.NotNull(error);
            Assert.DoesNotContain(sensitive, error.ToString());
            Assert.Null(error.InnerException);
            if (loggerFails) Assert.IsType<InvalidOperationException>(error);
            else if (failure is IOException) Assert.IsType<IOException>(error);
            else if (failure is TimeoutException) Assert.IsType<TimeoutException>(error);
            else if (failure is OperationCanceledException) Assert.IsType<OperationCanceledException>(error);
            else Assert.IsType<InvalidOperationException>(error);
            Assert.DoesNotContain(sink.Events, audit => audit.Status == "BREACH_SUPPORTED");
            Assert.All(logger.Messages, message => Assert.DoesNotContain(sensitive, message));
            if (loggerFails)
            {
                var audit = Assert.Single(sink.Events);
                Assert.Equal("LOGGING_FAILED", audit.Status);
                Assert.Equal("krpt.error_rate.failed", audit.EventType);
                Assert.Null(audit.Detail);
            }
        }
    }

    [Theory]
    [InlineData(1, false)]
    [InlineData(2, false)]
    [InlineData(1, true)]
    public async Task Logger_failure_attempts_redacted_failure_audit_and_never_returns_success(int failOnCall, bool sinkFails)
    {
        var calls = 0;
        var logger = new RecordingLogger
        {
            OnLog = () =>
            {
                if (++calls == failOnCall) throw new IOException("private-logger", new Exception("private-inner"));
            },
        };
        var sink = new AuditSink
        {
            OnPublish = (_, _) => sinkFails
                ? Task.FromException(new IOException("private-sink", new Exception("private-inner")))
                : Task.CompletedTask,
        };
        var envelope = Envelope();
        var error = await Record.ExceptionAsync(() =>
            new KrptErrorRateHandler(Evidence(), sink, logger).HandleAsync(envelope));
        Assert.NotNull(error);
        Assert.Null(error.InnerException);
        Assert.DoesNotContain("private-", error.ToString() + JsonSerializer.Serialize(sink.Attempts) + string.Join("", logger.Messages));
        Assert.Equal(failOnCall, sink.Attempts.Count);
        var failure = sink.Attempts[^1];
        Assert.Equal("krpt.error_rate.failed", failure.EventType);
        Assert.Equal("LOGGING_FAILED", failure.Status);
        Assert.Null(failure.Detail);
        Assert.Equal(envelope.CorrelationId, failure.CorrelationId);
        Assert.Equal(envelope.CausationId, failure.CausationId);
        Assert.DoesNotContain(sink.Events, audit => audit.Status == "BREACH_SUPPORTED");
    }

    [Fact]
    public void Typed_audit_sink_is_mandatory() => Assert.Throws<ArgumentNullException>(() =>
        new KrptErrorRateHandler(Evidence(), null!, NullLogger<KrptErrorRateHandler>.Instance));
}
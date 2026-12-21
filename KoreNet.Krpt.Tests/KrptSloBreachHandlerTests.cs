using System.Globalization;
using System.Numerics;
using System.Text.Json;
using KoreNet.Common.Krpt;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptSloBreachHandlerTests
{
    private static readonly DateTimeOffset Start = new(2026, 9, 1, 0, 0, 0, TimeSpan.Zero);
    private static readonly DateTimeOffset End = Start.AddDays(1);

    private sealed class RecordingLogger : ILogger<KrptSloBreachHandler>
    {
        public List<string> Messages { get; } = [];
        public IDisposable? BeginScope<TState>(TState state) where TState : notnull => null;
        public bool IsEnabled(LogLevel logLevel) => true;
        public void Log<TState>(LogLevel logLevel, EventId eventId, TState state,
            Exception? exception, Func<TState, Exception?, string> formatter) =>
            Messages.Add(formatter(state, exception));
    }

    private sealed class AuditSink(int failOn = 0) : IKrptSloBreachAuditSink
    {
        public List<KrptSloBreachAudit> Events { get; } = [];
        public Task PublishAsync(KrptSloBreachAudit audit, CancellationToken ct)
        {
            ct.ThrowIfCancellationRequested();
            if (Events.Count + 1 == failOn) throw new IOException("Audit unavailable");
            Events.Add(audit);
            return Task.CompletedTask;
        }
    }

    private static KrptSloBreachEvidence Evidence() => new(
        new("policy:1", "policy-store", "org", "service", "availability", "requests",
            0.99m, Start, End),
        new("observation:1", "metrics-store", "org", "service", "availability", "requests",
            100, 2, Start, End, End, true));

    private static KrptEnvelope Envelope() => KrptConformanceTests.EnvelopeFor(
        KrptConformanceTests.LoadRegistry().Get(KrptSloBreachHandler.Id), KrptExecutionMode.Validate) with
    {
        OrganizationId = "org", EntityId = "service", CreatedAt = End,
        EvidenceReferences = ["observation:1"], PolicyReferences = ["policy:1"],
        Boundary = KrptBoundary.InternalTruth, CausationId = "source-event",
    };

    private static KrptSloBreachHandler Handler(KrptSloBreachEvidence evidence, AuditSink sink) =>
        new(evidence, sink, NullLogger<KrptSloBreachHandler>.Instance);

    [Theory]
    [InlineData("0.99", 100, 2, true)]
    [InlineData("0.99", 100, 1, false)]
    [InlineData("0.99", 100, 0, false)]
    [InlineData("1", 100, 1, true)]
    [InlineData("1", 100, 0, false)]
    [InlineData("0", 100, 100, false)]
    [InlineData("0.6666666666666666666666666667", 3, 1, true)]
    [InlineData("0.6666666666666666666666666666", 3, 1, false)]
    [InlineData("0.9999999999999999999999999999", long.MaxValue, 1, true)]
    [InlineData("0.9999999999999999999999999999", long.MaxValue, 0, false)]
    [InlineData("0.0000000000000000000000000001", long.MaxValue, long.MaxValue, true)]
    [InlineData("0.0000000000000000000000000001", long.MaxValue, long.MaxValue - 1, false)]
    [InlineData("0.5", long.MaxValue, long.MaxValue / 2, false)]
    [InlineData("0.5", long.MaxValue, long.MaxValue / 2 + 1, true)]
    [InlineData("0.5", long.MaxValue - 1, (long.MaxValue - 1) / 2, false)]
    [InlineData("0", long.MaxValue, long.MaxValue, false)]
    [InlineData("1", long.MaxValue, long.MaxValue, true)]
    [InlineData("1.0000000000000000000000000000", long.MaxValue, 1, true)]
    [InlineData("0.0000000000000000000000000000", long.MaxValue, long.MaxValue, false)]
    [InlineData("0.9900", 100, 1, false)]
    public async Task Exact_comparison_distinguishes_breach_from_equality(string objective, long total,
        long bad, bool breached)
    {
        var evidence = Evidence();
        evidence = evidence with
        {
            Policy = evidence.Policy with { Objective = decimal.Parse(objective, CultureInfo.InvariantCulture) },
            Observation = evidence.Observation with { TotalEvents = total, BadEvents = bad },
        };
        var sink = new AuditSink();
        var envelope = Envelope();
        var dispatcher = new KrptDispatcher(KrptConformanceTests.LoadRegistry(), [Handler(evidence, sink)]);
        var result = await dispatcher.DispatchAsync(envelope);
        Assert.Equal(breached, result.Executed);
        using var document = JsonDocument.Parse(result.Detail!);
        var detail = document.RootElement;
        Assert.Equal(breached, detail.GetProperty("breached").GetBoolean());
        Assert.Equal(!breached, detail.GetProperty("compliant").GetBoolean());
        Assert.Equal(breached, detail.GetProperty("assertionSupported").GetBoolean());
        Assert.Equal(evidence.Policy.Objective!.Value, detail.GetProperty("objective").GetDecimal());
        Assert.Equal(total, detail.GetProperty("totalEvents").GetInt64());
        Assert.Equal(bad, detail.GetProperty("badEvents").GetInt64());
        Assert.False(detail.GetProperty("sourceAuthenticityVerified").GetBoolean());
        var digits = objective.Replace(".", "", StringComparison.Ordinal);
        var scale = objective.Contains('.') ? objective.Length - objective.IndexOf('.') - 1 : 0;
        var denominator = BigInteger.Pow(10, scale);
        var numerator = BigInteger.Parse(digits, CultureInfo.InvariantCulture);
        Assert.Equal(breached, (new BigInteger(total) - bad) * denominator < total * numerator);
        Assert.Equal(numerator.ToString(CultureInfo.InvariantCulture),
            detail.GetProperty("objectiveNumerator").GetString());
        Assert.Equal(denominator.ToString(CultureInfo.InvariantCulture),
            detail.GetProperty("objectiveDenominator").GetString());
        Assert.Equal(denominator.ToString(CultureInfo.InvariantCulture),
            detail.GetProperty("allowedBadDenominator").GetString());
        Assert.Equal((total * (denominator - numerator)).ToString(CultureInfo.InvariantCulture),
            detail.GetProperty("allowedBadNumerator").GetString());
        Assert.Equal(2, sink.Events.Count);
        Assert.Equal(result.Detail, sink.Events[^1].Detail);
        Assert.All(sink.Events, audit =>
        {
            Assert.Equal(envelope.CorrelationId, audit.CorrelationId);
            Assert.Equal(envelope.CausationId, audit.CausationId);
            Assert.Equal(envelope.KrptId, audit.KrptId);
            Assert.Equal(KrptSloBreachHandler.Id, audit.TriggerId);
            Assert.Equal(TimeSpan.Zero, audit.TimestampUtc.Offset);
        });
    }

    [Fact]
    public async Task Invalid_or_incomplete_evidence_is_refused_without_calculation()
    {
        var evidence = Evidence();
        var policy = evidence.Policy;
        var observation = evidence.Observation;
        KrptSloBreachEvidence[] invalid =
        [
            evidence with { Policy = null! }, evidence with { Observation = null! },
            evidence with { Policy = policy with { Objective = null } },
            evidence with { Policy = policy with { Objective = -0.01m } },
            evidence with { Policy = policy with { Objective = 1.01m } },
            evidence with { Policy = policy with { OrganizationId = "other" } },
            evidence with { Policy = policy with { EntityId = "other" } },
            evidence with { Policy = policy with { SourceSystem = "" } },
            evidence with { Policy = policy with { WindowStartUtc = End } },
            evidence with { Policy = policy with { WindowStartUtc = default } },
            evidence with { Policy = policy with { WindowStartUtc = End.AddTicks(1) } },
            evidence with { Policy = policy with { WindowEndUtc = default } },
            evidence with { Policy = policy with { WindowEndUtc = End.ToOffset(TimeSpan.FromHours(1)) } },
            evidence with { Policy = policy with { SloName = " " }, Observation = observation with { SloName = " " } },
            evidence with { Policy = policy with { Sli = " " }, Observation = observation with { Sli = " " } },
            evidence with { Policy = policy with { EvidenceReference = "other" } },
            evidence with { Observation = observation with { TotalEvents = null } },
            evidence with { Observation = observation with { TotalEvents = 0 } },
            evidence with { Observation = observation with { TotalEvents = -1 } },
            evidence with { Observation = observation with { BadEvents = null } },
            evidence with { Observation = observation with { BadEvents = -1 } },
            evidence with { Observation = observation with { BadEvents = 101 } },
            evidence with { Observation = observation with { BadEvents = long.MaxValue, TotalEvents = long.MaxValue - 1 } },
            evidence with { Observation = observation with { BadEvents = long.MinValue } },
            evidence with { Observation = observation with { TotalEvents = long.MinValue } },
            evidence with { Observation = observation with { CompleteWindow = null } },
            evidence with { Observation = observation with { CompleteWindow = false } },
            evidence with { Observation = observation with { SloName = "other" } },
            evidence with { Observation = observation with { Sli = "other" } },
            evidence with { Observation = observation with { EntityId = "other" } },
            evidence with { Observation = observation with { OrganizationId = "other" } },
            evidence with { Observation = observation with { SourceSystem = "" } },
            evidence with { Observation = observation with { EvidenceReference = "other" } },
            evidence with { Observation = observation with { WindowStartUtc = Start.AddTicks(1) } },
            evidence with { Observation = observation with { WindowStartUtc = Start.ToOffset(TimeSpan.FromHours(1)) } },
            evidence with { Observation = observation with { WindowEndUtc = End.AddTicks(1) } },
            evidence with { Observation = observation with { WindowEndUtc = End.ToOffset(TimeSpan.FromHours(1)) } },
            evidence with { Observation = observation with { CapturedAtUtc = default } },
            evidence with { Observation = observation with { CapturedAtUtc = End.ToOffset(TimeSpan.FromHours(1)) } },
            evidence with { Observation = observation with { CapturedAtUtc = End.AddTicks(-1) } },
            evidence with { Observation = observation with { CapturedAtUtc = End.AddTicks(1) } },
        ];
        foreach (var item in invalid)
        {
            var sink = new AuditSink();
            var result = await Handler(item, sink).HandleAsync(Envelope());
            Assert.False(result.Executed);
            Assert.Equal(KrptRefusalReason.EvidenceMismatch, result.Refusal);
            Assert.Equal("INVALID_EVIDENCE", Assert.Single(sink.Events).Status);
            Assert.Equal("INVALID_EVIDENCE", result.Detail);
            Assert.Null(sink.Events[0].Detail);
        }
    }

    [Theory]
    [InlineData(2, false)]
    [InlineData(1, false)]
    [InlineData(2, true)]
    public async Task Evidence_labels_are_not_exposed_in_results_audits_or_logs(long bad, bool invalid)
    {
        const string sensitive = "private-label-account-token";
        var evidence = Evidence();
        evidence = evidence with
        {
            Policy = evidence.Policy with
            {
                EvidenceReference = sensitive + "-policy", SourceSystem = sensitive + "-source",
                OrganizationId = sensitive + "-org", EntityId = sensitive + "-entity",
                SloName = sensitive + "-slo", Sli = sensitive + "-sli",
            },
            Observation = evidence.Observation with
            {
                EvidenceReference = sensitive + "-observation", SourceSystem = sensitive + "-metrics",
                OrganizationId = sensitive + "-org", EntityId = sensitive + "-entity",
                SloName = sensitive + "-slo", Sli = sensitive + "-sli",
                BadEvents = bad, CompleteWindow = !invalid,
            },
        };
        var envelope = Envelope() with
        {
            OrganizationId = evidence.Policy.OrganizationId, EntityId = evidence.Policy.EntityId,
            PolicyReferences = [evidence.Policy.EvidenceReference],
            EvidenceReferences = [evidence.Observation.EvidenceReference],
        };
        var sink = new AuditSink();
        var logger = new RecordingLogger();
        var result = await new KrptSloBreachHandler(evidence, sink, logger).HandleAsync(envelope);
        Assert.Equal(!invalid && bad == 2, result.Executed);
        Assert.Equal(invalid ? 1 : 2, sink.Events.Count);
        Assert.Equal(sink.Events.Count, logger.Messages.Count);
        Assert.DoesNotContain(sensitive, JsonSerializer.Serialize(result));
        Assert.DoesNotContain(sensitive, JsonSerializer.Serialize(sink.Events));
        Assert.All(logger.Messages, message => Assert.DoesNotContain(sensitive, message));
    }

    [Theory]
    [InlineData(null)]
    [InlineData("")]
    [InlineData(" \t\r\n")]
    public async Task Missing_evidence_labels_are_refused(string? missing)
    {
        var evidence = Evidence();
        KrptSloBreachEvidence[] invalid =
        [
            evidence with { Policy = evidence.Policy with { EvidenceReference = missing! } },
            evidence with { Observation = evidence.Observation with { EvidenceReference = missing! } },
            evidence with { Policy = evidence.Policy with { SourceSystem = missing! } },
            evidence with { Observation = evidence.Observation with { SourceSystem = missing! } },
            evidence with { Policy = evidence.Policy with { SloName = missing! } },
            evidence with { Observation = evidence.Observation with { SloName = missing! } },
            evidence with { Policy = evidence.Policy with { Sli = missing! } },
            evidence with { Observation = evidence.Observation with { Sli = missing! } },
        ];
        foreach (var item in invalid)
        {
            var sink = new AuditSink();
            var result = await Handler(item, sink).HandleAsync(Envelope());
            Assert.False(result.Executed);
            Assert.Equal("INVALID_EVIDENCE", result.Detail);
            Assert.Null(Assert.Single(sink.Events).Detail);
        }
    }

    [Theory]
    [InlineData(1)]
    [InlineData(TimeSpan.TicksPerDay * 30)]
    public async Task Explicit_matching_window_is_used_without_an_assumed_duration(long windowTicks)
    {
        var windowEnd = Start.AddTicks(windowTicks);
        var capturedAt = windowEnd.AddTicks(1);
        var evidence = Evidence();
        evidence = evidence with
        {
            Policy = evidence.Policy with { WindowEndUtc = windowEnd },
            Observation = evidence.Observation with { WindowEndUtc = windowEnd, CapturedAtUtc = capturedAt },
        };
        var sink = new AuditSink();
        var result = await Handler(evidence, sink).HandleAsync(Envelope() with { CreatedAt = capturedAt });
        Assert.True(result.Executed);
        Assert.Equal("BREACH_SUPPORTED", sink.Events[^1].Status);
    }

    [Fact]
    public async Task Envelope_binding_and_provenance_are_required()
    {
        var envelope = Envelope();
        KrptEnvelope[] invalid =
        [
            envelope with { TriggerId = "other" }, envelope with { Domain = "other" },
            envelope with { Kind = KrptKind.Command }, envelope with { CorrelationId = "" },
            envelope with { KrptId = "" }, envelope with { OrganizationId = null },
            envelope with { EntityId = null }, envelope with { CreatedAt = default },
            envelope with { OrganizationId = " " }, envelope with { EntityId = " " },
            envelope with { CreatedAt = End.ToOffset(TimeSpan.FromHours(1)) },
            envelope with { EvidenceReferences = null! }, envelope with { PolicyReferences = null! },
            envelope with { EvidenceReferences = [] }, envelope with { PolicyReferences = [] },
            envelope with { EvidenceReferences = ["observation:1", "observation:1"] },
            envelope with { PolicyReferences = ["policy:1", "policy:1"] },
            envelope with { Boundary = KrptBoundary.ExternalVerifiedFact },
            envelope with { Boundary = (KrptBoundary)999 },
        ];
        foreach (var item in invalid)
        {
            var sink = new AuditSink();
            Assert.False((await Handler(Evidence(), sink).HandleAsync(item)).Executed);
            Assert.Single(sink.Events);
        }
    }

    [Fact]
    public async Task Every_nonvalidate_mode_is_refused()
    {
        foreach (var mode in Enum.GetValues<KrptExecutionMode>().Append((KrptExecutionMode)999))
        {
            if (mode == KrptExecutionMode.Validate) continue;
            var sink = new AuditSink();
            Assert.False((await Handler(Evidence(), sink).HandleAsync(Envelope() with { ExecutionMode = mode })).Executed);
            Assert.Equal("UNSUPPORTED_MODE", Assert.Single(sink.Events).Status);
        }
    }

    [Theory]
    [InlineData(1)]
    [InlineData(2)]
    public async Task Audit_failure_prevents_success(int failOn)
    {
        await Assert.ThrowsAsync<IOException>(() => Handler(Evidence(), new AuditSink(failOn)).HandleAsync(Envelope()));
    }

    [Fact]
    public async Task Cancellation_and_catalog_observe_default_are_preserved()
    {
        var sink = new AuditSink();
        var handler = Handler(Evidence(), sink);
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => handler.HandleAsync(Envelope(), new CancellationToken(true)));
        var registry = KrptConformanceTests.LoadRegistry();
        Assert.Equal(KrptExecutionMode.Observe, registry.Get(handler.TriggerId).Mode);
        var dispatcher = new KrptDispatcher(registry, [handler]);
        Assert.Equal(KrptRefusalReason.ObserveMode,
            (await dispatcher.DispatchAsync(Envelope() with { ExecutionMode = KrptExecutionMode.Observe })).Refusal);
        Assert.Empty(sink.Events);
    }
}
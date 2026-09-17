using System.Text.Json;
using KoreNet.Common.Krpt;
using KoreReconcile.Core.Validation;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptUetrBoundaryAdditionalTests
{
    private const string Uetr = "123e4567-e89b-42d3-a456-426614174000";
    private const string OtherUetr = "123e4567-e89b-42d3-a456-426614174001";
    private static readonly DateTimeOffset Timestamp = new(2026, 9, 11, 0, 0, 0, TimeSpan.Zero);

    private sealed class Sink : IKrptUetrAuditSink
    {
        public List<KrptUetrAudit> Events { get; } = [];
        public List<KrptUetrAudit> Attempts { get; } = [];
        public IOException? FinalFailure { get; init; }

        public Task PublishAsync(KrptUetrAudit audit, CancellationToken ct)
        {
            ct.ThrowIfCancellationRequested();
            Attempts.Add(audit);
            if (Attempts.Count == 2 && FinalFailure is not null)
                return Task.FromException(FinalFailure);
            Events.Add(audit);
            return Task.CompletedTask;
        }
    }

    private static KrptUetrComparisonEvidence Evidence(bool unmatched) => new(
        new(Uetr, "source-record-1", "internal", "tenant-a", "transaction-1", Timestamp.AddMinutes(-1)),
        new(unmatched ? OtherUetr : Uetr, "source-record-2", "statement", "tenant-a", "transaction-1", Timestamp.AddSeconds(-1)));

    private static KrptEnvelope Envelope(bool unmatched) => KrptConformanceTests.EnvelopeFor(
        KrptConformanceTests.LoadRegistry().Get(unmatched ? KrptUetrUnmatchedHandler.Id : KrptUetrMatchedHandler.Id),
        KrptExecutionMode.Validate) with
    {
        OrganizationId = "tenant-a", EntityId = "transaction-1", CreatedAt = Timestamp,
        EvidenceReferences = ["source-record-1", "source-record-2"], CausationId = "request-cause",
        AuditClassification = "FINANCIAL", DataClassification = "RESTRICTED",
    };

    private static IKrptTriggerHandler Handler(bool unmatched, KrptUetrComparisonEvidence evidence, Sink sink) =>
        unmatched
            ? new KrptUetrUnmatchedHandler(evidence, sink, NullLogger<KrptUetrMatchedHandler>.Instance)
            : new KrptUetrMatchedHandler(evidence, sink, NullLogger<KrptUetrMatchedHandler>.Instance);

    private static void AssertEvidenceRefused(KrptDispatchResult result, Sink sink, KrptEnvelope envelope)
    {
        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.EvidenceMismatch, result.Refusal);
        Assert.Equal(envelope.TriggerId, result.TriggerId);
        Assert.Equal(envelope.CorrelationId, result.CorrelationId);
        Assert.Collection(sink.Events,
            audit =>
            {
                Assert.Equal("krpt.uetr.started", audit.EventType);
                Assert.Equal("VALIDATING_SUPPLIED_EVIDENCE", audit.Status);
            },
            audit =>
            {
                Assert.Equal("krpt.uetr.failed", audit.EventType);
                Assert.Equal("INVALID_EVIDENCE", audit.Status);
            });
        Assert.All(sink.Events, audit =>
        {
            Assert.Equal(envelope.TriggerId, audit.TriggerId);
            Assert.Equal(envelope.CorrelationId, audit.CorrelationId);
            Assert.Equal(envelope.CausationId, audit.CausationId);
            Assert.Equal(TimeSpan.Zero, audit.TimestampUtc.Offset);
        });
    }

    [Theory]
    [InlineData("\u00a0" + Uetr + "\u2003", true, "None")]
    [InlineData("\u00a0" + OtherUetr + "\u2003", false, "ValueMismatch")]
    [InlineData("123e4567-\u00a0e89b-42d3-a456-426614174000", false, "ObservedInvalid")]
    public async Task Unicode_whitespace_normalization_matches_validator_without_fabricating_matches(
        string observed, bool expectedMatch, string expectedMismatch)
    {
        var evidence = Evidence(false);
        evidence = evidence with { Observed = evidence.Observed with { Value = observed } };
        var comparison = new UetrValidator(NullLogger<UetrValidator>.Instance).Compare(Uetr, observed);
        var sink = new Sink();

        var result = await Handler(false, evidence, sink).HandleAsync(Envelope(false));

        Assert.Equal(expectedMatch, comparison.IsMatch);
        Assert.Equal(expectedMismatch, comparison.MismatchType.ToString());
        Assert.Equal(expectedMatch, result.Executed);
        Assert.Equal(expectedMatch ? KrptRefusalReason.None : KrptRefusalReason.EvidenceMismatch, result.Refusal);
        using var detail = JsonDocument.Parse(result.Detail!);
        Assert.Equal(comparison.IsMatch, detail.RootElement.GetProperty("matched").GetBoolean());
        Assert.Equal(expectedMatch, detail.RootElement.GetProperty("assertionSupported").GetBoolean());
        Assert.Equal(expectedMismatch, detail.RootElement.GetProperty("mismatchType").GetString());
        Assert.False(detail.RootElement.GetProperty("settlementVerified").GetBoolean());
        Assert.Equal("caller-supplied-unverified", detail.RootElement.GetProperty("provenance").GetString());
        Assert.Equal(Uetr, evidence.Canonical.Value);
        Assert.Equal(observed, evidence.Observed.Value);
        Assert.Equal(2, sink.Events.Count);
        Assert.Equal(expectedMatch ? "krpt.uetr.completed" : "krpt.uetr.failed", sink.Events[^1].EventType);
        Assert.Equal(expectedMatch ? "IDENTIFIERS_MATCH" : expectedMismatch, sink.Events[^1].Status);
    }

    [Theory]
    [InlineData(false, "evidence")]
    [InlineData(true, "evidence")]
    [InlineData(false, "canonical")]
    [InlineData(true, "canonical")]
    [InlineData(false, "observed")]
    [InlineData(true, "observed")]
    public async Task Null_evidence_or_observation_is_refused_and_audited(bool unmatched, string missing)
    {
        var evidence = Evidence(unmatched);
        evidence = missing switch
        {
            "evidence" => null!,
            "canonical" => evidence with { Canonical = null! },
            _ => evidence with { Observed = null! },
        };
        var sink = new Sink();
        var envelope = Envelope(unmatched);

        var result = await Handler(unmatched, evidence, sink).HandleAsync(envelope);

        AssertEvidenceRefused(result, sink, envelope);
    }

    [Theory]
    [InlineData(false, "not-a-uuid")]
    [InlineData(true, "not-a-uuid")]
    [InlineData(false, "123e4567-e89b-42d3-a456-42661417400")]
    [InlineData(true, "123e4567-e89b-42d3-a456-42661417400")]
    [InlineData(false, "123e4567-e89b-42d3-a456-42661417400g")]
    [InlineData(true, "123e4567-e89b-42d3-a456-42661417400g")]
    public async Task Malformed_canonical_never_supports_either_assertion(bool unmatched, string canonical)
    {
        var evidence = Evidence(unmatched);
        evidence = evidence with { Canonical = evidence.Canonical with { Value = canonical } };
        var sink = new Sink();

        var result = await Handler(unmatched, evidence, sink).HandleAsync(Envelope(unmatched));

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.EvidenceMismatch, result.Refusal);
        using var detail = JsonDocument.Parse(result.Detail!);
        Assert.False(detail.RootElement.GetProperty("matched").GetBoolean());
        Assert.False(detail.RootElement.GetProperty("assertionSupported").GetBoolean());
        Assert.False(detail.RootElement.GetProperty("settlementVerified").GetBoolean());
        Assert.Equal("CanonicalInvalid", detail.RootElement.GetProperty("mismatchType").GetString());
        Assert.Equal(2, sink.Events.Count);
        Assert.Equal("krpt.uetr.failed", sink.Events[^1].EventType);
        Assert.Equal("CanonicalInvalid", sink.Events[^1].Status);
        Assert.DoesNotContain(canonical, result.Detail!);
        Assert.DoesNotContain(canonical, JsonSerializer.Serialize(sink.Events));
        Assert.Equal(canonical, evidence.Canonical.Value);
    }

    [Theory]
    [InlineData(false, "null")]
    [InlineData(true, "null")]
    [InlineData(false, "empty")]
    [InlineData(true, "empty")]
    [InlineData(false, "one")]
    [InlineData(true, "one")]
    [InlineData(false, "three")]
    [InlineData(true, "three")]
    [InlineData(false, "duplicate")]
    [InlineData(true, "duplicate")]
    [InlineData(false, "unbound")]
    [InlineData(true, "unbound")]
    public async Task Envelope_requires_exactly_two_distinct_bound_references(bool unmatched, string defect)
    {
        var envelope = Envelope(unmatched) with
        {
            EvidenceReferences = defect switch
            {
                "null" => null!,
                "empty" => [],
                "one" => ["source-record-1"],
                "three" => ["source-record-1", "source-record-2", "source-record-3"],
                "duplicate" => ["source-record-1", "source-record-1"],
                _ => ["source-record-1", "source-record-3"],
            },
        };
        var sink = new Sink();

        var result = await Handler(unmatched, Evidence(unmatched), sink).HandleAsync(envelope);

        AssertEvidenceRefused(result, sink, envelope);
    }

    [Theory]
    [InlineData(false, "canonical-future")]
    [InlineData(true, "canonical-future")]
    [InlineData(false, "canonical-offset")]
    [InlineData(true, "canonical-offset")]
    [InlineData(false, "canonical-default")]
    [InlineData(true, "canonical-default")]
    [InlineData(false, "observed-default")]
    [InlineData(true, "observed-default")]
    [InlineData(true, "observed-future")]
    [InlineData(true, "observed-offset")]
    [InlineData(false, "envelope-offset")]
    [InlineData(true, "envelope-offset")]
    [InlineData(false, "envelope-default")]
    [InlineData(true, "envelope-default")]
    public async Task Timestamps_require_explicit_utc_and_observations_no_later_than_envelope(bool unmatched, string defect)
    {
        var evidence = Evidence(unmatched);
        var envelope = Envelope(unmatched);
        evidence = defect switch
        {
            "canonical-future" => evidence with { Canonical = evidence.Canonical with { ObservedAtUtc = Timestamp.AddTicks(1) } },
            "canonical-offset" => evidence with { Canonical = evidence.Canonical with { ObservedAtUtc = evidence.Canonical.ObservedAtUtc.ToOffset(TimeSpan.FromHours(2)) } },
            "canonical-default" => evidence with { Canonical = evidence.Canonical with { ObservedAtUtc = default } },
            "observed-default" => evidence with { Observed = evidence.Observed with { ObservedAtUtc = default } },
            "observed-future" => evidence with { Observed = evidence.Observed with { ObservedAtUtc = Timestamp.AddTicks(1) } },
            "observed-offset" => evidence with { Observed = evidence.Observed with { ObservedAtUtc = evidence.Observed.ObservedAtUtc.ToOffset(TimeSpan.FromHours(-2)) } },
            _ => evidence,
        };
        envelope = defect switch
        {
            "envelope-offset" => envelope with { CreatedAt = Timestamp.ToOffset(TimeSpan.FromHours(2)) },
            "envelope-default" => envelope with { CreatedAt = default },
            _ => envelope,
        };
        var sink = new Sink();

        var result = await Handler(unmatched, evidence, sink).HandleAsync(envelope);

        AssertEvidenceRefused(result, sink, envelope);
    }

    [Theory]
    [InlineData(false, 0)]
    [InlineData(true, 0)]
    [InlineData(false, -1)]
    [InlineData(true, -1)]
    public async Task Observations_at_or_one_tick_before_envelope_are_accepted(bool unmatched, int ticks)
    {
        var evidence = Evidence(unmatched);
        evidence = evidence with
        {
            Canonical = evidence.Canonical with { ObservedAtUtc = Timestamp.AddTicks(ticks) },
            Observed = evidence.Observed with { ObservedAtUtc = Timestamp.AddTicks(ticks) },
        };
        var sink = new Sink();

        var result = await Handler(unmatched, evidence, sink).HandleAsync(Envelope(unmatched));

        Assert.True(result.Executed);
        Assert.Equal(KrptRefusalReason.None, result.Refusal);
        using var detail = JsonDocument.Parse(result.Detail!);
        Assert.True(detail.RootElement.GetProperty("assertionSupported").GetBoolean());
        Assert.Equal(!unmatched, detail.RootElement.GetProperty("matched").GetBoolean());
        Assert.False(detail.RootElement.GetProperty("settlementVerified").GetBoolean());
        Assert.Equal(2, sink.Events.Count);
        Assert.Equal(unmatched ? "ValueMismatch" : "IDENTIFIERS_MATCH", sink.Events[^1].Status);
    }

    [Theory]
    [InlineData(false, true, "INVALID_EVIDENCE")]
    [InlineData(true, true, "INVALID_EVIDENCE")]
    [InlineData(true, false, "ValueMismatch")]
    public async Task Final_audit_failure_propagates_on_refusal_and_unmatched_paths(bool unmatched, bool invalidEvidence, string finalStatus)
    {
        var failure = new IOException("Private final audit delivery details");
        var sink = new Sink { FinalFailure = failure };
        var evidence = Evidence(unmatched);
        if (invalidEvidence) evidence = evidence with { Observed = null! };
        var envelope = Envelope(unmatched);

        var thrown = await Assert.ThrowsAsync<InvalidOperationException>(() => Handler(unmatched, evidence, sink).HandleAsync(envelope));

        Assert.DoesNotContain("Private", thrown.ToString());
        Assert.Null(thrown.InnerException);
        Assert.Equal("krpt.uetr.started", Assert.Single(sink.Events).EventType);
        Assert.Equal(2, sink.Attempts.Count);
        Assert.Equal("krpt.uetr.failed", sink.Attempts[^1].EventType);
        Assert.Equal(finalStatus, sink.Attempts[^1].Status);
        Assert.Equal(envelope.TriggerId, sink.Attempts[^1].TriggerId);
        Assert.Equal(envelope.CorrelationId, sink.Attempts[^1].CorrelationId);
        Assert.Equal(envelope.CausationId, sink.Attempts[^1].CausationId);
    }

    public static IEnumerable<object[]> ChangedEnvelopeFields()
    {
        foreach (var unmatched in new[] { false, true })
        foreach (var field in new[] { "kind", "risk", "authorization", "boundary", "version", "audit", "data", "idempotency" })
            yield return [unmatched, field];
    }

    [Theory]
    [MemberData(nameof(ChangedEnvelopeFields))]
    public async Task Direct_handlers_reject_changed_canonical_metadata(bool unmatched, string field)
    {
        var envelope = Envelope(unmatched);
        envelope = field switch
        {
            "kind" => envelope with { Kind = unmatched ? KrptKind.Event : KrptKind.Alert },
            "risk" => envelope with { Risk = KrptRisk.Low },
            "authorization" => envelope with { Authorization = KrptAuthorization.None },
            "boundary" => envelope with { Boundary = KrptBoundary.ExternalVerifiedFact },
            "version" => envelope with { Version = "2.0.0" },
            "audit" => envelope with { AuditClassification = "OPERATIONAL" },
            "data" => envelope with { DataClassification = "PUBLIC" },
            _ => envelope with { IdempotencyKey = " " },
        };
        var sink = new Sink();

        var result = await Handler(unmatched, Evidence(unmatched), sink).HandleAsync(envelope);

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.NotAuthorized, result.Refusal);
        var audit = Assert.Single(sink.Events);
        Assert.Equal("krpt.uetr.refused", audit.EventType);
        Assert.Equal("CATALOG_CONTRACT_CHANGED", audit.Status);
    }
}
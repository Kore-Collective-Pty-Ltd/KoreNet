using KoreNet.Common.Krpt;
using KoreReconcile.Core.Validation;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.Krpt.Tests;

/// <summary>
/// Why four of the eleven UETR triggers are implemented and seven are not.
///
/// The four that exist assert something about the supplied values themselves: two
/// identifiers match, they differ, one is absent, one is malformed. Each is decidable
/// from the request alone, which is why all four are bound to InternalTruth and why
/// the handlers record provenance as caller-supplied-unverified and settlementVerified
/// as false even when they succeed.
///
/// The seven that do not exist are claims about a UETR's lifecycle in the world:
/// created, received, status updated, expired, disputed, reconciled, settled. None is
/// decidable from the request, and the domain carries exactly one invariant - a UETR is
/// never fabricated. A handler that took the caller's word would turn an unverified
/// assertion into a FINANCIAL-classified audit record, which is precisely the artefact
/// a later reader treats as proof the event happened.
///
/// SETTLEMENT_EVIDENCE makes the missing requirement explicit rather than implicit: it
/// is the only trigger in the domain declaring ExternalVerifiedFact, the one boundary
/// the shipped pattern refuses outright. It is absent because the verified external
/// source it names does not exist - not because nobody reached it.
/// </summary>
public sealed class KrptUetrEvidenceBoundaryContractTests
{
    private static readonly string[] DecidableFromTheRequest =
    [
        "KRPT.UETR.MATCHED", "KRPT.UETR.UNMATCHED",
        "KRPT.UETR.MISSING", "KRPT.UETR.INVALID",
    ];

    private static readonly string[] ClaimsAboutTheWorld =
    [
        "KRPT.UETR.CREATED", "KRPT.UETR.RECEIVED", "KRPT.UETR.STATUS_UPDATED",
        "KRPT.UETR.SETTLEMENT_EVIDENCE", "KRPT.UETR.RECONCILIATION",
        "KRPT.UETR.EXPIRED", "KRPT.UETR.DISPUTED",
    ];

    private const string Uetr = "123e4567-e89b-42d3-a456-426614174000";
    private static readonly DateTimeOffset Timestamp = new(2026, 9, 11, 0, 0, 0, TimeSpan.Zero);

    public static TheoryData<string> EveryImplementedTrigger() => Data(DecidableFromTheRequest);

    public static TheoryData<string> EveryAbsentTrigger() => Data(ClaimsAboutTheWorld);

    private static TheoryData<string> Data(string[] triggerIds)
    {
        var data = new TheoryData<string>();
        foreach (var triggerId in triggerIds)
        {
            data.Add(triggerId);
        }

        return data;
    }

    private sealed class Sink : IKrptUetrAuditSink
    {
        public List<KrptUetrAudit> Events { get; } = [];

        public Task PublishAsync(KrptUetrAudit audit, CancellationToken ct)
        {
            Events.Add(audit);
            return Task.CompletedTask;
        }
    }

    [Theory]
    [MemberData(nameof(EveryImplementedTrigger))]
    public void An_implemented_uetr_trigger_is_bound_to_internal_truth(string triggerId)
    {
        var spec = KrptConformanceTests.LoadRegistry().Get(triggerId);

        Assert.Equal(KrptBoundary.InternalTruth, spec.Boundary);
        Assert.Equal("UETR", spec.Domain);
    }

    /// <summary>
    /// The domain names its own gap once. If a second trigger ever declares a verified
    /// external source, it needs the same scrutiny rather than inheriting this reasoning.
    /// </summary>
    [Fact]
    public void Settlement_evidence_is_the_only_uetr_trigger_demanding_a_verified_external_source()
    {
        var registry = KrptConformanceTests.LoadRegistry();

        var demanding = DecidableFromTheRequest.Concat(ClaimsAboutTheWorld)
            .Where(id => registry.Get(id).Boundary == KrptBoundary.ExternalVerifiedFact)
            .ToArray();

        Assert.Equal("KRPT.UETR.SETTLEMENT_EVIDENCE", Assert.Single(demanding));
    }

    /// <summary>
    /// The load-bearing one. A handler for SETTLEMENT_EVIDENCE could not be built on the
    /// shipped pattern even if someone tried: that pattern refuses every boundary except
    /// InternalTruth, and ExternalVerifiedFact is the boundary the trigger declares.
    /// </summary>
    [Fact]
    public async Task The_shipped_pattern_refuses_the_boundary_settlement_evidence_declares()
    {
        var registry = KrptConformanceTests.LoadRegistry();
        var declared = registry.Get("KRPT.UETR.SETTLEMENT_EVIDENCE").Boundary;
        var sink = new Sink();

        var envelope = KrptConformanceTests.EnvelopeFor(
            registry.Get(KrptUetrMatchedHandler.Id), KrptExecutionMode.Validate) with
        {
            OrganizationId = "tenant-a",
            EntityId = "transaction-1",
            CreatedAt = Timestamp,
            EvidenceReferences = ["source-record-1", "source-record-2"],
            AuditClassification = "FINANCIAL",
            DataClassification = "RESTRICTED",
            Boundary = declared,
        };
        var evidence = new KrptUetrComparisonEvidence(
            new(Uetr, "source-record-1", "internal", "tenant-a", "transaction-1", Timestamp.AddMinutes(-1)),
            new(Uetr, "source-record-2", "statement", "tenant-a", "transaction-1", Timestamp.AddSeconds(-1)));

        var result = await new KrptUetrMatchedHandler(evidence, sink, NullLogger<KrptUetrMatchedHandler>.Instance)
            .HandleAsync(envelope);

        Assert.False(result.Executed);
        Assert.Equal(KrptRefusalReason.NotAuthorized, result.Refusal);
        Assert.Equal("CATALOG_CONTRACT_CHANGED", Assert.Single(sink.Events).Status);
    }

    [Theory]
    [MemberData(nameof(EveryAbsentTrigger))]
    public void A_claim_about_the_world_has_no_handler(string triggerId)
    {
        Assert.DoesNotContain(triggerId, HandlerTriggerIds());
    }

    [Theory]
    [MemberData(nameof(EveryImplementedTrigger))]
    public void A_request_decidable_trigger_does_have_a_handler(string triggerId)
    {
        Assert.Contains(triggerId, HandlerTriggerIds());
    }

    private static string[] HandlerTriggerIds() =>
        new[] { typeof(KrptUetrMatchedHandler).Assembly, typeof(KrptDispatcher).Assembly }
            .Distinct()
            .SelectMany(assembly => assembly.GetTypes())
            .Where(type => !type.IsAbstract && typeof(IKrptTriggerHandler).IsAssignableFrom(type))
            .Select(type => (string?)type.GetField("Id")?.GetValue(null))
            .Where(id => id is not null)
            .Select(id => id!)
            .ToArray();
}

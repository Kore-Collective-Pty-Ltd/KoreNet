using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptPiiTests
{
    private static KrptEnvelope Envelope(string? dataClassification = "PII", string? koreId = null,
        string? actorId = null, string? entityId = null) => new()
    {
        TriggerId = "KRPT.IDENTITY.CREATED",
        KrptId = "krpt-identity-created-0001",
        Kind = KrptKind.Event,
        Domain = "IDENTITY",
        Version = "1.0.0",
        CorrelationId = "corr-identity-0001",
        IdempotencyKey = "idem-identity-0001",
        ExecutionMode = KrptExecutionMode.Validate,
        Risk = KrptRisk.Medium,
        Authorization = KrptAuthorization.Service,
        Boundary = KrptBoundary.InternalTruth,
        AuditClassification = "REGULATED",
        DataClassification = dataClassification,
        KoreId = koreId,
        ActorId = actorId,
        EntityId = entityId,
        CreatedAt = DateTimeOffset.UnixEpoch,
    };

    [Fact]
    public void Reference_is_deterministic_and_discloses_nothing()
    {
        const string koreId = "KOREID-9f2c4a17-6b83-4d21-9e55-0ac7134bb810";

        var first = KrptPii.Reference(koreId);

        Assert.Equal(first, KrptPii.Reference(koreId));
        Assert.NotEqual(first, KrptPii.Reference(koreId + "0"));
        Assert.StartsWith("pii:", first, StringComparison.Ordinal);
        Assert.DoesNotContain(koreId, first, StringComparison.Ordinal);
    }

    [Fact]
    public void Reference_of_absent_value_is_empty_not_a_digest_of_nothing()
    {
        Assert.Equal(string.Empty, KrptPii.Reference(null));
        Assert.Equal(string.Empty, KrptPii.Reference(string.Empty));
    }

    [Theory]
    [InlineData("KoreId")]
    [InlineData("ActorId")]
    [InlineData("EntityId")]
    public void Raw_subject_in_a_pii_payload_is_refused(string field)
    {
        const string subject = "KOREID-9f2c4a17-6b83-4d21-9e55-0ac7134bb810";
        var envelope = field switch
        {
            "KoreId" => Envelope(koreId: subject),
            "ActorId" => Envelope(actorId: subject),
            _ => Envelope(entityId: subject),
        };
        var payload = $$"""{"eventType":"krpt.identity.created","subject":"{{subject}}"}""";

        var error = Assert.Throws<InvalidOperationException>(() => KrptPii.AssertNoRawSubject(payload, envelope));

        Assert.Contains(field, error.Message, StringComparison.Ordinal);
        Assert.Contains("KRPT.IDENTITY.CREATED", error.Message, StringComparison.Ordinal);
        Assert.DoesNotContain(subject, error.Message, StringComparison.Ordinal);
    }

    [Fact]
    public void A_referenced_subject_passes()
    {
        const string subject = "KOREID-9f2c4a17-6b83-4d21-9e55-0ac7134bb810";
        var envelope = Envelope(koreId: subject, actorId: subject, entityId: subject);
        var payload = $$"""{"eventType":"krpt.identity.created","subject":"{{KrptPii.Reference(subject)}}"}""";

        KrptPii.AssertNoRawSubject(payload, envelope);
    }

    [Fact]
    public void A_non_pii_envelope_is_not_policed()
    {
        const string subject = "KOREID-9f2c4a17-6b83-4d21-9e55-0ac7134bb810";
        var envelope = Envelope(dataClassification: "INTERNAL", koreId: subject);

        KrptPii.AssertNoRawSubject($$"""{"subject":"{{subject}}"}""", envelope);
    }

    // A short identifier appears inside unrelated text constantly; policing it would
    // fail every audit rather than protect anyone.
    [Fact]
    public void A_subject_too_short_to_be_disclosure_does_not_trip_the_guard()
    {
        var envelope = Envelope(entityId: "7");

        KrptPii.AssertNoRawSubject("""{"count":7,"status":"CREATED"}""", envelope);
    }

    [Fact]
    public void Guard_is_inert_on_an_empty_payload_and_strict_about_a_missing_envelope()
    {
        KrptPii.AssertNoRawSubject(null, Envelope());
        KrptPii.AssertNoRawSubject(string.Empty, Envelope());
        Assert.Throws<ArgumentNullException>(() => KrptPii.AssertNoRawSubject("{}", null!));
    }
}

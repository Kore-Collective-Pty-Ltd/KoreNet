using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

/// <summary>
/// Covers which data classifications the shared subject guard engages for.
///
/// The guard originally tested for the literal "PII", which left SENSITIVE_HEALTH (MEDICAL) and
/// CONFIDENTIAL (VISIBILITY) outside it - the two classifications the catalog places ABOVE PII were
/// the two it ignored. These tests pin the widened set so a future edit cannot quietly narrow it
/// back, and pin that the genuinely less-strict classifications are still excluded.
/// </summary>
public sealed class KrptPiiClassificationTests
{
    private const string Subject = "krpt-pii-subject-5d81c4f2";

    private static KrptEnvelope Envelope(string classification) => new()
    {
        TriggerId = "KRPT.TEST.SUBJECT",
        KrptId = "krpt-test-subject",
        Kind = KrptKind.Event,
        Domain = "TEST",
        Version = "1.0.0",
        CorrelationId = "corr-pii-0001",
        IdempotencyKey = "idem-pii-0001",
        ExecutionMode = KrptExecutionMode.Validate,
        Risk = KrptRisk.Medium,
        Authorization = KrptAuthorization.Service,
        Boundary = KrptBoundary.InternalTruth,
        DataClassification = classification,
        OrganizationId = "9d2c4e77-1b60-4a85-9f3e-20a7c6e15b48",
        SourceSystem = "korenet-test",
        EntityId = Subject,
        CreatedAt = DateTimeOffset.UnixEpoch,
    };

    /// <summary>A classification stricter than PII cannot be less protected than PII.</summary>
    [Theory]
    [InlineData("PII")]
    [InlineData("SENSITIVE_HEALTH")]
    [InlineData("CONFIDENTIAL")]
    public void A_subject_protected_classification_refuses_a_raw_subject(string classification)
    {
        var envelope = Envelope(classification);
        Assert.True(KrptPii.IsPiiClassified(envelope));

        var error = Assert.Throws<InvalidOperationException>(() =>
            KrptPii.AssertNoRawSubject("{\"leaked\":\"" + Subject + "\"}", envelope));

        Assert.Contains("contains the raw value", error.Message, StringComparison.Ordinal);
        Assert.Contains(classification, error.Message, StringComparison.Ordinal);
    }

    /// <summary>
    /// The guard stays off for the classifications that do not make the subject disclosing.
    /// Families in those domains carry their own subject guard instead - GETBACK, BRYAN, NOTIFY,
    /// DIPLOMATIC, PAIR and RECON all do - so widening this set further would make those redundant
    /// rather than make anything safer.
    /// </summary>
    [Theory]
    [InlineData("RESTRICTED")]
    [InlineData("INTERNAL")]
    [InlineData("PUBLIC")]
    public void A_classification_outside_the_protected_set_is_left_to_its_family_guard(string classification)
    {
        var envelope = Envelope(classification);
        Assert.False(KrptPii.IsPiiClassified(envelope));

        KrptPii.AssertNoRawSubject("{\"leaked\":\"" + Subject + "\"}", envelope);
    }

    [Fact]
    public void Every_subject_field_is_inspected_not_just_the_entity()
    {
        var envelope = Envelope("SENSITIVE_HEALTH") with
        {
            EntityId = "entity-8f21ab94",
            ActorId = "actor-73cd05e1",
            KoreId = "koreid-46b9fa20",
        };

        foreach (var raw in new[] { "entity-8f21ab94", "actor-73cd05e1", "koreid-46b9fa20" })
        {
            Assert.Throws<InvalidOperationException>(() =>
                KrptPii.AssertNoRawSubject("{\"leaked\":\"" + raw + "\"}", envelope));
        }
    }

    /// <summary>The pseudonym is what a compliant payload carries, and it must not trip the guard
    /// that rejects the raw value.</summary>
    [Fact]
    public void The_pseudonymised_reference_passes_the_guard()
    {
        var envelope = Envelope("CONFIDENTIAL");

        KrptPii.AssertNoRawSubject(
            "{\"subjectReference\":\"" + KrptPii.Reference(Subject) + "\"}", envelope);
    }
}

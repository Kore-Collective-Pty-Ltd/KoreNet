using FluentAssertions;
using SovereignEnvelope.Models;
using SovereignEnvelope.Validation;
using Xunit;

namespace SovereignEnvelope.Tests;

public sealed class EnvelopeValidatorTests
{
    private static SovereignEnvelopeModel ValidEnvelope(Action<SovereignEnvelopeModel>? mutate = null)
    {
        var e = new SovereignEnvelopeModel
        {
            CorrelationId = "corr-001",
            UetrOrEquivalent = "uetr-abc",
            Actor = "test-actor",
            Intent = "SETTLEMENT_DISPATCH",
            PolicyRefs = ["policy-001"],
            EvidenceRefs = ["evidence-001"],
            UvMode = "UV_STANDARD",
            LickVariant = "LICK_PRAETOR",
            Signatures = ["sig-abc123"],
            IssuedAt = DateTimeOffset.UtcNow.AddSeconds(-5),
            ExpiresAt = DateTimeOffset.UtcNow.AddMinutes(5)
        };
        mutate?.Invoke(e);
        return e;
    }

    [Fact]
    public void Valid_envelope_passes_validation()
    {
        var result = EnvelopeValidator.Validate(ValidEnvelope());
        result.IsValid.Should().BeTrue();
    }

    [Fact]
    public void Missing_correlation_id_fails()
    {
        var result = EnvelopeValidator.Validate(ValidEnvelope(e => e.CorrelationId = ""));
        result.IsValid.Should().BeFalse();
        result.ErrorCode.Should().Be("ENVELOPE_MISSING_FIELD");
    }

    [Fact]
    public void Missing_actor_fails()
    {
        var result = EnvelopeValidator.Validate(ValidEnvelope(e => e.Actor = ""));
        result.IsValid.Should().BeFalse();
        result.ErrorCode.Should().Be("ENVELOPE_MISSING_FIELD");
    }

    [Fact]
    public void Expired_envelope_fails()
    {
        var result = EnvelopeValidator.Validate(ValidEnvelope(e =>
        {
            e.IssuedAt = DateTimeOffset.UtcNow.AddMinutes(-15);
            e.ExpiresAt = DateTimeOffset.UtcNow.AddMinutes(-5);
        }));
        result.IsValid.Should().BeFalse();
        result.ErrorCode.Should().Be("ENVELOPE_EXPIRED");
    }

    [Fact]
    public void Future_issued_envelope_fails_tolerance()
    {
        var result = EnvelopeValidator.Validate(ValidEnvelope(e =>
        {
            e.IssuedAt = DateTimeOffset.UtcNow.AddMinutes(5); // far future
            e.ExpiresAt = DateTimeOffset.UtcNow.AddMinutes(15);
        }));
        result.IsValid.Should().BeFalse();
        result.ErrorCode.Should().Be("ENVELOPE_FUTURE_ISSUED");
    }

    [Fact]
    public void Financially_material_intent_without_signature_fails()
    {
        var result = EnvelopeValidator.Validate(ValidEnvelope(e =>
        {
            e.Intent = "SETTLEMENT_DISPATCH";
            e.Signatures = []; // no sigs
        }));
        result.IsValid.Should().BeFalse();
        result.ErrorCode.Should().Be("ENVELOPE_UNSIGNED");
    }

    [Fact]
    public void Non_financial_intent_without_signature_passes()
    {
        var result = EnvelopeValidator.Validate(ValidEnvelope(e =>
        {
            e.Intent = "STATUS_QUERY";
            e.Signatures = [];
        }));
        result.IsValid.Should().BeTrue();
    }
}

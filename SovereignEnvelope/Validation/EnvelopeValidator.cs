using SovereignEnvelope.Models;

namespace SovereignEnvelope.Validation;

/// <summary>
/// Validates a <see cref="SovereignEnvelopeModel"/> according to fail-closed doctrine.
/// Any validation failure must result in request rejection — never a soft warning.
/// </summary>
public static class EnvelopeValidator
{
    public static EnvelopeValidationResult Validate(SovereignEnvelopeModel? envelope, bool requireSignatures = true)
    {
        if (envelope is null)
            return EnvelopeValidationResult.Fail("ENVELOPE_MISSING", "No SovereignEnvelope present on request.");

        if (string.IsNullOrWhiteSpace(envelope.CorrelationId))
            return EnvelopeValidationResult.Fail("ENVELOPE_INVALID", "correlation_id is required.");

        if (string.IsNullOrWhiteSpace(envelope.UetrOrEquivalent))
            return EnvelopeValidationResult.Fail("ENVELOPE_INVALID", "uetr_or_equivalent is required.");

        if (string.IsNullOrWhiteSpace(envelope.Actor))
            return EnvelopeValidationResult.Fail("ENVELOPE_INVALID", "actor is required.");

        if (string.IsNullOrWhiteSpace(envelope.Intent))
            return EnvelopeValidationResult.Fail("ENVELOPE_INVALID", "intent is required.");

        // Replay protection: envelope must not be expired.
        if (DateTimeOffset.UtcNow > envelope.ExpiresAt)
            return EnvelopeValidationResult.Fail("ENVELOPE_EXPIRED",
                $"Envelope expired at {envelope.ExpiresAt:O}. Current UTC: {DateTimeOffset.UtcNow:O}.");

        // Replay protection: envelope must not be issued in the future (clock skew tolerance 60s).
        if (envelope.IssuedAt > DateTimeOffset.UtcNow.AddSeconds(60))
            return EnvelopeValidationResult.Fail("ENVELOPE_FUTURE",
                $"Envelope issued_at {envelope.IssuedAt:O} is in the future.");

        // Signature requirement for financially material actions.
        if (requireSignatures && envelope.Signatures.Count == 0)
            return EnvelopeValidationResult.Fail("ENVELOPE_UNSIGNED",
                "At least one LICK signature is required for financially material actions.");

        return EnvelopeValidationResult.Ok();
    }
}

public sealed record EnvelopeValidationResult
{
    public bool IsValid { get; private init; }
    public string? ErrorCode { get; private init; }
    public string? ErrorMessage { get; private init; }

    public static EnvelopeValidationResult Ok() => new() { IsValid = true };

    public static EnvelopeValidationResult Fail(string code, string message) =>
        new() { IsValid = false, ErrorCode = code, ErrorMessage = message };
}

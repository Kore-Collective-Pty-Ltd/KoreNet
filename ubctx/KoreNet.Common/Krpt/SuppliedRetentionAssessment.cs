using System;

namespace KoreNet.Common.Krpt;

public sealed record SuppliedRetentionInput(
    string TenantId,
    string EntityId,
    string PolicyReference,
    DateTimeOffset? StartUtc,
    DateTimeOffset? EvaluationUtc,
    long? RetentionDurationSeconds,
    bool? LegalHold,
    bool? ImmutableEvidence);

public sealed class SuppliedRetentionResult
{
    internal SuppliedRetentionResult(SuppliedRetentionInput? input, string status,
        string reason, DateTimeOffset? expiryUtc = null)
    {
        Input = input;
        Status = status;
        Reason = reason;
        ExpiryUtc = expiryUtc;
    }

    public SuppliedRetentionInput? Input { get; }
    public string Status { get; }
    public string Reason { get; }
    public DateTimeOffset? ExpiryUtc { get; }
    public bool Eligible => Status == "ELIGIBLE_UNDER_SUPPLIED_INPUTS";
    public string Scope => "supplied-record-retention-prerequisite";
    public string Provenance => "caller-supplied-unverified";
    public bool Complete => false;
    public bool SourceAuthenticityVerified => false;
    public bool SourceCompletenessVerified => false;
    public bool PolicyTrustVerified => false;
    public bool PolicyAdoptionVerified => false;
    public bool PolicyApplicabilityVerified => false;
    public bool TenantBindingVerified => false;
    public bool EvaluationTimeVerified => false;
    public bool LegalHoldVerified => false;
    public bool ImmutableEvidenceVerified => false;
    public bool CanonicalTriggerImplemented => false;
    public bool FullAuthority => false;
    public bool DeletionAuthorized => false;
    public bool DeletionPerformed => false;
}

public static class SuppliedRetentionAssessment
{
    public const int MaximumReferenceLength = 512;
    public const long MaximumRetentionDurationSeconds = 315537897599;

    public static SuppliedRetentionResult Evaluate(SuppliedRetentionInput? input)
    {
        if (input is null)
            return new(null, "INDETERMINATE", "INPUT_REQUIRED");
        if (!ValidReference(input.TenantId) || !ValidReference(input.EntityId) ||
            !ValidReference(input.PolicyReference))
            return new(input, "INDETERMINATE", "INVALID_CONTEXT_REFERENCE");
        if (input.StartUtc is not { } start || input.EvaluationUtc is not { } evaluation ||
            start.Offset != TimeSpan.Zero || evaluation.Offset != TimeSpan.Zero || evaluation < start)
            return new(input, "INDETERMINATE", "INVALID_UTC_TIMELINE");
        if (input.RetentionDurationSeconds is not { } seconds ||
            seconds < 0 || seconds > MaximumRetentionDurationSeconds)
            return new(input, "INDETERMINATE", "INVALID_RETENTION_DURATION");

        var durationTicks = checked(seconds * TimeSpan.TicksPerSecond);
        if (durationTicks > DateTimeOffset.MaxValue.Ticks - start.Ticks)
            return new(input, "INDETERMINATE", "EXPIRY_OVERFLOW");
        var expiry = start.AddTicks(durationTicks);

        if (input.LegalHold is null || input.ImmutableEvidence is null)
            return new(input, "INDETERMINATE", "UNKNOWN_PROTECTION_FLAGS", expiry);
        if (input.LegalHold == true)
            return new(input, "INELIGIBLE", "LEGAL_HOLD", expiry);
        if (input.ImmutableEvidence == true)
            return new(input, "INELIGIBLE", "IMMUTABLE_EVIDENCE", expiry);
        return evaluation >= expiry
            ? new(input, "ELIGIBLE_UNDER_SUPPLIED_INPUTS", "RETENTION_EXPIRED", expiry)
            : new(input, "INELIGIBLE", "RETENTION_NOT_EXPIRED", expiry);
    }

    private static bool ValidReference(string? reference)
    {
        if (reference is null || reference.Length == 0 || reference.Length > MaximumReferenceLength ||
            char.IsWhiteSpace(reference[0]) || char.IsWhiteSpace(reference[^1]))
            return false;
        for (var index = 0; index < reference.Length; index++)
        {
            var character = reference[index];
            if (char.IsControl(character) || char.IsLowSurrogate(character))
                return false;
            if (!char.IsHighSurrogate(character))
                continue;
            if (index + 1 >= reference.Length || !char.IsLowSurrogate(reference[index + 1]))
                return false;
            index++;
        }
        return true;
    }
}
using System;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptRepair40RetentionTests
{
    private static readonly DateTimeOffset Start = new(2026, 9, 1, 0, 0, 0, TimeSpan.Zero);

    private static SuppliedRetentionInput Input() =>
        new("tenant:1", "record:1", "supplied-policy:1", Start, Start.AddSeconds(60), 60, false, false);

    [Theory]
    [InlineData(-1, false)]
    [InlineData(0, true)]
    [InlineData(1, true)]
    public void Exact_expiry_boundary_preserves_ticks(long deltaTicks, bool eligible)
    {
        var input = Input() with { EvaluationUtc = Start.AddTicks(600000000 + deltaTicks) };
        var result = SuppliedRetentionAssessment.Evaluate(input);
        Assert.Equal(eligible, result.Eligible);
        Assert.Equal(Start.AddMinutes(1), result.ExpiryUtc);
        Assert.Equal(eligible ? "RETENTION_EXPIRED" : "RETENTION_NOT_EXPIRED", result.Reason);
        Assert.Same(input, result.Input);
    }

    [Theory]
    [InlineData(-1, false)]
    [InlineData(0, true)]
    [InlineData(1, true)]
    public void Fractional_start_ticks_survive_expiry_calculation(long deltaTicks, bool eligible)
    {
        var start = new DateTimeOffset(2026, 12, 31, 23, 59, 59, TimeSpan.Zero).AddTicks(7654321);
        var expiry = new DateTimeOffset(2027, 1, 1, 0, 0, 0, TimeSpan.Zero).AddTicks(7654321);
        var result = SuppliedRetentionAssessment.Evaluate(Input() with
        {
            StartUtc = start, RetentionDurationSeconds = 1, EvaluationUtc = expiry.AddTicks(deltaTicks),
        });
        Assert.Equal(expiry, result.ExpiryUtc);
        Assert.Equal(eligible, result.Eligible);
        Assert.Equal(eligible ? "RETENTION_EXPIRED" : "RETENTION_NOT_EXPIRED", result.Reason);
    }

    [Theory]
    [InlineData(true, false, "LEGAL_HOLD")]
    [InlineData(false, true, "IMMUTABLE_EVIDENCE")]
    [InlineData(true, true, "LEGAL_HOLD")]
    public void Known_protection_never_allows_eligibility(bool hold, bool immutable, string reason)
    {
        var result = SuppliedRetentionAssessment.Evaluate(Input() with
        {
            LegalHold = hold, ImmutableEvidence = immutable, EvaluationUtc = DateTimeOffset.MaxValue,
        });
        Assert.False(result.Eligible);
        Assert.Equal("INELIGIBLE", result.Status);
        Assert.Equal(reason, result.Reason);
        Assert.Equal(Start.AddMinutes(1), result.ExpiryUtc);
    }

    [Theory]
    [InlineData(null, null)]
    [InlineData(null, false)]
    [InlineData(false, null)]
    [InlineData(null, true)]
    [InlineData(true, null)]
    public void Unknown_flags_are_indeterminate_even_when_other_flag_blocks(bool? hold, bool? immutable)
    {
        var result = SuppliedRetentionAssessment.Evaluate(Input() with
        {
            LegalHold = hold, ImmutableEvidence = immutable,
        });
        Assert.False(result.Eligible);
        Assert.Equal("INDETERMINATE", result.Status);
        Assert.Equal("UNKNOWN_PROTECTION_FLAGS", result.Reason);
        Assert.Equal(Start.AddMinutes(1), result.ExpiryUtc);
    }

    [Fact]
    public void Expiry_date_overflow_is_refused_without_throwing()
    {
        var result = SuppliedRetentionAssessment.Evaluate(Input() with
        {
            StartUtc = DateTimeOffset.MaxValue.AddTicks(-1),
            EvaluationUtc = DateTimeOffset.MaxValue, RetentionDurationSeconds = 1,
        });
        Assert.Equal("EXPIRY_OVERFLOW", result.Reason);
        Assert.Equal("INDETERMINATE", result.Status);
        Assert.Null(result.ExpiryUtc);
        Assert.False(result.Eligible);
    }

    [Fact]
    public void Exact_maximum_date_expiry_is_representable()
    {
        var result = SuppliedRetentionAssessment.Evaluate(Input() with
        {
            StartUtc = DateTimeOffset.MaxValue.AddSeconds(-1),
            EvaluationUtc = DateTimeOffset.MaxValue, RetentionDurationSeconds = 1,
        });
        Assert.Equal(DateTimeOffset.MaxValue, result.ExpiryUtc);
        Assert.True(result.Eligible);
    }

    [Theory]
    [InlineData(null)]
    [InlineData(-1L)]
    [InlineData(long.MinValue)]
    [InlineData(long.MaxValue)]
    [InlineData(315537897600L)]
    public void Missing_negative_and_oversized_durations_are_refused(long? seconds)
    {
        var result = SuppliedRetentionAssessment.Evaluate(Input() with { RetentionDurationSeconds = seconds });
        Assert.Equal("INVALID_RETENTION_DURATION", result.Reason);
        Assert.False(result.Eligible);
    }

    [Fact]
    public void Explicit_zero_duration_is_not_an_adopted_default()
    {
        var result = SuppliedRetentionAssessment.Evaluate(Input() with
        {
            RetentionDurationSeconds = 0, EvaluationUtc = Start,
        });
        Assert.True(result.Eligible);
        Assert.Equal(Start, result.ExpiryUtc);
        Assert.False(result.PolicyAdoptionVerified);
    }

    [Fact]
    public void Maximum_duration_uses_exact_integer_arithmetic()
    {
        var result = SuppliedRetentionAssessment.Evaluate(Input() with
        {
            StartUtc = DateTimeOffset.MinValue, EvaluationUtc = DateTimeOffset.MaxValue,
            RetentionDurationSeconds = SuppliedRetentionAssessment.MaximumRetentionDurationSeconds,
        });
        Assert.Equal(new DateTimeOffset(9999, 12, 31, 23, 59, 59, TimeSpan.Zero), result.ExpiryUtc);
        Assert.True(result.Eligible);
    }

    [Theory]
    [InlineData(9999999L, true)]
    [InlineData(10000000L, false)]
    public void Maximum_duration_last_representable_start_is_tick_exact(long startTicks, bool representable)
    {
        var result = SuppliedRetentionAssessment.Evaluate(Input() with
        {
            StartUtc = DateTimeOffset.MinValue.AddTicks(startTicks),
            EvaluationUtc = DateTimeOffset.MaxValue,
            RetentionDurationSeconds = SuppliedRetentionAssessment.MaximumRetentionDurationSeconds,
        });
        Assert.Equal(representable, result.Eligible);
        Assert.Equal(representable ? "RETENTION_EXPIRED" : "EXPIRY_OVERFLOW", result.Reason);
        Assert.Equal(representable ? "ELIGIBLE_UNDER_SUPPLIED_INPUTS" : "INDETERMINATE", result.Status);
        Assert.Equal(representable ? DateTimeOffset.MaxValue : (DateTimeOffset?)null, result.ExpiryUtc);
    }

    [Fact]
    public void Reassessment_of_copied_input_does_not_mutate_prior_input_or_result()
    {
        var input = Input();
        var snapshot = input with { };
        var original = SuppliedRetentionAssessment.Evaluate(input);
        var changed = input with { LegalHold = true, RetentionDurationSeconds = 120 };
        var reassessed = SuppliedRetentionAssessment.Evaluate(changed);

        Assert.Equal(snapshot, input);
        Assert.Same(input, original.Input);
        Assert.Equal(Start.AddMinutes(1), original.ExpiryUtc);
        Assert.Equal("RETENTION_EXPIRED", original.Reason);
        Assert.True(original.Eligible);
        Assert.Same(changed, reassessed.Input);
        Assert.Equal(Start.AddMinutes(2), reassessed.ExpiryUtc);
        Assert.Equal("LEGAL_HOLD", reassessed.Reason);
        Assert.False(reassessed.Eligible);
        foreach (var property in typeof(SuppliedRetentionResult).GetProperties())
            Assert.Null(property.SetMethod);
        foreach (var property in typeof(SuppliedRetentionInput).GetProperties())
            Assert.Contains(typeof(System.Runtime.CompilerServices.IsExternalInit),
                property.SetMethod!.ReturnParameter.GetRequiredCustomModifiers());
    }

    [Theory]
    [InlineData(null)]
    [InlineData("")]
    [InlineData(" ")]
    [InlineData(" leading")]
    [InlineData("trailing ")]
    [InlineData("embedded\nnewline")]
    public void Invalid_references_are_not_normalized_or_defaulted(string? reference)
    {
        foreach (var input in new[]
        {
            Input() with { TenantId = reference! }, Input() with { EntityId = reference! },
            Input() with { PolicyReference = reference! },
        })
        {
            var result = SuppliedRetentionAssessment.Evaluate(input);
            Assert.Equal("INVALID_CONTEXT_REFERENCE", result.Reason);
            Assert.False(result.Eligible);
        }
    }

    [Fact]
    public void References_are_bounded_and_require_well_formed_utf16()
    {
        foreach (var reference in new[] { new string('x', 513), new string('\ud800', 1), new string('\udc00', 1) })
            Assert.Equal("INVALID_CONTEXT_REFERENCE", SuppliedRetentionAssessment.Evaluate(
                Input() with { PolicyReference = reference }).Reason);
        Assert.True(SuppliedRetentionAssessment.Evaluate(Input() with
        {
            PolicyReference = new string('x', 512), EntityId = "record:\U0001F600",
        }).Eligible);
    }

    [Fact]
    public void Missing_non_utc_and_reversed_timestamps_are_refused()
    {
        foreach (var input in new[]
        {
            Input() with { StartUtc = null }, Input() with { EvaluationUtc = null },
            Input() with { StartUtc = Start.ToOffset(TimeSpan.FromHours(1)) },
            Input() with { EvaluationUtc = Start.ToOffset(TimeSpan.FromHours(-1)) },
            Input() with { EvaluationUtc = Start.AddTicks(-1) },
        })
        {
            var result = SuppliedRetentionAssessment.Evaluate(input);
            Assert.Equal("INVALID_UTC_TIMELINE", result.Reason);
            Assert.False(result.Eligible);
        }
        Assert.Equal("INPUT_REQUIRED", SuppliedRetentionAssessment.Evaluate(null).Reason);
    }

    [Fact]
    public void Every_outcome_has_explicit_unverified_incomplete_non_authoritative_posture()
    {
        foreach (var input in new SuppliedRetentionInput?[]
        {
            Input(), Input() with { EvaluationUtc = Start }, Input() with { LegalHold = true },
            Input() with { ImmutableEvidence = true }, Input() with { LegalHold = null }, null,
            Input() with { ImmutableEvidence = null },
            Input() with { LegalHold = true, ImmutableEvidence = true },
            Input() with { TenantId = "" }, Input() with { EvaluationUtc = null },
            Input() with { RetentionDurationSeconds = long.MaxValue },
            Input() with { StartUtc = DateTimeOffset.MaxValue, EvaluationUtc = DateTimeOffset.MaxValue },
        })
        {
            var result = SuppliedRetentionAssessment.Evaluate(input);
            Assert.Equal("caller-supplied-unverified", result.Provenance);
            Assert.Equal("supplied-record-retention-prerequisite", result.Scope);
            Assert.False(result.Complete);
            Assert.False(result.SourceAuthenticityVerified);
            Assert.False(result.SourceCompletenessVerified);
            Assert.False(result.PolicyTrustVerified);
            Assert.False(result.PolicyAdoptionVerified);
            Assert.False(result.PolicyApplicabilityVerified);
            Assert.False(result.TenantBindingVerified);
            Assert.False(result.EvaluationTimeVerified);
            Assert.False(result.LegalHoldVerified);
            Assert.False(result.ImmutableEvidenceVerified);
            Assert.False(result.CanonicalTriggerImplemented);
            Assert.False(result.FullAuthority);
            Assert.False(result.DeletionAuthorized);
            Assert.False(result.DeletionPerformed);
        }
    }
}
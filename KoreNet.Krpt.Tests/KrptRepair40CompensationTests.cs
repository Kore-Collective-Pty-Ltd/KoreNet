using System;
using System.Linq;
using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptRepair40CompensationTests
{
    private static readonly SuppliedCompensationContext Context = new("tenant-one", "run-one", "correlation-one");

    private static SuppliedSagaStep Step(int order, SuppliedCompensationStatus compensation,
        bool? required = true, SuppliedSagaStepStatus status = SuppliedSagaStepStatus.Succeeded) =>
        new($"step-{order}", order, status, required, compensation);

    private static SuppliedCompensationHistory History(params SuppliedSagaStep[] steps) =>
        new(Context.TenantId, Context.RunId, true, steps);

    [Fact]
    public void Completed_compensations_do_not_turn_downstream_failure_into_overall_success()
    {
        var result = SuppliedCompensationAssessment.Assess(Context, History(
            Step(1, SuppliedCompensationStatus.Succeeded),
            Step(2, SuppliedCompensationStatus.Succeeded, status: SuppliedSagaStepStatus.Failed),
            Step(3, SuppliedCompensationStatus.NotRequired, false, SuppliedSagaStepStatus.Cancelled)));

        Assert.Equal(SuppliedCompensationPrerequisiteStatus.Complete, result.Status);
        Assert.True(result.CompensationComplete);
        Assert.Equal(new SuppliedCompensationCounts(3, 1, 1, 1, 0, 0, 2, 2, 0, 0, 0), result.Counts);
        Assert.False(result.OverallSuccess);
        Assert.False(result.CompensationExecuted);
        Assert.False(result.CanonicalSagaVerified);
        Assert.Equal("caller-supplied-unverified", result.Provenance);
        Assert.Equal(Context, result.Context);
    }

    [Fact]
    public void Counts_partition_the_actual_supplied_steps_and_required_compensations()
    {
        var result = SuppliedCompensationAssessment.Assess(Context, History(
            Step(1, SuppliedCompensationStatus.Succeeded),
            Step(2, SuppliedCompensationStatus.Pending),
            Step(3, SuppliedCompensationStatus.InProgress),
            Step(4, SuppliedCompensationStatus.NotStarted),
            Step(5, SuppliedCompensationStatus.Failed, status: SuppliedSagaStepStatus.Failed),
            Step(6, SuppliedCompensationStatus.NotRequired, false, SuppliedSagaStepStatus.Cancelled)));

        Assert.Equal(SuppliedCompensationPrerequisiteStatus.Incomplete, result.Status);
        Assert.Equal(new SuppliedCompensationCounts(6, 4, 1, 1, 0, 0, 5, 1, 3, 1, 0), result.Counts);
        Assert.False(result.CompensationComplete);
    }

    [Theory]
    [InlineData(SuppliedCompensationStatus.NotStarted, 1, 0)]
    [InlineData(SuppliedCompensationStatus.Pending, 1, 0)]
    [InlineData(SuppliedCompensationStatus.InProgress, 1, 0)]
    [InlineData(SuppliedCompensationStatus.Failed, 0, 1)]
    public void Each_outstanding_required_compensation_blocks_completeness(
        SuppliedCompensationStatus status, int pending, int failed)
    {
        var result = SuppliedCompensationAssessment.Assess(Context, History(Step(1, status)));
        Assert.Equal(SuppliedCompensationPrerequisiteStatus.Incomplete, result.Status);
        Assert.Equal(pending, result.Counts!.PendingCompensations);
        Assert.Equal(failed, result.Counts.FailedCompensations);
        Assert.Equal(0, result.Counts.SucceededCompensations);
    }

    [Fact]
    public void Empty_history_and_absent_actions_never_imply_compensation_success()
    {
        var empty = SuppliedCompensationAssessment.Assess(Context, History());
        Assert.Equal(SuppliedCompensationPrerequisiteStatus.Indeterminate, empty.Status);
        Assert.Equal(0, empty.Counts!.Steps);
        Assert.False(empty.CompensationComplete);
        Assert.False(empty.OverallSuccess);

        var notRequired = SuppliedCompensationAssessment.Assess(Context,
            History(Step(1, SuppliedCompensationStatus.NotRequired, false)));
        Assert.Equal(SuppliedCompensationPrerequisiteStatus.NotRequired, notRequired.Status);
        Assert.Equal(0, notRequired.Counts!.RequiredCompensations);
        Assert.Equal(0, notRequired.Counts.SucceededCompensations);
        Assert.False(notRequired.CompensationComplete);
        Assert.False(notRequired.OverallSuccess);
    }

    [Fact]
    public void Incomplete_history_blocks_even_explicitly_successful_compensations()
    {
        var result = SuppliedCompensationAssessment.Assess(Context,
            History(Step(1, SuppliedCompensationStatus.Succeeded)) with { CompleteHistory = false });
        Assert.Equal(SuppliedCompensationPrerequisiteStatus.Indeterminate, result.Status);
        Assert.Equal(1, result.Counts!.SucceededCompensations);
        Assert.False(result.CompensationComplete);
    }

    [Theory]
    [InlineData(SuppliedSagaStepStatus.Unknown)]
    [InlineData(SuppliedSagaStepStatus.NotStarted)]
    [InlineData(SuppliedSagaStepStatus.InProgress)]
    public void Unresolved_step_blocks_completeness_even_when_another_step_is_compensated(SuppliedSagaStepStatus status)
    {
        var result = SuppliedCompensationAssessment.Assess(Context, History(
            Step(1, SuppliedCompensationStatus.Succeeded),
            Step(2, SuppliedCompensationStatus.NotRequired, false, status)));
        Assert.Equal(SuppliedCompensationPrerequisiteStatus.Indeterminate, result.Status);
        Assert.Equal(1, result.Counts!.UnresolvedSteps);
        Assert.False(result.CompensationComplete);
    }

    [Fact]
    public void Unknown_requirements_and_statuses_remain_unknown_with_visible_outstanding_counts()
    {
        var result = SuppliedCompensationAssessment.Assess(Context, History(
            Step(1, SuppliedCompensationStatus.Succeeded, null),
            Step(2, SuppliedCompensationStatus.Unknown),
            Step(3, SuppliedCompensationStatus.Pending),
            Step(4, SuppliedCompensationStatus.Failed)));
        Assert.Equal(SuppliedCompensationPrerequisiteStatus.Indeterminate, result.Status);
        Assert.Equal(new SuppliedCompensationCounts(4, 4, 0, 0, 0, 1, 3, 0, 1, 1, 1), result.Counts);
        Assert.False(result.CompensationComplete);
    }

    [Theory]
    [InlineData("tenant-two", "run-one")]
    [InlineData("tenant-one", "run-two")]
    [InlineData("Tenant-one", "run-one")]
    public void Tenant_and_run_must_match_exactly(string tenant, string run)
    {
        var result = SuppliedCompensationAssessment.Assess(Context,
            History(Step(1, SuppliedCompensationStatus.Succeeded)) with { TenantId = tenant, RunId = run });
        AssertInvalid(result, "context-mismatch");
    }

    [Fact]
    public void Duplicate_step_ids_are_not_deduplicated_or_counted_as_success()
    {
        var first = Step(1, SuppliedCompensationStatus.Succeeded);
        AssertInvalid(SuppliedCompensationAssessment.Assess(Context,
            History(first, first with { Order = 2 })), "duplicate-step-id");
    }

    [Theory]
    [InlineData(0, 1)]
    [InlineData(-1, 1)]
    [InlineData(1, 1)]
    [InlineData(2, 1)]
    public void Orders_must_be_positive_unique_and_supplied_in_increasing_order(int first, int second)
    {
        AssertInvalid(SuppliedCompensationAssessment.Assess(Context, History(
            Step(1, SuppliedCompensationStatus.Succeeded) with { Order = first },
            Step(2, SuppliedCompensationStatus.Succeeded) with { Order = second })), "invalid-step-order");
    }

    [Fact]
    public void Maximum_order_is_valid_without_overflow_but_duplicate_and_decreasing_orders_are_invalid()
    {
        var maximum = Step(int.MaxValue, SuppliedCompensationStatus.Succeeded);
        var single = SuppliedCompensationAssessment.Assess(Context, History(maximum));
        Assert.Equal(SuppliedCompensationPrerequisiteStatus.Complete, single.Status);
        Assert.True(single.CompensationComplete);
        Assert.Equal(1, single.Counts!.Steps);
        Assert.Equal(1, single.Counts.SucceededCompensations);

        var increasing = SuppliedCompensationAssessment.Assess(Context, History(
            Step(int.MaxValue - 1, SuppliedCompensationStatus.Succeeded), maximum));
        Assert.Equal(SuppliedCompensationPrerequisiteStatus.Complete, increasing.Status);
        Assert.Equal(2, increasing.Counts!.Steps);
        Assert.Equal(2, increasing.Counts.SucceededCompensations);

        AssertInvalid(SuppliedCompensationAssessment.Assess(Context, History(
            maximum, Step(1, SuppliedCompensationStatus.Succeeded) with { Order = int.MaxValue })),
            "invalid-step-order");
        AssertInvalid(SuppliedCompensationAssessment.Assess(Context, History(
            maximum, Step(1, SuppliedCompensationStatus.Succeeded))), "invalid-step-order");
    }

    [Fact]
    public void Undefined_enum_values_are_rejected()
    {
        var step = Step(1, SuppliedCompensationStatus.Succeeded);
        AssertInvalid(SuppliedCompensationAssessment.Assess(Context,
            History(step with { Status = (SuppliedSagaStepStatus)999 })), "invalid-status");
        AssertInvalid(SuppliedCompensationAssessment.Assess(Context,
            History(step with { CompensationStatus = (SuppliedCompensationStatus)999 })), "invalid-status");
    }

    [Theory]
    [InlineData(false, SuppliedCompensationStatus.Succeeded, SuppliedSagaStepStatus.Succeeded)]
    [InlineData(false, SuppliedCompensationStatus.Failed, SuppliedSagaStepStatus.Succeeded)]
    [InlineData(false, SuppliedCompensationStatus.Pending, SuppliedSagaStepStatus.Succeeded)]
    [InlineData(true, SuppliedCompensationStatus.NotRequired, SuppliedSagaStepStatus.Failed)]
    [InlineData(true, SuppliedCompensationStatus.Succeeded, SuppliedSagaStepStatus.NotStarted)]
    public void Contradictory_observations_are_not_silently_repaired(bool required,
        SuppliedCompensationStatus compensation, SuppliedSagaStepStatus status)
    {
        AssertInvalid(SuppliedCompensationAssessment.Assess(Context,
            History(Step(1, compensation, required, status))), "contradictory-step");
    }

    [Fact]
    public void Null_inputs_are_invalid_not_zero_success()
    {
        AssertInvalid(SuppliedCompensationAssessment.Assess(null, History()), "invalid-context");
        AssertInvalid(SuppliedCompensationAssessment.Assess(Context, null), "invalid-history-context");
        AssertInvalid(SuppliedCompensationAssessment.Assess(Context, History() with { Steps = null! }), "invalid-step-count");
        AssertInvalid(SuppliedCompensationAssessment.Assess(Context, History(new SuppliedSagaStep[] { null! })), "invalid-step-id");
    }

    [Theory]
    [InlineData(null)]
    [InlineData("")]
    [InlineData(" ")]
    [InlineData("tenant one")]
    [InlineData("tenant\nprivate")]
    public void Context_and_step_identifiers_are_bounded_nonblank_tokens(string? invalid)
    {
        AssertInvalid(SuppliedCompensationAssessment.Assess(Context with { TenantId = invalid! }, History()), "invalid-context");
        AssertInvalid(SuppliedCompensationAssessment.Assess(Context with { RunId = invalid! }, History()), "invalid-context");
        AssertInvalid(SuppliedCompensationAssessment.Assess(Context with { CorrelationId = invalid! }, History()), "invalid-context");
        AssertInvalid(SuppliedCompensationAssessment.Assess(Context, History() with { TenantId = invalid! }), "invalid-history-context");
        AssertInvalid(SuppliedCompensationAssessment.Assess(Context, History() with { RunId = invalid! }), "invalid-history-context");
        AssertInvalid(SuppliedCompensationAssessment.Assess(Context,
            History(Step(1, SuppliedCompensationStatus.Succeeded) with { StepId = invalid! })), "invalid-step-id");
    }

    [Fact]
    public void Exact_limits_are_accepted_and_over_limits_rejected()
    {
        var identifier = new string('a', SuppliedCompensationAssessment.MaxIdentifierLength);
        var context = new SuppliedCompensationContext(identifier, identifier, identifier);
        var steps = Enumerable.Range(1, SuppliedCompensationAssessment.MaxSteps)
            .Select(order => Step(order, SuppliedCompensationStatus.Succeeded)).ToArray();
        steps[0] = steps[0] with { StepId = identifier };
        var history = new SuppliedCompensationHistory(identifier, identifier, true, steps);
        var result = SuppliedCompensationAssessment.Assess(context, history);
        Assert.Equal(SuppliedCompensationPrerequisiteStatus.Complete, result.Status);
        Assert.Equal(SuppliedCompensationAssessment.MaxSteps, result.Counts!.Steps);
        Assert.Equal(SuppliedCompensationAssessment.MaxSteps, result.Counts.SucceededCompensations);
        AssertInvalid(SuppliedCompensationAssessment.Assess(context with { RunId = identifier + "a" }, history), "invalid-context");
        AssertInvalid(SuppliedCompensationAssessment.Assess(context, history with { TenantId = identifier + "a" }), "invalid-history-context");
        AssertInvalid(SuppliedCompensationAssessment.Assess(Context,
            History(steps[0] with { StepId = identifier + "a" })), "invalid-step-id");
        AssertInvalid(SuppliedCompensationAssessment.Assess(context,
            history with { Steps = steps.Append(Step(513, SuppliedCompensationStatus.Succeeded)).ToArray() }), "invalid-step-count");
    }

    [Fact]
    public void Assessment_is_deterministic_does_not_mutate_input_or_fabricate_timestamps()
    {
        var history = History(Step(1, SuppliedCompensationStatus.Succeeded));
        var before = JsonSerializer.Serialize(history);
        var first = SuppliedCompensationAssessment.Assess(Context, history);
        Assert.Equal(first, SuppliedCompensationAssessment.Assess(Context, history));
        Assert.Equal(before, JsonSerializer.Serialize(history));
        Assert.DoesNotContain(typeof(SuppliedCompensationResult).GetProperties(),
            property => property.PropertyType == typeof(DateTime) || property.PropertyType == typeof(DateTimeOffset) ||
                property.PropertyType == typeof(DateTime?) || property.PropertyType == typeof(DateTimeOffset?));
    }

    [Theory]
    [InlineData(SuppliedCompensationStatus.NotStarted, 1, 0)]
    [InlineData(SuppliedCompensationStatus.Pending, 1, 0)]
    [InlineData(SuppliedCompensationStatus.InProgress, 1, 0)]
    [InlineData(SuppliedCompensationStatus.Failed, 0, 1)]
    public void Incomplete_history_takes_precedence_over_outstanding_compensations_without_losing_counts(
        SuppliedCompensationStatus status, int pending, int failed)
    {
        var history = History(
            Step(1, SuppliedCompensationStatus.Succeeded),
            Step(2, status, status: SuppliedSagaStepStatus.Failed)) with { CompleteHistory = false };
        var before = JsonSerializer.Serialize(history);

        var result = SuppliedCompensationAssessment.Assess(Context, history);

        Assert.Equal(SuppliedCompensationPrerequisiteStatus.Indeterminate, result.Status);
        Assert.Equal("insufficient-supplied-history", result.ReasonCode);
        Assert.Equal(new SuppliedCompensationCounts(2, 1, 1, 0, 0, 0, 2, 1, pending, failed, 0), result.Counts);
        Assert.False(result.CompensationComplete);
        Assert.False(result.OverallSuccess);
        Assert.False(result.CompensationExecuted);
        Assert.False(result.CanonicalSagaVerified);
        Assert.Equal("caller-supplied-unverified", result.Provenance);
        Assert.Equal(before, JsonSerializer.Serialize(history));
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public void Nonadjacent_conflicting_duplicate_invalidates_the_entire_history_even_when_incomplete(bool completeHistory)
    {
        var first = Step(1, SuppliedCompensationStatus.Succeeded);
        var history = History(first, Step(2, SuppliedCompensationStatus.Pending),
            first with { Order = 3, Status = SuppliedSagaStepStatus.Failed,
                CompensationStatus = SuppliedCompensationStatus.Failed }) with { CompleteHistory = completeHistory };
        var before = JsonSerializer.Serialize(history);

        var result = SuppliedCompensationAssessment.Assess(Context, history);

        AssertInvalid(result, "duplicate-step-id");
        Assert.Equal(Context, result.Context);
        Assert.False(result.CompensationExecuted);
        Assert.False(result.CanonicalSagaVerified);
        Assert.Equal(before, JsonSerializer.Serialize(history));
    }

    [Fact]
    public void Case_distinct_ids_and_noncontiguous_increasing_orders_preserve_both_supplied_steps()
    {
        var history = History(
            Step(7, SuppliedCompensationStatus.Succeeded) with { StepId = "step-A" },
            Step(42, SuppliedCompensationStatus.Succeeded) with { StepId = "step-a" });
        var before = JsonSerializer.Serialize(history);

        var result = SuppliedCompensationAssessment.Assess(Context, history);

        Assert.Equal(SuppliedCompensationPrerequisiteStatus.Complete, result.Status);
        Assert.Equal("supplied-compensation-prerequisite-complete", result.ReasonCode);
        Assert.Equal(new SuppliedCompensationCounts(2, 2, 0, 0, 0, 0, 2, 2, 0, 0, 0), result.Counts);
        Assert.True(result.CompensationComplete);
        Assert.False(result.OverallSuccess);
        Assert.False(result.CompensationExecuted);
        Assert.False(result.CanonicalSagaVerified);
        Assert.Equal(before, JsonSerializer.Serialize(history));
    }

    [Fact]
    public void Late_decreasing_order_discards_partial_counts_without_sorting_the_supplied_history()
    {
        var history = History(Step(1, SuppliedCompensationStatus.Succeeded),
            Step(3, SuppliedCompensationStatus.Succeeded),
            Step(2, SuppliedCompensationStatus.Failed));
        var before = JsonSerializer.Serialize(history);

        var result = SuppliedCompensationAssessment.Assess(Context, history);

        AssertInvalid(result, "invalid-step-order");
        Assert.Equal(Context, result.Context);
        Assert.Equal(before, JsonSerializer.Serialize(history));
    }

    private static void AssertInvalid(SuppliedCompensationResult result, string reason)
    {
        Assert.Equal(SuppliedCompensationPrerequisiteStatus.InvalidInput, result.Status);
        Assert.Equal(reason, result.ReasonCode);
        Assert.Null(result.Counts);
        Assert.False(result.CompensationComplete);
        Assert.False(result.OverallSuccess);
    }
}
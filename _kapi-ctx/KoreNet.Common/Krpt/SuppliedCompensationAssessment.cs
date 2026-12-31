using System;
using System.Collections.Generic;

namespace KoreNet.Common.Krpt;

public enum SuppliedSagaStepStatus
{
    Unknown = 0,
    NotStarted,
    InProgress,
    Succeeded,
    Failed,
    Cancelled,
}

public enum SuppliedCompensationStatus
{
    Unknown = 0,
    NotRequired,
    NotStarted,
    Pending,
    InProgress,
    Succeeded,
    Failed,
}

public enum SuppliedCompensationPrerequisiteStatus
{
    InvalidInput = 0,
    Indeterminate,
    NotRequired,
    Incomplete,
    Complete,
}

public sealed record SuppliedCompensationContext(string TenantId, string RunId, string CorrelationId);

public sealed record SuppliedSagaStep(
    string StepId,
    int Order,
    SuppliedSagaStepStatus Status,
    bool? RequiresCompensation,
    SuppliedCompensationStatus CompensationStatus);

public sealed record SuppliedCompensationHistory(
    string TenantId,
    string RunId,
    bool CompleteHistory,
    IReadOnlyList<SuppliedSagaStep> Steps);

public sealed record SuppliedCompensationCounts(
    int Steps,
    int SucceededSteps,
    int FailedSteps,
    int CancelledSteps,
    int UnresolvedSteps,
    int UnknownRequirements,
    int RequiredCompensations,
    int SucceededCompensations,
    int PendingCompensations,
    int FailedCompensations,
    int UnknownCompensations);

public sealed record SuppliedCompensationResult(
    SuppliedCompensationPrerequisiteStatus Status,
    string ReasonCode,
    SuppliedCompensationContext? Context,
    SuppliedCompensationCounts? Counts)
{
    public string Provenance => "caller-supplied-unverified";
    public bool CompensationComplete => Status == SuppliedCompensationPrerequisiteStatus.Complete;
    public bool OverallSuccess => false;
    public bool CompensationExecuted => false;
    public bool CanonicalSagaVerified => false;
}

public static class SuppliedCompensationAssessment
{
    public const int MaxSteps = 512;
    public const int MaxIdentifierLength = 128;

    public static SuppliedCompensationResult Assess(
        SuppliedCompensationContext? context,
        SuppliedCompensationHistory? history)
    {
        if (context is null || !ValidIdentifier(context.TenantId) ||
            !ValidIdentifier(context.RunId) || !ValidIdentifier(context.CorrelationId))
            return Invalid("invalid-context", null);

        if (history is null || !ValidIdentifier(history.TenantId) || !ValidIdentifier(history.RunId))
            return Invalid("invalid-history-context", context);

        if (!string.Equals(context.TenantId, history.TenantId, StringComparison.Ordinal) ||
            !string.Equals(context.RunId, history.RunId, StringComparison.Ordinal))
            return Invalid("context-mismatch", context);

        if (history.Steps is null || history.Steps.Count > MaxSteps)
            return Invalid("invalid-step-count", context);

        var stepIds = new HashSet<string>(StringComparer.Ordinal);
        var previousOrder = 0;
        var stepCount = history.Steps.Count;
        var succeededSteps = 0;
        var failedSteps = 0;
        var cancelledSteps = 0;
        var unresolvedSteps = 0;
        var unknownRequirements = 0;
        var requiredCompensations = 0;
        var succeededCompensations = 0;
        var pendingCompensations = 0;
        var failedCompensations = 0;
        var unknownCompensations = 0;

        for (var index = 0; index < stepCount; index++)
        {
            var step = history.Steps[index];
            if (step is null || !ValidIdentifier(step.StepId))
                return Invalid("invalid-step-id", context);
            if (!stepIds.Add(step.StepId))
                return Invalid("duplicate-step-id", context);
            if (step.Order <= previousOrder)
                return Invalid("invalid-step-order", context);
            previousOrder = step.Order;

            if (!Enum.IsDefined(typeof(SuppliedSagaStepStatus), step.Status) ||
                !Enum.IsDefined(typeof(SuppliedCompensationStatus), step.CompensationStatus))
                return Invalid("invalid-status", context);

            var compensationAttempted = step.CompensationStatus is
                SuppliedCompensationStatus.Pending or SuppliedCompensationStatus.InProgress or
                SuppliedCompensationStatus.Succeeded or SuppliedCompensationStatus.Failed;
            if ((step.RequiresCompensation == false && compensationAttempted) ||
                (step.RequiresCompensation == true && step.CompensationStatus == SuppliedCompensationStatus.NotRequired) ||
                (step.Status == SuppliedSagaStepStatus.NotStarted && compensationAttempted))
                return Invalid("contradictory-step", context);

            switch (step.Status)
            {
                case SuppliedSagaStepStatus.Succeeded: succeededSteps++; break;
                case SuppliedSagaStepStatus.Failed: failedSteps++; break;
                case SuppliedSagaStepStatus.Cancelled: cancelledSteps++; break;
                default: unresolvedSteps++; break;
            }

            if (step.RequiresCompensation is null)
            {
                unknownRequirements++;
                continue;
            }
            if (step.RequiresCompensation == false)
                continue;

            requiredCompensations++;
            switch (step.CompensationStatus)
            {
                case SuppliedCompensationStatus.Succeeded: succeededCompensations++; break;
                case SuppliedCompensationStatus.Failed: failedCompensations++; break;
                case SuppliedCompensationStatus.NotStarted:
                case SuppliedCompensationStatus.Pending:
                case SuppliedCompensationStatus.InProgress: pendingCompensations++; break;
                default: unknownCompensations++; break;
            }
        }

        var counts = new SuppliedCompensationCounts(stepCount, succeededSteps, failedSteps,
            cancelledSteps, unresolvedSteps, unknownRequirements, requiredCompensations,
            succeededCompensations, pendingCompensations, failedCompensations, unknownCompensations);

        if (!history.CompleteHistory || stepCount == 0 || unresolvedSteps > 0 ||
            unknownRequirements > 0 || unknownCompensations > 0)
            return new(SuppliedCompensationPrerequisiteStatus.Indeterminate,
                "insufficient-supplied-history", context, counts);
        if (failedCompensations > 0 || pendingCompensations > 0)
            return new(SuppliedCompensationPrerequisiteStatus.Incomplete,
                "required-compensation-outstanding", context, counts);
        if (requiredCompensations == 0)
            return new(SuppliedCompensationPrerequisiteStatus.NotRequired,
                "no-supplied-compensation-required", context, counts);

        return new(SuppliedCompensationPrerequisiteStatus.Complete,
            "supplied-compensation-prerequisite-complete", context, counts);
    }

    private static SuppliedCompensationResult Invalid(string reason, SuppliedCompensationContext? context) =>
        new(SuppliedCompensationPrerequisiteStatus.InvalidInput, reason, context, null);

    private static bool ValidIdentifier(string? identifier)
    {
        if (string.IsNullOrEmpty(identifier) || identifier.Length > MaxIdentifierLength)
            return false;
        foreach (var character in identifier)
        {
            if (!((character >= 'a' && character <= 'z') || (character >= 'A' && character <= 'Z') ||
                (character >= '0' && character <= '9') || character is '-' or '_' or '.' or ':'))
                return false;
        }
        return true;
    }
}
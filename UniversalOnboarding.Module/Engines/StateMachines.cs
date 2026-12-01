namespace UniversalOnboarding.Module.Engines;

/// <summary>
/// Onboarding state machine (§9). All eight onboarding kinds traverse the same
/// lifecycle — the engine is metadata-driven, not per-form.
/// </summary>
public class OnboardingStateMachine
{
    private static readonly Dictionary<string, HashSet<string>> Transitions = new()
    {
        ["DISCOVER"] = new() { "STARTED", "ARCHIVED" },
        ["STARTED"] = new() { "DRAFT", "ARCHIVED" },
        ["DRAFT"] = new() { "SUBMITTED", "ARCHIVED" },
        ["SUBMITTED"] = new() { "VERIFYING", "REJECTED" },
        ["VERIFYING"] = new() { "UNDER_REVIEW", "REMEDIATION", "REJECTED" },
        ["UNDER_REVIEW"] = new() { "AWAITING_APPROVAL", "REMEDIATION", "REJECTED" },
        ["REMEDIATION"] = new() { "SUBMITTED", "REJECTED" },
        ["AWAITING_APPROVAL"] = new() { "APPROVED", "REJECTED", "REMEDIATION" },
        ["APPROVED"] = new() { "BLUEPRINT_GENERATED" },
        ["BLUEPRINT_GENERATED"] = new() { "DSM_GENERATED" },
        ["DSM_GENERATED"] = new() { "DSM_VALIDATED", "FAILED" },
        ["DSM_VALIDATED"] = new() { "DSM_APPROVED", "REMEDIATION" },
        ["DSM_APPROVED"] = new() { "PLANNING" },
        ["PLANNING"] = new() { "PROVISIONING" },
        ["PROVISIONING"] = new() { "CONFIGURING", "FAILED", "ROLLBACK_REQUIRED" },
        ["CONFIGURING"] = new() { "VALIDATING", "FAILED" },
        ["VALIDATING"] = new() { "TESTING", "FAILED", "ROLLBACK_REQUIRED" },
        ["TESTING"] = new() { "TRAINING", "FAILED" },
        ["TRAINING"] = new() { "CERTIFICATION", "READY_FOR_ACTIVATION" },
        ["CERTIFICATION"] = new() { "READY_FOR_ACTIVATION" },
        ["READY_FOR_ACTIVATION"] = new() { "ACTIVE" },
        ["ACTIVE"] = new() { "SUSPENDED", "RESTRICTED", "TERMINATED" },
        ["SUSPENDED"] = new() { "ACTIVE", "TERMINATED" },
        ["RESTRICTED"] = new() { "ACTIVE", "SUSPENDED", "TERMINATED" },
        ["REJECTED"] = new() { "DRAFT", "ARCHIVED" },
        ["FAILED"] = new() { "PROVISIONING", "ROLLBACK_REQUIRED", "TERMINATED" },
        ["ROLLBACK_REQUIRED"] = new() { "PROVISIONING", "TERMINATED" },
        ["TERMINATED"] = new() { "ARCHIVED" },
        ["ARCHIVED"] = new()
    };

    public bool CanTransition(string from, string to)
        => Transitions.TryGetValue(from, out var set) && set.Contains(to);

    public void Guard(string from, string to)
    {
        if (!CanTransition(from, to))
            throw new InvalidOperationException($"Illegal onboarding transition {from} → {to}.");
    }

    public IReadOnlyCollection<string> Next(string from)
        => Transitions.TryGetValue(from, out var set) ? set : Array.Empty<string>();
}

/// <summary>DSM lifecycle state machine (§25).</summary>
public class DsmStateMachine
{
    private static readonly Dictionary<string, HashSet<string>> Transitions = new()
    {
        ["DRAFT"] = new() { "GENERATED", "ARCHIVED" },
        ["GENERATED"] = new() { "VALIDATED", "FAILED" },
        ["VALIDATED"] = new() { "PENDING_APPROVAL", "FAILED" },
        ["PENDING_APPROVAL"] = new() { "APPROVED", "FAILED" },
        ["APPROVED"] = new() { "PLANNED", "SUPERSEDED" },
        ["PLANNED"] = new() { "APPLYING", "SUPERSEDED" },
        ["APPLYING"] = new() { "APPLIED", "FAILED", "ROLLBACK_REQUIRED" },
        ["APPLIED"] = new() { "VERIFIED", "ROLLBACK_REQUIRED" },
        ["VERIFIED"] = new() { "ACTIVE", "ROLLBACK_REQUIRED" },
        ["ACTIVE"] = new() { "SUPERSEDED", "ARCHIVED" },
        ["ROLLBACK_REQUIRED"] = new() { "ROLLED_BACK", "APPLYING" },
        ["ROLLED_BACK"] = new() { "PLANNED", "ARCHIVED" },
        ["FAILED"] = new() { "GENERATED", "ARCHIVED" },
        ["SUPERSEDED"] = new() { "ARCHIVED" },
        ["ARCHIVED"] = new()
    };

    public bool CanTransition(string from, string to)
        => Transitions.TryGetValue(from, out var set) && set.Contains(to);

    public void Guard(string from, string to)
    {
        if (!CanTransition(from, to))
            throw new InvalidOperationException($"Illegal DSM transition {from} → {to}.");
    }
}

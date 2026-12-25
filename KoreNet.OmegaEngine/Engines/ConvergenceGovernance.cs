using KoreNet.OmegaEngine.Capabilities;

namespace KoreNet.OmegaEngine.Engines;

/// <summary>
/// Ω01 convergence governance workflow — turns convergence analysis gaps into
/// governed remediation actions. The workflow never remediates autonomously:
/// every action requires a governance approval record before it may be marked
/// in-progress, and closure requires post-remediation verification evidence.
/// Fail closed: unverifiable closure leaves the action open.
/// </summary>
public sealed class ConvergenceGovernance
{
    public enum ActionState { Proposed, Approved, InProgress, VerificationPending, Closed, Rejected }

    public enum GapSeverity { Critical, High, Medium, Low }

    public sealed record RemediationAction(
        string ActionId,
        string GapKind,
        string GapDescription,
        GapSeverity Severity,
        ActionState State,
        string? ApprovalRef,
        string? ApprovedBy,
        IReadOnlyList<string> EvidenceRefs);

    public sealed record GovernanceApproval(
        string ApprovalRef, string ApprovedBy, DateTimeOffset ApprovedAt, string SignatureRef);

    /// <summary>Severity classification by gap kind — deterministic, documented.</summary>
    public static GapSeverity Classify(string gapKind) => gapKind switch
    {
        "MISSING_ACTUAL" => GapSeverity.Critical,   // required component absent from the estate
        "DRIFTED" => GapSeverity.High,              // observed version diverges from desired
        "DUPLICATE" => GapSeverity.Medium,          // capability claimed by multiple components
        "MISSING_DESIRED" => GapSeverity.Low,       // observed component outside desired-state coverage
        _ => GapSeverity.Medium,
    };

    /// <summary>Convert a convergence assessment into proposed remediation actions.</summary>
    public IReadOnlyList<RemediationAction> Propose(OmegaTranscendentalService.ArchitectureAssessment assessment)
    {
        ArgumentNullException.ThrowIfNull(assessment);
        return assessment.Gaps.Select((g, i) => new RemediationAction(
            ActionId: $"conv-{i + 1:D4}",
            GapKind: g.Kind,
            GapDescription: g.Detail,
            Severity: Classify(g.Kind),
            State: ActionState.Proposed,
            ApprovalRef: null,
            ApprovedBy: null,
            EvidenceRefs: Array.Empty<string>())).ToList();
    }

    /// <summary>
    /// Approve an action. Critical-severity actions additionally require the
    /// approval to carry a signature reference — unsigned critical approvals
    /// are refused (fail closed).
    /// </summary>
    public RemediationAction Approve(RemediationAction action, GovernanceApproval approval)
    {
        ArgumentNullException.ThrowIfNull(approval);
        if (action.State != ActionState.Proposed)
            throw new InvalidOperationException($"cannot approve action in state {action.State}");
        if (string.IsNullOrWhiteSpace(approval.ApprovedBy))
            throw new InvalidOperationException("approval requires an approver identity");
        if (action.Severity == GapSeverity.Critical && string.IsNullOrWhiteSpace(approval.SignatureRef))
            throw new InvalidOperationException(
                "critical-severity convergence actions require a signed approval — refused");
        return action with
        {
            State = ActionState.Approved,
            ApprovalRef = approval.ApprovalRef,
            ApprovedBy = approval.ApprovedBy,
        };
    }

    /// <summary>Begin execution — only from Approved. The workflow performs no
    /// remediation itself; execution is the operator's act, tracked here.</summary>
    public RemediationAction BeginExecution(RemediationAction action)
    {
        if (action.State != ActionState.Approved)
            throw new InvalidOperationException(
                $"cannot execute action in state {action.State} — governance approval required first");
        return action with { State = ActionState.InProgress };
    }

    /// <summary>Mark execution complete, awaiting post-remediation verification.</summary>
    public RemediationAction ExecutionComplete(RemediationAction action, string executionEvidenceRef)
    {
        if (action.State != ActionState.InProgress)
            throw new InvalidOperationException($"action is not in progress (state {action.State})");
        if (string.IsNullOrWhiteSpace(executionEvidenceRef))
            throw new InvalidOperationException("execution completion requires an evidence reference");
        return action with
        {
            State = ActionState.VerificationPending,
            EvidenceRefs = action.EvidenceRefs.Concat(new[] { executionEvidenceRef }).ToList(),
        };
    }

    /// <summary>
    /// Close the action — only when post-remediation verification evidence shows
    /// the underlying gap resolved. Re-running the convergence assessment must
    /// no longer contain the gap; absence of that evidence keeps it open.
    /// </summary>
    public RemediationAction Close(
        RemediationAction action,
        OmegaTranscendentalService.ArchitectureAssessment postRemediationAssessment,
        string verificationEvidenceRef)
    {
        if (action.State != ActionState.VerificationPending)
            throw new InvalidOperationException($"cannot close action in state {action.State}");
        if (string.IsNullOrWhiteSpace(verificationEvidenceRef))
            throw new InvalidOperationException("closure requires verification evidence — fail closed");
        var stillOpen = postRemediationAssessment.Gaps.Any(g =>
            g.Kind == action.GapKind && g.Detail == action.GapDescription);
        if (stillOpen)
            throw new InvalidOperationException(
                "post-remediation assessment still contains the gap — closure refused");
        return action with
        {
            State = ActionState.Closed,
            EvidenceRefs = action.EvidenceRefs.Concat(new[] { verificationEvidenceRef }).ToList(),
        };
    }
}

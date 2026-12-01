namespace KoreNet.OmegaEngine.DesiredState;

/// <summary>
/// The availability posture a reconcile target reports. Anything other than
/// <see cref="Healthy"/> is an availability incident — never evidence of
/// scale-down intent. A failed pod, a capacity shortage or an unavailable
/// external node is answered with a governed recovery signal (scale up /
/// replace), never a suspension.
/// </summary>
public enum ScaleAvailabilitySignal
{
    Healthy,
    FailedPods,
    CapacityShortage,
    ExternalNodeUnavailable,
}

/// <summary>
/// How a reconcile decision was reached. <see cref="EnforceHumanInstruction"/>
/// means a durable authenticated instruction is in force and sets the
/// effective replica count. <see cref="RestoreApprovedTarget"/> means the
/// last governing instruction expired or was explicitly restored/revoked and
/// the prior approved target is back in force. <see cref="ApprovedFloor"/>
/// means no instruction governs the target at all — the approved floor is
/// the only answer automation may produce.
/// </summary>
public enum ScaleDecisionKind
{
    EnforceHumanInstruction,
    RestoreApprovedTarget,
    ApprovedFloor,
}

/// <summary>
/// Non-authoritative signals raised alongside a decision. Flags are how the
/// reconciler reports the things it must never silently absorb: unexplained
/// low replica counts, unresolved membership, and availability incidents.
/// </summary>
[Flags]
public enum ScaleDecisionFlag
{
    None = 0,

    /// <summary>
    /// The target is observed below its effective replica count and no active
    /// instruction explains it. A pre-existing low replica count is not
    /// evidence of intent — it is a discrepancy.
    /// </summary>
    UnexplainedReduction = 1,

    /// <summary>
    /// The target's desk/node membership could not be resolved, so member-
    /// scoped instructions cannot be fully evaluated. A discovery issue —
    /// the target is reconciled to its approved state, never exempted.
    /// </summary>
    UnresolvedMembership = 2,

    /// <summary>
    /// The target reported a non-healthy availability signal — an
    /// availability incident, recorded on the decision.
    /// </summary>
    AvailabilityIncident = 4,

    /// <summary>
    /// Recovery requires governance — scale up or replace under the approved
    /// target; the incident is never treated as an instruction.
    /// </summary>
    GovernedRecoveryRequired = 8,
}

/// <summary>
/// The outcome of one reconcile pass over the target set.
/// <see cref="Reconciled"/> means every target sits at its approved floor or
/// an enforced instruction. <see cref="AttentionRequired"/> means at least
/// one decision carries a flag — discrepancy, discovery issue or incident —
/// that a human or a governed runbook must look at.
/// </summary>
public enum ScaleReconcileStatus { Reconciled, AttentionRequired }

/// <summary>
/// One workload/member under reconciliation. The approved numbers are the
/// desired-state half of the decision: <see cref="ApprovedFloorReplicas"/> is
/// the minimum the platform may ever run (the approved floor) and
/// <see cref="ApprovedTargetReplicas"/> is the count approved before any
/// instruction — the "prior approved target" a lapsed instruction restores.
/// </summary>
/// <remarks>
/// <see cref="ObservedReplicas"/> is evidence, not authority: a low observed
/// count without a matching instruction is flagged as an unexplained
/// reduction, never blessed. <see cref="MembershipResolved"/> false marks a
/// newly discovered or unresolved member — reconciled normally, flagged as a
/// discovery issue, never silently exempted.
/// </remarks>
public sealed record ScaleReconcileTarget(
    string Name,
    string Namespace,
    DesiredComponentKind Kind,
    int ApprovedFloorReplicas,
    int ApprovedTargetReplicas)
{
    /// <summary>Currently observed desired replicas, or null when unobserved.</summary>
    public int? ObservedReplicas { get; init; }

    /// <summary>Node this target resolves to, when known — enables node-scoped instructions.</summary>
    public string? NodeName { get; init; }

    /// <summary>Desk this target resolves to, when known — enables desk-scoped instructions.</summary>
    public string? DeskId { get; init; }

    /// <summary>
    /// False when desk/node membership cannot be resolved — node- and
    /// desk-scoped instructions then cannot be fully evaluated and the
    /// decision is flagged <see cref="ScaleDecisionFlag.UnresolvedMembership"/>.
    /// </summary>
    public bool MembershipResolved { get; init; } = true;

    /// <summary>Reported availability posture; non-healthy raises an incident + governed recovery.</summary>
    public ScaleAvailabilitySignal Availability { get; init; } = ScaleAvailabilitySignal.Healthy;
}

/// <summary>
/// The decision for one target: the effective replica count automation may
/// hold, how it was reached, which instruction (if any) drove it, and every
/// flag the pass raised.
/// </summary>
public sealed record ScaleDecision(
    string TargetName,
    string Namespace,
    ScaleDecisionKind Kind,
    int EffectiveReplicas,
    int ApprovedFloorReplicas,
    int ApprovedTargetReplicas,
    string? AppliedInstructionId,
    ScaleDecisionFlag Flags,
    IReadOnlyList<string> Findings);

/// <summary>Aggregate counts for the report header.</summary>
public sealed record ScaleReconcileSummary(
    int TargetCount,
    int EnforcedInstructionCount,
    int RestoredCount,
    int FloorCount,
    int DiscrepancyCount,
    int DiscoveryIssueCount,
    int IncidentCount);

/// <summary>
/// The outcome of <see cref="ScaleInstructionReconciler.Reconcile"/> — the
/// effective fleet scale posture plus every discrepancy, discovery issue and
/// incident the pass surfaced. Deterministically ordered so the same inputs
/// always produce the same report.
/// </summary>
public sealed record ScaleReconcileReport(
    ScaleReconcileStatus OverallStatus,
    IReadOnlyList<ScaleDecision> Decisions,
    ScaleReconcileSummary Summary,
    IReadOnlyList<string> Warnings);

/// <summary>
/// Pure desired-target-vs-instruction reconciliation — the scale-control
/// half of the desired-state machinery. Given each target's approved state
/// and the durable instruction set, it produces the effective replica target
/// automation must hold.
/// </summary>
/// <remarks>
/// Semantics, all fail-closed and none negotiable:
/// <list type="bullet">
/// <item>An in-force instruction → the requested count is enforced, every
/// cycle, until it expires or is explicitly restored/revoked. Instructions
/// are durable — they bind on every reconcile, not just the first.</item>
/// <item>An expired/restored/revoked instruction → the prior approved target
/// is restored.</item>
/// <item>No instruction → the approved floor. Automation scales up and
/// replaces failures; it never suspends the idle.</item>
/// <item>A pre-existing low replica count is NOT evidence of intent — it is
/// an <see cref="ScaleDecisionFlag.UnexplainedReduction"/> discrepancy.</item>
/// <item>Unresolved desk/node membership is a discovery issue — the target is
/// reconciled to approved state, never silently exempted.</item>
/// <item>Failed pods, capacity shortage or an unavailable external node are
/// availability incidents with a governed recovery signal — never read as
/// scale-down instructions.</item>
/// </list>
/// There is no I/O and no clock access beyond the supplied instant — the
/// report is a function of its inputs and can be recomputed and re-verified
/// by any party holding the same targets, instructions and instant.
/// </remarks>
public static class ScaleInstructionReconciler
{
    /// <summary>
    /// Reconcile every target against the instruction set at
    /// <paramref name="nowUtc"/>.
    /// </summary>
    /// <param name="targets">The approved scale targets (from desired-state).</param>
    /// <param name="instructions">The durable instruction set (from <see cref="IScaleInstructionStore"/>).</param>
    /// <param name="nowUtc">The instant to evaluate expiry against — passed, never read from a clock, so decisions are deterministic.</param>
    public static ScaleReconcileReport Reconcile(
        IReadOnlyList<ScaleReconcileTarget> targets,
        IReadOnlyList<ScaleDownInstruction> instructions,
        DateTimeOffset nowUtc)
    {
        var warnings = new List<string>();

        // Fail closed twice: the store validates at load, and the reconciler
        // re-validates so a hand-assembled instruction set cannot sneak an
        // invalid record past the gate.
        var valid = new List<ScaleDownInstruction>();
        foreach (var instruction in instructions)
        {
            var violations = ScaleInstructionValidator.Validate(instruction);
            if (violations.Count == 0)
            {
                valid.Add(instruction);
            }
            else
            {
                warnings.Add(
                    $"instruction '{instruction?.InstructionId ?? "<null>"}' failed validation " +
                    $"({string.Join("; ", violations)}) — treated as absent");
            }
        }

        var decisions = targets
            .OrderBy(t => t.Namespace, StringComparer.Ordinal)
            .ThenBy(t => t.Name, StringComparer.Ordinal)
            .Select(t => Decide(t, valid, nowUtc))
            .ToList();

        var flagged = decisions.Count(d => d.Flags != ScaleDecisionFlag.None);
        var summary = new ScaleReconcileSummary(
            decisions.Count,
            decisions.Count(d => d.Kind == ScaleDecisionKind.EnforceHumanInstruction),
            decisions.Count(d => d.Kind == ScaleDecisionKind.RestoreApprovedTarget),
            decisions.Count(d => d.Kind == ScaleDecisionKind.ApprovedFloor),
            decisions.Count(d => (d.Flags & ScaleDecisionFlag.UnexplainedReduction) != 0),
            decisions.Count(d => (d.Flags & ScaleDecisionFlag.UnresolvedMembership) != 0),
            decisions.Count(d => (d.Flags & ScaleDecisionFlag.AvailabilityIncident) != 0));

        return new ScaleReconcileReport(
            flagged > 0 ? ScaleReconcileStatus.AttentionRequired : ScaleReconcileStatus.Reconciled,
            decisions, summary, warnings);
    }

    /// <summary>
    /// Decide the effective replica count for one target.
    /// </summary>
    private static ScaleDecision Decide(
        ScaleReconcileTarget target,
        IReadOnlyList<ScaleDownInstruction> instructions,
        DateTimeOffset nowUtc)
    {
        var flags = ScaleDecisionFlag.None;
        var findings = new List<string>();

        if (!target.MembershipResolved)
        {
            flags |= ScaleDecisionFlag.UnresolvedMembership;
            findings.Add(
                "unresolved desk/node membership — discovery issue; reconciled to approved state without silent exemption");
        }

        var applicable = instructions
            .Where(i => ScopeMatches(i.Scope, target))
            .ToList();

        var active = applicable
            .Where(i => IsInForce(i, nowUtc))
            .OrderByDescending(i => i.IssuedAt)
            .ThenBy(i => i.InstructionId, StringComparer.Ordinal)
            .ToList();

        var lapsed = applicable
            .Where(i => !IsInForce(i, nowUtc))
            .OrderByDescending(i => i.IssuedAt)
            .ThenBy(i => i.InstructionId, StringComparer.Ordinal)
            .ToList();

        ScaleDecisionKind kind;
        int effective;
        string? appliedId = null;

        if (active.Count > 0)
        {
            var winner = active[0];
            kind = ScaleDecisionKind.EnforceHumanInstruction;
            effective = winner.RequestedReplicas;
            appliedId = winner.InstructionId;
            findings.Add(
                $"human instruction {winner.InstructionId} in force " +
                $"({winner.Scope.Kind}/{winner.Scope.Selector}, issued by " +
                $"{winner.IssuedBy.HumanIdentity} under {winner.IssuedBy.Authority}): " +
                $"requested {winner.RequestedReplicas} — '{winner.Reason}'");
            foreach (var extra in active.Skip(1))
            {
                findings.Add(
                    $"additional active instruction {extra.InstructionId} " +
                    $"(requested {extra.RequestedReplicas}) superseded by later-issued {winner.InstructionId}");
            }
            if (lapsed.Count > 0)
            {
                findings.Add(
                    $"{lapsed.Count} lapsed/terminal instruction(s) also match but are superseded while an instruction is in force");
            }
        }
        else if (lapsed.Count > 0)
        {
            kind = ScaleDecisionKind.RestoreApprovedTarget;
            effective = PriorApproved(target);
            var last = lapsed[0];
            findings.Add(
                $"instruction {last.InstructionId} no longer in force " +
                $"({DescribeCessation(last, nowUtc)}) — restoring prior approved target {effective}");
        }
        else
        {
            kind = ScaleDecisionKind.ApprovedFloor;
            effective = PriorApproved(target);
            findings.Add(
                $"no governing instruction — holding approved target {effective}");
        }

        // The approved floor is a hard lower bound automation can never break;
        // only an in-force human instruction may set a lower effective count.
        if (kind != ScaleDecisionKind.EnforceHumanInstruction && effective < target.ApprovedFloorReplicas)
        {
            findings.Add(
                $"prior approved target {effective} is below approved floor {target.ApprovedFloorReplicas} — floor wins (approved-state contradiction)");
            effective = target.ApprovedFloorReplicas;
        }

        if (target.ObservedReplicas is { } observed)
        {
            if (observed < effective)
            {
                if (kind == ScaleDecisionKind.EnforceHumanInstruction)
                {
                    findings.Add(
                        $"observed {observed} below instructed {effective} — enforcement lag, scale up to the instructed count");
                }
                else
                {
                    flags |= ScaleDecisionFlag.UnexplainedReduction;
                    findings.Add(
                        $"observed {observed} below effective {effective} with no instruction in force — " +
                        "a pre-existing low replica count is not evidence of intent; discrepancy raised");
                }
            }
            else if (observed > effective && kind == ScaleDecisionKind.EnforceHumanInstruction)
            {
                findings.Add(
                    $"observed {observed} above instructed {effective} — scale down to the instructed count");
            }
        }

        if (target.Availability != ScaleAvailabilitySignal.Healthy)
        {
            flags |= ScaleDecisionFlag.AvailabilityIncident | ScaleDecisionFlag.GovernedRecoveryRequired;
            findings.Add(
                $"availability incident ({DescribeAvailability(target.Availability)}) — recorded; " +
                "governed recovery signalled (scale up / replace under approved target, never suspension)");
        }

        return new ScaleDecision(
            target.Name, target.Namespace, kind, effective,
            target.ApprovedFloorReplicas, target.ApprovedTargetReplicas,
            appliedId, flags, findings);
    }

    /// <summary>The approved count to hold absent an in-force instruction: the prior approved target, never below the floor.</summary>
    private static int PriorApproved(ScaleReconcileTarget target) =>
        Math.Max(target.ApprovedFloorReplicas, target.ApprovedTargetReplicas);

    /// <summary>
    /// An instruction is in force when its stored lifecycle is non-terminal
    /// AND its expiry has not lapsed at <paramref name="nowUtc"/>. Stored
    /// <c>expired</c>/<c>restored</c>/<c>revoked</c> statuses are terminal
    /// even if the clock would still admit the instruction — an explicit
    /// human transition ends intent immediately.
    /// </summary>
    private static bool IsInForce(ScaleDownInstruction instruction, DateTimeOffset nowUtc) =>
        instruction.Status is ScaleInstructionLifecycle.Issued or ScaleInstructionLifecycle.Active
        && (instruction.ExpiresAt is null || instruction.ExpiresAt > nowUtc);

    private static string DescribeCessation(ScaleDownInstruction instruction, DateTimeOffset nowUtc) =>
        instruction.Status switch
        {
            ScaleInstructionLifecycle.Expired => "status=expired",
            ScaleInstructionLifecycle.Restored => "status=restored (explicit human restore)",
            ScaleInstructionLifecycle.Revoked => "status=revoked",
            _ => $"expiresAt {instruction.ExpiresAt:O} lapsed at {nowUtc:O}",
        };

    private static string DescribeAvailability(ScaleAvailabilitySignal signal) => signal switch
    {
        ScaleAvailabilitySignal.FailedPods => "failed pods",
        ScaleAvailabilitySignal.CapacityShortage => "capacity shortage",
        ScaleAvailabilitySignal.ExternalNodeUnavailable => "external node unavailable",
        _ => "unknown",
    };

    /// <summary>
    /// Whether an instruction scope binds a target. Workload scope requires
    /// the namespace plus an exact name match or the namespace-wide
    /// <c>*</c> selector. Node/desk scopes match on resolved membership —
    /// a target whose membership is unknown cannot be matched by a member-
    /// scoped instruction.
    /// </summary>
    private static bool ScopeMatches(ScaleInstructionScope scope, ScaleReconcileTarget target) =>
        scope.Kind switch
        {
            ScaleInstructionScopeKind.Workload =>
                string.Equals(scope.Namespace, target.Namespace, StringComparison.Ordinal)
                && (scope.Selector == "*"
                    || string.Equals(scope.Selector, target.Name, StringComparison.Ordinal)),
            ScaleInstructionScopeKind.Node =>
                target.NodeName is not null
                && string.Equals(scope.Selector, target.NodeName, StringComparison.Ordinal),
            ScaleInstructionScopeKind.Desk =>
                target.DeskId is not null
                && string.Equals(scope.Selector, target.DeskId, StringComparison.Ordinal),
            _ => false,
        };
}

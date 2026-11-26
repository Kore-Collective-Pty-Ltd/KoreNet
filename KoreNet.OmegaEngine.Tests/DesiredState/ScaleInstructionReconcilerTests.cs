using FluentAssertions;
using KoreNet.OmegaEngine.DesiredState;
using Xunit;

namespace KoreNet.OmegaEngine.Tests.DesiredState;

/// <summary>
/// The scale-control reconciler must enforce durable human scale-down
/// instructions — and nothing else. Instructions apply, expire and restore;
/// they are durable across reconcile cycles; scope limits bind; a low
/// observed count without an instruction is a discrepancy, never intent.
/// </summary>
public class ScaleInstructionReconcilerTests
{
    private static readonly DateTimeOffset T0 =
        new(2026, 2, 1, 12, 0, 0, TimeSpan.Zero);

    private static ScaleDownInstruction Instruction(
        string id = "sdi-20260201-test",
        ScaleInstructionScopeKind kind = ScaleInstructionScopeKind.Workload,
        string selector = "settlement-api",
        string? ns = "korenet",
        int requested = 0,
        ScaleInstructionLifecycle status = ScaleInstructionLifecycle.Active,
        DateTimeOffset? expiresAt = null,
        DateTimeOffset? issuedAt = null) =>
        new(id,
            new ScaleInstructionIssuer("bryan.maiden@korenet", "owner"),
            "koreid:mfa:session-9f3",
            new ScaleInstructionScope(kind, selector) { Namespace = ns },
            requested,
            issuedAt ?? T0.AddHours(-1),
            "maintenance window RB-2026-114 — desk quiet hours",
            status)
        {
            ExpiresAt = expiresAt,
            RestorationCondition = "RB-2026-114 closed",
        };

    private static ScaleReconcileTarget Target(
        string name = "settlement-api",
        string ns = "korenet",
        int floor = 2,
        int approved = 3,
        int? observed = 3) =>
        new(name, ns, DesiredComponentKind.Deployment, floor, approved)
        {
            ObservedReplicas = observed,
        };

    private static ScaleDecision DecideOne(
        ScaleReconcileTarget target,
        params ScaleDownInstruction[] instructions) =>
        ScaleInstructionReconciler
            .Reconcile([target], instructions, T0)
            .Decisions.Should().ContainSingle().Which;

    // ---------- instruction apply / expire / restore ----------

    [Fact]
    public void Active_instruction_enforces_requested_replicas()
    {
        var decision = DecideOne(Target(), Instruction(requested: 0));

        decision.Kind.Should().Be(ScaleDecisionKind.EnforceHumanInstruction);
        decision.EffectiveReplicas.Should().Be(0,
            "a durable authenticated instruction may hold a workload at zero — automation alone never may");
        decision.AppliedInstructionId.Should().Be("sdi-20260201-test");
        decision.Findings.Should().Contain(f => f.Contains("bryan.maiden@korenet"));
    }

    [Fact]
    public void Issued_status_is_in_force_just_like_active()
    {
        var decision = DecideOne(Target(), Instruction(
            status: ScaleInstructionLifecycle.Issued, requested: 1));

        decision.Kind.Should().Be(ScaleDecisionKind.EnforceHumanInstruction);
        decision.EffectiveReplicas.Should().Be(1);
    }

    [Fact]
    public void Expired_instruction_restores_prior_approved_target()
    {
        var decision = DecideOne(Target(approved: 3), Instruction(
            requested: 0, expiresAt: T0.AddMinutes(-1)));

        decision.Kind.Should().Be(ScaleDecisionKind.RestoreApprovedTarget);
        decision.EffectiveReplicas.Should().Be(3,
            "the lapsed instruction no longer binds — the prior approved target returns");
        decision.AppliedInstructionId.Should().BeNull();
        decision.Findings.Should().Contain(f => f.Contains("lapsed"));
    }

    [Fact]
    public void Explicitly_restored_instruction_releases_target_immediately()
    {
        var decision = DecideOne(Target(approved: 3), Instruction(
            requested: 0,
            status: ScaleInstructionLifecycle.Restored,
            expiresAt: T0.AddDays(30)));

        decision.Kind.Should().Be(ScaleDecisionKind.RestoreApprovedTarget,
            "a stored terminal status ends intent even when the clock would still admit it");
        decision.EffectiveReplicas.Should().Be(3);
    }

    [Fact]
    public void Revoked_instruction_releases_target()
    {
        var decision = DecideOne(Target(approved: 2),
            Instruction(status: ScaleInstructionLifecycle.Revoked));

        decision.Kind.Should().Be(ScaleDecisionKind.RestoreApprovedTarget);
        decision.EffectiveReplicas.Should().Be(2);
    }

    [Fact]
    public void Instruction_is_durable_across_reconcile_cycles()
    {
        var instruction = Instruction(requested: 0);
        var targets = new[] { Target() };

        var first = ScaleInstructionReconciler.Reconcile(targets, [instruction], T0);
        var second = ScaleInstructionReconciler.Reconcile(
            targets, [instruction], T0.AddDays(7));

        first.Decisions[0].EffectiveReplicas.Should().Be(0);
        second.Decisions[0].EffectiveReplicas.Should().Be(0,
            "an instruction with no expiry binds on every cycle until restored — durability is the point");
        second.Decisions[0].Kind.Should().Be(ScaleDecisionKind.EnforceHumanInstruction);
    }

    // ---------- scope limits ----------

    [Fact]
    public void Workload_instruction_does_not_leak_to_other_workloads_or_namespaces()
    {
        var targets = new[]
        {
            Target("settlement-api"),
            Target("other-api"),
            Target("settlement-api", ns: "banks"),
        };

        var report = ScaleInstructionReconciler.Reconcile(
            targets, [Instruction(selector: "settlement-api", ns: "korenet", requested: 0)], T0);

        report.Decisions.Single(d => d.TargetName == "settlement-api" && d.Namespace == "korenet")
            .Kind.Should().Be(ScaleDecisionKind.EnforceHumanInstruction);
        report.Decisions.Single(d => d.TargetName == "other-api")
            .Kind.Should().Be(ScaleDecisionKind.ApprovedFloor);
        report.Decisions.Single(d => d.TargetName == "settlement-api" && d.Namespace == "banks")
            .Kind.Should().Be(ScaleDecisionKind.ApprovedFloor,
                "same name, different namespace — the instruction does not follow");
    }

    [Fact]
    public void Wildcard_selector_binds_every_workload_in_the_namespace()
    {
        var report = ScaleInstructionReconciler.Reconcile(
            [Target("a"), Target("b"), Target("c", ns: "other")],
            [Instruction(selector: "*", requested: 1)], T0);

        report.Decisions.Where(d => d.Namespace == "korenet")
            .Should().OnlyContain(d => d.Kind == ScaleDecisionKind.EnforceHumanInstruction);
        report.Decisions.Single(d => d.Namespace == "other")
            .Kind.Should().Be(ScaleDecisionKind.ApprovedFloor);
    }

    [Fact]
    public void Node_and_desk_scopes_bind_membership_not_names()
    {
        var onNode = Target("w1") with { NodeName = "agent-node-7", DeskId = "treasury" };
        var elsewhere = Target("w2") with { NodeName = "agent-node-9", DeskId = "retail" };

        var report = ScaleInstructionReconciler.Reconcile(
            [onNode, elsewhere],
            [
                Instruction("sdi-20260201-node", ScaleInstructionScopeKind.Node,
                    "agent-node-7", ns: null, requested: 0),
            ], T0);

        report.Decisions.Single(d => d.TargetName == "w1")
            .Kind.Should().Be(ScaleDecisionKind.EnforceHumanInstruction);
        report.Decisions.Single(d => d.TargetName == "w2")
            .Kind.Should().Be(ScaleDecisionKind.ApprovedFloor);
    }

    [Fact]
    public void Member_scoped_instruction_cannot_bind_unresolved_membership()
    {
        var target = Target("w1") with { MembershipResolved = false };

        var decision = DecideOne(target,
            Instruction("sdi-20260201-node", ScaleInstructionScopeKind.Node,
                "agent-node-7", ns: null, requested: 0));

        decision.Kind.Should().Be(ScaleDecisionKind.ApprovedFloor,
            "unresolved membership cannot match a node-scoped instruction");
        decision.Flags.Should().HaveFlag(ScaleDecisionFlag.UnresolvedMembership,
            "new/unresolved membership is a discovery issue — reconciled, never silently exempted");
        decision.EffectiveReplicas.Should().Be(3);
    }

    // ---------- no-instruction floor ----------

    [Fact]
    public void No_instruction_holds_the_approved_target()
    {
        var decision = DecideOne(Target(floor: 2, approved: 3));

        decision.Kind.Should().Be(ScaleDecisionKind.ApprovedFloor);
        decision.EffectiveReplicas.Should().Be(3);
        decision.Flags.Should().Be(ScaleDecisionFlag.None);
    }

    [Fact]
    public void Approved_floor_is_a_hard_lower_bound_without_an_instruction()
    {
        // Approved-state contradiction: prior approved target below the floor.
        var decision = DecideOne(Target(floor: 4, approved: 2));

        decision.EffectiveReplicas.Should().Be(4,
            "automation never goes below the approved floor — the floor wins the contradiction");
    }

    // ---------- discrepancy flagging ----------

    [Fact]
    public void Low_observed_count_without_instruction_is_a_discrepancy_not_intent()
    {
        var report = ScaleInstructionReconciler.Reconcile(
            [Target(approved: 3, observed: 0)], [], T0);

        report.OverallStatus.Should().Be(ScaleReconcileStatus.AttentionRequired);
        var decision = report.Decisions[0];
        decision.Flags.Should().HaveFlag(ScaleDecisionFlag.UnexplainedReduction,
            "a pre-existing low replica count is not evidence of intent — it is flagged, not blessed");
        decision.EffectiveReplicas.Should().Be(3,
            "the approved target stands — automation scales back up, it does not ratify the low count");
        decision.Findings.Should().Contain(f => f.Contains("not evidence of intent"));
    }

    [Fact]
    public void Low_observed_count_after_restore_is_still_a_discrepancy()
    {
        var decision = DecideOne(Target(approved: 3, observed: 0),
            Instruction(requested: 0, expiresAt: T0.AddMinutes(-5)));

        decision.Kind.Should().Be(ScaleDecisionKind.RestoreApprovedTarget);
        decision.Flags.Should().HaveFlag(ScaleDecisionFlag.UnexplainedReduction);
    }

    [Fact]
    public void Observed_below_instructed_count_is_enforcement_lag_not_discrepancy()
    {
        var decision = DecideOne(Target(approved: 3, observed: 0),
            Instruction(requested: 1));

        decision.Kind.Should().Be(ScaleDecisionKind.EnforceHumanInstruction);
        decision.Flags.Should().NotHaveFlag(ScaleDecisionFlag.UnexplainedReduction);
        decision.Findings.Should().Contain(f => f.Contains("enforcement lag"));
    }

    // ---------- availability incidents ----------

    [Fact]
    public void Availability_signals_raise_incidents_and_governed_recovery_never_suspension()
    {
        var report = ScaleInstructionReconciler.Reconcile(
            [Target(approved: 2, observed: 1) with
             {
                 Availability = ScaleAvailabilitySignal.CapacityShortage,
             }],
            [], T0);

        var decision = report.Decisions[0];
        decision.Flags.Should().HaveFlag(ScaleDecisionFlag.AvailabilityIncident);
        decision.Flags.Should().HaveFlag(ScaleDecisionFlag.GovernedRecoveryRequired);
        decision.EffectiveReplicas.Should().Be(2,
            "a capacity shortage triggers governed recovery to the approved target — it is never read as an instruction");
        report.OverallStatus.Should().Be(ScaleReconcileStatus.AttentionRequired);
    }

    // ---------- competing instructions ----------

    [Fact]
    public void Later_issued_instruction_wins_when_several_are_active()
    {
        var older = Instruction("sdi-20260201-old", requested: 0, issuedAt: T0.AddHours(-3));
        var newer = Instruction("sdi-20260201-new", requested: 1, issuedAt: T0.AddMinutes(-10));

        var decision = DecideOne(Target(), older, newer);

        decision.EffectiveReplicas.Should().Be(1);
        decision.AppliedInstructionId.Should().Be("sdi-20260201-new");
        decision.Findings.Should().Contain(f => f.Contains("superseded"));
    }

    // ---------- validation: missing identity / authority / scope ----------

    [Fact]
    public void Validator_rejects_missing_identity_authority_and_scope()
    {
        var baseLine = Instruction();

        ScaleInstructionValidator.IsValid(baseLine).Should().BeTrue();

        ScaleInstructionValidator.Validate(baseLine with
            {
                IssuedBy = baseLine.IssuedBy with { HumanIdentity = "" },
            })
            .Should().ContainSingle(v => v.Contains("humanIdentity"));

        ScaleInstructionValidator.Validate(baseLine with
            {
                IssuedBy = baseLine.IssuedBy with { Authority = "" },
            })
            .Should().ContainSingle(v => v.Contains("authority"));

        ScaleInstructionValidator.Validate(baseLine with { Scope = null! })
            .Should().ContainSingle(v => v.Contains("scope is required"));

        ScaleInstructionValidator.Validate(baseLine with
            {
                Scope = baseLine.Scope with { Namespace = "  " },
            })
            .Should().ContainSingle(v => v.Contains("namespace"));

        ScaleInstructionValidator.Validate(baseLine with { AuthenticatedBy = "" })
            .Should().ContainSingle(v => v.Contains("authenticatedBy"));
    }

    [Fact]
    public void Reconciler_treats_invalid_instructions_as_absent_and_warns()
    {
        var bogus = Instruction() with { IssuedBy = new ScaleInstructionIssuer("", "") };

        var report = ScaleInstructionReconciler.Reconcile(
            [Target()], [bogus], T0);

        report.Decisions[0].Kind.Should().Be(ScaleDecisionKind.ApprovedFloor,
            "an instruction without identity/authority is not an instruction — it binds nothing");
        report.Warnings.Should().ContainSingle(w => w.Contains("failed validation"));
    }

    // ---------- determinism ----------

    [Fact]
    public void Reconcile_is_deterministic_for_identical_inputs()
    {
        var targets = new[] { Target("b"), Target("a") };
        var instructions = new[] { Instruction(selector: "a") };

        var first = ScaleInstructionReconciler.Reconcile(targets, instructions, T0);
        var second = ScaleInstructionReconciler.Reconcile(targets, instructions, T0);

        first.Should().BeEquivalentTo(second);
    }
}

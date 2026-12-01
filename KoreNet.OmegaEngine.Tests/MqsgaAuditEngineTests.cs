using FluentAssertions;
using KoreNet.OmegaEngine.Mqsga;
using Xunit;

namespace KoreNet.OmegaEngine.Tests;

public class MqsgaAuditEngineTests
{
    private static readonly MqsgaAuditEngine Engine = new();
    private static readonly MqsgaSubject Subject = new("svc-omega", "owner-eng", ["signer-1"]);
    private static readonly MqsgaAuditor Auditor = new("auditor-mqsga", ["audit"]);
    private static readonly DateTimeOffset T0 = new(2026, 10, 29, 0, 0, 0, TimeSpan.Zero);
    private static readonly DateTimeOffset T1 = new(2026, 10, 29, 1, 0, 0, TimeSpan.Zero);

    private static List<MqsgaGateResult> AllGates(GateVerdict v = GateVerdict.Pass) =>
        MqsgaGates.All.Select(g => new MqsgaGateResult(g, v, [$"ev-{g}"], [])).ToList();

    [Fact]
    public void Self_audit_is_refused_not_flagged()
    {
        var selfAuditor = new MqsgaAuditor("owner-eng", ["audit"]);
        var act = () => Engine.RunAudit(MqsgaAuditKind.OnDemand, Subject, selfAuditor, AllGates(), [], [], T0, T1);
        act.Should().Throw<InvalidOperationException>().WithMessage("*not independent*");
    }

    [Fact]
    public void Auditor_without_audit_permission_is_refused()
    {
        var act = () => Engine.RunAudit(MqsgaAuditKind.OnDemand, Subject, new MqsgaAuditor("ext", []), AllGates(), [], [], T0, T1);
        act.Should().Throw<InvalidOperationException>().WithMessage("*audit permission*");
    }

    [Fact]
    public void Audit_completion_is_distinct_from_control_success()
    {
        var gates = AllGates();
        gates[3] = gates[3] with { Verdict = GateVerdict.Fail, Findings = ["no security evidence"] };

        var report = Engine.RunAudit(MqsgaAuditKind.Scheduled, Subject, Auditor, gates, [], [], T0, T1);

        report.AuditComplete.Should().BeTrue("all sixteen gates carried a verdict");
        report.Outcome.Should().Be(MqsgaOutcome.ControlsFailed,
            "a complete audit can report failed controls — completion is not success");
    }

    [Fact]
    public void Missing_gates_yield_audit_incomplete_not_failure()
    {
        var report = Engine.RunAudit(
            MqsgaAuditKind.OnDemand, Subject, Auditor,
            [new MqsgaGateResult("BUILD", GateVerdict.Pass, ["ev"], [])],
            [], [], T0, T1);

        report.AuditComplete.Should().BeFalse();
        report.Outcome.Should().Be(MqsgaOutcome.AuditIncomplete);
        report.Gates.Should().HaveCount(16, "the report normalises to the full gate set");
        report.Gates.Should().Contain(g => g.Gate == "CHAOS" && g.Verdict == GateVerdict.NotRun);
    }

    [Fact]
    public void All_gates_passing_yields_controls_verified()
    {
        var report = Engine.RunAudit(MqsgaAuditKind.PreDeployment, Subject, Auditor, AllGates(), [], [], T0, T1);
        report.Outcome.Should().Be(MqsgaOutcome.ControlsVerified);
    }

    [Fact]
    public void Audit_seal_binds_to_report_content()
    {
        var report = Engine.RunAudit(MqsgaAuditKind.PostDeployment, Subject, Auditor, AllGates(), [], ["scope-note"], T0, T1);
        Engine.VerifySeal(report).Should().BeTrue();

        var tampered = report with
        {
            Gates = report.Gates.Select(g =>
                g.Gate == "UNIT" ? g with { Verdict = GateVerdict.Fail } : g).ToList(),
        };
        Engine.VerifySeal(tampered).Should().BeFalse(
            "changing a verdict after sealing must break the seal");
    }

    [Fact]
    public void Passing_gate_without_evidence_fails_controls_and_remains_sealed()
    {
        var gates = AllGates();
        gates[3] = gates[3] with { EvidenceRefs = [] };
        var report = Engine.RunAudit(
            MqsgaAuditKind.PreDeployment, Subject, Auditor, gates, [], [], T0, T1);
        report.AuditComplete.Should().BeTrue();
        report.Outcome.Should().Be(MqsgaOutcome.ControlsFailed);
        report.Gates[3].Verdict.Should().Be(GateVerdict.Fail);
        Engine.VerifySeal(report).Should().BeTrue();
        MqsgaAuditEngine.IsSatisfying(report).Should().BeFalse();
    }

    [Fact]
    public void Placeholder_evidence_is_not_valid_for_a_pass()
    {
        var gates = AllGates();
        gates[0] = gates[0] with { EvidenceRefs = ["not-measured"] };
        var report = Engine.RunAudit(
            MqsgaAuditKind.PreDeployment, Subject, Auditor, gates, [], [], T0, T1);
        report.Outcome.Should().Be(MqsgaOutcome.ControlsFailed);
    }

    [Fact]
    public void Forged_outcome_cannot_reuse_the_original_audit_seal()
    {
        var gates = AllGates();
        gates[3] = gates[3] with { Verdict = GateVerdict.Fail };
        var report = Engine.RunAudit(
            MqsgaAuditKind.PostDeployment, Subject, Auditor, gates, [], [], T0, T1);
        Engine.VerifySeal(report).Should().BeTrue();

        var forged = report with {
            Outcome = MqsgaOutcome.ControlsVerified,
            AuditComplete = true,
        };
        Engine.VerifySeal(forged).Should().BeFalse(
            "changing the outcome cannot turn failed sealed gates into accepted controls");
        MqsgaAuditEngine.IsSatisfying(forged).Should().BeFalse();
    }

    [Fact]
    public void Duplicate_gate_submissions_are_rejected()
    {
        var gates = AllGates();
        gates.Add(gates[0]);
        var act = () => Engine.RunAudit(
            MqsgaAuditKind.OnDemand, Subject, Auditor, gates, [], [], T0, T1);
        act.Should().Throw<InvalidOperationException>().WithMessage("*duplicate audit gates*");
    }

    [Fact]
    public void Unknown_gate_names_are_rejected()
    {
        var act = () => Engine.RunAudit(MqsgaAuditKind.OnDemand, Subject, Auditor,
            [new MqsgaGateResult("MADE_UP", GateVerdict.Pass, [], [])], [], [], T0, T1);
        act.Should().Throw<InvalidOperationException>().WithMessage("*unknown audit gates*");
    }
}

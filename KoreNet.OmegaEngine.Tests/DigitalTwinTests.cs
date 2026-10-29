using FluentAssertions;
using KoreNet.OmegaEngine.Cascades;
using KoreNet.OmegaEngine.Twins;
using Xunit;

namespace KoreNet.OmegaEngine.Tests;

public class DigitalTwinTests
{
    private static TwinSnapshot Snap() => new("snap-1", DateTimeOffset.UtcNow,
        new Dictionary<string, decimal> { ["nostro-usd"] = 1000m, ["vault-zar"] = 500m });

    [Fact]
    public void Projection_is_non_authoritative_and_never_mutates_snapshot()
    {
        var twin = new DigitalTwin(Snap());
        var p = twin.Project(new Scenario("stress", [
            new ScenarioStep("transfer", "nostro-usd", 600m, "vault-zar"),
        ]));

        p.IsAuthoritative.Should().BeFalse();
        p.Positions["nostro-usd"].Should().Be(400m);
        p.Positions["vault-zar"].Should().Be(1100m);
        // twin second run reproduces identical state — snapshot untouched
        twin.Project(new Scenario("again", [new ScenarioStep("adjust", "nostro-usd", 0m)]))
            .Positions["nostro-usd"].Should().Be(1000m);
    }

    [Fact]
    public void Breaches_are_reported_not_hidden()
    {
        var twin = new DigitalTwin(Snap());
        var p = twin.Project(new Scenario("overdraw", [
            new ScenarioStep("transfer", "nostro-usd", 1500m, "vault-zar"),
        ]));
        p.Breaches.Should().Contain(b => b.Contains("nostro-usd"));
    }

    [Fact]
    public void Stress_reports_worst_case_across_scenarios()
    {
        var twin = new DigitalTwin(Snap());
        var report = twin.Stress([
            new Scenario("s1", [new ScenarioStep("transfer", "nostro-usd", 300m, "x")]),
            new Scenario("s2", [new ScenarioStep("transfer", "nostro-usd", 900m, "x")]),
        ]);
        report.WorstCasePositions["nostro-usd"].Should().Be(100m);
        report.ScenariosRun.Should().Be(2);
    }
}

public class CascadeDefinitionsTests
{
    [Fact]
    public void All_sixteen_families_have_definitions_and_acyclic_triggers()
    {
        var defs = CascadeDefinitions.All();
        defs.Select(d => d.Family).Should().BeEquivalentTo(Enum.GetValues<CascadeFamily>());
        CascadeEngine.FindCycles(defs).Should().BeEmpty();
        new CascadeDefinitionRegistry(defs).All.Should().HaveCount(16);
    }

    [Fact]
    public void Jubilee_implements_the_section29_workflow_with_approval_gate()
    {
        var def = new CascadeDefinitionRegistry(CascadeDefinitions.All()).For(CascadeFamily.Jubilee);
        def.Stages.Select(s => s.StageId).Should().ContainInOrder(
            ["discover", "verify", "reconcile", "eligibility", "approve", "execute", "update_records", "verify_result", "seal_result"]);
        def.Stages.Single(s => s.StageId == "approve").RequiresApproval.Should().BeTrue(
            "debt relief always passes a human approval gate");
    }

    [Fact]
    public async Task Jubilee_cascade_halts_at_approval_gate()
    {
        var store = new InMemoryCascadeStore();
        var engine = new CascadeEngine(store, new AuditOnlyStageHandler());
        var def = new CascadeDefinitionRegistry(CascadeDefinitions.All()).For(CascadeFamily.Jubilee);
        var evt = new CascadeEvent("j1", null, "c1", CascadeFamily.Jubilee, "p", [], DateTimeOffset.UtcNow);

        var runTask = engine.ExecuteAsync(def, evt);
        await Task.Delay(200);
        (await store.GetRunAsync("j1"))!.Status.Should().Be(RunStatus.AwaitingApproval);

        engine.Approve("j1");
        var run = await runTask;
        run.Status.Should().Be(RunStatus.Completed);
    }

    [Fact]
    public void Registry_refuses_cyclic_definition_sets()
    {
        var act = () => new CascadeDefinitionRegistry(
        [
            new CascadeDefinition(CascadeFamily.Evidence, [], [CascadeFamily.Ledger]),
            new CascadeDefinition(CascadeFamily.Ledger, [], [CascadeFamily.Evidence]),
        ]);
        act.Should().Throw<InvalidOperationException>();
    }
}

public class SealSignerTests
{
    [Fact]
    public void Hmac_signatures_verify_and_reject_tampering()
    {
        var key = new byte[32];
        Random.Shared.NextBytes(key);
        var signer = new KoreNet.OmegaEngine.Harmonic.HmacSha256SealSigner(key, "signer-1");

        var hash = System.Security.Cryptography.SHA256.HashData("commitment"u8.ToArray());
        var sig = signer.Sign(hash);

        signer.Verify(hash, sig).Should().BeTrue();
        signer.Verify(System.Security.Cryptography.SHA256.HashData("other"u8.ToArray()), sig)
            .Should().BeFalse();
        signer.Verify(hash, "zz").Should().BeFalse();
    }

    [Fact]
    public void Short_keys_are_rejected()
    {
        var act = () => new KoreNet.OmegaEngine.Harmonic.HmacSha256SealSigner(new byte[16], "x");
        act.Should().Throw<ArgumentException>();
    }
}

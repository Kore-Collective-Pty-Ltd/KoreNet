using FluentAssertions;
using KoreNet.PreGenesisReadiness.Application.Validators;
using KoreNet.PreGenesisReadiness.Core.Enums;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.PreGenesisReadiness.Tests;

public sealed class GoLiveControlValidatorTests
{
    /// <summary>
    /// Measured from korenet_fabric on 2026-09-20 via count(*). Every topology register is
    /// populated except public.correspondent_relationships, which is empty. All 50 accounts have
    /// treasury_profile_id, vault_id and corridor_id NULL, which is 150 unresolved references.
    /// </summary>
    private static FakeFactProbe MeasuredEstate()
    {
        var probe = new FakeFactProbe()
            .WithTable("genesis_finalization", "institution_records", 46)
            .WithTable("genesis_finalization", "account_records", 50)
            .WithTable("genesis_finalization", "treasury_profiles", 5)
            .WithTable("genesis_finalization", "vault_records", 5)
            .WithTable("genesis_finalization", "corridor_records", 6)
            .WithTable("genesis_finalization", "liquidity_routes", 4)
            .WithTable("genesis_ledger", "ledger_merge_jobs", 6)
            .WithTable("public", "correspondent_relationships", 0);

        foreach (var column in new[] { "treasury_profile_id", "vault_id", "corridor_id" })
        {
            probe.WithConditionCount("genesis_finalization", "account_records", column, ColumnCondition.Null, 50);
        }

        return probe;
    }

    private static GoLiveControlValidator Validator(IReadinessFactProbe? probe) =>
        new(NullLogger<GoLiveControlValidator>.Instance, governanceProvider: null, probe);

    private static async Task<IReadOnlyList<CheckResult>> RunAsync(IReadinessFactProbe? probe) =>
        (await Validator(probe).ValidateAsync(Guid.NewGuid(), Guid.NewGuid())).Checks;

    private static CheckResult Check(IReadOnlyList<CheckResult> checks, string name) =>
        checks.Single(c => c.CheckName == name);

    [Fact]
    public async Task Populated_Topology_Registers_Pass()
    {
        var checks = await RunAsync(MeasuredEstate());

        foreach (var name in new[]
                 {
                     "stanlib_in_institution_topology", "accounts_in_account_topology",
                     "treasury_topology_registered", "vault_topology_registered",
                     "corridor_graph_registered", "ledger_graph_registered", "routing_map_generated",
                 })
        {
            Check(checks, name).Status.Should().Be(CheckStatus.Passed);
        }
    }

    [Fact]
    public async Task Empty_Correspondent_Graph_Fails()
    {
        var check = Check(await RunAsync(MeasuredEstate()), "correspondent_graph_registered");

        check.Status.Should().Be(CheckStatus.Failed);
        check.StatusDetail.Should().Contain("is empty");
    }

    /// <summary>
    /// A reference column that is NULL on every row is a broken reference, and the check that
    /// was named for exactly this reported a hardcoded pass.
    /// </summary>
    [Fact]
    public async Task Unresolved_Account_References_Fail()
    {
        var check = Check(await RunAsync(MeasuredEstate()), "no_broken_references");

        check.Status.Should().Be(CheckStatus.Failed);
        check.StatusDetail.Should().Contain("150 unresolved references");
        check.StatusDetail.Should().Contain("treasury_profile_id=50");
    }

    [Fact]
    public async Task Resolved_References_Pass()
    {
        var probe = new FakeFactProbe()
            .WithTable("genesis_finalization", "account_records", 50);

        Check(await RunAsync(probe), "no_broken_references").Status.Should().Be(CheckStatus.Passed);
    }

    /// <summary>Governance verification already fails closed and must stay that way.</summary>
    [Fact]
    public async Task Governance_Without_A_Provider_Still_Fails_Closed()
    {
        var checks = await RunAsync(MeasuredEstate());

        foreach (var name in new[]
                 {
                     "sentinel_armed", "gbcc_armed", "kors_armed",
                     "global_autonomy_state_ready", "genesis_sealed",
                 })
        {
            Check(checks, name).Status.Should().Be(CheckStatus.Failed);
        }
    }

    [Fact]
    public async Task Unregistered_Probe_Fails_Closed()
    {
        var checks = await RunAsync(probe: null);

        Check(checks, "corridor_graph_registered").Status.Should().Be(CheckStatus.Error);
        checks.Should().NotContain(c => c.Status == CheckStatus.Passed);
    }

    [Fact]
    public async Task Probe_Failure_Reports_Error_Not_Passed()
    {
        var checks = await RunAsync(new FakeFactProbe { Throws = new InvalidOperationException("refused") });

        Check(checks, "corridor_graph_registered").Status.Should().Be(CheckStatus.Error);
        checks.Should().NotContain(c => c.Status == CheckStatus.Passed);
    }

    [Fact]
    public async Task Every_Pass_Carries_Evidence()
    {
        var checks = await RunAsync(MeasuredEstate());

        checks.Should().NotContain(c => c.Status == CheckStatus.Passed && !c.IsEvidenced);
    }

    [Fact]
    public async Task No_Original_Check_Name_Disappears()
    {
        var names = (await RunAsync(MeasuredEstate())).Select(c => c.CheckName).ToList();

        names.Should().Contain(
        [
            "stanlib_in_institution_topology", "accounts_in_account_topology",
            "treasury_topology_registered", "vault_topology_registered", "corridor_graph_registered",
            "correspondent_graph_registered", "ledger_graph_registered", "routing_map_generated",
            "no_broken_references", "no_unowned_nodes", "cutover_plan_defined",
            "rollback_procedure_documented", "sentinel_armed", "gbcc_armed", "kors_armed",
            "global_autonomy_state_ready", "genesis_sealed",
        ]);
    }

    [Fact]
    public async Task Domain_Is_NotReady_Against_Measured_Estate()
    {
        var result = await Validator(MeasuredEstate()).ValidateAsync(Guid.NewGuid(), Guid.NewGuid());

        result.Classification.Should().Be(ReadinessClassification.NotReady);
    }
}

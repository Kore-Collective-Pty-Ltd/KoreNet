using FluentAssertions;
using KoreNet.PreGenesisReadiness.Application.Validators;
using KoreNet.PreGenesisReadiness.Core.Enums;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.PreGenesisReadiness.Tests;

public sealed class ToggleDependencyValidatorTests
{
    private const string Schema = "genesis_finalization";
    private const string Table = "toggle_records";
    private const string NameColumn = "toggle_name";

    private static readonly string[] StanlibToggles =
    {
        "STANLIB_ONBOARDING_ACTIVE", "STANLIB_ACCOUNT_CREATION", "STANLIB_TREASURY_ACTIVE",
        "STANLIB_VAULT_ACTIVE", "STANLIB_CORRIDORS_ACTIVE", "STANLIB_SETTLEMENT_ENABLED",
        "STANLIB_LIQUIDITY_ROUTING", "STANLIB_RECON_ENABLED", "STANLIB_GO_LIVE",
    };

    private static readonly string[] GlobalToggles =
    {
        "GLOBAL_LEDGER_RECON_ENABLED", "GLOBAL_LEDGER_MERGE_ALLOWED", "GLOBAL_SYNC_ALLOWED",
        "PAYMENT_REMEDIATION_ENABLED", "VAULT_HYDRATION_ALLOWED", "CUTOVER_CONTROL_ACTIVE",
    };

    /// <summary>
    /// Measured from korenet_fabric on 2026-09-20. Nine toggle records, all Production scope,
    /// all carrying a dependency graph and approval path. STANLIB_GO_LIVE is the one disabled
    /// toggle, which is the correct state. NONE of the six GLOBAL toggles exists.
    /// </summary>
    private static FakeFactProbe MeasuredEstate()
    {
        var probe = new FakeFactProbe().WithTable(Schema, Table, 9);
        foreach (var toggle in StanlibToggles)
        {
            probe.WithValueMatch(Schema, Table, NameColumn, toggle, 1);
        }

        return probe;
    }

    private static ToggleDependencyValidator Validator(IReadinessFactProbe? probe) =>
        new(NullLogger<ToggleDependencyValidator>.Instance, probe);

    private static async Task<IReadOnlyList<CheckResult>> RunAsync(IReadinessFactProbe? probe) =>
        (await Validator(probe).ValidateAsync(Guid.NewGuid(), Guid.NewGuid())).Checks;

    private static CheckResult Check(IReadOnlyList<CheckResult> checks, string name) =>
        checks.Single(c => c.CheckName == name);

    /// <summary>Six declared global toggles do not exist, and the validator passed all six.</summary>
    [Fact]
    public async Task Global_Toggles_Do_Not_Exist()
    {
        var checks = await RunAsync(MeasuredEstate());

        foreach (var toggle in GlobalToggles)
        {
            var check = Check(checks, $"toggle_definition_exists_{toggle}");
            check.Status.Should().Be(CheckStatus.Failed);
            check.StatusDetail.Should().Contain("is absent");
        }
    }

    [Fact]
    public async Task Stanlib_Toggles_Exist()
    {
        var checks = await RunAsync(MeasuredEstate());

        foreach (var toggle in StanlibToggles)
        {
            Check(checks, $"toggle_definition_exists_{toggle}").Status.Should().Be(CheckStatus.Passed);
        }
    }

    /// <summary>
    /// STANLIB_GO_LIVE is disabled and that is correct, so no check may fail merely because a
    /// toggle is off.
    /// </summary>
    [Fact]
    public async Task A_Disabled_Toggle_Is_Not_A_Failure()
    {
        var checks = await RunAsync(MeasuredEstate());

        Check(checks, "toggle_definition_exists_STANLIB_GO_LIVE").Status.Should().Be(CheckStatus.Passed);
        Check(checks, "toggle_state_exists_STANLIB_GO_LIVE").Status.Should().Be(CheckStatus.Passed);
        checks.Should().NotContain(c =>
            c.CheckName.EndsWith("_STANLIB_GO_LIVE", StringComparison.Ordinal)
            && c.Status == CheckStatus.Failed);
    }

    [Fact]
    public async Task Fields_On_An_Absent_Toggle_Fail_Rather_Than_Skip()
    {
        var check = Check(await RunAsync(MeasuredEstate()), "dependency_graph_valid_GLOBAL_SYNC_ALLOWED");

        check.Status.Should().Be(CheckStatus.Failed);
        check.StatusDetail.Should().Contain("does not exist");
    }

    [Fact]
    public async Task Missing_Dependency_Graph_Fails()
    {
        var probe = MeasuredEstate()
            .WithScopedCondition(Schema, Table, NameColumn, "STANLIB_VAULT_ACTIVE",
                "dependency_graph_json", ColumnCondition.NullOrEmptyJson, 1);

        var checks = await RunAsync(probe);

        Check(checks, "dependency_graph_valid_STANLIB_VAULT_ACTIVE").Status.Should().Be(CheckStatus.Failed);
        Check(checks, "dependency_graph_valid_STANLIB_RECON_ENABLED").Status.Should().Be(CheckStatus.Passed);
    }

    [Fact]
    public async Task Unregistered_Probe_Fails_Closed()
    {
        var checks = await RunAsync(probe: null);

        Check(checks, "toggle_definition_exists_STANLIB_GO_LIVE").Status.Should().Be(CheckStatus.Error);
        checks.Should().NotContain(c => c.Status == CheckStatus.Passed);
    }

    [Fact]
    public async Task Probe_Failure_Reports_Error_Not_Passed()
    {
        var checks = await RunAsync(new FakeFactProbe { Throws = new InvalidOperationException("refused") });

        Check(checks, "toggle_definition_exists_STANLIB_GO_LIVE").Status.Should().Be(CheckStatus.Error);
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

        foreach (var toggle in StanlibToggles.Concat(GlobalToggles))
        {
            names.Should().Contain(
            [
                $"toggle_definition_exists_{toggle}", $"toggle_state_exists_{toggle}",
                $"dependency_graph_valid_{toggle}", $"approval_path_valid_{toggle}",
                $"no_conflicting_state_{toggle}", $"environment_scope_valid_{toggle}",
                $"audit_history_present_{toggle}",
            ]);
        }
    }

    [Fact]
    public async Task Domain_Is_NotReady_Against_Measured_Estate()
    {
        var result = await Validator(MeasuredEstate()).ValidateAsync(Guid.NewGuid(), Guid.NewGuid());

        result.Classification.Should().Be(ReadinessClassification.NotReady);
    }
}

using FluentAssertions;
using KoreNet.PreGenesisReadiness.Application.Validators;
using KoreNet.PreGenesisReadiness.Core.Enums;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.PreGenesisReadiness.Tests;

public sealed class TreasuryTopologyValidatorTests
{
    private const string Schema = "public";

    /// <summary>
    /// Measured from korenet_fabric on 2026-09-20 via count(*): KoreTreasuries 0,
    /// treasury_policy_limits 0, TreasuryRecipients 5, TreasuryTransfers 129.
    /// </summary>
    private static FakeFactProbe MeasuredEstate() =>
        new FakeFactProbe()
            .WithTable(Schema, "KoreTreasuries", 0)
            .WithTable(Schema, "treasury_policy_limits", 0)
            .WithTable(Schema, "TreasuryRecipients", 5)
            .WithTable(Schema, "TreasuryTransfers", 129);

    private static FakeFactProbe ConfiguredEstate() =>
        new FakeFactProbe()
            .WithTable(Schema, "KoreTreasuries", 1)
            .WithTable(Schema, "treasury_policy_limits", 12)
            .WithTable(Schema, "TreasuryRecipients", 5);

    private static TreasuryTopologyValidator Validator(IReadinessFactProbe? probe) =>
        new(NullLogger<TreasuryTopologyValidator>.Instance, probe);

    private static async Task<IReadOnlyList<CheckResult>> RunAsync(IReadinessFactProbe? probe) =>
        (await Validator(probe).ValidateAsync(Guid.NewGuid(), Guid.NewGuid())).Checks;

    private static CheckResult Check(IReadOnlyList<CheckResult> checks, string name) =>
        checks.Single(c => c.CheckName == name);

    [Fact]
    public async Task Empty_Treasury_Root_Fails()
    {
        var checks = await RunAsync(MeasuredEstate());

        var check = Check(checks, "treasury_root_exists");
        check.Status.Should().Be(CheckStatus.Failed);
        check.StatusDetail.Should().Contain("no rows");
    }

    [Fact]
    public async Task Desks_Fail_When_The_Root_Is_Empty()
    {
        var checks = await RunAsync(MeasuredEstate());

        foreach (var desk in Enum.GetValues<TreasuryDesk>())
        {
            var check = Check(checks, $"treasury_desk_defined_{desk}");
            check.Status.Should().Be(CheckStatus.Failed);
            check.StatusDetail.Should().Contain("holds no treasury");
        }
    }

    [Fact]
    public async Task Desks_Are_Unevaluated_Rather_Than_Passed_When_The_Root_Exists()
    {
        var checks = await RunAsync(ConfiguredEstate());

        foreach (var desk in Enum.GetValues<TreasuryDesk>())
        {
            Check(checks, $"treasury_desk_defined_{desk}").Status.Should().Be(CheckStatus.Skipped);
        }
    }

    [Fact]
    public async Task Empty_Policy_Limits_Fail_Every_Policy_Backed_Check()
    {
        var checks = await RunAsync(MeasuredEstate());

        foreach (var name in new[] { "liquidity_rules_defined", "reserve_thresholds_defined", "exposure_caps_defined" })
        {
            Check(checks, name).Status.Should().Be(CheckStatus.Failed);
        }
    }

    [Fact]
    public async Task Populated_Policy_Limits_Pass_With_Evidence()
    {
        var checks = await RunAsync(ConfiguredEstate());

        var check = Check(checks, "liquidity_rules_defined");
        check.Status.Should().Be(CheckStatus.Passed);
        check.EvidenceJson.Should().Contain("\"rowCount\":12");
    }

    [Fact]
    public async Task Account_Mappings_Pass_On_Measured_Estate()
    {
        var checks = await RunAsync(MeasuredEstate());

        var check = Check(checks, "account_mappings_complete");
        check.Status.Should().Be(CheckStatus.Passed);
        check.EvidenceJson.Should().Contain("\"rowCount\":5");
    }

    [Fact]
    public async Task Unregistered_Probe_Fails_Closed()
    {
        var checks = await RunAsync(probe: null);

        Check(checks, "treasury_root_exists").Status.Should().Be(CheckStatus.Error);
        checks.Should().NotContain(c => c.Status == CheckStatus.Passed);
    }

    [Fact]
    public async Task Probe_Failure_Reports_Error_Not_Passed()
    {
        var checks = await RunAsync(new FakeFactProbe { Throws = new InvalidOperationException("refused") });

        Check(checks, "treasury_root_exists").Status.Should().Be(CheckStatus.Error);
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
        var checks = await RunAsync(MeasuredEstate());
        var names = checks.Select(c => c.CheckName).ToList();

        names.Should().Contain(
        [
            "treasury_root_exists", "liquidity_rules_defined", "reserve_thresholds_defined",
            "sweep_rules_defined", "standing_settlement_rules_defined", "exposure_caps_defined",
            "jurisdiction_profile_linked", "account_mappings_complete", "funding_pathways_defined",
            "fallback_routes_defined", "policy_checks_configured",
        ]);
        foreach (var desk in Enum.GetValues<TreasuryDesk>())
        {
            names.Should().Contain($"treasury_desk_defined_{desk}");
        }
    }

    [Fact]
    public async Task Domain_Is_NotReady_Against_Measured_Estate()
    {
        var result = await Validator(MeasuredEstate()).ValidateAsync(Guid.NewGuid(), Guid.NewGuid());

        result.Classification.Should().Be(ReadinessClassification.NotReady);
    }
}

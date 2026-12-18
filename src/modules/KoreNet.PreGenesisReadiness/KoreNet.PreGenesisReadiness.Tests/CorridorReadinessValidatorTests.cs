using FluentAssertions;
using KoreNet.PreGenesisReadiness.Application.Validators;
using KoreNet.PreGenesisReadiness.Core.Enums;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.PreGenesisReadiness.Tests;

public sealed class CorridorReadinessValidatorTests
{
    private const string Schema = "genesis_finalization";
    private const string Table = "corridor_records";
    private const string NameColumn = "corridor_name";

    private static readonly string[] Records =
    {
        "STANLIB_FNB", "STANLIB_ABSA", "STANLIB_STANDARD_BANK",
        "STANLIB_DEUTSCHE_BANK", "STANLIB_BARCLAYS", "STANLIB_HSBC",
    };

    /// <summary>
    /// Measured from korenet_fabric on 2026-09-20: six corridor records, one per required
    /// corridor, with columns for every property these checks assert.
    /// </summary>
    private static FakeFactProbe AllPresent()
    {
        var probe = new FakeFactProbe().WithTable(Schema, Table, 6);
        foreach (var record in Records)
        {
            probe.WithValueMatch(Schema, Table, NameColumn, record, 1);
        }
        return probe;
    }

    private static CorridorReadinessValidator Validator(IReadinessFactProbe? probe) =>
        new(NullLogger<CorridorReadinessValidator>.Instance, probe);

    private static async Task<IReadOnlyList<CheckResult>> RunAsync(IReadinessFactProbe? probe) =>
        (await Validator(probe).ValidateAsync(Guid.NewGuid(), Guid.NewGuid())).Checks;

    private static CheckResult Check(IReadOnlyList<CheckResult> checks, string name) =>
        checks.Single(c => c.CheckName == name);

    [Fact]
    public async Task Present_Corridor_With_All_Fields_Set_Passes()
    {
        var checks = await RunAsync(AllPresent());

        Check(checks, $"corridor_entity_exists_{CorrespondentInstitution.FNB}")
            .Status.Should().Be(CheckStatus.Passed);
        Check(checks, $"settlement_rule_defined_{CorrespondentInstitution.FNB}")
            .Status.Should().Be(CheckStatus.Passed);
    }

    [Fact]
    public async Task Absent_Corridor_Fails_And_Its_Fields_Fail_With_It()
    {
        var probe = new FakeFactProbe().WithTable(Schema, Table, 6);
        foreach (var record in Records.Where(r => r != "STANLIB_HSBC"))
        {
            probe.WithValueMatch(Schema, Table, NameColumn, record, 1);
        }

        var checks = await RunAsync(probe);

        Check(checks, $"corridor_entity_exists_{CorrespondentInstitution.HSBC}")
            .Status.Should().Be(CheckStatus.Failed);
        var field = Check(checks, $"settlement_rule_defined_{CorrespondentInstitution.HSBC}");
        field.Status.Should().Be(CheckStatus.Failed);
        field.StatusDetail.Should().Contain("does not exist");
    }

    [Fact]
    public async Task Empty_Json_Field_Fails_Its_Check()
    {
        var probe = AllPresent().WithScopedCondition(
            Schema, Table, NameColumn, "STANLIB_FNB",
            "settlement_rules_json", ColumnCondition.NullOrEmptyJson, 1);

        var checks = await RunAsync(probe);

        var check = Check(checks, $"settlement_rule_defined_{CorrespondentInstitution.FNB}");
        check.Status.Should().Be(CheckStatus.Failed);
        check.StatusDetail.Should().Contain("settlement_rules_json");
    }

    [Fact]
    public async Task Untrue_Toggle_Fails_Its_Check()
    {
        var probe = AllPresent().WithScopedCondition(
            Schema, Table, NameColumn, "STANLIB_ABSA",
            "toggle_exists", ColumnCondition.NotTrue, 1);

        var checks = await RunAsync(probe);

        Check(checks, $"corridor_toggle_exists_{CorrespondentInstitution.ABSA}")
            .Status.Should().Be(CheckStatus.Failed);
    }

    [Fact]
    public async Task A_Deficient_Field_On_One_Corridor_Does_Not_Fail_Another()
    {
        var probe = AllPresent().WithScopedCondition(
            Schema, Table, NameColumn, "STANLIB_FNB",
            "currency_routes_json", ColumnCondition.NullOrEmptyJson, 1);

        var checks = await RunAsync(probe);

        Check(checks, $"currency_route_defined_{CorrespondentInstitution.FNB}")
            .Status.Should().Be(CheckStatus.Failed);
        Check(checks, $"currency_route_defined_{CorrespondentInstitution.ABSA}")
            .Status.Should().Be(CheckStatus.Passed);
    }

    [Fact]
    public async Task Rail_Validation_Is_Skipped_Never_Passed()
    {
        var checks = await RunAsync(AllPresent());

        foreach (var rail in new[] { PaymentRailType.SwiftMT103, PaymentRailType.RTGS })
        {
            Check(checks, $"rail_{rail}_validated_{CorrespondentInstitution.FNB}")
                .Status.Should().Be(CheckStatus.Skipped);
        }
    }

    [Fact]
    public async Task Unregistered_Probe_Fails_Closed()
    {
        var checks = await RunAsync(probe: null);

        Check(checks, $"corridor_entity_exists_{CorrespondentInstitution.FNB}")
            .Status.Should().Be(CheckStatus.Error);
        checks.Should().NotContain(c => c.Status == CheckStatus.Passed);
    }

    [Fact]
    public async Task Probe_Failure_Reports_Error_Not_Passed()
    {
        var checks = await RunAsync(new FakeFactProbe { Throws = new InvalidOperationException("refused") });

        checks.Should().NotContain(c => c.Status == CheckStatus.Passed);
        Check(checks, $"corridor_entity_exists_{CorrespondentInstitution.FNB}")
            .Status.Should().Be(CheckStatus.Error);
    }

    [Fact]
    public async Task Every_Pass_Carries_Evidence()
    {
        var checks = await RunAsync(AllPresent());

        checks.Should().NotContain(c => c.Status == CheckStatus.Passed && !c.IsEvidenced);
    }

    [Fact]
    public async Task No_Original_Check_Name_Disappears()
    {
        var checks = await RunAsync(AllPresent());
        var names = checks.Select(c => c.CheckName).ToList();

        foreach (var institution in Enum.GetValues<CorrespondentInstitution>()
                     .Where(i => names.Any(n => n.EndsWith($"_{i}", StringComparison.Ordinal))))
        {
            names.Should().Contain(
            [
                $"corridor_entity_exists_{institution}", $"source_institution_mapped_{institution}",
                $"destination_institution_mapped_{institution}", $"currency_route_defined_{institution}",
                $"rail_types_configured_{institution}", $"settlement_rule_defined_{institution}",
                $"compliance_profile_attached_{institution}", $"operating_windows_defined_{institution}",
                $"account_mappings_complete_{institution}", $"no_unresolved_dependency_{institution}",
                $"corridor_toggle_exists_{institution}", $"corridor_activation_prerequisites_{institution}",
            ]);
        }
    }

    [Fact]
    public async Task Domain_Is_NotReady_While_Rails_Are_Unevaluated()
    {
        // Every corridor field is satisfied; the unevaluated no_unresolved_dependency blocker holds.
        var result = await Validator(AllPresent()).ValidateAsync(Guid.NewGuid(), Guid.NewGuid());

        result.Classification.Should().Be(ReadinessClassification.NotReady);
    }
}

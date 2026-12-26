using FluentAssertions;
using KoreNet.PreGenesisReadiness.Application.Validators;
using KoreNet.PreGenesisReadiness.Core.Enums;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.PreGenesisReadiness.Tests;

public sealed class CorrespondentLinkageValidatorTests
{
    private const string CorridorSchema = "genesis_finalization";
    private const string CorridorTable = "corridor_records";
    private const string NostroSchema = "public";
    private const string NostroTable = "nostro_accounts";

    private static readonly (string Name, string Label)[] Correspondents =
    {
        ("FNB", "FNB"), ("ABSA", "ABSA"), ("Standard Bank", "StandardBank"),
        ("Deutsche Bank", "DeutscheBank"), ("Barclays", "Barclays"), ("HSBC", "HSBC"),
    };

    /// <summary>
    /// Measured from korenet_fabric on 2026-09-20. The six corridors each name a correspondent
    /// as a free-text label — FNB, ABSA, StandardBank, DeutscheBank, Barclays, HSBC — and there
    /// is no correspondent institution id column, so the correspondent side is not a foreign key.
    /// None of the six labels matches a bank_name in the 408 nostro accounts exactly. The control
    /// holds: bank_name is populated on all 408 rows, so the failure to match is real. Names in
    /// those registers are full legal names such as "First National Bank" and "Deutsche Bank AG".
    /// public.correspondent_relationships is empty.
    /// </summary>
    private static FakeFactProbe MeasuredEstate()
    {
        var probe = new FakeFactProbe()
            .WithTable(CorridorSchema, CorridorTable, 6)
            .WithTable(NostroSchema, NostroTable, 408)
            .WithTable("public", "correspondent_relationships", 0);

        foreach (var (_, label) in Correspondents)
        {
            probe.WithValueMatch(CorridorSchema, CorridorTable, "correspondent", label, 1);
        }

        return probe;
    }

    private static CorrespondentLinkageValidator Validator(IReadinessFactProbe? probe) =>
        new(NullLogger<CorrespondentLinkageValidator>.Instance, probe);

    private static async Task<IReadOnlyList<CheckResult>> RunAsync(IReadinessFactProbe? probe) =>
        (await Validator(probe).ValidateAsync(Guid.NewGuid(), Guid.NewGuid())).Checks;

    private static CheckResult Check(IReadOnlyList<CheckResult> checks, string name) =>
        checks.Single(c => c.CheckName == name);

    [Fact]
    public async Task Every_Correspondent_Is_Named_On_A_Corridor()
    {
        var checks = await RunAsync(MeasuredEstate());

        foreach (var (name, _) in Correspondents)
        {
            Check(checks, $"correspondent_institution_exists_{name}").Status.Should().Be(CheckStatus.Passed);
            Check(checks, $"corridor_linkage_valid_{name}").Status.Should().Be(CheckStatus.Passed);
        }
    }

    /// <summary>The label names a correspondent but resolves to no account.</summary>
    [Fact]
    public async Task No_Correspondent_Label_Resolves_To_An_Account()
    {
        var checks = await RunAsync(MeasuredEstate());

        foreach (var (name, label) in Correspondents)
        {
            var check = Check(checks, $"correspondent_account_exists_{name}");
            check.Status.Should().Be(CheckStatus.Failed);
            check.StatusDetail.Should().Contain(label);
            check.StatusDetail.Should().Contain("resolves to no account");
        }
    }

    [Fact]
    public async Task Resolving_Label_Passes()
    {
        var probe = MeasuredEstate()
            .WithValueMatch(NostroSchema, NostroTable, "bank_name", "HSBC", 28);

        var check = Check(await RunAsync(probe), "correspondent_account_exists_HSBC");
        check.Status.Should().Be(CheckStatus.Passed);
        check.StatusDetail.Should().Contain("28 nostro account");
    }

    [Fact]
    public async Task Empty_Relationship_Register_Fails()
    {
        var check = Check(await RunAsync(MeasuredEstate()), "correspondent_relationship_registered_FNB");

        check.Status.Should().Be(CheckStatus.Failed);
        check.StatusDetail.Should().Contain("correspondent_relationships is empty");
    }

    [Fact]
    public async Task Populated_Relationship_Register_Passes()
    {
        var probe = MeasuredEstate().WithTable("public", "correspondent_relationships", 6);

        Check(await RunAsync(probe), "correspondent_relationship_registered_FNB")
            .Status.Should().Be(CheckStatus.Passed);
    }

    [Fact]
    public async Task Correspondent_Absent_From_Every_Corridor_Fails()
    {
        var checks = await RunAsync(new FakeFactProbe().WithTable(CorridorSchema, CorridorTable, 6));

        Check(checks, "correspondent_institution_exists_FNB").Status.Should().Be(CheckStatus.Failed);
        Check(checks, "corridor_linkage_valid_FNB").Status.Should().Be(CheckStatus.Failed);
    }

    [Fact]
    public async Task Unregistered_Probe_Fails_Closed()
    {
        var checks = await RunAsync(probe: null);

        Check(checks, "correspondent_institution_exists_FNB").Status.Should().Be(CheckStatus.Error);
        checks.Should().NotContain(c => c.Status == CheckStatus.Passed);
    }

    [Fact]
    public async Task Probe_Failure_Reports_Error_Not_Passed()
    {
        var checks = await RunAsync(new FakeFactProbe { Throws = new InvalidOperationException("refused") });

        Check(checks, "correspondent_institution_exists_FNB").Status.Should().Be(CheckStatus.Error);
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

        foreach (var (name, _) in Correspondents)
        {
            names.Should().Contain(
            [
                $"correspondent_institution_exists_{name}", $"correspondent_account_exists_{name}",
                $"routing_metadata_captured_{name}", $"counterparty_classification_valid_{name}",
                $"ledger_mapping_valid_{name}", $"treasury_linkage_valid_{name}",
                $"corridor_linkage_valid_{name}", $"compliance_linkage_valid_{name}",
                $"settlement_path_resolvable_{name}",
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

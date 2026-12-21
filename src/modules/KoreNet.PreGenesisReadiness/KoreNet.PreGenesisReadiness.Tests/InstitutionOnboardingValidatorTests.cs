using FluentAssertions;
using KoreNet.PreGenesisReadiness.Application.Validators;
using KoreNet.PreGenesisReadiness.Core.Enums;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.PreGenesisReadiness.Tests;

public sealed class InstitutionOnboardingValidatorTests
{
    private const string Schema = "genesis_finalization";
    private const string Table = "institution_records";
    private const string NameColumn = "institution_name";
    private const string Institution = "STANLIB";

    /// <summary>
    /// Measured from korenet_fabric on 2026-09-20. 46 institution records. STANLIB is the only
    /// one with registered_in_vault true — the other 45 are registered everywhere except the
    /// vault. Every STANLIB linkage flag is set, so this domain's probed checks pass.
    /// </summary>
    private static FakeFactProbe MeasuredEstate() =>
        new FakeFactProbe()
            .WithTable(Schema, Table, 46)
            .WithValueMatch(Schema, Table, NameColumn, Institution, 1);

    private static InstitutionOnboardingValidator Validator(IReadinessFactProbe? probe) =>
        new(NullLogger<InstitutionOnboardingValidator>.Instance, probe);

    private static async Task<IReadOnlyList<CheckResult>> RunAsync(IReadinessFactProbe? probe) =>
        (await Validator(probe).ValidateAsync(Guid.NewGuid(), Guid.NewGuid())).Checks;

    private static CheckResult Check(IReadOnlyList<CheckResult> checks, string name) =>
        checks.Single(c => c.CheckName == name);

    [Fact]
    public async Task Every_Subsystem_Linkage_Passes_For_Stanlib()
    {
        var checks = await RunAsync(MeasuredEstate());

        foreach (var name in new[]
                 {
                     "linked_kore_governance", "linked_kore_treasury", "linked_kore_vault",
                     "linked_kore_ledger", "linked_kore_router", "linked_kore_compliance",
                     "linked_kore_pulse",
                 })
        {
            Check(checks, name).Status.Should().Be(CheckStatus.Passed);
        }
    }

    [Fact]
    public async Task Unregistered_Subsystem_Fails_With_The_Column_Named()
    {
        var probe = MeasuredEstate()
            .WithScopedCondition(Schema, Table, NameColumn, Institution,
                "registered_in_vault", ColumnCondition.NotTrue, 1);

        var check = Check(await RunAsync(probe), "linked_kore_vault");
        check.Status.Should().Be(CheckStatus.Failed);
        check.StatusDetail.Should().Contain("registered_in_vault");
    }

    [Fact]
    public async Task Missing_Institution_Fails_Every_Field()
    {
        var checks = await RunAsync(new FakeFactProbe().WithTable(Schema, Table, 46));

        Check(checks, "institution_record_exists").Status.Should().Be(CheckStatus.Failed);
        Check(checks, "linked_kore_ledger").StatusDetail.Should().Contain("does not exist");
    }

    [Fact]
    public async Task Onboarding_Workflow_Assertions_Are_Skipped()
    {
        var checks = await RunAsync(MeasuredEstate());

        foreach (var name in new[]
                 {
                     "regulatory_profile_complete", "onboarding_case_exists",
                     "onboarding_workflow_state_valid", "mandatory_documents_registered",
                 })
        {
            Check(checks, name).Status.Should().Be(CheckStatus.Skipped);
        }
    }

    [Fact]
    public async Task Unregistered_Probe_Fails_Closed()
    {
        var checks = await RunAsync(probe: null);

        Check(checks, "institution_record_exists").Status.Should().Be(CheckStatus.Error);
        checks.Should().NotContain(c => c.Status == CheckStatus.Passed);
    }

    [Fact]
    public async Task Probe_Failure_Reports_Error_Not_Passed()
    {
        var checks = await RunAsync(new FakeFactProbe { Throws = new InvalidOperationException("refused") });

        Check(checks, "institution_record_exists").Status.Should().Be(CheckStatus.Error);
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
            "institution_record_exists", "institution_profile_complete", "jurisdiction_assigned",
            "regulatory_profile_complete", "onboarding_case_exists", "onboarding_workflow_state_valid",
            "mandatory_documents_registered", "institution_not_suspended", "linked_kore_governance",
            "linked_kore_treasury", "linked_kore_vault", "linked_kore_ledger", "linked_kore_router",
            "linked_kore_compliance", "linked_kore_pulse",
        ]);
    }

    [Fact]
    public async Task Unevaluated_Blockers_Keep_The_Domain_NotReady()
    {
        var result = await Validator(MeasuredEstate()).ValidateAsync(Guid.NewGuid(), Guid.NewGuid());

        result.Classification.Should().Be(ReadinessClassification.NotReady);
    }
}

using FluentAssertions;
using KoreNet.PreGenesisReadiness.Application.Validators;
using KoreNet.PreGenesisReadiness.Core.Enums;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.PreGenesisReadiness.Tests;

public sealed class AccountNumberRegistrationValidatorTests
{
    private const string Schema = "genesis_finalization";
    private const string Table = "account_records";

    /// <summary>
    /// Measured from korenet_fabric on 2026-09-20 via count(*). All 50 accounts have
    /// account_number NULL and is_account_number_registered false.
    /// </summary>
    private static FakeFactProbe MeasuredEstate() =>
        new FakeFactProbe()
            .WithTable(Schema, Table, 50)
            .WithConditionCount(Schema, Table, "account_number", ColumnCondition.NullOrBlank, 50)
            .WithConditionCount(Schema, Table, "is_account_number_registered", ColumnCondition.NotTrue, 50);

    private static FakeFactProbe IssuedEstate() =>
        new FakeFactProbe()
            .WithTable(Schema, Table, 50)
            .WithConditionCount(Schema, Table, "account_number", ColumnCondition.NullOrBlank, 0)
            .WithConditionCount(Schema, Table, "is_account_number_registered", ColumnCondition.NotTrue, 0);

    private static AccountNumberRegistrationValidator Validator(IReadinessFactProbe? probe) =>
        new(NullLogger<AccountNumberRegistrationValidator>.Instance, probe);

    private static async Task<IReadOnlyList<CheckResult>> RunAsync(IReadinessFactProbe? probe) =>
        (await Validator(probe).ValidateAsync(Guid.NewGuid(), Guid.NewGuid())).Checks;

    private static CheckResult Check(IReadOnlyList<CheckResult> checks, string name) =>
        checks.Single(c => c.CheckName == name);

    [Fact]
    public async Task No_Account_Carries_A_Number()
    {
        var check = Check(await RunAsync(MeasuredEstate()), "account_numbers_issued");

        check.Status.Should().Be(CheckStatus.Failed);
        check.StatusDetail.Should().Contain("50 of 50");
        check.StatusDetail.Should().Contain("no account can be credited or debited");
    }

    [Fact]
    public async Task No_Account_Number_Is_Registered()
    {
        var check = Check(await RunAsync(MeasuredEstate()), "account_numbers_registered");

        check.Status.Should().Be(CheckStatus.Failed);
        check.StatusDetail.Should().Contain("50 of 50");
    }

    [Fact]
    public async Task Issued_Accounts_Pass()
    {
        var checks = await RunAsync(IssuedEstate());

        Check(checks, "account_numbers_issued").Status.Should().Be(CheckStatus.Passed);
        Check(checks, "account_numbers_registered").Status.Should().Be(CheckStatus.Passed);
    }

    [Fact]
    public async Task Absent_Relation_Fails_Rather_Than_Skips()
    {
        var checks = await RunAsync(new FakeFactProbe());

        Check(checks, "account_numbers_issued").Status.Should().Be(CheckStatus.Failed);
        Check(checks, "account_numbers_registered").Status.Should().Be(CheckStatus.Failed);
    }

    /// <summary>
    /// The original eleven assert workflows and policies nothing records. They must report
    /// Skipped, never a pass.
    /// </summary>
    [Fact]
    public async Task Workflow_Assertions_Are_Skipped()
    {
        var checks = await RunAsync(MeasuredEstate());

        foreach (var name in new[]
                 {
                     "account_number_request_workflow_exists", "validation_rules_configured",
                     "secure_entry_path_exists", "api_callback_path_exists",
                     "file_ingestion_path_exists", "operations_confirmation_screen_exists",
                     "masking_policy_configured", "uniqueness_checks_configured",
                     "audit_trail_configured", "encryption_protection_configured",
                     "evidence_attachment_flow_configured",
                 })
        {
            Check(checks, name).Status.Should().Be(CheckStatus.Skipped);
        }
    }

    [Fact]
    public async Task Unregistered_Probe_Fails_Closed()
    {
        var checks = await RunAsync(probe: null);

        Check(checks, "account_numbers_issued").Status.Should().Be(CheckStatus.Error);
        checks.Should().NotContain(c => c.Status == CheckStatus.Passed);
    }

    [Fact]
    public async Task Probe_Failure_Reports_Error_Not_Passed()
    {
        var checks = await RunAsync(new FakeFactProbe { Throws = new InvalidOperationException("refused") });

        Check(checks, "account_numbers_issued").Status.Should().Be(CheckStatus.Error);
        checks.Should().NotContain(c => c.Status == CheckStatus.Passed);
    }

    [Fact]
    public async Task Every_Pass_Carries_Evidence()
    {
        var checks = await RunAsync(IssuedEstate());

        checks.Should().NotContain(c => c.Status == CheckStatus.Passed && !c.IsEvidenced);
    }

    [Fact]
    public async Task Domain_Is_NotReady_Against_Measured_Estate()
    {
        var result = await Validator(MeasuredEstate()).ValidateAsync(Guid.NewGuid(), Guid.NewGuid());

        result.Classification.Should().Be(ReadinessClassification.NotReady);
    }
}

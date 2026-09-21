using FluentAssertions;
using KoreNet.PreGenesisReadiness.Application.Validators;
using KoreNet.PreGenesisReadiness.Core.Enums;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.PreGenesisReadiness.Tests;

public sealed class SignatoryAuthorityValidatorTests
{
    private const string Schema = "genesis_finalization";
    private const string Table = "signatory_records";
    private const string NameColumn = "full_name";
    private const string Signatory = "Bryan Wayne Maiden";

    /// <summary>
    /// Measured from korenet_fabric on 2026-09-20. One signatory record: Bryan Wayne Maiden,
    /// Sole Institutional Signatory, is_sole_signatory and is_active true, expires_at NULL so it
    /// never expires, mandate STANLIB-MANDATE-001, specimen STANLIB-SIGNATURE-001, and five
    /// authority scopes recorded. This record is genuinely complete.
    /// </summary>
    private static FakeFactProbe MeasuredEstate() =>
        new FakeFactProbe()
            .WithTable(Schema, Table, 1)
            .WithValueMatch(Schema, Table, NameColumn, Signatory, 1);

    private static SignatoryAuthorityValidator Validator(IReadinessFactProbe? probe) =>
        new(NullLogger<SignatoryAuthorityValidator>.Instance, probe);

    private static async Task<IReadOnlyList<CheckResult>> RunAsync(IReadinessFactProbe? probe) =>
        (await Validator(probe).ValidateAsync(Guid.NewGuid(), Guid.NewGuid())).Checks;

    private static CheckResult Check(IReadOnlyList<CheckResult> checks, string name) =>
        checks.Single(c => c.CheckName == name);

    [Fact]
    public async Task Complete_Signatory_Record_Passes()
    {
        var checks = await RunAsync(MeasuredEstate());

        foreach (var name in new[]
                 {
                     "signatory_record_exists", "sole_signatory_flag_set", "authority_scope_defined",
                     "mandate_document_present", "specimen_signature_present",
                     "approval_authority_active", "signatory_not_expired_revoked_suspended",
                 })
        {
            Check(checks, name).Status.Should().Be(CheckStatus.Passed);
        }
    }

    /// <summary>A NULL expiry means no expiry, so it must not read as expired.</summary>
    [Fact]
    public async Task Null_Expiry_Is_Not_Expired()
    {
        Check(await RunAsync(MeasuredEstate()), "signatory_not_expired_revoked_suspended")
            .Status.Should().Be(CheckStatus.Passed);
    }

    [Fact]
    public async Task Expired_Signatory_Fails()
    {
        var probe = MeasuredEstate()
            .WithScopedCondition(Schema, Table, NameColumn, Signatory, "expires_at", ColumnCondition.Expired, 1);

        Check(await RunAsync(probe), "signatory_not_expired_revoked_suspended")
            .Status.Should().Be(CheckStatus.Failed);
    }

    [Fact]
    public async Task Inactive_Signatory_Fails()
    {
        var probe = MeasuredEstate()
            .WithScopedCondition(Schema, Table, NameColumn, Signatory, "is_active", ColumnCondition.NotTrue, 1);

        Check(await RunAsync(probe), "approval_authority_active").Status.Should().Be(CheckStatus.Failed);
    }

    [Fact]
    public async Task Missing_Record_Fails_Every_Field()
    {
        var checks = await RunAsync(new FakeFactProbe().WithTable(Schema, Table, 0));

        Check(checks, "signatory_record_exists").Status.Should().Be(CheckStatus.Failed);
        Check(checks, "mandate_document_present").StatusDetail.Should().Contain("no signatory record exists");
    }

    /// <summary>Per-scope linkages live inside a JSON array and are not separately assertable.</summary>
    [Fact]
    public async Task Scope_Linkages_Are_Skipped()
    {
        var checks = await RunAsync(MeasuredEstate());

        foreach (var name in new[]
                 {
                     "signatory_identity_verified", "treasury_authority_linked", "vault_authority_linked",
                     "corridor_activation_authority_linked", "settlement_approval_authority_linked",
                 })
        {
            Check(checks, name).Status.Should().Be(CheckStatus.Skipped);
        }
    }

    [Fact]
    public async Task Unregistered_Probe_Fails_Closed()
    {
        var checks = await RunAsync(probe: null);

        Check(checks, "signatory_record_exists").Status.Should().Be(CheckStatus.Error);
        checks.Should().NotContain(c => c.Status == CheckStatus.Passed);
    }

    [Fact]
    public async Task Probe_Failure_Reports_Error_Not_Passed()
    {
        var checks = await RunAsync(new FakeFactProbe { Throws = new InvalidOperationException("refused") });

        Check(checks, "signatory_record_exists").Status.Should().Be(CheckStatus.Error);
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
            "signatory_record_exists", "signatory_identity_verified", "sole_signatory_flag_set",
            "authority_scope_defined", "mandate_document_present", "specimen_signature_present",
            "approval_authority_active", "treasury_authority_linked", "vault_authority_linked",
            "corridor_activation_authority_linked", "settlement_approval_authority_linked",
            "signatory_not_expired_revoked_suspended",
        ]);
    }

    /// <summary>
    /// The scope linkages are genesis blockers that cannot be evaluated, so the domain is not
    /// ready even though every probed check passes.
    /// </summary>
    [Fact]
    public async Task Unevaluated_Blockers_Keep_The_Domain_NotReady()
    {
        var result = await Validator(MeasuredEstate()).ValidateAsync(Guid.NewGuid(), Guid.NewGuid());

        result.Classification.Should().Be(ReadinessClassification.NotReady);
    }
}

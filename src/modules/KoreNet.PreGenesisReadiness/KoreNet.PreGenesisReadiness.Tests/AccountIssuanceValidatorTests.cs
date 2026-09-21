using FluentAssertions;
using KoreNet.PreGenesisReadiness.Application.Validators;
using KoreNet.PreGenesisReadiness.Core.Enums;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.PreGenesisReadiness.Tests;

public sealed class AccountIssuanceValidatorTests
{
    private const string Schema = "genesis_finalization";
    private const string Table = "account_records";
    private const string ClassColumn = "account_class";

    /// <summary>
    /// The 10 classes the register actually holds. The AccountClass enum declares 12 —
    /// BridgeAccount and ReconciliationHolding have no accounts at all.
    /// </summary>
    private static readonly AccountClass[] PresentClasses =
    {
        AccountClass.MasterOperating, AccountClass.TreasuryControl, AccountClass.ReserveLiquidity,
        AccountClass.Settlement, AccountClass.CorrespondentClearing, AccountClass.VaultMirror,
        AccountClass.Escrow, AccountClass.Suspense, AccountClass.Fee, AccountClass.LiquidityStaging,
    };

    /// <summary>
    /// Measured from korenet_fabric on 2026-09-20 via count(*). 50 accounts, 5 per class across
    /// 10 of the 12 declared classes, one per currency (USD, EUR, ZAR, USDT, ETH). Every account
    /// carries institution_id, signatory_id, currency, account_label and is_active. NONE carries
    /// treasury_profile_id, vault_id or corridor_id — all three are NULL on all 50.
    /// </summary>
    private static FakeFactProbe MeasuredEstate()
    {
        var probe = new FakeFactProbe().WithTable(Schema, Table, 50);

        foreach (var cls in PresentClasses)
        {
            var name = cls.ToString();
            probe.WithValueMatch(Schema, Table, ClassColumn, name, 5);

            foreach (var column in new[] { "treasury_profile_id", "vault_id", "corridor_id" })
            {
                probe.WithScopedCondition(Schema, Table, ClassColumn, name, column, ColumnCondition.Null, 5);
            }
        }

        return probe;
    }

    private static AccountIssuanceValidator Validator(IReadinessFactProbe? probe) =>
        new(NullLogger<AccountIssuanceValidator>.Instance, probe);

    private static async Task<IReadOnlyList<CheckResult>> RunAsync(IReadinessFactProbe? probe) =>
        (await Validator(probe).ValidateAsync(Guid.NewGuid(), Guid.NewGuid())).Checks;

    private static CheckResult Check(IReadOnlyList<CheckResult> checks, string name) =>
        checks.Single(c => c.CheckName == name);

    /// <summary>Two declared account classes have no accounts at all.</summary>
    [Fact]
    public async Task Classes_With_No_Accounts_Fail()
    {
        var checks = await RunAsync(MeasuredEstate());

        foreach (var cls in new[] { AccountClass.BridgeAccount, AccountClass.ReconciliationHolding })
        {
            var check = Check(checks, $"account_definition_exists_{cls}");
            check.Status.Should().Be(CheckStatus.Failed);
            check.StatusDetail.Should().Contain("No account of class");
        }
    }

    [Fact]
    public async Task Present_Classes_Pass_With_Counts()
    {
        var checks = await RunAsync(MeasuredEstate());

        foreach (var cls in PresentClasses)
        {
            var check = Check(checks, $"account_definition_exists_{cls}");
            check.Status.Should().Be(CheckStatus.Passed);
            check.StatusDetail.Should().Contain("5 accounts defined");
        }
    }

    /// <summary>A field on a class with no accounts fails rather than being reported unevaluated.</summary>
    [Fact]
    public async Task Fields_On_An_Absent_Class_Fail_Rather_Than_Skip()
    {
        var checks = await RunAsync(MeasuredEstate());

        var check = Check(checks, $"currency_mapping_valid_{AccountClass.BridgeAccount}");
        check.Status.Should().Be(CheckStatus.Failed);
        check.StatusDetail.Should().Contain("no account of class");
    }

    [Fact]
    public async Task Unbound_Accounts_Fail_Treasury_Vault_And_Corridor()
    {
        var checks = await RunAsync(MeasuredEstate());

        foreach (var check in new[]
                 {
                     $"treasury_mapping_assigned_{AccountClass.Settlement}",
                     $"vault_mapping_assigned_{AccountClass.Settlement}",
                     $"corridor_mapping_assigned_{AccountClass.Settlement}",
                 })
        {
            var result = Check(checks, check);
            result.Status.Should().Be(CheckStatus.Failed);
            result.StatusDetail.Should().Contain("5 of 5");
        }
    }

    [Fact]
    public async Task Bound_Fields_Pass()
    {
        var checks = await RunAsync(MeasuredEstate());

        Check(checks, $"ownership_mapped_{AccountClass.Settlement}").Status.Should().Be(CheckStatus.Passed);
        Check(checks, $"signatory_mapping_assigned_{AccountClass.Settlement}").Status.Should().Be(CheckStatus.Passed);
        Check(checks, $"currency_mapping_valid_{AccountClass.Settlement}").Status.Should().Be(CheckStatus.Passed);
    }

    /// <summary>A deficient field on one class must not fail another.</summary>
    [Fact]
    public async Task Field_Deficiency_Is_Scoped_To_Its_Own_Class()
    {
        var probe = MeasuredEstate()
            .WithScopedCondition(Schema, Table, ClassColumn, AccountClass.Escrow.ToString(),
                "currency", ColumnCondition.NullOrBlank, 2);

        var checks = await RunAsync(probe);

        Check(checks, $"currency_mapping_valid_{AccountClass.Escrow}").Status.Should().Be(CheckStatus.Failed);
        Check(checks, $"currency_mapping_valid_{AccountClass.Settlement}").Status.Should().Be(CheckStatus.Passed);
    }

    [Fact]
    public async Task Unregistered_Probe_Fails_Closed()
    {
        var checks = await RunAsync(probe: null);

        Check(checks, $"account_definition_exists_{AccountClass.Settlement}").Status.Should().Be(CheckStatus.Error);
        checks.Should().NotContain(c => c.Status == CheckStatus.Passed);
    }

    [Fact]
    public async Task Probe_Failure_Reports_Error_Not_Passed()
    {
        var checks = await RunAsync(new FakeFactProbe { Throws = new InvalidOperationException("refused") });

        Check(checks, $"account_definition_exists_{AccountClass.Settlement}").Status.Should().Be(CheckStatus.Error);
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

        foreach (var cls in Enum.GetValues<AccountClass>())
        {
            names.Should().Contain(
            [
                $"account_definition_exists_{cls}", $"account_purpose_assigned_{cls}",
                $"currency_mapping_valid_{cls}", $"ownership_mapped_{cls}",
                $"signatory_mapping_assigned_{cls}", $"treasury_mapping_assigned_{cls}",
                $"vault_mapping_assigned_{cls}", $"corridor_mapping_assigned_{cls}",
                $"status_valid_{cls}", $"no_duplicate_role_{cls}",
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

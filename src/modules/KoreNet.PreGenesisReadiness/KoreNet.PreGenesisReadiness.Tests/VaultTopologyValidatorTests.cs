using FluentAssertions;
using KoreNet.PreGenesisReadiness.Application.Validators;
using KoreNet.PreGenesisReadiness.Core.Enums;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.PreGenesisReadiness.Tests;

public sealed class VaultTopologyValidatorTests
{
    private const string Schema = "public";
    private const string Table = "Vaults";

    /// <summary>
    /// Measured from korenet_fabric on 2026-09-20 via count(*): 822 vaults, none named STANLIB_*,
    /// 589 with no OwnerId, 822 with no OwnershipEvidenceRef, 765 with no AuthorizedSigners,
    /// 635 with no Custodian, 36 unnamed, 733 carrying a non-zero balance.
    /// </summary>
    private static FakeFactProbe MeasuredEstate() =>
        new FakeFactProbe()
            .WithTable(Schema, Table, 822)
            .WithConditionCount(Schema, Table, "OwnerId", ColumnCondition.NullOrBlank, 589)
            .WithConditionCount(Schema, Table, "OwnershipEvidenceRef", ColumnCondition.NullOrBlank, 822)
            .WithConditionCount(Schema, Table, "AuthorizedSigners", ColumnCondition.NullOrEmptyArray, 765)
            .WithConditionCount(Schema, Table, "Custodian", ColumnCondition.NullOrBlank, 635)
            .WithConditionCount(Schema, Table, "VaultName", ColumnCondition.NullOrBlank, 36)
            .WithConditionCount(Schema, Table, "Balance", ColumnCondition.NonZero, 733);

    private static FakeFactProbe CleanEstate() =>
        new FakeFactProbe()
            .WithTable(Schema, Table, 5)
            .WithConditionCount(Schema, Table, "Balance", ColumnCondition.NonZero, 5)
            .WithValueMatch(Schema, Table, "VaultName", "STANLIB_RESERVE_VAULT", 1)
            .WithValueMatch(Schema, Table, "VaultName", "STANLIB_TREASURY_VAULT", 1)
            .WithValueMatch(Schema, Table, "VaultName", "STANLIB_SETTLEMENT_VAULT", 1)
            .WithValueMatch(Schema, Table, "VaultName", "STANLIB_CRYPTO_VAULT", 1)
            .WithValueMatch(Schema, Table, "VaultName", "STANLIB_ESCROW_VAULT", 1);

    private static VaultTopologyValidator Validator(IReadinessFactProbe? probe) =>
        new(NullLogger<VaultTopologyValidator>.Instance, probe);

    private static async Task<IReadOnlyList<CheckResult>> RunAsync(IReadinessFactProbe? probe) =>
        (await Validator(probe).ValidateAsync(Guid.NewGuid(), Guid.NewGuid())).Checks;

    private static CheckResult Check(IReadOnlyList<CheckResult> checks, string name) =>
        checks.Single(c => c.CheckName == name);

    [Fact]
    public async Task Absent_Stanlib_Vaults_Fail()
    {
        var checks = await RunAsync(MeasuredEstate());

        foreach (var vault in Enum.GetValues<StanlibVault>())
        {
            var check = checks.SingleOrDefault(c => c.CheckName == $"vault_exists_{vault}");
            if (check is null)
            {
                continue;
            }
            check.Status.Should().Be(CheckStatus.Failed);
            check.StatusDetail.Should().Contain("absent");
        }
    }

    [Fact]
    public async Task Present_Vault_Passes_With_Evidence()
    {
        var checks = await RunAsync(CleanEstate());

        var check = Check(checks, $"vault_exists_{StanlibVault.ReserveVault}");
        check.Status.Should().Be(CheckStatus.Passed);
        check.EvidenceJson.Should().Contain("STANLIB_RESERVE_VAULT");
    }

    [Fact]
    public async Task Missing_Ownership_Fails_With_Counts()
    {
        var checks = await RunAsync(MeasuredEstate());

        var check = Check(checks, "vault_ownership_assigned");
        check.Status.Should().Be(CheckStatus.Failed);
        check.StatusDetail.Should().Contain("589 of 822");
    }

    [Fact]
    public async Task Missing_Ownership_Evidence_Fails_For_Every_Vault()
    {
        var checks = await RunAsync(MeasuredEstate());

        var check = Check(checks, "vault_ownership_evidence_recorded");
        check.Status.Should().Be(CheckStatus.Failed);
        check.StatusDetail.Should().Contain("822 of 822");
    }

    /// <summary>
    /// 733 carry a balance and 822 lack ownership evidence out of 822 rows, so at least
    /// 733 carry a balance with no evidence behind it. The §5.0 defect, stated arithmetically.
    /// </summary>
    [Fact]
    public async Task Balances_Without_Ownership_Evidence_Are_Reported()
    {
        var checks = await RunAsync(MeasuredEstate());

        var check = Check(checks, "vault_balances_have_ownership_evidence");
        check.Status.Should().Be(CheckStatus.Failed);
        check.StatusDetail.Should().Contain("at least 733");
    }

    [Fact]
    public async Task Balances_Check_Passes_When_Counts_Do_Not_Force_An_Overlap()
    {
        var checks = await RunAsync(CleanEstate());

        Check(checks, "vault_balances_have_ownership_evidence").Status.Should().Be(CheckStatus.Passed);
    }

    [Fact]
    public async Task Signatory_Policy_Fails_When_The_Vault_Does_Not_Exist()
    {
        var checks = await RunAsync(MeasuredEstate());

        var check = Check(checks, $"signatory_policy_linked_{StanlibVault.ReserveVault}");
        check.Status.Should().Be(CheckStatus.Failed);
        check.StatusDetail.Should().Contain("does not exist");
    }

    [Fact]
    public async Task Unregistered_Probe_Fails_Closed()
    {
        var checks = await RunAsync(probe: null);

        Check(checks, $"vault_exists_{StanlibVault.ReserveVault}").Status.Should().Be(CheckStatus.Error);
        checks.Should().NotContain(c => c.Status == CheckStatus.Passed);
    }

    [Fact]
    public async Task Probe_Failure_Reports_Error_Not_Passed()
    {
        var checks = await RunAsync(new FakeFactProbe { Throws = new InvalidOperationException("refused") });

        Check(checks, $"vault_exists_{StanlibVault.ReserveVault}").Status.Should().Be(CheckStatus.Error);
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

        foreach (var vault in new[]
                 {
                     StanlibVault.ReserveVault, StanlibVault.TreasuryVault, StanlibVault.SettlementVault,
                     StanlibVault.CryptoVault, StanlibVault.EscrowVault,
                 })
        {
            names.Should().Contain(
            [
                $"vault_exists_{vault}", $"vault_type_valid_{vault}", $"currency_buckets_configured_{vault}",
                $"account_pairing_configured_{vault}", $"treasury_binding_configured_{vault}",
                $"signatory_policy_linked_{vault}", $"activation_state_recorded_{vault}",
                $"routing_rules_defined_{vault}", $"liquidity_thresholds_defined_{vault}",
                $"no_broken_dependency_{vault}",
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

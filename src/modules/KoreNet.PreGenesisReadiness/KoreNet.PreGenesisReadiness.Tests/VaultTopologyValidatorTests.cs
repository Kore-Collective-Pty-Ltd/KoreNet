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
    private const string GenesisSchema = "genesis_finalization";
    private const string GenesisTable = "vault_records";
    private const string NameColumn = "vault_name";

    private static readonly string[] VaultNames =
    {
        "STANLIB_RESERVE_VAULT", "STANLIB_TREASURY_VAULT", "STANLIB_SETTLEMENT_VAULT",
        "STANLIB_CRYPTO_VAULT", "STANLIB_ESCROW_VAULT",
    };

    /// <summary>
    /// Measured from korenet_fabric on 2026-09-20 via count(*). Two registers disagree.
    /// genesis_finalization.vault_records holds all five STANLIB vaults, each active and bound to
    /// a treasury and a signatory policy, but with account_pairing_json, routing_rules_json and
    /// reserve_buffers_json NULL on all five. public."Vaults" holds 822 operational vaults and
    /// none of the five: ILIKE '%stanlib%' returns 0, so the absence is real and not a bad query.
    /// Of those 822: 589 have no OwnerId, 822 no OwnershipEvidenceRef, 765 no AuthorizedSigners,
    /// 635 no Custodian, 36 unnamed, 733 carrying a non-zero balance.
    /// </summary>
    private static FakeFactProbe MeasuredEstate()
    {
        var probe = new FakeFactProbe()
            .WithTable(Schema, Table, 822)
            .WithConditionCount(Schema, Table, "OwnerId", ColumnCondition.NullOrBlank, 589)
            .WithConditionCount(Schema, Table, "OwnershipEvidenceRef", ColumnCondition.NullOrBlank, 822)
            .WithConditionCount(Schema, Table, "AuthorizedSigners", ColumnCondition.NullOrEmptyArray, 765)
            .WithConditionCount(Schema, Table, "Custodian", ColumnCondition.NullOrBlank, 635)
            .WithConditionCount(Schema, Table, "VaultName", ColumnCondition.NullOrBlank, 36)
            .WithConditionCount(Schema, Table, "Balance", ColumnCondition.NonZero, 733)
            .WithTable(GenesisSchema, GenesisTable, 5);

        foreach (var name in VaultNames)
        {
            probe.WithValueMatch(GenesisSchema, GenesisTable, NameColumn, name, 1);

            // Null on all five in the genesis register.
            foreach (var column in new[] { "account_pairing_json", "routing_rules_json", "reserve_buffers_json" })
            {
                probe.WithScopedCondition(
                    GenesisSchema, GenesisTable, NameColumn, name, column, ColumnCondition.NullOrEmptyJson, 1);
            }
        }

        return probe;
    }

    private static FakeFactProbe CleanEstate()
    {
        var probe = new FakeFactProbe()
            .WithTable(Schema, Table, 5)
            .WithConditionCount(Schema, Table, "Balance", ColumnCondition.NonZero, 5)
            .WithTable(GenesisSchema, GenesisTable, 5);

        foreach (var name in VaultNames)
        {
            probe.WithValueMatch(GenesisSchema, GenesisTable, NameColumn, name, 1);
            probe.WithValueMatch(Schema, Table, "VaultName", name, 1);
        }

        return probe;
    }

    private static VaultTopologyValidator Validator(IReadinessFactProbe? probe) =>
        new(NullLogger<VaultTopologyValidator>.Instance, probe);

    private static async Task<IReadOnlyList<CheckResult>> RunAsync(IReadinessFactProbe? probe) =>
        (await Validator(probe).ValidateAsync(Guid.NewGuid(), Guid.NewGuid())).Checks;

    private static CheckResult Check(IReadOnlyList<CheckResult> checks, string name) =>
        checks.Single(c => c.CheckName == name);

    /// <summary>
    /// The five vaults exist. An earlier revision probed only public."Vaults" and reported them
    /// absent, which was a false negative against the wrong register.
    /// </summary>
    [Fact]
    public async Task Stanlib_Vaults_Exist_In_The_Genesis_Register()
    {
        var checks = await RunAsync(MeasuredEstate());

        foreach (var vault in Enum.GetValues<StanlibVault>())
        {
            var check = checks.SingleOrDefault(c => c.CheckName == $"vault_exists_{vault}");
            if (check is null)
            {
                continue;
            }
            check.Status.Should().Be(CheckStatus.Passed);
            check.EvidenceJson.Should().Contain("vault_records");
        }
    }

    /// <summary>
    /// Existing in the genesis register is not the same as existing operationally, and the
    /// distinction is what the earlier revision collapsed.
    /// </summary>
    [Fact]
    public async Task Genesis_Vaults_Are_Not_Materialised_Operationally()
    {
        var checks = await RunAsync(MeasuredEstate());

        var check = Check(checks, $"vault_materialised_in_operational_register_{StanlibVault.ReserveVault}");
        check.Status.Should().Be(CheckStatus.Failed);
        check.StatusDetail.Should().Contain("genesis register");
        check.StatusDetail.Should().Contain("no row in");
    }

    [Fact]
    public async Task Materialised_Vault_Passes()
    {
        var checks = await RunAsync(CleanEstate());

        Check(checks, $"vault_materialised_in_operational_register_{StanlibVault.ReserveVault}")
            .Status.Should().Be(CheckStatus.Passed);
    }

    [Fact]
    public async Task Absent_Genesis_Vault_Fails()
    {
        var checks = await RunAsync(new FakeFactProbe().WithTable(GenesisSchema, GenesisTable, 0));

        var check = Check(checks, $"vault_exists_{StanlibVault.ReserveVault}");
        check.Status.Should().Be(CheckStatus.Failed);
        check.StatusDetail.Should().Contain("absent");
    }

    /// <summary>A field on a vault that does not exist is a failure, not an open question.</summary>
    [Fact]
    public async Task Fields_On_An_Absent_Vault_Fail_Rather_Than_Skip()
    {
        var checks = await RunAsync(new FakeFactProbe().WithTable(GenesisSchema, GenesisTable, 0));

        var check = Check(checks, $"treasury_binding_configured_{StanlibVault.ReserveVault}");
        check.Status.Should().Be(CheckStatus.Failed);
        check.StatusDetail.Should().Contain("does not exist");
    }

    [Fact]
    public async Task Unset_Genesis_Fields_Fail_With_The_Column_Named()
    {
        var checks = await RunAsync(MeasuredEstate());

        var check = Check(checks, $"account_pairing_configured_{StanlibVault.ReserveVault}");
        check.Status.Should().Be(CheckStatus.Failed);
        check.StatusDetail.Should().Contain("account_pairing_json");
    }

    [Fact]
    public async Task Set_Genesis_Fields_Pass()
    {
        var checks = await RunAsync(MeasuredEstate());

        Check(checks, $"treasury_binding_configured_{StanlibVault.ReserveVault}")
            .Status.Should().Be(CheckStatus.Passed);
        Check(checks, $"signatory_policy_linked_{StanlibVault.ReserveVault}")
            .Status.Should().Be(CheckStatus.Passed);
    }

    /// <summary>A deficient field on one vault must not fail another.</summary>
    [Fact]
    public async Task Field_Deficiency_Is_Scoped_To_Its_Own_Vault()
    {
        var probe = new FakeFactProbe().WithTable(GenesisSchema, GenesisTable, 5);
        foreach (var name in VaultNames)
        {
            probe.WithValueMatch(GenesisSchema, GenesisTable, NameColumn, name, 1);
        }
        probe.WithScopedCondition(
            GenesisSchema, GenesisTable, NameColumn, "STANLIB_RESERVE_VAULT",
            "vault_type", ColumnCondition.NullOrBlank, 1);

        var checks = await RunAsync(probe);

        Check(checks, $"vault_type_valid_{StanlibVault.ReserveVault}").Status.Should().Be(CheckStatus.Failed);
        Check(checks, $"vault_type_valid_{StanlibVault.TreasuryVault}").Status.Should().Be(CheckStatus.Passed);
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

using FluentAssertions;
using KoreNet.PreGenesisReadiness.Application.Validators;
using KoreNet.PreGenesisReadiness.Core.Enums;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.PreGenesisReadiness.Tests;

public sealed class VaultHydrationValidatorTests
{
    private const string Schema = "genesis_finalization";
    private const string Table = "vault_hydration_events";

    private static readonly (string Name, string VaultType)[] Vaults =
    {
        ("STANLIB_RESERVE_VAULT", "ReserveVault"),
        ("STANLIB_TREASURY_VAULT", "TreasuryVault"),
        ("STANLIB_SETTLEMENT_VAULT", "SettlementVault"),
        ("STANLIB_CRYPTO_VAULT", "CryptoVault"),
        ("STANLIB_ESCROW_VAULT", "EscrowVault"),
    };

    private static readonly string[] EventTypes =
    {
        "link_treasury_accounts", "create_liquidity_pools", "establish_reserve_buffers",
        "bind_vaults_to_corridors", "activate_vault_thresholds",
    };

    /// <summary>
    /// Measured from korenet_fabric on 2026-09-20. 25 hydration events: five event types against
    /// each of the five vaults, every one successful. This domain's probed checks genuinely pass.
    /// </summary>
    private static FakeFactProbe MeasuredEstate()
    {
        var probe = new FakeFactProbe().WithTable(Schema, Table, 25);
        foreach (var (_, vaultType) in Vaults)
        {
            foreach (var eventType in EventTypes)
            {
                probe.WithPairMatch(Schema, Table, "vault_type", vaultType, "event_type", eventType, 1);
            }
        }

        return probe;
    }

    private static VaultHydrationValidator Validator(IReadinessFactProbe? probe) =>
        new(NullLogger<VaultHydrationValidator>.Instance, probe);

    private static async Task<IReadOnlyList<CheckResult>> RunAsync(IReadinessFactProbe? probe) =>
        (await Validator(probe).ValidateAsync(Guid.NewGuid(), Guid.NewGuid())).Checks;

    private static CheckResult Check(IReadOnlyList<CheckResult> checks, string name) =>
        checks.Single(c => c.CheckName == name);

    [Fact]
    public async Task Recorded_Hydration_Events_Pass()
    {
        var checks = await RunAsync(MeasuredEstate());

        foreach (var (name, _) in Vaults)
        {
            foreach (var check in new[]
                     {
                         "linked_accounts_exist", "funding_routes_defined", "reserve_buffer_thresholds",
                         "treasury_source_available", "corridor_route_exists", "activation_toggles_present",
                     })
            {
                Check(checks, $"{check}_{name}").Status.Should().Be(CheckStatus.Passed);
            }
        }
    }

    [Fact]
    public async Task All_Hydration_Events_Succeeded()
    {
        var check = Check(await RunAsync(MeasuredEstate()), "vault_hydration_events_successful");

        check.Status.Should().Be(CheckStatus.Passed);
        check.StatusDetail.Should().Contain("All 25");
    }

    [Fact]
    public async Task Failed_Hydration_Event_Fails()
    {
        var probe = MeasuredEstate()
            .WithConditionCount(Schema, Table, "is_successful", ColumnCondition.NotTrue, 3);

        var check = Check(await RunAsync(probe), "vault_hydration_events_successful");
        check.Status.Should().Be(CheckStatus.Failed);
        check.StatusDetail.Should().Contain("3 of 25");
    }

    /// <summary>A missing event for one vault must not fail another.</summary>
    [Fact]
    public async Task Missing_Event_Is_Scoped_To_Its_Own_Vault()
    {
        var probe = new FakeFactProbe().WithTable(Schema, Table, 24);
        foreach (var (_, vaultType) in Vaults)
        {
            foreach (var eventType in EventTypes)
            {
                if (vaultType == "EscrowVault" && eventType == "bind_vaults_to_corridors")
                {
                    continue;
                }
                probe.WithPairMatch(Schema, Table, "vault_type", vaultType, "event_type", eventType, 1);
            }
        }

        var checks = await RunAsync(probe);

        Check(checks, "corridor_route_exists_STANLIB_ESCROW_VAULT").Status.Should().Be(CheckStatus.Failed);
        Check(checks, "corridor_route_exists_STANLIB_RESERVE_VAULT").Status.Should().Be(CheckStatus.Passed);
    }

    [Fact]
    public async Task Absent_Relation_Fails_Rather_Than_Skips()
    {
        var checks = await RunAsync(new FakeFactProbe());

        Check(checks, "linked_accounts_exist_STANLIB_RESERVE_VAULT").Status.Should().Be(CheckStatus.Failed);
        Check(checks, "vault_hydration_events_successful").Status.Should().Be(CheckStatus.Failed);
    }

    [Fact]
    public async Task Unprobed_Checks_Are_Skipped()
    {
        var checks = await RunAsync(MeasuredEstate());

        Check(checks, "policy_checks_green_STANLIB_RESERVE_VAULT").Status.Should().Be(CheckStatus.Skipped);
        Check(checks, "recon_checkpoint_baseline_STANLIB_RESERVE_VAULT").Status.Should().Be(CheckStatus.Skipped);
    }

    [Fact]
    public async Task Unregistered_Probe_Fails_Closed()
    {
        var checks = await RunAsync(probe: null);

        Check(checks, "linked_accounts_exist_STANLIB_RESERVE_VAULT").Status.Should().Be(CheckStatus.Error);
        checks.Should().NotContain(c => c.Status == CheckStatus.Passed);
    }

    [Fact]
    public async Task Probe_Failure_Reports_Error_Not_Passed()
    {
        var checks = await RunAsync(new FakeFactProbe { Throws = new InvalidOperationException("refused") });

        Check(checks, "linked_accounts_exist_STANLIB_RESERVE_VAULT").Status.Should().Be(CheckStatus.Error);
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

        foreach (var (name, _) in Vaults)
        {
            names.Should().Contain(
            [
                $"linked_accounts_exist_{name}", $"funding_routes_defined_{name}",
                $"reserve_buffer_thresholds_{name}", $"treasury_source_available_{name}",
                $"corridor_route_exists_{name}", $"activation_toggles_present_{name}",
                $"policy_checks_green_{name}", $"recon_checkpoint_baseline_{name}",
            ]);
        }
    }

    [Fact]
    public async Task Unevaluated_Blockers_Keep_The_Domain_NotReady()
    {
        var result = await Validator(MeasuredEstate()).ValidateAsync(Guid.NewGuid(), Guid.NewGuid());

        result.Classification.Should().Be(ReadinessClassification.NotReady);
    }
}

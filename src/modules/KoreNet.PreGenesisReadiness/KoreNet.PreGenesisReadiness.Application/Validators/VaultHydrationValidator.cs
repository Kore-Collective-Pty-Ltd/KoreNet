using System.Text.Json;
using KoreNet.PreGenesisReadiness.Core.Enums;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.PreGenesisReadiness.Application.Validators;

/// <summary>
/// Section 7 (Hydration subset) — Vault Hydration Readiness. Never hydrates.
/// </summary>
/// <remarks>
/// <c>genesis_finalization.vault_hydration_events</c> records five event types against each of
/// the five vaults, and those events answer six of these eight checks directly.
/// </remarks>
public sealed class VaultHydrationValidator : IReadinessValidator
{
    private const string Schema = "genesis_finalization";
    private const string Table = "vault_hydration_events";
    private const string VaultColumn = "vault_type";
    private const string EventColumn = "event_type";

    private readonly IReadinessFactProbe? _probe;
    private readonly ILogger<VaultHydrationValidator> _logger;

    public ReadinessDomain Domain => ReadinessDomain.VaultHydration;
    public int Order => 7;

    private static readonly (string Name, string VaultType)[] Vaults =
    {
        ("STANLIB_RESERVE_VAULT", "ReserveVault"),
        ("STANLIB_TREASURY_VAULT", "TreasuryVault"),
        ("STANLIB_SETTLEMENT_VAULT", "SettlementVault"),
        ("STANLIB_CRYPTO_VAULT", "CryptoVault"),
        ("STANLIB_ESCROW_VAULT", "EscrowVault"),
    };

    /// <summary>Each check and the hydration event that evidences it.</summary>
    private static readonly (string Check, string EventType, bool IsGenesisBlocker)[] EventChecks =
    {
        ("linked_accounts_exist", "link_treasury_accounts", true),
        ("funding_routes_defined", "create_liquidity_pools", true),
        ("reserve_buffer_thresholds", "establish_reserve_buffers", true),
        ("treasury_source_available", "link_treasury_accounts", true),
        ("corridor_route_exists", "bind_vaults_to_corridors", true),
        ("activation_toggles_present", "activate_vault_thresholds", false),
    };

    private static readonly (string Check, bool IsGenesisBlocker)[] UnprobedChecks =
    {
        ("policy_checks_green", true),
        ("recon_checkpoint_baseline", true),
    };

    public VaultHydrationValidator(
        ILogger<VaultHydrationValidator> logger,
        IReadinessFactProbe? probe = null)
    {
        _logger = logger;
        _probe = probe;
    }

    public async Task<DomainValidationResult> ValidateAsync(
        Guid tenantId, Guid runId, CancellationToken ct = default)
    {
        _logger.LogInformation("Executing vault hydration readiness checks. RunId={RunId}", runId);

        var checks = new List<CheckResult>();

        foreach (var (name, vaultType) in Vaults)
        {
            var entity = $"STANLIB/{name}";

            foreach (var (check, eventType, blocker) in EventChecks)
            {
                var checkName = $"{check}_{name}";

                if (_probe is null)
                {
                    checks.Add(FailClosed(checkName, entity, $"{check} for {name}"));
                    continue;
                }

                checks.Add(await EventAsync(checkName, entity, name, vaultType, eventType, check, blocker, ct)
                    .ConfigureAwait(false));
            }

            foreach (var (check, blocker) in UnprobedChecks)
            {
                checks.Add(DataBackedCheck.NotYetImplemented(
                    $"{check}_{name}", entity, $"{check} for {name}", blocker));
            }
        }

        checks.Add(_probe is null
            ? FailClosed("vault_hydration_events_successful", "Vaults/Hydration", "Hydration outcome")
            : await AllSuccessfulAsync(ct).ConfigureAwait(false));

        var (classification, score) = ReadinessClassifier.Classify(checks);
        _logger.LogInformation(
            "Vault hydration readiness: {Classification}, Score={Score}, Passed={Passed}, Failed={Failed}, Skipped={Skipped}",
            classification, score,
            checks.Count(c => c.Status == CheckStatus.Passed),
            checks.Count(c => c.Status is CheckStatus.Failed or CheckStatus.Error),
            checks.Count(c => c.Status == CheckStatus.Skipped));

        return new DomainValidationResult(Domain, classification, checks, score);
    }

    private async Task<CheckResult> EventAsync(
        string checkName, string entity, string vaultName, string vaultType,
        string eventType, string check, bool isGenesisBlocker, CancellationToken ct)
    {
        try
        {
            var events = await _probe!
                .CountMatchingPairAsync(Schema, Table, VaultColumn, vaultType, EventColumn, eventType, ct)
                .ConfigureAwait(false);

            return events > 0
                ? new CheckResult(checkName, entity,
                    CheckStatus.Passed, $"{check}: {eventType} recorded for {vaultName}", isGenesisBlocker,
                    Evidence(new { vault = vaultName, vaultType, eventType, events, method = "count(*)" }))
                : new CheckResult(checkName, entity,
                    CheckStatus.Failed, $"{check}: no {eventType} event for {vaultName}", isGenesisBlocker,
                    Evidence(new { vault = vaultName, vaultType, eventType, events = 0, method = "count(*)" }));
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            return Errored(checkName, entity, $"{check} for {vaultName}", ex);
        }
    }

    private async Task<CheckResult> AllSuccessfulAsync(CancellationToken ct)
    {
        const string checkName = "vault_hydration_events_successful";
        const string entity = "Vaults/Hydration";
        try
        {
            var all = await _probe!.InspectTableAsync(Schema, Table, ct).ConfigureAwait(false);
            if (!all.Exists || all.RowCount == 0)
            {
                return new CheckResult(checkName, entity,
                    CheckStatus.Failed, $"{Schema}.{Table} records no hydration event", true,
                    Evidence(new { relation = $"{Schema}.{Table}", exists = all.Exists, rowCount = all.RowCount }));
            }

            var failed = await _probe!
                .CountWhereAsync(Schema, Table, "is_successful", ColumnCondition.NotTrue, ct)
                .ConfigureAwait(false);

            return failed == 0
                ? new CheckResult(checkName, entity,
                    CheckStatus.Passed, $"All {all.RowCount} hydration events succeeded", true,
                    Evidence(new { relation = all.QualifiedName, total = all.RowCount, failed = 0, method = "count(*)" }))
                : new CheckResult(checkName, entity,
                    CheckStatus.Failed, $"{failed} of {all.RowCount} hydration events did not succeed", true,
                    Evidence(new { relation = all.QualifiedName, total = all.RowCount, failed, method = "count(*)" }));
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            return Errored(checkName, entity, "Hydration outcome", ex);
        }
    }

    private static CheckResult FailClosed(string checkName, string entity, string detail) =>
        new(checkName, entity, CheckStatus.Error,
            $"{detail} — FAIL_CLOSED: no fact probe registered", true,
            Evidence(new { probe = "unregistered" }));

    private static CheckResult Errored(string checkName, string entity, string detail, Exception ex) =>
        new(checkName, entity, CheckStatus.Error,
            $"{detail} — NOT VERIFIED: {ex.GetType().Name}: {ex.Message}", true,
            Evidence(new { error = ex.GetType().Name }));

    private static string Evidence(object value) => JsonSerializer.Serialize(value);
}

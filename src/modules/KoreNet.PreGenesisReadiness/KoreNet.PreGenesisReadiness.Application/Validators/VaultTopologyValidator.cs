using System.Text.Json;
using KoreNet.PreGenesisReadiness.Core.Enums;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.PreGenesisReadiness.Application.Validators;

/// <summary>
/// Section 7 — Vault Readiness.
/// </summary>
/// <remarks>
/// Previously reported 50 hardcoded passes. Two registers exist and they disagree:
/// <c>genesis_finalization.vault_records</c> is the genesis register and holds all five STANLIB
/// vaults; <c>public."Vaults"</c> is the operational register and holds none of them among its
/// 822 rows. Existence is judged against the genesis register, and operational materialisation
/// is a separate check rather than being confused for absence.
/// </remarks>
public sealed class VaultTopologyValidator : IReadinessValidator
{
    private const string GenesisSchema = "genesis_finalization";
    private const string GenesisTable = "vault_records";
    private const string GenesisNameColumn = "vault_name";

    private const string VaultSchema = "public";
    private const string VaultTable = "Vaults";

    private readonly IReadinessFactProbe? _probe;
    private readonly ILogger<VaultTopologyValidator> _logger;

    public ReadinessDomain Domain => ReadinessDomain.VaultTopology;
    public int Order => 6;

    private static readonly (StanlibVault Vault, string Name)[] RequiredVaults =
    {
        (StanlibVault.ReserveVault, "STANLIB_RESERVE_VAULT"),
        (StanlibVault.TreasuryVault, "STANLIB_TREASURY_VAULT"),
        (StanlibVault.SettlementVault, "STANLIB_SETTLEMENT_VAULT"),
        (StanlibVault.CryptoVault, "STANLIB_CRYPTO_VAULT"),
        (StanlibVault.EscrowVault, "STANLIB_ESCROW_VAULT")
    };

    /// <summary>Each per-vault check and the genesis register column that answers it.</summary>
    private static readonly (string Check, string Column, ColumnCondition Deficient, bool IsGenesisBlocker)[] FieldChecks =
    {
        ("vault_type_valid", "vault_type", ColumnCondition.NullOrBlank, true),
        ("currency_buckets_configured", "currency_buckets_json", ColumnCondition.NullOrEmptyJson, true),
        ("account_pairing_configured", "account_pairing_json", ColumnCondition.NullOrEmptyJson, true),
        ("treasury_binding_configured", "treasury_binding_id", ColumnCondition.Null, true),
        ("signatory_policy_linked", "signatory_policy_id", ColumnCondition.Null, true),
        ("activation_state_recorded", "is_active", ColumnCondition.NotTrue, false),
        ("routing_rules_defined", "routing_rules_json", ColumnCondition.NullOrEmptyJson, false),
        ("liquidity_thresholds_defined", "liquidity_thresholds_json", ColumnCondition.NullOrEmptyJson, false),
        ("reserve_buffers_defined", "reserve_buffers_json", ColumnCondition.NullOrEmptyJson, false),
    };

    /// <summary>Per-vault checks no column on the genesis register answers.</summary>
    private static readonly (string Name, bool IsGenesisBlocker)[] UnprobedPerVaultChecks =
    {
        ("no_broken_dependency", true),
    };

    public VaultTopologyValidator(
        ILogger<VaultTopologyValidator> logger,
        IReadinessFactProbe? probe = null)
    {
        _logger = logger;
        _probe = probe;
    }

    public async Task<DomainValidationResult> ValidateAsync(
        Guid tenantId, Guid runId, CancellationToken ct = default)
    {
        _logger.LogInformation("Executing vault topology readiness checks. RunId={RunId}", runId);

        var checks = new List<CheckResult>();

        foreach (var (vault, name) in RequiredVaults)
        {
            var entity = $"STANLIB/{name}";

            if (_probe is null)
            {
                checks.Add(FailClosed($"vault_exists_{vault}", entity, $"Vault {name}"));
                checks.Add(FailClosed($"vault_materialised_in_operational_register_{vault}", entity,
                    $"Operational row for {name}"));
                foreach (var (check, _, _, _) in FieldChecks)
                {
                    checks.Add(FailClosed($"{check}_{vault}", entity, $"{check} for {name}"));
                }
            }
            else
            {
                await EvaluateVaultAsync(checks, vault, name, entity, ct).ConfigureAwait(false);
            }

            foreach (var (check, blocker) in UnprobedPerVaultChecks)
            {
                checks.Add(DataBackedCheck.NotYetImplemented(
                    $"{check}_{vault}", entity, $"{check} for {name}", blocker));
            }
        }

        if (_probe is null)
        {
            checks.Add(FailClosed("vault_register_present", "Vaults/Register", "Vault register"));
        }
        else
        {
            checks.AddRange(await RegisterIntegrityAsync(ct).ConfigureAwait(false));
        }

        var (classification, score) = ReadinessClassifier.Classify(checks);
        _logger.LogInformation(
            "Vault topology readiness: {Classification}, Score={Score}, Passed={Passed}, Failed={Failed}, Skipped={Skipped}",
            classification, score,
            checks.Count(c => c.Status == CheckStatus.Passed),
            checks.Count(c => c.Status is CheckStatus.Failed or CheckStatus.Error),
            checks.Count(c => c.Status == CheckStatus.Skipped));

        return new DomainValidationResult(Domain, classification, checks, score);
    }

    private async Task EvaluateVaultAsync(
        List<CheckResult> checks, StanlibVault vault, string name, string entity, CancellationToken ct)
    {
        long present;
        try
        {
            present = await _probe!
                .CountMatchingAsync(GenesisSchema, GenesisTable, GenesisNameColumn, name, ct)
                .ConfigureAwait(false);
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            checks.Add(Errored($"vault_exists_{vault}", entity, $"Vault {name}", ex));
            foreach (var (check, _, _, _) in FieldChecks)
            {
                checks.Add(Errored($"{check}_{vault}", entity, $"{check} for {name}", ex));
            }
            return;
        }

        checks.Add(present > 0
            ? new CheckResult($"vault_exists_{vault}", entity,
                CheckStatus.Passed, $"Vault {name} present in the genesis register", true,
                Evidence(new { vaultName = name, register = $"{GenesisSchema}.{GenesisTable}", matches = present, method = "count(*)" }))
            : new CheckResult($"vault_exists_{vault}", entity,
                CheckStatus.Failed, $"Vault {name} is absent from {GenesisSchema}.{GenesisTable}", true,
                Evidence(new { vaultName = name, register = $"{GenesisSchema}.{GenesisTable}", matches = 0, method = "count(*)" })));

        checks.Add(await MaterialisedAsync(vault, name, entity, ct).ConfigureAwait(false));

        foreach (var (check, column, deficientWhen, blocker) in FieldChecks)
        {
            var checkName = $"{check}_{vault}";

            // A field on a vault that does not exist is a failure, not an open question.
            if (present == 0)
            {
                checks.Add(new CheckResult(checkName, entity,
                    CheckStatus.Failed, $"{check}: vault {name} does not exist", blocker,
                    Evidence(new { vaultName = name, vaultExists = false })));
                continue;
            }

            try
            {
                var deficient = await _probe!
                    .CountMatchingWhereAsync(
                        GenesisSchema, GenesisTable, GenesisNameColumn, name, column, deficientWhen, ct)
                    .ConfigureAwait(false);

                checks.Add(deficient == 0
                    ? new CheckResult(checkName, entity,
                        CheckStatus.Passed, $"{check} satisfied for {name}", blocker,
                        Evidence(new { vaultName = name, column, deficient = 0, method = "count(*)" }))
                    : new CheckResult(checkName, entity,
                        CheckStatus.Failed, $"{check}: {column} is not set on {name}", blocker,
                        Evidence(new { vaultName = name, column, deficient, condition = deficientWhen.ToString(), method = "count(*)" })));
            }
            catch (Exception ex) when (ex is not OperationCanceledException)
            {
                checks.Add(Errored(checkName, entity, $"{check} for {name}", ex));
            }
        }
    }

    /// <summary>
    /// A genesis record is not an operational vault. Until the row exists in the operational
    /// register the vault cannot carry a balance, so the two registers are reported separately.
    /// </summary>
    private async Task<CheckResult> MaterialisedAsync(
        StanlibVault vault, string name, string entity, CancellationToken ct)
    {
        var checkName = $"vault_materialised_in_operational_register_{vault}";
        try
        {
            var matches = await _probe!
                .CountMatchingAsync(VaultSchema, VaultTable, "VaultName", name, ct)
                .ConfigureAwait(false);

            return matches > 0
                ? new CheckResult(checkName, entity,
                    CheckStatus.Passed, $"Vault {name} has an operational row", false,
                    Evidence(new { vaultName = name, register = $"{VaultSchema}.{VaultTable}", matches, method = "count(*)" }))
                : new CheckResult(checkName, entity,
                    CheckStatus.Failed,
                    $"Vault {name} exists in the genesis register but has no row in {VaultSchema}.{VaultTable}", false,
                    Evidence(new { vaultName = name, register = $"{VaultSchema}.{VaultTable}", matches = 0, method = "count(*)" }));
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            return Errored(checkName, entity, $"Operational row for {name}", ex);
        }
    }

    /// <summary>
    /// Integrity of the register as a whole. A vault carrying a balance with no owner, signatories
    /// or ownership evidence is the §5.0 defect: the balance was written, not posted.
    /// </summary>
    private async Task<List<CheckResult>> RegisterIntegrityAsync(CancellationToken ct)
    {
        const string entity = "Vaults/Register";
        var results = new List<CheckResult>();

        try
        {
            var register = await _probe!.InspectTableAsync(VaultSchema, VaultTable, ct).ConfigureAwait(false);
            if (!register.Exists)
            {
                results.Add(new CheckResult("vault_register_present", entity,
                    CheckStatus.Failed, $"{VaultSchema}.{VaultTable} does not exist", true,
                    Evidence(new { exists = false })));
                return results;
            }

            results.Add(new CheckResult("vault_register_present", entity,
                CheckStatus.Passed, $"Vault register holds {register.RowCount} rows", true,
                Evidence(new { rowCount = register.RowCount, method = "count(*)" })));

            foreach (var (checkName, column, condition, blocker) in new (string, string, ColumnCondition, bool)[]
                     {
                         ("vault_ownership_assigned", "OwnerId", ColumnCondition.NullOrBlank, true),
                         ("vault_ownership_evidence_recorded", "OwnershipEvidenceRef", ColumnCondition.NullOrBlank, true),
                         ("vault_signatories_configured", "AuthorizedSigners", ColumnCondition.NullOrEmptyArray, true),
                         ("vault_custodian_assigned", "Custodian", ColumnCondition.NullOrBlank, true),
                         ("vault_named", "VaultName", ColumnCondition.NullOrBlank, false),
                     })
            {
                var deficient = await _probe!
                    .CountWhereAsync(VaultSchema, VaultTable, column, condition, ct)
                    .ConfigureAwait(false);

                results.Add(deficient == 0
                    ? new CheckResult(checkName, entity,
                        CheckStatus.Passed, $"All {register.RowCount} vaults carry {column}", blocker,
                        Evidence(new { column, deficient = 0, total = register.RowCount, method = "count(*)" }))
                    : new CheckResult(checkName, entity,
                        CheckStatus.Failed, $"{deficient} of {register.RowCount} vaults have no {column}", blocker,
                        Evidence(new { column, deficient, total = register.RowCount, method = "count(*)" })));
            }

            results.Add(await BalancesWithoutEvidenceAsync(register.RowCount, entity, ct).ConfigureAwait(false));
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            results.Add(Errored("vault_register_present", entity, "Vault register integrity", ex));
        }

        return results;
    }

    private async Task<CheckResult> BalancesWithoutEvidenceAsync(long total, string entity, CancellationToken ct)
    {
        var withBalance = await _probe!
            .CountWhereAsync(VaultSchema, VaultTable, "Balance", ColumnCondition.NonZero, ct)
            .ConfigureAwait(false);
        var withoutEvidence = await _probe!
            .CountWhereAsync(VaultSchema, VaultTable, "OwnershipEvidenceRef", ColumnCondition.NullOrBlank, ct)
            .ConfigureAwait(false);

        // Both counts are over the same relation, so once they exceed the total an overlap is certain.
        var guaranteedOverlap = withBalance + withoutEvidence - total;

        return guaranteedOverlap > 0
            ? new CheckResult("vault_balances_have_ownership_evidence", entity,
                CheckStatus.Failed,
                $"{withBalance} vaults carry a balance and {withoutEvidence} have no ownership evidence, " +
                $"so at least {guaranteedOverlap} carry a balance without it", true,
                Evidence(new { withBalance, withoutEvidence, total, guaranteedOverlap, method = "count(*)" }))
            : new CheckResult("vault_balances_have_ownership_evidence", entity,
                CheckStatus.Passed,
                $"{withBalance} vaults carry a balance; the counts do not force a vault to lack evidence", true,
                Evidence(new { withBalance, withoutEvidence, total, guaranteedOverlap = 0, method = "count(*)" }));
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

using System.Text.Json;
using KoreNet.PreGenesisReadiness.Core.Enums;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.PreGenesisReadiness.Application.Validators;

/// <summary>
/// Section 7 — Vault Readiness.
/// </summary>
/// <remarks>
/// Previously reported 50 hardcoded passes, including <c>vault_exists_*</c> for five STANLIB
/// vaults that match zero rows in <c>public."Vaults"</c>. Checks the probe cannot answer are
/// reported as <see cref="CheckStatus.Skipped"/>.
/// </remarks>
public sealed class VaultTopologyValidator : IReadinessValidator
{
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

    /// <summary>Per-vault checks no column probe can answer, and whether each blocks genesis.</summary>
    private static readonly (string Name, bool IsGenesisBlocker)[] UnprobedPerVaultChecks =
    {
        ("vault_type_valid", true),
        ("currency_buckets_configured", true),
        ("account_pairing_configured", true),
        ("treasury_binding_configured", true),
        ("activation_state_recorded", false),
        ("routing_rules_defined", false),
        ("liquidity_thresholds_defined", false),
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

            checks.Add(_probe is null
                ? FailClosed($"vault_exists_{vault}", entity, $"Vault {name}")
                : await VaultExistsAsync(vault, name, entity, ct).ConfigureAwait(false));

            checks.Add(_probe is null
                ? FailClosed($"signatory_policy_linked_{vault}", entity, $"Signatory policy for {name}")
                : await SignatoryPolicyAsync(vault, name, entity, ct).ConfigureAwait(false));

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

    private async Task<CheckResult> VaultExistsAsync(
        StanlibVault vault, string name, string entity, CancellationToken ct)
    {
        try
        {
            var matches = await _probe!
                .CountMatchingAsync(VaultSchema, VaultTable, "VaultName", name, ct)
                .ConfigureAwait(false);

            return matches > 0
                ? new CheckResult($"vault_exists_{vault}", entity,
                    CheckStatus.Passed, $"Vault {name} present ({matches} rows)", true,
                    Evidence(new { vaultName = name, matches, method = "count(*)" }))
                : new CheckResult($"vault_exists_{vault}", entity,
                    CheckStatus.Failed, $"Vault {name} is absent from {VaultSchema}.{VaultTable}", true,
                    Evidence(new { vaultName = name, matches = 0, method = "count(*)" }));
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            return Errored($"vault_exists_{vault}", entity, $"Vault {name}", ex);
        }
    }

    private async Task<CheckResult> SignatoryPolicyAsync(
        StanlibVault vault, string name, string entity, CancellationToken ct)
    {
        try
        {
            var matches = await _probe!
                .CountMatchingAsync(VaultSchema, VaultTable, "VaultName", name, ct)
                .ConfigureAwait(false);

            // A policy linked to a vault that does not exist is a failure, not an open question.
            return matches == 0
                ? new CheckResult($"signatory_policy_linked_{vault}", entity,
                    CheckStatus.Failed, $"Vault {name} does not exist, so no signatory policy is linked", true,
                    Evidence(new { vaultName = name, vaultExists = false }))
                : DataBackedCheck.NotYetImplemented(
                    $"signatory_policy_linked_{vault}", entity, $"Signatory policy for {name}", true);
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            return Errored($"signatory_policy_linked_{vault}", entity, $"Signatory policy for {name}", ex);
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

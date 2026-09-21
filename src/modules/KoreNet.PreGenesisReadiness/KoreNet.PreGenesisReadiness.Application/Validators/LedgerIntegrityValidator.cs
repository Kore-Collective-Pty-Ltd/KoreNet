using KoreNet.PreGenesisReadiness.Core.Enums;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.PreGenesisReadiness.Application.Validators;

/// <summary>
/// Section 13 — Ledger Integrity Readiness.
/// </summary>
/// <remarks>
/// Every check here is either backed by an observed fact or reported as
/// <see cref="CheckStatus.Skipped"/>. It previously returned 98 hardcoded
/// <see cref="CheckStatus.Passed"/> results with no data access at all, which is why
/// <c>ledger_state_consistent_treasury</c> and <c>account_to_ledger_mappings_liquidity</c>
/// reported "Passed" against schemas holding zero rows.
/// </remarks>
public sealed class LedgerIntegrityValidator : IReadinessValidator
{
    private readonly IReadinessFactProbe _probe;
    private readonly ILogger<LedgerIntegrityValidator> _logger;

    public ReadinessDomain Domain => ReadinessDomain.LedgerIntegrity;
    public int Order => 11;

    /// <summary>
    /// Authoritative relation backing each ledger scope. A scope absent from this map has no
    /// evidenced relation and is reported as not evaluated — never as passing.
    /// </summary>
    private static readonly IReadOnlyDictionary<string, (string Schema, string Table)> ScopeRelations =
        new Dictionary<string, (string, string)>(StringComparer.Ordinal)
        {
            ["treasury"] = ("public", "TreasuryTransfers"),
            ["vault"] = ("public", "Vaults"),
            ["settlement"] = ("settlement", "payment"),
            ["reconciliation"] = ("settlement", "settlement_confirmation"),
        };

    private static readonly string[] LedgerScopes =
    {
        "treasury", "vault", "settlement", "correspondent", "suspense", "liquidity", "reconciliation"
    };

    /// <summary>Checks a population probe cannot answer; they need their own probes.</summary>
    private static readonly string[] UnprobedChecks =
    {
        "naming_conventions_normalized",
        "ledger_ownership_assigned",
        "no_duplicate_logical_ledgers",
        "no_orphan_ledgers",
        "debit_credit_rules_configured",
        "recon_baselines_captured",
        "vault_to_ledger_mappings",
        "corridor_to_ledger_mappings",
        "no_null_ownership",
        "no_broken_fk",
        "no_failed_migrations",
    };

    public LedgerIntegrityValidator(IReadinessFactProbe probe, ILogger<LedgerIntegrityValidator> logger)
    {
        _probe = probe;
        _logger = logger;
    }

    public async Task<DomainValidationResult> ValidateAsync(
        Guid tenantId, Guid runId, CancellationToken ct = default)
    {
        _logger.LogInformation("Executing ledger integrity readiness checks. RunId={RunId}", runId);

        var checks = new List<CheckResult>();

        foreach (var scope in LedgerScopes)
        {
            var entity = $"Ledger/{scope}";

            if (!ScopeRelations.TryGetValue(scope, out var relation))
            {
                checks.Add(DataBackedCheck.NotYetImplemented(
                    $"ledger_schema_exists_{scope}", entity,
                    $"No authoritative relation is mapped for {scope}", true));
                checks.Add(DataBackedCheck.NotYetImplemented(
                    $"account_to_ledger_mappings_{scope}", entity,
                    $"Account-to-ledger mappings for {scope}", true));
                checks.Add(DataBackedCheck.NotYetImplemented(
                    $"ledger_state_consistent_{scope}", entity,
                    $"Ledger state consistency for {scope}", true));
            }
            else
            {
                // Structural: the relation must exist, but may legitimately be empty.
                checks.Add(await DataBackedCheck.RequirePopulatedAsync(
                    _probe, $"ledger_schema_exists_{scope}", relation.Schema, relation.Table,
                    $"Ledger relation present for {scope}", isGenesisBlocker: true,
                    minimumRows: 0, ct: ct).ConfigureAwait(false));

                // Data: these assert the ledger actually holds records.
                checks.Add(await DataBackedCheck.RequirePopulatedAsync(
                    _probe, $"account_to_ledger_mappings_{scope}", relation.Schema, relation.Table,
                    $"Account-to-ledger mappings for {scope}", isGenesisBlocker: true,
                    minimumRows: 1, ct: ct).ConfigureAwait(false));

                checks.Add(await DataBackedCheck.RequirePopulatedAsync(
                    _probe, $"ledger_state_consistent_{scope}", relation.Schema, relation.Table,
                    $"Ledger state consistency for {scope}", isGenesisBlocker: true,
                    minimumRows: 1, ct: ct).ConfigureAwait(false));
            }

            foreach (var check in UnprobedChecks)
            {
                checks.Add(DataBackedCheck.NotYetImplemented(
                    $"{check}_{scope}", entity, $"{check} for {scope}", isGenesisBlocker: false));
            }
        }

        var (classification, score) = ReadinessClassifier.Classify(checks);
        _logger.LogInformation(
            "Ledger integrity readiness: {Classification}, Score={Score}, Passed={Passed}, Failed={Failed}, Skipped={Skipped}",
            classification, score,
            checks.Count(c => c.Status == CheckStatus.Passed),
            checks.Count(c => c.Status == CheckStatus.Failed),
            checks.Count(c => c.Status == CheckStatus.Skipped));

        return new DomainValidationResult(Domain, classification, checks, score);
    }
}

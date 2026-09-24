using System.Text.Json;
using KoreNet.PreGenesisReadiness.Core.Enums;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.PreGenesisReadiness.Application.Validators;

/// <summary>
/// Section 21 — Global Topology Readiness / Go-Live Control.
/// Governance checks verify ACTUAL service state via IGovernanceStatusProvider and already fail
/// closed. The topology checks used to be hardcoded passes and now count the register each one
/// names.
/// </summary>
public sealed class GoLiveControlValidator : IReadinessValidator
{
    private readonly ILogger<GoLiveControlValidator> _logger;
    private readonly IGovernanceStatusProvider? _governanceProvider;
    private readonly IReadinessFactProbe? _probe;

    public ReadinessDomain Domain => ReadinessDomain.GoLiveControl;
    public int Order => 22;

    /// <summary>Each topology check and the register that has to be populated for it to hold.</summary>
    private static readonly (string Check, string Entity, string Schema, string Table)[] TopologyChecks =
    {
        ("stanlib_in_institution_topology", "Topology/Institution", "genesis_finalization", "institution_records"),
        ("accounts_in_account_topology", "Topology/Account", "genesis_finalization", "account_records"),
        ("treasury_topology_registered", "Topology/Treasury", "genesis_finalization", "treasury_profiles"),
        ("vault_topology_registered", "Topology/Vault", "genesis_finalization", "vault_records"),
        ("corridor_graph_registered", "Topology/Corridor", "genesis_finalization", "corridor_records"),
        ("correspondent_graph_registered", "Topology/Correspondent", "public", "correspondent_relationships"),
        ("ledger_graph_registered", "Topology/Ledger", "genesis_ledger", "ledger_merge_jobs"),
        ("routing_map_generated", "Topology/RoutingMap", "genesis_finalization", "liquidity_routes"),
    };

    /// <summary>
    /// A reference column that must resolve. All three are NULL on every account, which is what
    /// a broken reference looks like when nothing checks for one.
    /// </summary>
    private static readonly string[] AccountReferenceColumns =
    {
        "treasury_profile_id", "vault_id", "corridor_id",
    };

    private static readonly (string Check, string Entity, bool IsGenesisBlocker)[] UnprobedChecks =
    {
        ("no_unowned_nodes", "Topology/Ownership", true),
        ("cutover_plan_defined", "GoLive/CutoverPlan", true),
        ("rollback_procedure_documented", "GoLive/Rollback", true),
    };

    public GoLiveControlValidator(
        ILogger<GoLiveControlValidator> logger,
        IGovernanceStatusProvider? governanceProvider = null,
        IReadinessFactProbe? probe = null)
    {
        _logger = logger;
        _governanceProvider = governanceProvider;
        _probe = probe;
    }

    public async Task<DomainValidationResult> ValidateAsync(Guid tenantId, Guid runId, CancellationToken ct = default)
    {
        _logger.LogInformation("Executing go-live control / global topology readiness checks. RunId={RunId}", runId);

        var checks = new List<CheckResult>();

        if (_probe is null)
        {
            foreach (var (check, entity, _, _) in TopologyChecks)
            {
                checks.Add(FailClosed(check, entity, check));
            }
            checks.Add(FailClosed("no_broken_references", "Topology/References", "no_broken_references"));
        }
        else
        {
            await EvaluateTopologyAsync(checks, ct).ConfigureAwait(false);
        }

        foreach (var (check, entity, blocker) in UnprobedChecks)
        {
            checks.Add(DataBackedCheck.NotYetImplemented(check, entity, check, blocker));
        }

        // Governance system checks — verified against actual service state
        var governanceChecks = await VerifyGovernanceSystemsAsync(ct);
        checks.AddRange(governanceChecks);

        var (classification, score) = ReadinessClassifier.Classify(checks);
        _logger.LogInformation("Go-live control readiness: {Classification}, Score={Score}", classification, score);

        return new DomainValidationResult(Domain, classification, checks, score);
    }

    private async Task EvaluateTopologyAsync(List<CheckResult> checks, CancellationToken ct)
    {
        foreach (var (check, entity, schema, table) in TopologyChecks)
        {
            try
            {
                var fact = await _probe!.InspectTableAsync(schema, table, ct).ConfigureAwait(false);

                checks.Add(fact.Exists && fact.RowCount > 0
                    ? new CheckResult(check, entity,
                        CheckStatus.Passed, $"{fact.QualifiedName} holds {fact.RowCount} rows", true,
                        Evidence(new { relation = fact.QualifiedName, rowCount = fact.RowCount, method = "count(*)" }))
                    : new CheckResult(check, entity,
                        CheckStatus.Failed,
                        fact.Exists
                            ? $"{fact.QualifiedName} is empty, so the topology it registers does not exist"
                            : $"{schema}.{table} does not exist",
                        true,
                        Evidence(new { relation = $"{schema}.{table}", exists = fact.Exists, rowCount = fact.RowCount, method = "count(*)" })));
            }
            catch (Exception ex) when (ex is not OperationCanceledException)
            {
                checks.Add(Errored(check, entity, check, ex));
            }
        }

        checks.Add(await BrokenReferencesAsync(ct).ConfigureAwait(false));
    }

    private async Task<CheckResult> BrokenReferencesAsync(CancellationToken ct)
    {
        const string checkName = "no_broken_references";
        const string entity = "Topology/References";
        const string schema = "genesis_finalization";
        const string table = "account_records";

        try
        {
            var accounts = await _probe!.InspectTableAsync(schema, table, ct).ConfigureAwait(false);
            if (!accounts.Exists || accounts.RowCount == 0)
            {
                return new CheckResult(checkName, entity,
                    CheckStatus.Failed, $"{schema}.{table} holds no account to carry a reference", true,
                    Evidence(new { relation = $"{schema}.{table}", exists = accounts.Exists, rowCount = accounts.RowCount }));
            }

            var unresolved = new Dictionary<string, long>(StringComparer.Ordinal);
            foreach (var column in AccountReferenceColumns)
            {
                unresolved[column] = await _probe!
                    .CountWhereAsync(schema, table, column, ColumnCondition.Null, ct).ConfigureAwait(false);
            }

            var broken = unresolved.Values.Sum();

            return broken == 0
                ? new CheckResult(checkName, entity,
                    CheckStatus.Passed, $"All {accounts.RowCount} accounts resolve every reference", true,
                    Evidence(new { relation = accounts.QualifiedName, total = accounts.RowCount, unresolved, method = "count(*)" }))
                : new CheckResult(checkName, entity,
                    CheckStatus.Failed,
                    $"{broken} unresolved references across {accounts.RowCount} accounts: "
                    + string.Join(", ", unresolved.Select(kv => $"{kv.Key}={kv.Value}")), true,
                    Evidence(new { relation = accounts.QualifiedName, total = accounts.RowCount, unresolved, broken, method = "count(*)" }));
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            return Errored(checkName, entity, checkName, ex);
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

    /// <summary>
    /// Verifies actual armed/autonomous state of all governance systems.
    /// FAILS CLOSED: if the provider is not registered or any check throws,
    /// the governance checks report Failed (genesis blocker).
    /// </summary>
    private async Task<List<CheckResult>> VerifyGovernanceSystemsAsync(CancellationToken ct)
    {
        var results = new List<CheckResult>();

        if (_governanceProvider == null)
        {
            _logger.LogError("FAIL_CLOSED: IGovernanceStatusProvider not registered — all governance checks FAILED");
            results.Add(new CheckResult("sentinel_armed", "GoLive/Sentinel",
                CheckStatus.Failed, "FAIL_CLOSED: IGovernanceStatusProvider not registered — cannot verify Sentinel state", true));
            results.Add(new CheckResult("gbcc_armed", "GoLive/GBCC",
                CheckStatus.Failed, "FAIL_CLOSED: IGovernanceStatusProvider not registered — cannot verify GBCC state", true));
            results.Add(new CheckResult("kors_armed", "GoLive/KORS",
                CheckStatus.Failed, "FAIL_CLOSED: IGovernanceStatusProvider not registered — cannot verify KORS state", true));
            results.Add(new CheckResult("global_autonomy_state_ready", "GoLive/Autonomy",
                CheckStatus.Failed, "FAIL_CLOSED: IGovernanceStatusProvider not registered — cannot verify GlobalAutonomyState", true));
            results.Add(new CheckResult("genesis_sealed", "GoLive/Genesis",
                CheckStatus.Failed, "FAIL_CLOSED: IGovernanceStatusProvider not registered — cannot verify Genesis sealed state", true));
            return results;
        }

        // Sentinel verification
        try
        {
            var sentinel = await _governanceProvider.GetSentinelStateAsync(ct);
            if (sentinel.IsArmed && sentinel.IsAutonomous)
            {
                results.Add(new CheckResult("sentinel_armed", "GoLive/Sentinel",
                    CheckStatus.Passed, $"Sentinel armed and autonomous: Mode={sentinel.Mode}", true,
                    System.Text.Json.JsonSerializer.Serialize(sentinel)));
                _logger.LogInformation("Sentinel governance check PASSED: Mode={Mode}, Armed={Armed}, Autonomous={Autonomous}",
                    sentinel.Mode, sentinel.IsArmed, sentinel.IsAutonomous);
            }
            else
            {
                results.Add(new CheckResult("sentinel_armed", "GoLive/Sentinel",
                    CheckStatus.Failed,
                    $"Sentinel NOT armed/autonomous: Mode={sentinel.Mode}, Armed={sentinel.IsArmed}, Autonomous={sentinel.IsAutonomous}. {sentinel.Detail}",
                    true, System.Text.Json.JsonSerializer.Serialize(sentinel)));
                _logger.LogError("Sentinel governance check FAILED: Mode={Mode}, Armed={Armed}, Autonomous={Autonomous}",
                    sentinel.Mode, sentinel.IsArmed, sentinel.IsAutonomous);
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "FAIL_CLOSED: Sentinel governance check threw exception");
            results.Add(new CheckResult("sentinel_armed", "GoLive/Sentinel",
                CheckStatus.Failed, $"FAIL_CLOSED: Sentinel verification failed: {ex.Message}", true));
        }

        // GBCC verification
        try
        {
            var gbcc = await _governanceProvider.GetGbccStateAsync(ct);
            if (gbcc.IsArmed && gbcc.IsAutonomous)
            {
                results.Add(new CheckResult("gbcc_armed", "GoLive/GBCC",
                    CheckStatus.Passed, $"GBCC armed and autonomous: Mode={gbcc.Mode}", true,
                    System.Text.Json.JsonSerializer.Serialize(gbcc)));
                _logger.LogInformation("GBCC governance check PASSED: Mode={Mode}, Armed={Armed}, Autonomous={Autonomous}",
                    gbcc.Mode, gbcc.IsArmed, gbcc.IsAutonomous);
            }
            else
            {
                results.Add(new CheckResult("gbcc_armed", "GoLive/GBCC",
                    CheckStatus.Failed,
                    $"GBCC NOT armed/autonomous: Mode={gbcc.Mode}, Armed={gbcc.IsArmed}, Autonomous={gbcc.IsAutonomous}. {gbcc.Detail}",
                    true, System.Text.Json.JsonSerializer.Serialize(gbcc)));
                _logger.LogError("GBCC governance check FAILED: Mode={Mode}, Armed={Armed}, Autonomous={Autonomous}",
                    gbcc.Mode, gbcc.IsArmed, gbcc.IsAutonomous);
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "FAIL_CLOSED: GBCC governance check threw exception");
            results.Add(new CheckResult("gbcc_armed", "GoLive/GBCC",
                CheckStatus.Failed, $"FAIL_CLOSED: GBCC verification failed: {ex.Message}", true));
        }

        // KORS verification
        try
        {
            var kors = await _governanceProvider.GetKorsStateAsync(ct);
            if (kors.IsArmed && kors.IsAutonomous)
            {
                results.Add(new CheckResult("kors_armed", "GoLive/KORS",
                    CheckStatus.Passed, $"KORS armed and autonomous: Mode={kors.Mode}", true,
                    System.Text.Json.JsonSerializer.Serialize(kors)));
                _logger.LogInformation("KORS governance check PASSED: Mode={Mode}, Armed={Armed}, Autonomous={Autonomous}",
                    kors.Mode, kors.IsArmed, kors.IsAutonomous);
            }
            else
            {
                results.Add(new CheckResult("kors_armed", "GoLive/KORS",
                    CheckStatus.Failed,
                    $"KORS NOT armed/autonomous: Mode={kors.Mode}, Armed={kors.IsArmed}, Autonomous={kors.IsAutonomous}. {kors.Detail}",
                    true, System.Text.Json.JsonSerializer.Serialize(kors)));
                _logger.LogError("KORS governance check FAILED: Mode={Mode}, Armed={Armed}, Autonomous={Autonomous}",
                    kors.Mode, kors.IsArmed, kors.IsAutonomous);
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "FAIL_CLOSED: KORS governance check threw exception");
            results.Add(new CheckResult("kors_armed", "GoLive/KORS",
                CheckStatus.Failed, $"FAIL_CLOSED: KORS verification failed: {ex.Message}", true));
        }

        // GlobalAutonomyState — derived from all three governance systems
        try
        {
            var autonomy = await _governanceProvider.GetGlobalAutonomyStateAsync(ct);
            if (autonomy.IsActive)
            {
                results.Add(new CheckResult("global_autonomy_state_ready", "GoLive/Autonomy",
                    CheckStatus.Passed, "GlobalAutonomyState: ACTIVE — all governance systems armed and autonomous", true,
                    System.Text.Json.JsonSerializer.Serialize(autonomy)));
                _logger.LogInformation("GlobalAutonomyState: ACTIVE");
            }
            else
            {
                results.Add(new CheckResult("global_autonomy_state_ready", "GoLive/Autonomy",
                    CheckStatus.Failed, $"GlobalAutonomyState: NOT ACTIVE — {autonomy.Detail}", true,
                    System.Text.Json.JsonSerializer.Serialize(autonomy)));
                _logger.LogError("GlobalAutonomyState: NOT ACTIVE — {Detail}", autonomy.Detail);
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "FAIL_CLOSED: GlobalAutonomyState check threw exception");
            results.Add(new CheckResult("global_autonomy_state_ready", "GoLive/Autonomy",
                CheckStatus.Failed, $"FAIL_CLOSED: GlobalAutonomyState verification failed: {ex.Message}", true));
        }

        // Genesis SEALED verification — epoch must be in terminal SEALED state
        try
        {
            var genesis = await _governanceProvider.GetGenesisSealedStateAsync(ct);
            if (genesis.IsSealed)
            {
                results.Add(new CheckResult("genesis_sealed", "GoLive/Genesis",
                    CheckStatus.Passed,
                    $"Genesis SEALED: Epoch={genesis.EpochId}, SealHash={genesis.SealHash}, SealedAt={genesis.SealedAtUtc:O}", true,
                    System.Text.Json.JsonSerializer.Serialize(genesis)));
                _logger.LogInformation("Genesis sealed check PASSED: Epoch={EpochId}, SealHash={SealHash}",
                    genesis.EpochId, genesis.SealHash);
            }
            else
            {
                results.Add(new CheckResult("genesis_sealed", "GoLive/Genesis",
                    CheckStatus.Failed,
                    $"Genesis NOT SEALED — {genesis.Detail}", true,
                    System.Text.Json.JsonSerializer.Serialize(genesis)));
                _logger.LogError("Genesis sealed check FAILED: {Detail}", genesis.Detail);
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "FAIL_CLOSED: Genesis sealed check threw exception");
            results.Add(new CheckResult("genesis_sealed", "GoLive/Genesis",
                CheckStatus.Failed, $"FAIL_CLOSED: Genesis sealed verification failed: {ex.Message}", true));
        }

        return results;
    }

    private static (ReadinessClassification, decimal) CalculateClassification(List<CheckResult> checks)
    {
        var total = checks.Count;
        var passed = checks.Count(c => c.Status == CheckStatus.Passed);
        var blockersFailed = checks.Count(c => c.Status == CheckStatus.Failed && c.IsGenesisBlocker);
        var score = total > 0 ? (decimal)passed / total * 100 : 0;

        if (blockersFailed > 0) return (ReadinessClassification.NotReady, score);
        var failed = checks.Count(c => c.Status == CheckStatus.Failed);
        if (failed > 0) return (ReadinessClassification.ReadyWithMajorExceptions, score);
        var warnings = checks.Count(c => c.Status == CheckStatus.Warning);
        if (warnings > 0) return (ReadinessClassification.ReadyWithControlledExceptions, score);
        return (ReadinessClassification.ReadyForGenesis, score);
    }
}

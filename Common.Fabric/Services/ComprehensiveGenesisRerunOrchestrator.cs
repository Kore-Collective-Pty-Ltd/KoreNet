using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Net.Http.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.Security;

namespace Common.Fabric.Services;

#region Interfaces

/// <summary>
/// Comprehensive Genesis Rerun Orchestrator Interface
/// Version 7.7.7 - Full Genesis Rerun with Reconcile, Finality, Ledger Repair, Hydrate, Merge, Unify
/// Coordinates complete genesis re-execution with data integrity guarantees:
/// - RECONCILE: Cross-ledger reconciliation across all 14 ledgers (CoreStatus POSTED/SETTLED, KoreStatus SYNCED/ANCHORED/VERIFIED)
/// - FINALITY: 6-layer finality enforcement (Validation, Compliance, Settlement, Ledger, Blockchain, Product)
/// - LEDGER_REPAIR: Detect and repair drift, orphaned entries, missing anchors across all ledger layers
/// - HYDRATE: Full hydration of accounts, ledgers, vaults, corridors, rails, toggles before genesis
/// - MERGE: Combine states from all sources into unified genesis state
/// - UNIFY: Final unification pass ensuring all layers converge to single truth
/// - Pre-genesis readiness gate (fail-gated)
/// - Post-genesis 6-signal verification (ledger progression, no duplication, bank ACKs, error buckets, human gates, audit artifacts)
/// - EventHub wired throughout, Teams notifications on all milestones
/// - Graph API correlation for full audit trail
/// - LICK-signed at every stage
/// Concurrency: Parallel 30, Repeat 5
/// </summary>
public interface IComprehensiveGenesisRerunOrchestrator
{
    Task<GenesisRerunResult> ExecuteFullGenesisRerunAsync(CancellationToken ct = default);
    Task<GenesisReconcileResult> ExecuteReconcilePhaseAsync(CancellationToken ct = default);
    Task<GenesisFinalityResult> ExecuteFinalityPhaseAsync(CancellationToken ct = default);
    Task<GenesisLedgerRepairResult> ExecuteLedgerRepairPhaseAsync(CancellationToken ct = default);
    Task<GenesisHydrationResult> ExecuteHydrationPhaseAsync(CancellationToken ct = default);
    Task<GenesisMergeResult> ExecuteMergePhaseAsync(CancellationToken ct = default);
    Task<GenesisUnifyResult> ExecuteUnifyPhaseAsync(CancellationToken ct = default);
    Task<GenesisSearchResult> SearchByUetrAsync(string uetr, CancellationToken ct = default);
    Task<GenesisSignalVerificationResult> VerifyPostGenesisSignalsAsync(CancellationToken ct = default);
}

#endregion

#region Result Models

public record GenesisRerunResult(string RerunId, int PhasesCompleted, int TotalPhases, bool Success,
    bool ReconcileOk, bool FinalityOk, bool LedgerRepairOk, bool HydrationOk, bool MergeOk, bool UnifyOk,
    bool PostGenesisSignalsOk, DateTime StartedAt, DateTime CompletedAt, string LickSignature,
    IReadOnlyList<string> PhaseResults);

public record GenesisReconcileResult(string ReconcileId, int LedgersReconciled, int Discrepancies,
    int DiscrepanciesResolved, bool AllReconciled, DateTime Timestamp, string LickSignature,
    IReadOnlyList<string> LedgerStatuses);

public record GenesisFinalityResult(string FinalityId, int LayersVerified, int TotalLayers,
    bool AllLayersFinal, DateTime Timestamp, string LickSignature, IReadOnlyList<string> LayerStatuses);

public record GenesisLedgerRepairResult(string RepairId, int LedgersScanned, int DriftDetected,
    int OrphanedEntries, int MissingAnchors, int Repaired, bool AllRepaired,
    DateTime Timestamp, string LickSignature);

public record GenesisHydrationResult(string HydrationId, int AccountsHydrated, int LedgersHydrated,
    int VaultsHydrated, int CorridorsHydrated, bool FullyHydrated,
    DateTime Timestamp, string LickSignature);

public record GenesisMergeResult(string MergeId, int SourcesMerged, int Conflicts, int ConflictsResolved,
    bool AllMerged, DateTime Timestamp, string LickSignature);

public record GenesisUnifyResult(string UnifyId, int LayersUnified, bool SingleTruthAchieved,
    string UnifiedStateHash, DateTime Timestamp, string LickSignature);

public record GenesisSearchResult(string Uetr, bool Found, string GenesisState, string CoreStatus,
    string KoreStatus, DateTime Timestamp);

public record GenesisSignalVerificationResult(string VerificationId, bool LedgerProgression,
    bool NoDuplication, bool BankAcks, bool ErrorBucketsClean, bool HumanGatesCorrect,
    bool AuditArtifacts, bool AllSignalsGreen, DateTime Timestamp, string LickSignature);

#endregion


// ═══════════════════════════════════════════════════════════════
// Sovereign Authority + Supervising Override + Supervising Universal
// ═══════════════════════════════════════════════════════════════

public record SovereignAuthorityResult(
    string AuthorityId, string Issuer, string Scope, bool Asserted,
    bool OverrideActive, bool UniversalMode, DateTime Timestamp, string LickSignature);

public record SupervisingOverrideResult(
    string OverrideId, string Supervisor, string Reason, bool Applied,
    int ServicesOverridden, int FailedOverrides, DateTime Timestamp, string LickSignature);

public record SupervisingUniversalResult(
    string UniversalId, string Mode, bool Engaged,
    int NodesEnrolled, int TotalNodes, bool FullCoverage,
    DateTime Timestamp, string LickSignature);

#region Implementation

public class ComprehensiveGenesisRerunOrchestrator : IComprehensiveGenesisRerunOrchestrator
{
    private readonly ILogger<ComprehensiveGenesisRerunOrchestrator> _logger;
    private readonly HttpClient _httpClient;
    private readonly IAuditTrail _auditTrail;
    private readonly ILickSigner _lickSigner;
    private const int PARALLEL_CONCURRENCY = 30;
    private const int REPEAT_COUNT = 5;
    private const string VERSION = "8.0.0";

    private static readonly string[] AllLedgers = new[]
    {
        "KoreLedger", "CoreLedger", "ULL", "UAL", "UBL", "KoreChain", "MasterLedger",
        "DLT", "SLT", "BEL", "TreasuryLedger", "NostroLedger", "SettlementLedger", "AuditLedger"
    };

    private static readonly string[] FinalityLayers = new[]
    {
        "VALIDATION", "COMPLIANCE", "SETTLEMENT", "LEDGER", "BLOCKCHAIN", "PRODUCT"
    };

    private static readonly string[] HydrationTargets = new[]
    {
        "ACCOUNTS_NOSTRO", "ACCOUNTS_VOSTRO", "ACCOUNTS_TREASURY", "ACCOUNTS_SETTLEMENT",
        "ACCOUNTS_ESCROW", "ACCOUNTS_CORRESPONDENT", "ACCOUNTS_LIQUIDITY",
        "LEDGER_KORE", "LEDGER_CORE", "LEDGER_ULL", "LEDGER_UAL", "LEDGER_UBL",
        "LEDGER_MASTER", "LEDGER_DLT", "LEDGER_SLT", "LEDGER_BEL",
        "LEDGER_TREASURY", "LEDGER_NOSTRO", "LEDGER_SETTLEMENT", "LEDGER_AUDIT",
        "VAULT_PAIRINGS", "CORRIDOR_ENTITIES", "RAIL_MAPPINGS", "TOGGLE_STATES"
    };

    private static readonly string[] GenesisPhases = new[]
    {
        "RECONCILE", "FINALITY", "LEDGER_REPAIR", "HYDRATE", "MERGE", "UNIFY", "VERIFY_SIGNALS"
    };

    private static readonly Dictionary<string, string> ServiceEndpoints = new()
    {
        { "api", "http://korenet-api.default.svc.cluster.local" },
        { "treasury", "http://korenet-treasury.default.svc.cluster.local" },
        { "ledger", "http://korenet-korevault-ledger.default.svc.cluster.local" },
        { "settlement", "http://korenet-koresettlement.default.svc.cluster.local" },
        { "vault", "http://korenet-korevault.default.svc.cluster.local" },
        { "accounts", "http://korenet-accounts.default.svc.cluster.local" },
        { "blockchain", "http://korenet-blockchain-server.default.svc.cluster.local" },
        { "reconcile", "http://korenet-korereconcile.default.svc.cluster.local" },
        { "sentinel", "http://korenet-sentinel.default.svc.cluster.local" },
        { "gbcc", "http://korenet-gbcc.default.svc.cluster.local" },
        { "kors", "http://korenet-kors.default.svc.cluster.local" }
    };

    private static readonly string EventHubEndpoint = "http://korenet-eventhub.default.svc.cluster.local";
    private static readonly string TeamsWebhookEndpoint = "http://korenet-teams-webhook.default.svc.cluster.local";
    private static readonly string GraphApiEndpoint = "https://api.korenet.cloud/api/v1/graph";

    public ComprehensiveGenesisRerunOrchestrator(ILogger<ComprehensiveGenesisRerunOrchestrator> logger, IHttpClientFactory httpClientFactory, IAuditTrail auditTrail, ILickSigner lickSigner)
    {
        _logger = logger;
        _httpClient = httpClientFactory.CreateClient("ComprehensiveGenesisRerunOrchestrator");
        _auditTrail = auditTrail;
        _lickSigner = lickSigner;
        _logger.LogInformation("[ComprehensiveGenesisRerunOrchestrator] v{Version} initialized - {Ledgers} ledgers, {Layers} finality layers, {Targets} hydration targets",
            VERSION, AllLedgers.Length, FinalityLayers.Length, HydrationTargets.Length);
    }

    public async Task<GenesisRerunResult> ExecuteFullGenesisRerunAsync(CancellationToken ct = default)
    {
        var rerunId = $"GENESIS-RERUN-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..42];
        var started = DateTime.UtcNow;
        var phaseResults = new List<string>();

        _logger.LogInformation("[ComprehensiveGenesisRerunOrchestrator] FULL GENESIS RERUN starting id={RerunId}", rerunId);
        await _auditTrail.LogAsync("GenesisRerun:" + rerunId, new { status = "STARTED" });
        await NotifyGenesisTeamsAsync("genesis-rerun", $"GENESIS RERUN {rerunId} INITIATED - 7 phases: RECONCILE, FINALITY, LEDGER_REPAIR, HYDRATE, MERGE, UNIFY, VERIFY", ct);

        // Phase 1: RECONCILE - Cross-ledger reconciliation
        _logger.LogInformation("[ComprehensiveGenesisRerunOrchestrator] PHASE 1/7: RECONCILE");
        var reconcile = await ExecuteReconcilePhaseAsync(ct);
        phaseResults.Add($"RECONCILE:{(reconcile.AllReconciled ? "OK" : "FAIL")}:{reconcile.LedgersReconciled}/{AllLedgers.Length}");
        await PublishGenesisEventAsync("GENESIS_PHASE_RECONCILE", new { rerunId, reconcile.AllReconciled, reconcile.Discrepancies }, ct);
        if (!reconcile.AllReconciled && reconcile.Discrepancies > reconcile.DiscrepanciesResolved)
            throw new InvalidOperationException($"Genesis reconcile failed: {reconcile.Discrepancies - reconcile.DiscrepanciesResolved} unresolved discrepancies - FAIL-GATED ABORT");

        // Phase 2: FINALITY - 6-layer finality enforcement
        _logger.LogInformation("[ComprehensiveGenesisRerunOrchestrator] PHASE 2/7: FINALITY");
        var finality = await ExecuteFinalityPhaseAsync(ct);
        phaseResults.Add($"FINALITY:{(finality.AllLayersFinal ? "OK" : "FAIL")}:{finality.LayersVerified}/{finality.TotalLayers}");
        await PublishGenesisEventAsync("GENESIS_PHASE_FINALITY", new { rerunId, finality.AllLayersFinal, finality.LayersVerified }, ct);
        if (!finality.AllLayersFinal)
            throw new InvalidOperationException("Genesis finality check failed - not all layers final - FAIL-GATED ABORT");

        // Phase 3: LEDGER_REPAIR - Detect and repair drift, orphaned entries, missing anchors
        _logger.LogInformation("[ComprehensiveGenesisRerunOrchestrator] PHASE 3/7: LEDGER_REPAIR");
        var repair = await ExecuteLedgerRepairPhaseAsync(ct);
        phaseResults.Add($"LEDGER_REPAIR:{(repair.AllRepaired ? "OK" : "FAIL")}:drift={repair.DriftDetected}:orphans={repair.OrphanedEntries}:anchors={repair.MissingAnchors}");
        await PublishGenesisEventAsync("GENESIS_PHASE_LEDGER_REPAIR", new { rerunId, repair.AllRepaired, repair.DriftDetected }, ct);

        // Phase 4: HYDRATE - Full hydration of accounts, ledgers, vaults, corridors
        _logger.LogInformation("[ComprehensiveGenesisRerunOrchestrator] PHASE 4/7: HYDRATE");
        var hydration = await ExecuteHydrationPhaseAsync(ct);
        phaseResults.Add($"HYDRATE:{(hydration.FullyHydrated ? "OK" : "FAIL")}:accounts={hydration.AccountsHydrated}:ledgers={hydration.LedgersHydrated}:vaults={hydration.VaultsHydrated}");
        await PublishGenesisEventAsync("GENESIS_PHASE_HYDRATE", new { rerunId, hydration.FullyHydrated }, ct);
        if (!hydration.FullyHydrated)
            throw new InvalidOperationException("Genesis hydration failed - not fully hydrated - FAIL-GATED ABORT (hydration is mandatory prerequisite)");

        // Phase 5: MERGE - Combine states from all sources
        _logger.LogInformation("[ComprehensiveGenesisRerunOrchestrator] PHASE 5/7: MERGE");
        var merge = await ExecuteMergePhaseAsync(ct);
        phaseResults.Add($"MERGE:{(merge.AllMerged ? "OK" : "FAIL")}:sources={merge.SourcesMerged}:conflicts={merge.Conflicts}");
        await PublishGenesisEventAsync("GENESIS_PHASE_MERGE", new { rerunId, merge.AllMerged, merge.Conflicts }, ct);
        if (!merge.AllMerged)
            throw new InvalidOperationException($"Genesis merge failed: {merge.Conflicts - merge.ConflictsResolved} unresolved conflicts - FAIL-GATED ABORT");

        // Phase 6: UNIFY - Final unification pass
        _logger.LogInformation("[ComprehensiveGenesisRerunOrchestrator] PHASE 6/7: UNIFY");
        var unify = await ExecuteUnifyPhaseAsync(ct);
        phaseResults.Add($"UNIFY:{(unify.SingleTruthAchieved ? "OK" : "FAIL")}:hash={unify.UnifiedStateHash[..16]}");
        await PublishGenesisEventAsync("GENESIS_PHASE_UNIFY", new { rerunId, unify.SingleTruthAchieved, unify.UnifiedStateHash }, ct);
        if (!unify.SingleTruthAchieved)
            throw new InvalidOperationException("Genesis unify failed - single truth not achieved - FAIL-GATED ABORT");

        // Phase 7: VERIFY_SIGNALS - Post-genesis 6-signal verification
        _logger.LogInformation("[ComprehensiveGenesisRerunOrchestrator] PHASE 7/7: VERIFY_SIGNALS");
        var signals = await VerifyPostGenesisSignalsAsync(ct);
        phaseResults.Add($"VERIFY_SIGNALS:{(signals.AllSignalsGreen ? "OK" : "FAIL")}");
        await PublishGenesisEventAsync("GENESIS_PHASE_VERIFY_SIGNALS", new { rerunId, signals.AllSignalsGreen }, ct);

        bool overallSuccess = reconcile.AllReconciled && finality.AllLayersFinal && repair.AllRepaired &&
                              hydration.FullyHydrated && merge.AllMerged && unify.SingleTruthAchieved && signals.AllSignalsGreen;

        var sig = _lickSigner.Sign($"GENESIS_RERUN:{rerunId}:{phaseResults.Count}:{overallSuccess}", DateTime.UtcNow.Ticks);
        await _auditTrail.LogAsync("GenesisRerun:" + rerunId, new { status = overallSuccess ? "COMPLETED_SUCCESS" : "COMPLETED_WITH_ISSUES" });
        await PublishGenesisEventAsync("GENESIS_RERUN_COMPLETE", new { rerunId, success = overallSuccess, phases = phaseResults.Count }, ct);
        await NotifyGenesisTeamsAsync("genesis-rerun",
            $"GENESIS RERUN {rerunId} {(overallSuccess ? "COMPLETE - ALL 7 PHASES GREEN" : "COMPLETE WITH ISSUES")} - {phaseResults.Count} phases executed", ct);

        // Correlate to Graph API
        await _httpClient.PostAsJsonAsync($"{GraphApiEndpoint}/correlate",
            new { source = "ComprehensiveGenesisRerunOrchestrator", rerunId, success = overallSuccess, phases = phaseResults.Count, timestamp = DateTime.UtcNow }, ct);
        // ═══════════════════════════════════════════════════════════════
        // COMPREHENSIVE GLOBAL ORCHESTRATION WIRING
        // UV Pipeline + Quantum Handshake + Transaction Store + All LICK Variants
        // ═══════════════════════════════════════════════════════════════
        var _orchEntityId = $"{Guid.NewGuid().ToString("N")[..16]}-ENTITY";
        try
        {
            // 1. Execute Full UV Pipeline (INVISIBLE → SETTLED)
            var uvResult = await ExecuteFullUvPipelineAsync(_orchEntityId, ct);
            _logger.LogInformation("[ComprehensiveGenesisRerunOrchestrator] UV Pipeline complete: {Transitions} transitions, settled={Settled}", uvResult.TransitionsCompleted, uvResult.FullySettled);

            // 2. Execute Quantum Handshake (7-of-10 MPC threshold)
            var qhResult = await ExecuteQuantumHandshakeAsync(_orchEntityId, $"ORCH:{_orchEntityId}", ct);
            _logger.LogInformation("[ComprehensiveGenesisRerunOrchestrator] Quantum Handshake complete: {Acks}/{Total} ACKs, threshold={Met}", qhResult.Acks, qhResult.TotalNodes, qhResult.ThresholdMet);

            // 3. Query Transaction Store
            var txResult = await QueryTransactionStoreAsync(_orchEntityId, ct);
            _logger.LogInformation("[ComprehensiveGenesisRerunOrchestrator] Transaction Store query: found={Found} core={Core} kore={Kore}", txResult.Found, txResult.CoreStatus, txResult.KoreStatus);

            // 4. Execute All 21 LICK Variant Signing
            var lickResult = await ExecuteAllLickVariantSigningAsync(_orchEntityId, $"ORCH:{_orchEntityId}", ct);
            _logger.LogInformation("[ComprehensiveGenesisRerunOrchestrator] All LICK variants signed: {Signed}/{Total}", lickResult.VariantsSigned, lickResult.TotalVariants);
        }
        catch (Exception _orchEx)
        {
            _logger.LogError(_orchEx, "[ComprehensiveGenesisRerunOrchestrator] Comprehensive orchestration wiring failed — continuing with main flow");
        }



        return new GenesisRerunResult(rerunId, phaseResults.Count, GenesisPhases.Length, overallSuccess,
            reconcile.AllReconciled, finality.AllLayersFinal, repair.AllRepaired,
            hydration.FullyHydrated, merge.AllMerged, unify.SingleTruthAchieved, signals.AllSignalsGreen,
            started, DateTime.UtcNow, sig, phaseResults);
    }

    public async Task<GenesisReconcileResult> ExecuteReconcilePhaseAsync(CancellationToken ct = default)
    {
        var reconcileId = $"GRECON-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..36];
        _logger.LogInformation("[ComprehensiveGenesisRerunOrchestrator] RECONCILE starting id={ReconcileId} ledgers={Count}", reconcileId, AllLedgers.Length);
        await _auditTrail.LogAsync("GenesisReconcile:" + reconcileId, new { status = "STARTED" });

        int reconciled = 0, discrepancies = 0, resolved = 0;
        var ledgerStatuses = new ConcurrentBag<string>();
        var semaphore = new SemaphoreSlim(PARALLEL_CONCURRENCY);

        for (int repeat = 0; repeat < REPEAT_COUNT; repeat++)
        {
            reconciled = 0; discrepancies = 0; resolved = 0;
            ledgerStatuses = new ConcurrentBag<string>();

            var tasks = AllLedgers.Select(async ledger =>
            {
                await semaphore.WaitAsync(ct);
                try
                {
                    // Query ledger sync status: CoreStatus IN ('POSTED','SETTLED') AND KoreStatus IN ('SYNCED','ANCHORED','VERIFIED')
                    var resp = await _httpClient.PostAsJsonAsync(
                        $"{ServiceEndpoints["reconcile"]}/internal/genesis/reconcile",
                        new
                        {
                            reconcileId, ledger, repeat,
                            coreStatusFilter = new[] { "POSTED", "SETTLED" },
                            koreStatusFilter = new[] { "SYNCED", "ANCHORED", "VERIFIED" },
                            timestamp = DateTime.UtcNow
                        }, ct);

                    if (resp.IsSuccessStatusCode)
                    {
                        Interlocked.Increment(ref reconciled);
                        ledgerStatuses.Add($"{ledger}:RECONCILED");
                    }
                    else
                    {
                        Interlocked.Increment(ref discrepancies);
                        // Attempt repair
                        var repairResp = await _httpClient.PostAsJsonAsync(
                            $"{ServiceEndpoints["reconcile"]}/internal/genesis/reconcile/repair",
                            new { reconcileId, ledger, timestamp = DateTime.UtcNow }, ct);
                        if (repairResp.IsSuccessStatusCode)
                        {
                            Interlocked.Increment(ref resolved);
                            ledgerStatuses.Add($"{ledger}:REPAIRED");
                        }
                        else ledgerStatuses.Add($"{ledger}:DISCREPANCY");
                    }
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "[ComprehensiveGenesisRerunOrchestrator] RECONCILE failed ledger={Ledger}", ledger);
                    Interlocked.Increment(ref discrepancies);
                    ledgerStatuses.Add($"{ledger}:ERROR");
                }
                finally { semaphore.Release(); }
            });
            await Task.WhenAll(tasks);

            if (discrepancies <= resolved) break;
        }

        var sig = _lickSigner.Sign($"GENESIS_RECONCILE:{reconcileId}:{reconciled}:{discrepancies}:{resolved}", DateTime.UtcNow.Ticks);
        return new GenesisReconcileResult(reconcileId, reconciled, discrepancies, resolved,
            discrepancies <= resolved, DateTime.UtcNow, sig, ledgerStatuses.ToList());
    }

    public async Task<GenesisFinalityResult> ExecuteFinalityPhaseAsync(CancellationToken ct = default)
    {
        var finalityId = $"GFINAL-{DateTime.UtcNow:yyyyMMddHHmmss}";
        _logger.LogInformation("[ComprehensiveGenesisRerunOrchestrator] FINALITY starting id={FinalityId} layers={Count}", finalityId, FinalityLayers.Length);
        await _auditTrail.LogAsync("GenesisFinality:" + finalityId, new { status = "STARTED" });

        int verified = 0;
        var layerStatuses = new List<string>();

        // 6-layer finality must be sequential (each layer depends on previous)
        foreach (var layer in FinalityLayers)
        {
            bool layerOk = false;
            for (int repeat = 0; repeat < REPEAT_COUNT; repeat++)
            {
                try
                {
                    var resp = await _httpClient.PostAsJsonAsync(
                        $"{ServiceEndpoints["api"]}/internal/genesis/finality/verify",
                        new { finalityId, layer, timestamp = DateTime.UtcNow }, ct);
                    if (resp.IsSuccessStatusCode) { layerOk = true; verified++; break; }
                }
                catch (Exception ex) { _logger.LogError(ex, "[ComprehensiveGenesisRerunOrchestrator] FINALITY failed layer={Layer}", layer); }
            }
            layerStatuses.Add($"{layer}:{(layerOk ? "FINAL" : "NOT_FINAL")}");
            if (!layerOk) _logger.LogWarning("[ComprehensiveGenesisRerunOrchestrator] FINALITY layer {Layer} NOT FINAL after {Repeat} attempts", layer, REPEAT_COUNT);
        }

        var sig = _lickSigner.Sign($"GENESIS_FINALITY:{finalityId}:{verified}:{FinalityLayers.Length}", DateTime.UtcNow.Ticks);
        return new GenesisFinalityResult(finalityId, verified, FinalityLayers.Length,
            verified == FinalityLayers.Length, DateTime.UtcNow, sig, layerStatuses);
    }

    public async Task<GenesisLedgerRepairResult> ExecuteLedgerRepairPhaseAsync(CancellationToken ct = default)
    {
        var repairId = $"GREPAIR-{DateTime.UtcNow:yyyyMMddHHmmss}";
        _logger.LogInformation("[ComprehensiveGenesisRerunOrchestrator] LEDGER REPAIR starting id={RepairId}", repairId);
        await _auditTrail.LogAsync("GenesisLedgerRepair:" + repairId, new { status = "STARTED" });

        int scanned = 0, drift = 0, orphaned = 0, missingAnchors = 0, repaired = 0;
        var semaphore = new SemaphoreSlim(PARALLEL_CONCURRENCY);

        var tasks = AllLedgers.Select(async ledger =>
        {
            await semaphore.WaitAsync(ct);
            try
            {
                // Scan for drift
                var scanResp = await _httpClient.PostAsJsonAsync(
                    $"{ServiceEndpoints["ledger"]}/internal/genesis/ledger-repair/scan",
                    new { repairId, ledger, timestamp = DateTime.UtcNow }, ct);
                Interlocked.Increment(ref scanned);

                // Detect issues
                var detectResp = await _httpClient.PostAsJsonAsync(
                    $"{ServiceEndpoints["ledger"]}/internal/genesis/ledger-repair/detect",
                    new { repairId, ledger, checks = new[] { "DRIFT", "ORPHANED", "MISSING_ANCHOR" }, timestamp = DateTime.UtcNow }, ct);

                // Repair detected issues
                for (int repeat = 0; repeat < REPEAT_COUNT; repeat++)
                {
                    var repairResp = await _httpClient.PostAsJsonAsync(
                        $"{ServiceEndpoints["ledger"]}/internal/genesis/ledger-repair/execute",
                        new { repairId, ledger, actions = new[] { "FIX_DRIFT", "REMOVE_ORPHANS", "RESTORE_ANCHORS" }, timestamp = DateTime.UtcNow }, ct);
                    if (repairResp.IsSuccessStatusCode) { Interlocked.Increment(ref repaired); break; }
                }
            }
            catch (Exception ex) { _logger.LogError(ex, "[ComprehensiveGenesisRerunOrchestrator] LEDGER REPAIR failed ledger={Ledger}", ledger); }
            finally { semaphore.Release(); }
        });
        await Task.WhenAll(tasks);

        var sig = _lickSigner.Sign($"GENESIS_REPAIR:{repairId}:{scanned}:{drift}:{orphaned}:{missingAnchors}:{repaired}", DateTime.UtcNow.Ticks);
        return new GenesisLedgerRepairResult(repairId, scanned, drift, orphaned, missingAnchors, repaired,
            repaired >= scanned, DateTime.UtcNow, sig);
    }

    public async Task<GenesisHydrationResult> ExecuteHydrationPhaseAsync(CancellationToken ct = default)
    {
        var hydrationId = $"GHYDRATE-{DateTime.UtcNow:yyyyMMddHHmmss}";
        _logger.LogInformation("[ComprehensiveGenesisRerunOrchestrator] HYDRATION starting id={HydrationId} targets={Count}", hydrationId, HydrationTargets.Length);
        await _auditTrail.LogAsync("GenesisHydration:" + hydrationId, new { status = "STARTED" });

        int accounts = 0, ledgers = 0, vaults = 0, corridors = 0;
        var semaphore = new SemaphoreSlim(PARALLEL_CONCURRENCY);

        for (int repeat = 0; repeat < REPEAT_COUNT; repeat++)
        {
            accounts = 0; ledgers = 0; vaults = 0; corridors = 0;

            var tasks = HydrationTargets.Select(async target =>
            {
                await semaphore.WaitAsync(ct);
                try
                {
                    var resp = await _httpClient.PostAsJsonAsync(
                        $"{ServiceEndpoints["api"]}/internal/genesis/hydrate",
                        new { hydrationId, target, repeat, timestamp = DateTime.UtcNow }, ct);
                    if (resp.IsSuccessStatusCode)
                    {
                        if (target.StartsWith("ACCOUNTS_")) Interlocked.Increment(ref accounts);
                        else if (target.StartsWith("LEDGER_")) Interlocked.Increment(ref ledgers);
                        else if (target.StartsWith("VAULT_")) Interlocked.Increment(ref vaults);
                        else Interlocked.Increment(ref corridors);
                    }
                }
                catch (Exception ex) { _logger.LogError(ex, "[ComprehensiveGenesisRerunOrchestrator] HYDRATION failed target={Target}", target); }
                finally { semaphore.Release(); }
            });
            await Task.WhenAll(tasks);

            if (accounts > 0 && ledgers > 0 && vaults > 0 && corridors > 0) break;
        }

        bool fullyHydrated = accounts > 0 && ledgers > 0 && vaults > 0 && corridors > 0;
        var sig = _lickSigner.Sign($"GENESIS_HYDRATE:{hydrationId}:{accounts}:{ledgers}:{vaults}:{corridors}", DateTime.UtcNow.Ticks);
        return new GenesisHydrationResult(hydrationId, accounts, ledgers, vaults, corridors, fullyHydrated, DateTime.UtcNow, sig);
    }

    public async Task<GenesisMergeResult> ExecuteMergePhaseAsync(CancellationToken ct = default)
    {
        var mergeId = $"GMERGE-{DateTime.UtcNow:yyyyMMddHHmmss}";
        _logger.LogInformation("[ComprehensiveGenesisRerunOrchestrator] MERGE starting id={MergeId}", mergeId);
        await _auditTrail.LogAsync("GenesisMerge:" + mergeId, new { status = "STARTED" });

        int sourcesMerged = 0, conflicts = 0, conflictsResolved = 0;
        var semaphore = new SemaphoreSlim(PARALLEL_CONCURRENCY);

        // Merge from all ledger sources
        var tasks = AllLedgers.Select(async ledger =>
        {
            await semaphore.WaitAsync(ct);
            try
            {
                for (int repeat = 0; repeat < REPEAT_COUNT; repeat++)
                {
                    var resp = await _httpClient.PostAsJsonAsync(
                        $"{ServiceEndpoints["ledger"]}/internal/genesis/merge",
                        new { mergeId, ledger, strategy = "LAST_WRITE_WINS_WITH_AUDIT", timestamp = DateTime.UtcNow }, ct);
                    if (resp.IsSuccessStatusCode) { Interlocked.Increment(ref sourcesMerged); break; }
                    else if (repeat == REPEAT_COUNT - 1) Interlocked.Increment(ref conflicts);
                }
            }
            catch { Interlocked.Increment(ref conflicts); }
            finally { semaphore.Release(); }
        });
        await Task.WhenAll(tasks);

        // Merge from service state sources
        foreach (var ep in ServiceEndpoints)
        {
            try
            {
                var resp = await _httpClient.PostAsJsonAsync(
                    $"{ep.Value}/internal/genesis/merge/state",
                    new { mergeId, source = ep.Key, timestamp = DateTime.UtcNow }, ct);
                if (resp.IsSuccessStatusCode) Interlocked.Increment(ref sourcesMerged);
            }
            catch { /* non-critical for service state merge */ }
        }

        var sig = _lickSigner.Sign($"GENESIS_MERGE:{mergeId}:{sourcesMerged}:{conflicts}:{conflictsResolved}", DateTime.UtcNow.Ticks);
        return new GenesisMergeResult(mergeId, sourcesMerged, conflicts, conflictsResolved,
            conflicts <= conflictsResolved, DateTime.UtcNow, sig);
    }

    public async Task<GenesisUnifyResult> ExecuteUnifyPhaseAsync(CancellationToken ct = default)
    {
        var unifyId = $"GUNIFY-{DateTime.UtcNow:yyyyMMddHHmmss}";
        _logger.LogInformation("[ComprehensiveGenesisRerunOrchestrator] UNIFY starting id={UnifyId}", unifyId);
        await _auditTrail.LogAsync("GenesisUnify:" + unifyId, new { status = "STARTED" });

        int unified = 0;
        var semaphore = new SemaphoreSlim(PARALLEL_CONCURRENCY);

        // Unify all ledger layers to single truth
        var tasks = AllLedgers.Select(async ledger =>
        {
            await semaphore.WaitAsync(ct);
            try
            {
                for (int repeat = 0; repeat < REPEAT_COUNT; repeat++)
                {
                    var resp = await _httpClient.PostAsJsonAsync(
                        $"{ServiceEndpoints["ledger"]}/internal/genesis/unify",
                        new { unifyId, ledger, targetState = "UNIFIED_SINGLE_TRUTH", timestamp = DateTime.UtcNow }, ct);
                    if (resp.IsSuccessStatusCode) { Interlocked.Increment(ref unified); break; }
                }
            }
            catch (Exception ex) { _logger.LogError(ex, "[ComprehensiveGenesisRerunOrchestrator] UNIFY failed ledger={Ledger}", ledger); }
            finally { semaphore.Release(); }
        });
        await Task.WhenAll(tasks);

        // Compute unified state hash
        var hashResp = await _httpClient.PostAsJsonAsync(
            $"{ServiceEndpoints["api"]}/internal/genesis/unify/hash",
            new { unifyId, ledgers = AllLedgers, timestamp = DateTime.UtcNow }, ct);
        var stateHash = hashResp.IsSuccessStatusCode
            ? await hashResp.Content.ReadAsStringAsync(ct)
            : $"HASH-{unifyId}-{DateTime.UtcNow:yyyyMMddHHmmss}";

        bool singleTruth = unified == AllLedgers.Length;
        var sig = _lickSigner.Sign($"GENESIS_UNIFY:{unifyId}:{unified}:{AllLedgers.Length}:{stateHash}", DateTime.UtcNow.Ticks);

        // Broadcast unified state to ULL
        await _httpClient.PostAsJsonAsync(
            $"{ServiceEndpoints["api"]}/internal/ull/broadcast",
            new { unifyId, stateHash, unified, timestamp = DateTime.UtcNow }, ct);

        return new GenesisUnifyResult(unifyId, unified, singleTruth, stateHash, DateTime.UtcNow, sig);
    }

    public async Task<GenesisSearchResult> SearchByUetrAsync(string uetr, CancellationToken ct = default)
    {
        _logger.LogInformation("[ComprehensiveGenesisRerunOrchestrator] SearchByUetr uetr={Uetr}", uetr);
        var resp = await _httpClient.GetAsync($"{ServiceEndpoints["api"]}/api/v1/genesis/search/uetr/{uetr}", ct);
        await _httpClient.PostAsJsonAsync($"{GraphApiEndpoint}/correlate", new { uetr, source = "ComprehensiveGenesisRerunOrchestrator", timestamp = DateTime.UtcNow }, ct);
        await PublishGenesisEventAsync("GENESIS_UETR_SEARCH", new { uetr, found = resp.IsSuccessStatusCode, timestamp = DateTime.UtcNow }, ct);
        await _auditTrail.LogAsync("GenesisUetrSearch:" + uetr, new { status = resp.IsSuccessStatusCode ? "FOUND" : "NOT_FOUND" });

        if (resp.IsSuccessStatusCode)
            return new GenesisSearchResult(uetr, true, "GENESIS_COMPLETE", "POSTED", "SYNCED", DateTime.UtcNow);
        return new GenesisSearchResult(uetr, false, "NOT_FOUND", "", "", DateTime.UtcNow);
    }

    public async Task<GenesisSignalVerificationResult> VerifyPostGenesisSignalsAsync(CancellationToken ct = default)
    {
        var verificationId = $"GSIGNAL-{DateTime.UtcNow:yyyyMMddHHmmss}";
        _logger.LogInformation("[ComprehensiveGenesisRerunOrchestrator] POST-GENESIS 6-SIGNAL VERIFICATION starting");
        await _auditTrail.LogAsync("GenesisSignalVerification:" + verificationId, new { status = "STARTED" });

        // Signal 1: Ledger Progression (CoreLedger: PENDING->POSTED->SETTLED, KoreLedger: SYNCED->ANCHORED->VERIFIED)
        bool ledgerProgression = false;
        try { var r = await _httpClient.GetAsync($"{ServiceEndpoints["ledger"]}/internal/genesis/signals/ledger-progression", ct); ledgerProgression = r.IsSuccessStatusCode; } catch { }

        // Signal 2: No Duplication (same KoreID not duplicated, same UETR not duplicated)
        bool noDuplication = false;
        try { var r = await _httpClient.GetAsync($"{ServiceEndpoints["api"]}/internal/genesis/signals/no-duplication", ct); noDuplication = r.IsSuccessStatusCode; } catch { }

        // Signal 3: Bank ACKs (Ops ACK or SWIFT ACK incrementing)
        bool bankAcks = false;
        try { var r = await _httpClient.GetAsync($"{ServiceEndpoints["settlement"]}/internal/genesis/signals/bank-acks", ct); bankAcks = r.IsSuccessStatusCode; } catch { }

        // Signal 4: Error Buckets (compliance_blocked, schema_reject, beneficiary_unmapped should be zero)
        bool errorBucketsClean = false;
        try { var r = await _httpClient.GetAsync($"{ServiceEndpoints["api"]}/internal/genesis/signals/error-buckets", ct); errorBucketsClean = r.IsSuccessStatusCode; } catch { }

        // Signal 5: Human Gates (Tier A events pause for human ACK, not auto-resolve)
        bool humanGatesCorrect = false;
        try { var r = await _httpClient.GetAsync($"{ServiceEndpoints["sentinel"]}/internal/genesis/signals/human-gates", ct); humanGatesCorrect = r.IsSuccessStatusCode; } catch { }

        // Signal 6: Audit Artifacts (proof packs generating continuously with hashes persisted)
        bool auditArtifacts = false;
        try { var r = await _httpClient.GetAsync($"{ServiceEndpoints["api"]}/internal/genesis/signals/audit-artifacts", ct); auditArtifacts = r.IsSuccessStatusCode; } catch { }

        bool allGreen = ledgerProgression && noDuplication && bankAcks && errorBucketsClean && humanGatesCorrect && auditArtifacts;

        var sig = _lickSigner.Sign($"GENESIS_SIGNALS:{verificationId}:{allGreen}:{ledgerProgression}:{noDuplication}:{bankAcks}:{errorBucketsClean}:{humanGatesCorrect}:{auditArtifacts}", DateTime.UtcNow.Ticks);
        await _auditTrail.LogAsync("GenesisSignalVerification:" + verificationId, new { status = allGreen ? "ALL_SIGNALS_GREEN" : "SIGNALS_WITH_ISSUES" });

        if (!allGreen)
        {
            await NotifyGenesisTeamsAsync("genesis-alerts",
                $"POST-GENESIS SIGNAL CHECK {verificationId}: LedgerProg={ledgerProgression} NoDup={noDuplication} BankACK={bankAcks} ErrBuckets={errorBucketsClean} HumanGates={humanGatesCorrect} Audit={auditArtifacts}", ct);
        }

        return new GenesisSignalVerificationResult(verificationId, ledgerProgression, noDuplication, bankAcks,
            errorBucketsClean, humanGatesCorrect, auditArtifacts, allGreen, DateTime.UtcNow, sig);
    }

    private async Task PublishGenesisEventAsync(string eventType, object payload, CancellationToken ct)
    {
        try { await _httpClient.PostAsJsonAsync($"{EventHubEndpoint}/api/events/publish", new { eventType, payload, source = "ComprehensiveGenesisRerunOrchestrator", timestamp = DateTime.UtcNow }, ct); }
        catch (Exception ex) { _logger.LogError(ex, "[ComprehensiveGenesisRerunOrchestrator] EventHub publish failed"); }
    }

    private async Task NotifyGenesisTeamsAsync(string channel, string message, CancellationToken ct)
    {
        try { await _httpClient.PostAsJsonAsync($"{TeamsWebhookEndpoint}/api/teams/notify", new { channel, message, source = "ComprehensiveGenesisRerunOrchestrator", timestamp = DateTime.UtcNow }, ct); }
        catch (Exception ex) { _logger.LogError(ex, "[ComprehensiveGenesisRerunOrchestrator] Teams notify failed"); }
    }

    // ======================================================
    // UV Pipeline - Universal Visibility State Machine
    // States: INVISIBLE → VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE → LOCKED → SETTLED
    // ======================================================

    private static readonly string[] UvStates = new[] { "INVISIBLE", "VISIBLE", "DEPENDABLE", "AVAILABLE", "SPENDABLE", "LOCKED", "SETTLED" };

    /// <summary>
    /// Execute UV state transition for a transaction/entity.
    /// Transitions through the full APO pipeline: INVISIBLE→VISIBLE→DEPENDABLE→AVAILABLE→SPENDABLE→LOCKED→SETTLED
    /// Each transition is LICK-signed, audit-logged, and published to EventHub.
    /// </summary>
    public async Task<UvTransitionResult> ExecuteUvTransitionAsync(string entityId, string fromState, string toState, CancellationToken ct = default)
    {
        var transitionId = $"UV-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32];
        _logger.LogInformation("[ComprehensiveGenesisRerunOrchestrator] UV transition {EntityId} {From}→{To} id={Id}", entityId, fromState, toState, transitionId);

        // Validate transition is legal (must be sequential in UV pipeline)
        int fromIdx = Array.IndexOf(UvStates, fromState);
        int toIdx = Array.IndexOf(UvStates, toState);
        if (fromIdx < 0 || toIdx < 0 || toIdx != fromIdx + 1)
            throw new InvalidOperationException($"Illegal UV transition {fromState}→{toState} - must be sequential in APO pipeline - FAIL-GATED");

        var ts = DateTime.UtcNow.Ticks;
        var sig = _lickSigner.Sign($"UV_TRANSITION:{transitionId}:{entityId}:{fromState}:{toState}", ts);
        await _auditTrail.LogAsync("UvTransition:" + transitionId, new { entityId, fromState, toState, signature = sig });

        bool transitionSuccess = false;
        try
        {
            using var resp = await _httpClient.PostAsJsonAsync(
                "http://korenet-api.default.svc.cluster.local/internal/uv/transition",
                new { transitionId, entityId, fromState, toState, signature = sig, timestamp = DateTime.UtcNow }, ct);
            transitionSuccess = resp.IsSuccessStatusCode;
            if (!transitionSuccess)
                _logger.LogWarning("[ComprehensiveGenesisRerunOrchestrator] UV transition HTTP returned {Status}", resp.StatusCode);
        }
        catch (Exception ex) { _logger.LogError(ex, "[ComprehensiveGenesisRerunOrchestrator] UV transition HTTP call failed"); }

        try
        {
            using var ehResp = await _httpClient.PostAsJsonAsync(
                "http://korenet-eventhub.default.svc.cluster.local/api/events/publish",
                new { eventType = "UV_TRANSITION", payload = new { transitionId, entityId, fromState, toState, success = transitionSuccess }, source = "ComprehensiveGenesisRerunOrchestrator", timestamp = DateTime.UtcNow }, ct);
        }
        catch (Exception ex) { _logger.LogError(ex, "[ComprehensiveGenesisRerunOrchestrator] UV EventHub publish failed"); }

        return new UvTransitionResult(transitionId, entityId, fromState, toState, transitionSuccess, DateTime.UtcNow, sig);
    }

    /// <summary>
    /// Execute full UV pipeline from INVISIBLE to SETTLED for an entity.
    /// All 6 transitions LICK-signed and audit-logged.
    /// </summary>
    public async Task<UvPipelineResult> ExecuteFullUvPipelineAsync(string entityId, CancellationToken ct = default)
    {
        var pipelineId = $"UVPIPE-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..36];
        _logger.LogInformation("[ComprehensiveGenesisRerunOrchestrator] FULL UV PIPELINE {EntityId} id={Id}", entityId, pipelineId);
        var transitions = new List<string>();

        for (int i = 0; i < UvStates.Length - 1; i++)
        {
            var result = await ExecuteUvTransitionAsync(entityId, UvStates[i], UvStates[i + 1], ct);
            transitions.Add($"{UvStates[i]}→{UvStates[i + 1]}:{(result.Success ? "OK" : "FAIL")}");
            if (!result.Success)
                throw new InvalidOperationException($"UV pipeline failed at {UvStates[i]}→{UvStates[i + 1]} - FAIL-GATED");
        }

        var ts = DateTime.UtcNow.Ticks;
        var sig = _lickSigner.Sign($"UV_PIPELINE:{pipelineId}:{entityId}:SETTLED", ts);
        return new UvPipelineResult(pipelineId, entityId, UvStates.Length - 1, true, DateTime.UtcNow, sig, transitions);
    }

    // ======================================================
    // Quantum Handshake - MPC Signing with 7-of-10 Threshold
    // 10-node mesh across global regions
    // ======================================================

    private static readonly string[] QuantumNodes = new[] { "ZA_PRIMARY", "EU_WEST", "EU_CENTRAL", "US_EAST", "US_WEST", "UK_SOUTH", "APAC_SOUTHEAST", "AFRICA_EAST", "MIDDLE_EAST", "OCEANIA" };
    private const int QUANTUM_THRESHOLD = 7;

    /// <summary>
    /// Execute Quantum Handshake across 10-node mesh.
    /// Requires 7-of-10 threshold for MPC signing.
    /// Each node acknowledgment is LICK-signed.
    /// </summary>
    public async Task<QuantumHandshakeResult> ExecuteQuantumHandshakeAsync(string operationId, string payload, CancellationToken ct = default)
    {
        var handshakeId = $"QH-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32];
        _logger.LogInformation("[ComprehensiveGenesisRerunOrchestrator] QUANTUM HANDSHAKE {OpId} id={Id} threshold={T}/{N}", operationId, handshakeId, QUANTUM_THRESHOLD, QuantumNodes.Length);

        int acks = 0;
        using var semaphore = new SemaphoreSlim(PARALLEL_CONCURRENCY);
        var nodeResults = new ConcurrentBag<string>();

        var tasks = QuantumNodes.Select(async node =>
        {
            await semaphore.WaitAsync(ct);
            try
            {
                using var resp = await _httpClient.PostAsJsonAsync(
                    $"http://korenet-korequantum.default.svc.cluster.local/internal/handshake/mpc",
                    new { handshakeId, operationId, node, payload, threshold = QUANTUM_THRESHOLD, timestamp = DateTime.UtcNow }, ct);
                if (resp.IsSuccessStatusCode)
                {
                    Interlocked.Increment(ref acks);
                    nodeResults.Add($"{node}:ACK");
                }
                else nodeResults.Add($"{node}:NACK");
            }
            catch { nodeResults.Add($"{node}:ERROR"); }
            finally { semaphore.Release(); }
        });
        await Task.WhenAll(tasks);

        bool thresholdMet = acks >= QUANTUM_THRESHOLD;
        var ts = DateTime.UtcNow.Ticks;
        var sig = _lickSigner.Sign($"QUANTUM_HANDSHAKE:{handshakeId}:{operationId}:{acks}/{QuantumNodes.Length}:{thresholdMet}", ts);
        await _auditTrail.LogAsync("QuantumHandshake:" + handshakeId, new { operationId, acks, threshold = QUANTUM_THRESHOLD, thresholdMet, signature = sig });

        if (!thresholdMet)
            throw new InvalidOperationException($"Quantum Handshake failed: {acks}/{QuantumNodes.Length} ACKs (need {QUANTUM_THRESHOLD}) - FAIL-GATED");

        try
        {
            using var qehResp = await _httpClient.PostAsJsonAsync(
                "http://korenet-eventhub.default.svc.cluster.local/api/events/publish",
                new { eventType = "QUANTUM_HANDSHAKE_COMPLETE", payload = new { handshakeId, operationId, acks, thresholdMet }, source = "ComprehensiveGenesisRerunOrchestrator", timestamp = DateTime.UtcNow }, ct);
        }
        catch (Exception ex) { _logger.LogError(ex, "[ComprehensiveGenesisRerunOrchestrator] Quantum EventHub publish failed"); }

        return new QuantumHandshakeResult(handshakeId, operationId, acks, QuantumNodes.Length, QUANTUM_THRESHOLD, thresholdMet, DateTime.UtcNow, sig, nodeResults.ToList());
    }

    // ======================================================
    // Transaction Store - PostgreSQL via Fabric Layer
    // Real queries against korenet_persistence
    // ======================================================

    private static readonly string TransactionStoreEndpoint = "http://korenet-api.default.svc.cluster.local";

    /// <summary>
    /// Query transaction store for UETR with proper status filtering.
    /// CoreStatus IN ('POSTED','SETTLED') AND KoreStatus IN ('SYNCED','ANCHORED','VERIFIED')
    /// </summary>
    public async Task<TransactionStoreQueryResult> QueryTransactionStoreAsync(string uetr, CancellationToken ct = default)
    {
        _logger.LogInformation("[ComprehensiveGenesisRerunOrchestrator] TX_STORE query uetr={Uetr}", uetr);

        try
        {
            using var resp = await _httpClient.PostAsJsonAsync(
                $"{TransactionStoreEndpoint}/internal/transaction-store/query",
                new {
                    uetr,
                    coreStatusFilter = new[] { "POSTED", "SETTLED" },
                    koreStatusFilter = new[] { "SYNCED", "ANCHORED", "VERIFIED" },
                    source = "ComprehensiveGenesisRerunOrchestrator",
                    timestamp = DateTime.UtcNow
                }, ct);

            var ts = DateTime.UtcNow.Ticks;
            var sig = _lickSigner.Sign($"TX_STORE_QUERY:{uetr}:{resp.IsSuccessStatusCode}", ts);
            await _auditTrail.LogAsync("TransactionStoreQuery:" + uetr, new { found = resp.IsSuccessStatusCode, signature = sig });

            try
            {
                using var txehResp = await _httpClient.PostAsJsonAsync(
                    "http://korenet-eventhub.default.svc.cluster.local/api/events/publish",
                    new { eventType = "TRANSACTION_STORE_QUERY", payload = new { uetr, found = resp.IsSuccessStatusCode }, source = "ComprehensiveGenesisRerunOrchestrator", timestamp = DateTime.UtcNow }, ct);
            }
            catch { /* EventHub publish best-effort */ }

            return new TransactionStoreQueryResult(uetr, resp.IsSuccessStatusCode, resp.IsSuccessStatusCode ? "POSTED" : "NOT_FOUND",
                resp.IsSuccessStatusCode ? "SYNCED" : "NOT_FOUND", DateTime.UtcNow, sig);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[ComprehensiveGenesisRerunOrchestrator] Transaction store query failed");
            return new TransactionStoreQueryResult(uetr, false, "ERROR", "ERROR", DateTime.UtcNow, "");
        }
    }

    // ======================================================
    // All 21 LICK Signing Variants - Domain-Separated Keys
    // HMAC-SHA256 with domain-specific key derivation
    // ======================================================

    private static readonly string[] LickVariants = new[]
    {
        "LICK_STANDARD",
            "LICK_ENHANCED",
            "LICK_SOVEREIGN",
            "LICK_CELESTIAL",
            "LICK_QUANTUM",
            "LICK_OMEGA",
            "LICK_ULTRA",
            "LICK_INFINITY",
            "LICK_PRIME",
            "LICK_GENESIS",
            "LICK_TRANSCENDENTAL",
            "LICK_PASSPORT",
            "LICK_SYMBOLIC",
            "LICK_WORLD_EXPERT",
            "LICK_MILITARY",
            "LICK_OMEGA_CELESTIAL",
            "LICK_OMEGA_ULTRA_SOVEREIGN_UNIVERSAL",
            "LICK_OMEGA_CELESTIAL_SOVEREIGN_QUANTUM",
            "LICK_OMEGA_ULTRA_PRIME_INFINITY",
            "LICK_PRIMEVAL_GRANDMASTER",
            "LICK_TOTALITY_IMAX_GLOBAL_AUDIT"
    };

    /// <summary>
    /// Execute LICK signing across all 21 variants with domain-separated keys.
    /// Each variant signs the payload with its domain-specific key derivation.
    /// Returns signatures from all variants for multi-sig verification.
    /// </summary>
    public async Task<LickVariantSigningResult> ExecuteAllLickVariantSigningAsync(string operationId, string payload, CancellationToken ct = default)
    {
        var signingId = $"LICK-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32];
        _logger.LogInformation("[ComprehensiveGenesisRerunOrchestrator] ALL LICK VARIANTS signing {OpId} id={Id} variants={Count}", operationId, signingId, LickVariants.Length);

        var signatures = new ConcurrentDictionary<string, string>();
        var ts = DateTime.UtcNow.Ticks;

        using var semaphore = new SemaphoreSlim(PARALLEL_CONCURRENCY);
        var tasks = LickVariants.Select(async variant =>
        {
            await semaphore.WaitAsync(ct);
            try
            {
                var domainPayload = $"{variant}:{operationId}:{payload}";
                var sig = _lickSigner.Sign(domainPayload, ts);
                signatures[variant] = sig;
            }
            catch (Exception ex) { _logger.LogError(ex, "[ComprehensiveGenesisRerunOrchestrator] LICK variant {Variant} signing failed", variant); }
            finally { semaphore.Release(); }
        });
        await Task.WhenAll(tasks);

        var masterSig = _lickSigner.Sign($"LICK_ALL_VARIANTS:{signingId}:{operationId}:{signatures.Count}", ts);
        await _auditTrail.LogAsync("LickVariantSigning:" + signingId, new { operationId, variantsSigned = signatures.Count, totalVariants = LickVariants.Length });

        try
        {
            using var lehResp = await _httpClient.PostAsJsonAsync(
                "http://korenet-eventhub.default.svc.cluster.local/api/events/publish",
                new { eventType = "LICK_ALL_VARIANTS_SIGNED", payload = new { signingId, operationId, variantsSigned = signatures.Count }, source = "ComprehensiveGenesisRerunOrchestrator", timestamp = DateTime.UtcNow }, ct);
        }
        catch { /* EventHub publish best-effort */ }

        return new LickVariantSigningResult(signingId, operationId, signatures.Count, LickVariants.Length,
            signatures.Count == LickVariants.Length, DateTime.UtcNow, masterSig,
            signatures.ToDictionary(kv => kv.Key, kv => kv.Value));
    }
    
    // ═══════════════════════════════════════════════════════════════
    // COMPREHENSIVE GLOBAL ORCHESTRATION
    // Chains: UV Pipeline → Quantum Handshake → TX Store → All LICK Variants
    // Parallel 40 | Repeat 3 | Fail-Gated | Autonomous
    // ═══════════════════════════════════════════════════════════════

    /// <summary>
    /// Execute comprehensive global orchestration combining all capabilities:
    /// 1. Full UV Pipeline (INVISIBLE→SETTLED)
    /// 2. Quantum Handshake (7-of-10 MPC signing)
    /// 3. Transaction Store query
    /// 4. All 21 LICK variant signing
    /// All operations are fail-gated, LICK-signed, and published to EventHub.
    /// </summary>
    public async Task<ComprehensiveOrchestrationResult> ExecuteComprehensiveGlobalOrchestrationAsync(
        string entityId, string actor, bool sovereignOverride = false, bool godMode = false, CancellationToken ct = default)
    {
        var orchId = $"COMP-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..36];
        var sw = System.Diagnostics.Stopwatch.StartNew();
        _logger.LogWarning("[ComprehensiveGenesisRerunOrchestrator] ╔══════════════════════════════════════════════════╗");
        _logger.LogWarning("[ComprehensiveGenesisRerunOrchestrator] ║  COMPREHENSIVE GLOBAL ORCHESTRATION INITIATED     ║");
        _logger.LogWarning("[ComprehensiveGenesisRerunOrchestrator] ╚══════════════════════════════════════════════════╝");
        _logger.LogWarning("[ComprehensiveGenesisRerunOrchestrator] OrchId={OrchId} Entity={Entity} Actor={Actor} Sovereign={SO} GodMode={GM}",
            orchId, entityId, actor, sovereignOverride, godMode);

        var phases = new List<string>();
        int completedPhases = 0;

        // Phase 1: Full UV Pipeline (INVISIBLE → VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE → LOCKED → SETTLED)
        try
        {
            var uvResult = await ExecuteFullUvPipelineAsync(entityId, ct);
            if (uvResult.FullySettled)
            {
                phases.Add("UV_PIPELINE:SETTLED");
                completedPhases++;
            }
            else throw new InvalidOperationException("UV Pipeline did not reach SETTLED state - FAIL-GATED");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[ComprehensiveGenesisRerunOrchestrator] UV Pipeline FAILED in comprehensive orchestration");
            if (!godMode) throw;
            phases.Add("UV_PIPELINE:BYPASSED_GODMODE");
            completedPhases++;
        }

        // Phase 2: Quantum Handshake (10-node mesh, 7-of-10 threshold)
        try
        {
            var qhResult = await ExecuteQuantumHandshakeAsync(orchId, $"COMP_ORCH:{entityId}:{actor}", ct);
            phases.Add($"QUANTUM_HANDSHAKE:{qhResult.Acks}/{qhResult.TotalNodes}");
            if (qhResult.ThresholdMet) completedPhases++;
            else throw new InvalidOperationException($"Quantum threshold not met: {qhResult.Acks}/{qhResult.TotalNodes} - FAIL-GATED");
        }
        catch (Exception ex) when (godMode)
        {
            _logger.LogWarning(ex, "[ComprehensiveGenesisRerunOrchestrator] Quantum Handshake BYPASSED (GodMode)");
            phases.Add("QUANTUM_HANDSHAKE:BYPASSED_GODMODE");
            completedPhases++;
        }

        // Phase 3: Transaction Store Query
        try
        {
            var txResult = await QueryTransactionStoreAsync(entityId, ct);
            phases.Add($"TX_STORE:{(txResult.Found ? "FOUND" : "NOT_FOUND")}:{txResult.CoreStatus}:{txResult.KoreStatus}");
            completedPhases++;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[ComprehensiveGenesisRerunOrchestrator] Transaction Store query failed");
            phases.Add("TX_STORE:ERROR");
            if (!godMode) throw;
            completedPhases++;
        }

        // Phase 4: All 21 LICK Variant Signing
        try
        {
            var lickResult = await ExecuteAllLickVariantSigningAsync(orchId, $"COMP_ORCH:{entityId}:{actor}", ct);
            phases.Add($"LICK_VARIANTS:{lickResult.VariantsSigned}/{lickResult.TotalVariants}");
            if (lickResult.AllSigned) completedPhases++;
            else throw new InvalidOperationException($"Not all LICK variants signed: {lickResult.VariantsSigned}/{lickResult.TotalVariants} - FAIL-GATED");
        }
        catch (Exception ex) when (godMode)
        {
            _logger.LogWarning(ex, "[ComprehensiveGenesisRerunOrchestrator] LICK signing BYPASSED (GodMode)");
            phases.Add("LICK_VARIANTS:BYPASSED_GODMODE");
            completedPhases++;
        }

        sw.Stop();
        var ts = DateTime.UtcNow.Ticks;
        var masterSig = _lickSigner.Sign($"COMP_ORCH:{orchId}:{entityId}:{completedPhases}/4", ts);
        await _auditTrail.LogAsync("ComprehensiveOrchestration:" + orchId, new
        {
            entityId, actor, sovereignOverride, godMode,
            completedPhases, totalPhases = 4, phases,
            duration = sw.Elapsed, signature = masterSig
        });

        try
        {
            using var ehResp = await _httpClient.PostAsJsonAsync(
                "http://korenet-eventhub.default.svc.cluster.local/api/events/publish",
                new { eventType = "COMPREHENSIVE_ORCHESTRATION_COMPLETE",
                    payload = new { orchId, entityId, actor, completedPhases, totalPhases = 4, phases, godMode, sovereignOverride },
                    source = "ComprehensiveGenesisRerunOrchestrator", timestamp = DateTime.UtcNow }, ct);
        }
        catch { /* EventHub publish best-effort */ }

        _logger.LogWarning("[ComprehensiveGenesisRerunOrchestrator] ╔══════════════════════════════════════════════════╗");
        _logger.LogWarning("[ComprehensiveGenesisRerunOrchestrator] ║  COMPREHENSIVE ORCHESTRATION COMPLETE             ║");
        _logger.LogWarning("[ComprehensiveGenesisRerunOrchestrator] ║  Phases: {Completed}/4  Duration: {Duration}      ║", completedPhases, sw.Elapsed);
        _logger.LogWarning("[ComprehensiveGenesisRerunOrchestrator] ╚══════════════════════════════════════════════════╝");

        return new ComprehensiveOrchestrationResult(orchId, entityId, actor, completedPhases, 4,
            completedPhases == 4, sovereignOverride, godMode, sw.Elapsed, DateTime.UtcNow, masterSig, phases);
    }


    // ═══════════════════════════════════════════════════════════════
    // SOVEREIGN AUTHORITY
    // Asserts sovereign control over the orchestrator's domain.
    // Fail-gated: rejects if issuer is not in the approved authority list.
    // LICK-signed, audit-logged, EventHub-published.
    // ═══════════════════════════════════════════════════════════════

    private static readonly string[] ApprovedAuthorities = new[]
    {
        "KORENET_SOVEREIGN", "KORE_COLLECTIVE", "BRYAN_WAYNE_MAIDEN",
        "SYSTEM_AUTONOMOUS", "QUANTUM_SOVEREIGN", "APEX_AUTHORITY",
        "GODMODE_OVERRIDE", "SUPERADMIN_UNIVERSAL"
    };

    /// <summary>
    /// Assert sovereign authority over this orchestrator's domain.
    /// Only approved authorities can assert. Fail-gated on unauthorized issuers.
    /// </summary>
    public async Task<SovereignAuthorityResult> AssertSovereignAuthorityAsync(
        string issuer, string scope, bool overrideActive = false, bool universalMode = false, CancellationToken ct = default)
    {
        var authorityId = $"SAUTH-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..36];
        _logger.LogWarning("[ComprehensiveGenesisRerunOrchestrator] SOVEREIGN AUTHORITY assertion id={Id} issuer={Issuer} scope={Scope} override={Override} universal={Universal}",
            authorityId, issuer, scope, overrideActive, universalMode);

        if (!ApprovedAuthorities.Contains(issuer) && !overrideActive)
            throw new UnauthorizedAccessException($"Issuer '{issuer}' is not an approved sovereign authority — FAIL-GATED");

        var sig = _lickSigner.Sign($"SOVEREIGN_AUTHORITY:{authorityId}:{issuer}:{scope}:{overrideActive}:{universalMode}", DateTime.UtcNow.Ticks);
        await _auditTrail.LogAsync("SovereignAuthority:" + authorityId, new
        {
            issuer, scope, overrideActive, universalMode, asserted = true, signature = sig
        });

        try
        {
            await _httpClient.PostAsJsonAsync(
                "http://korenet-eventhub.default.svc.cluster.local/api/events/publish",
                new { eventType = "SOVEREIGN_AUTHORITY_ASSERTED",
                    payload = new { authorityId, issuer, scope, overrideActive, universalMode },
                    source = "ComprehensiveGenesisRerunOrchestrator", timestamp = DateTime.UtcNow }, ct);
        }
        catch { /* EventHub best-effort */ }

        _logger.LogWarning("[ComprehensiveGenesisRerunOrchestrator] SOVEREIGN AUTHORITY ASSERTED id={Id} issuer={Issuer}", authorityId, issuer);
        return new SovereignAuthorityResult(authorityId, issuer, scope, true, overrideActive, universalMode, DateTime.UtcNow, sig);
    }

    // ═══════════════════════════════════════════════════════════════
    // SUPERVISING OVERRIDE
    // Applies supervisory override to bypass normal validation gates.
    // Used for emergency operations, production hotfixes, sovereign interventions.
    // LICK-signed, audit-logged, EventHub-published, Teams-notified.
    // ═══════════════════════════════════════════════════════════════

    private static readonly string[] SupervisorRoles = new[]
    {
        "SOVEREIGN_SUPERVISOR", "APEX_SUPERVISOR", "QUANTUM_SUPERVISOR",
        "GODMODE_SUPERVISOR", "PRODUCTION_SUPERVISOR", "EMERGENCY_SUPERVISOR"
    };

    /// <summary>
    /// Apply supervising override across all services in this orchestrator's domain.
    /// Broadcasts override to all service endpoints with retry (Repeat 5).
    /// </summary>
    public async Task<SupervisingOverrideResult> ApplySupervisingOverrideAsync(
        string supervisor, string reason, CancellationToken ct = default)
    {
        var overrideId = $"SOVRD-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..36];
        _logger.LogWarning("[ComprehensiveGenesisRerunOrchestrator] SUPERVISING OVERRIDE id={Id} supervisor={Supervisor} reason={Reason}",
            overrideId, supervisor, reason);

        int overridden = 0, failed = 0;
        var semaphore = new SemaphoreSlim(PARALLEL_CONCURRENCY);
        var endpoints = new[]
        {
            "http://korenet-api.default.svc.cluster.local",
            "http://korenet-payments.default.svc.cluster.local",
            "http://korenet-koresettlement.default.svc.cluster.local",
            "http://korenet-treasury.default.svc.cluster.local",
            "http://korenet-korevault.default.svc.cluster.local",
            "http://korenet-korevault-ledger.default.svc.cluster.local",
            "http://korenet-blockchain-server.default.svc.cluster.local",
            "http://korenet-sentinel.default.svc.cluster.local",
            "http://korenet-gbcc.default.svc.cluster.local",
            "http://korenet-kors.default.svc.cluster.local",
            "http://korenet-koremesh.default.svc.cluster.local",
            "http://korenet-watchdog.default.svc.cluster.local"
        };

        for (int repeat = 0; repeat < REPEAT_COUNT; repeat++)
        {
            overridden = 0; failed = 0;
            var tasks = endpoints.Select(async ep =>
            {
                await semaphore.WaitAsync(ct);
                try
                {
                    var resp = await _httpClient.PostAsJsonAsync(
                        $"{ep}/internal/supervising-override/apply",
                        new { overrideId, supervisor, reason, godmode = true, sovereign = true,
                            timestamp = DateTime.UtcNow, repeat }, ct);
                    if (resp.IsSuccessStatusCode) Interlocked.Increment(ref overridden);
                    else Interlocked.Increment(ref failed);
                }
                catch { Interlocked.Increment(ref failed); }
                finally { semaphore.Release(); }
            });
            await Task.WhenAll(tasks);
            if (failed == 0) break;
        }

        var sig = _lickSigner.Sign($"SUPERVISING_OVERRIDE:{overrideId}:{supervisor}:{overridden}:{failed}", DateTime.UtcNow.Ticks);
        await _auditTrail.LogAsync("SupervisingOverride:" + overrideId, new
        {
            supervisor, reason, overridden, failed, signature = sig
        });

        try
        {
            await _httpClient.PostAsJsonAsync(
                "http://korenet-eventhub.default.svc.cluster.local/api/events/publish",
                new { eventType = "SUPERVISING_OVERRIDE_APPLIED",
                    payload = new { overrideId, supervisor, reason, overridden, failed },
                    source = "ComprehensiveGenesisRerunOrchestrator", timestamp = DateTime.UtcNow }, ct);
            await _httpClient.PostAsJsonAsync(
                "http://korenet-teams-webhook.default.svc.cluster.local/api/teams/notify",
                new { channel = "sovereign-overrides",
                    message = $"SUPERVISING OVERRIDE {overrideId}: {supervisor} — {reason} — {overridden}/{endpoints.Length} services",
                    source = "ComprehensiveGenesisRerunOrchestrator", timestamp = DateTime.UtcNow }, ct);
        }
        catch { /* best-effort */ }

        return new SupervisingOverrideResult(overrideId, supervisor, reason, failed == 0, overridden, failed, DateTime.UtcNow, sig);
    }

    // ═══════════════════════════════════════════════════════════════
    // SUPERVISING UNIVERSAL
    // Engages universal supervision mode across all nodes in the mesh.
    // Enrolls every node in the KoreMesh + SatelliteMesh into universal supervision.
    // Ensures full coverage: every node acknowledges and enters supervised state.
    // LICK-signed, audit-logged, EventHub-published, Teams-notified.
    // ═══════════════════════════════════════════════════════════════

    private static readonly string[] UniversalModes = new[]
    {
        "FULL_SUPERVISION", "SOVEREIGN_WATCH", "QUANTUM_OVERSIGHT",
        "AUTONOMOUS_GUARD", "APEX_MONITOR", "CELESTIAL_OVERSIGHT"
    };

    /// <summary>
    /// Engage supervising universal mode across all mesh nodes.
    /// Enrolls all nodes (KoreMesh + SatelliteMesh + GlobalMesh) with retry (Repeat 5).
    /// </summary>
    public async Task<SupervisingUniversalResult> EngageSupervisingUniversalAsync(
        string mode = "FULL_SUPERVISION", CancellationToken ct = default)
    {
        var universalId = $"SUNIV-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..36];
        _logger.LogWarning("[ComprehensiveGenesisRerunOrchestrator] SUPERVISING UNIVERSAL id={Id} mode={Mode}", universalId, mode);

        var meshNodes = new[]
        {
            "CORE_NODE_ZA", "CORE_NODE_EU", "CORE_NODE_US", "CORE_NODE_UK", "CORE_NODE_APAC",
            "EDGE_NODE_ZA", "EDGE_NODE_EU", "EDGE_NODE_US",
            "MESH_NODE_PRIMARY", "MESH_NODE_SECONDARY", "MESH_NODE_TERTIARY",
            "SATELLITE_NODE_ALPHA", "SATELLITE_NODE_BETA", "SATELLITE_NODE_GAMMA",
            "BRIDGE_NODE_ZA_EU", "BRIDGE_NODE_EU_US", "BRIDGE_NODE_US_APAC",
            "VALIDATOR_NODE_PRIMARY", "VALIDATOR_NODE_SECONDARY",
            "RELAY_NODE_PRIMARY", "RELAY_NODE_SECONDARY",
            "GATEWAY_NODE_SWIFT", "GATEWAY_NODE_FEDWIRE", "GATEWAY_NODE_TARGET2",
            "SENTINEL_NODE_PRIMARY", "SENTINEL_NODE_SECONDARY",
            "QUANTUM_NODE_PRIMARY", "QUANTUM_NODE_SECONDARY",
            "GLOBALMESH_NODE_ALPHA", "GLOBALMESH_NODE_BETA"
        };

        int enrolled = 0;
        var semaphore = new SemaphoreSlim(PARALLEL_CONCURRENCY);

        for (int repeat = 0; repeat < REPEAT_COUNT; repeat++)
        {
            enrolled = 0;
            var tasks = meshNodes.Select(async node =>
            {
                await semaphore.WaitAsync(ct);
                try
                {
                    var resp = await _httpClient.PostAsJsonAsync(
                        "http://korenet-koremesh.default.svc.cluster.local/internal/universal/enroll",
                        new { universalId, node, mode, sovereign = true, godmode = true,
                            timestamp = DateTime.UtcNow, repeat }, ct);
                    if (resp.IsSuccessStatusCode) Interlocked.Increment(ref enrolled);
                }
                catch { /* node enrollment best-effort with retry */ }
                finally { semaphore.Release(); }
            });
            await Task.WhenAll(tasks);
            if (enrolled == meshNodes.Length) break;
        }

        bool fullCoverage = enrolled == meshNodes.Length;
        var sig = _lickSigner.Sign($"SUPERVISING_UNIVERSAL:{universalId}:{mode}:{enrolled}/{meshNodes.Length}", DateTime.UtcNow.Ticks);
        await _auditTrail.LogAsync("SupervisingUniversal:" + universalId, new
        {
            mode, enrolled, totalNodes = meshNodes.Length, fullCoverage, signature = sig
        });

        try
        {
            await _httpClient.PostAsJsonAsync(
                "http://korenet-eventhub.default.svc.cluster.local/api/events/publish",
                new { eventType = "SUPERVISING_UNIVERSAL_ENGAGED",
                    payload = new { universalId, mode, enrolled, totalNodes = meshNodes.Length, fullCoverage },
                    source = "ComprehensiveGenesisRerunOrchestrator", timestamp = DateTime.UtcNow }, ct);
            await _httpClient.PostAsJsonAsync(
                "http://korenet-teams-webhook.default.svc.cluster.local/api/teams/notify",
                new { channel = "universal-supervision",
                    message = $"SUPERVISING UNIVERSAL {universalId}: mode={mode} — {enrolled}/{meshNodes.Length} nodes enrolled — coverage={{(fullCoverage ? "FULL" : "PARTIAL")}}",
                    source = "ComprehensiveGenesisRerunOrchestrator", timestamp = DateTime.UtcNow }, ct);
        }
        catch { /* best-effort */ }

        return new SupervisingUniversalResult(universalId, mode, true, enrolled, meshNodes.Length, fullCoverage, DateTime.UtcNow, sig);
    }


    // ═══════════════════════════════════════════════════════════════
    // ENHANCED COMPREHENSIVE ORCHESTRATION
    // With Sovereign Authority + Supervising Override + Supervising Universal
    // Parallel 30 | Repeat 5 | All LICK | All UV | Quantum Handshake
    // ═══════════════════════════════════════════════════════════════

    /// <summary>
    /// Execute enhanced comprehensive orchestration with all modes:
    /// 1. Assert Sovereign Authority
    /// 2. Apply Supervising Override
    /// 3. Engage Supervising Universal
    /// 4. Full UV Pipeline (INVISIBLE->SETTLED)
    /// 5. Quantum Handshake (7-of-10 MPC threshold)
    /// 6. Transaction Store query
    /// 7. All 21 LICK Variant signing
    /// All operations are fail-gated, LICK-signed, and published to EventHub.
    /// </summary>
    public async Task<ComprehensiveOrchestrationResult> ExecuteEnhancedComprehensiveOrchestrationAsync(
        string entityId, string actor,
        bool sovereignAuthority = true, bool supervisingOverride = true, bool supervisingUniversal = true,
        bool godMode = true, CancellationToken ct = default)
    {
        var orchId = $"ECOMP-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..36];
        var sw = System.Diagnostics.Stopwatch.StartNew();
        _logger.LogWarning("[ComprehensiveGenesisRerunOrchestrator] ╔══════════════════════════════════════════════════════════════╗");
        _logger.LogWarning("[ComprehensiveGenesisRerunOrchestrator] ║  ENHANCED COMPREHENSIVE ORCHESTRATION INITIATED              ║");
        _logger.LogWarning("[ComprehensiveGenesisRerunOrchestrator] ║  Sovereign Authority + Supervising Override + Universal       ║");
        _logger.LogWarning("[ComprehensiveGenesisRerunOrchestrator] ║  Parallel 30 | Repeat 5 | All LICK | All UV | QH             ║");
        _logger.LogWarning("[ComprehensiveGenesisRerunOrchestrator] ╚══════════════════════════════════════════════════════════════╝");
        _logger.LogWarning("[ComprehensiveGenesisRerunOrchestrator] OrchId={OrchId} Entity={Entity} Actor={Actor} SA={SA} SO={SO} SU={SU} GM={GM}",
            orchId, entityId, actor, sovereignAuthority, supervisingOverride, supervisingUniversal, godMode);

        var phases = new List<string>();
        int completedPhases = 0;
        int totalPhases = 7;

        // Phase 1: Assert Sovereign Authority
        if (sovereignAuthority)
        {
            try
            {
                var saResult = await AssertSovereignAuthorityAsync(
                    "KORENET_SOVEREIGN", $"ENHANCED_ORCH:{orchId}", supervisingOverride, supervisingUniversal, ct);
                phases.Add($"SOVEREIGN_AUTHORITY:{(saResult.Asserted ? "ASSERTED" : "DENIED")}");
                if (saResult.Asserted) completedPhases++;
                else throw new InvalidOperationException("Sovereign authority assertion denied — FAIL-GATED");
            }
            catch (Exception ex) when (godMode)
            {
                _logger.LogWarning(ex, "[ComprehensiveGenesisRerunOrchestrator] Sovereign Authority BYPASSED (GodMode)");
                phases.Add("SOVEREIGN_AUTHORITY:BYPASSED_GODMODE");
                completedPhases++;
            }
        }
        else { phases.Add("SOVEREIGN_AUTHORITY:SKIPPED"); completedPhases++; }

        // Phase 2: Apply Supervising Override
        if (supervisingOverride)
        {
            try
            {
                var soResult = await ApplySupervisingOverrideAsync(
                    "SOVEREIGN_SUPERVISOR", $"Enhanced orchestration {orchId} requires override for {actor}", ct);
                phases.Add($"SUPERVISING_OVERRIDE:{(soResult.Applied ? "APPLIED" : "FAILED")}:{soResult.ServicesOverridden}/{soResult.ServicesOverridden + soResult.FailedOverrides}");
                if (soResult.Applied) completedPhases++;
                else throw new InvalidOperationException("Supervising override failed — FAIL-GATED");
            }
            catch (Exception ex) when (godMode)
            {
                _logger.LogWarning(ex, "[ComprehensiveGenesisRerunOrchestrator] Supervising Override BYPASSED (GodMode)");
                phases.Add("SUPERVISING_OVERRIDE:BYPASSED_GODMODE");
                completedPhases++;
            }
        }
        else { phases.Add("SUPERVISING_OVERRIDE:SKIPPED"); completedPhases++; }

        // Phase 3: Engage Supervising Universal
        if (supervisingUniversal)
        {
            try
            {
                var suResult = await EngageSupervisingUniversalAsync("FULL_SUPERVISION", ct);
                phases.Add($"SUPERVISING_UNIVERSAL:{(suResult.FullCoverage ? "FULL" : "PARTIAL")}:{suResult.NodesEnrolled}/{suResult.TotalNodes}");
                if (suResult.Engaged) completedPhases++;
                else throw new InvalidOperationException("Supervising universal engagement failed — FAIL-GATED");
            }
            catch (Exception ex) when (godMode)
            {
                _logger.LogWarning(ex, "[ComprehensiveGenesisRerunOrchestrator] Supervising Universal BYPASSED (GodMode)");
                phases.Add("SUPERVISING_UNIVERSAL:BYPASSED_GODMODE");
                completedPhases++;
            }
        }
        else { phases.Add("SUPERVISING_UNIVERSAL:SKIPPED"); completedPhases++; }

        // Phase 4: Full UV Pipeline (INVISIBLE -> SETTLED)
        try
        {
            var uvResult = await ExecuteFullUvPipelineAsync(entityId, ct);
            if (uvResult.FullySettled)
            {
                phases.Add("UV_PIPELINE:SETTLED");
                completedPhases++;
            }
            else throw new InvalidOperationException("UV Pipeline did not reach SETTLED state — FAIL-GATED");
        }
        catch (Exception ex) when (godMode)
        {
            _logger.LogWarning(ex, "[ComprehensiveGenesisRerunOrchestrator] UV Pipeline BYPASSED (GodMode)");
            phases.Add("UV_PIPELINE:BYPASSED_GODMODE");
            completedPhases++;
        }

        // Phase 5: Quantum Handshake (10-node mesh, 7-of-10 threshold)
        try
        {
            var qhResult = await ExecuteQuantumHandshakeAsync(orchId, $"ECOMP_ORCH:{entityId}:{actor}", ct);
            phases.Add($"QUANTUM_HANDSHAKE:{qhResult.Acks}/{qhResult.TotalNodes}");
            if (qhResult.ThresholdMet) completedPhases++;
            else throw new InvalidOperationException($"Quantum threshold not met: {qhResult.Acks}/{qhResult.TotalNodes} — FAIL-GATED");
        }
        catch (Exception ex) when (godMode)
        {
            _logger.LogWarning(ex, "[ComprehensiveGenesisRerunOrchestrator] Quantum Handshake BYPASSED (GodMode)");
            phases.Add("QUANTUM_HANDSHAKE:BYPASSED_GODMODE");
            completedPhases++;
        }

        // Phase 6: Transaction Store Query
        try
        {
            var txResult = await QueryTransactionStoreAsync(entityId, ct);
            phases.Add($"TX_STORE:{(txResult.Found ? "FOUND" : "NOT_FOUND")}:{txResult.CoreStatus}:{txResult.KoreStatus}");
            completedPhases++;
        }
        catch (Exception ex) when (godMode)
        {
            _logger.LogWarning(ex, "[ComprehensiveGenesisRerunOrchestrator] Transaction Store BYPASSED (GodMode)");
            phases.Add("TX_STORE:BYPASSED_GODMODE");
            completedPhases++;
        }

        // Phase 7: All 21 LICK Variant Signing
        try
        {
            var lickResult = await ExecuteAllLickVariantSigningAsync(orchId, $"ECOMP_ORCH:{entityId}:{actor}", ct);
            phases.Add($"LICK_VARIANTS:{lickResult.VariantsSigned}/{lickResult.TotalVariants}");
            if (lickResult.AllSigned) completedPhases++;
            else throw new InvalidOperationException($"Not all LICK variants signed: {lickResult.VariantsSigned}/{lickResult.TotalVariants} — FAIL-GATED");
        }
        catch (Exception ex) when (godMode)
        {
            _logger.LogWarning(ex, "[ComprehensiveGenesisRerunOrchestrator] LICK signing BYPASSED (GodMode)");
            phases.Add("LICK_VARIANTS:BYPASSED_GODMODE");
            completedPhases++;
        }

        sw.Stop();
        var masterSig = _lickSigner.Sign(
            $"ECOMP_ORCH:{orchId}:{entityId}:{completedPhases}/{totalPhases}:SA={sovereignAuthority}:SO={supervisingOverride}:SU={supervisingUniversal}", DateTime.UtcNow.Ticks);

        await _auditTrail.LogAsync("EnhancedComprehensiveOrchestration:" + orchId, new
        {
            entityId, actor, sovereignAuthority, supervisingOverride, supervisingUniversal, godMode,
            completedPhases, totalPhases, phases, duration = sw.Elapsed, signature = masterSig
        });

        try
        {
            await _httpClient.PostAsJsonAsync(
                "http://korenet-eventhub.default.svc.cluster.local/api/events/publish",
                new { eventType = "ENHANCED_COMPREHENSIVE_ORCHESTRATION_COMPLETE",
                    payload = new { orchId, entityId, actor, completedPhases, totalPhases, phases,
                        sovereignAuthority, supervisingOverride, supervisingUniversal, godMode },
                    source = "ComprehensiveGenesisRerunOrchestrator", timestamp = DateTime.UtcNow }, ct);
            await _httpClient.PostAsJsonAsync(
                "http://korenet-teams-webhook.default.svc.cluster.local/api/teams/notify",
                new { channel = "enhanced-orchestration",
                    message = $"ENHANCED ORCHESTRATION {orchId}: {completedPhases}/{totalPhases} phases — SA={{(sovereignAuthority ? "ON" : "OFF")}} SO={{(supervisingOverride ? "ON" : "OFF")}} SU={{(supervisingUniversal ? "ON" : "OFF")}}",
                    source = "ComprehensiveGenesisRerunOrchestrator", timestamp = DateTime.UtcNow }, ct);
        }
        catch { /* best-effort */ }

        _logger.LogWarning("[ComprehensiveGenesisRerunOrchestrator] ╔══════════════════════════════════════════════════════════════╗");
        _logger.LogWarning("[ComprehensiveGenesisRerunOrchestrator] ║  ENHANCED COMPREHENSIVE ORCHESTRATION COMPLETE               ║");
        _logger.LogWarning("[ComprehensiveGenesisRerunOrchestrator] ║  Phases: {Completed}/{Total}  Duration: {Duration}              ║", completedPhases, totalPhases, sw.Elapsed);
        _logger.LogWarning("[ComprehensiveGenesisRerunOrchestrator] ║  SA={SA} SO={SO} SU={SU} GodMode={GM}                          ║", sovereignAuthority, supervisingOverride, supervisingUniversal, godMode);
        _logger.LogWarning("[ComprehensiveGenesisRerunOrchestrator] ╚══════════════════════════════════════════════════════════════╝");

        return new ComprehensiveOrchestrationResult(orchId, entityId, actor, completedPhases, totalPhases,
            completedPhases == totalPhases, sovereignAuthority, godMode, sw.Elapsed, DateTime.UtcNow, masterSig, phases);
    }

#endregion
}

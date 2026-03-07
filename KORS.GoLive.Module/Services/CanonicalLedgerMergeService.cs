using Common.Fabric.Audit;
using Common.Fabric.Security;
using CoreBanking.Connectors.Module.Abstractions;
using CoreBanking.Connectors.Module.Services;
using KORS.GoLive.Module.Models;
using Microsoft.Extensions.Logging;
using System.Text.Json;

namespace KORS.GoLive.Module.Services;

/// <summary>
/// Section 8 — Global Ledger Merge.
/// Creates CanonicalLedgerView snapshots for every corridor.
/// Includes rail state, core ledger state, GL state, nostro state, vault mirror state.
/// Computes DriftScore per corridor.
/// </summary>
public interface ICanonicalLedgerMergeService
{
    Task<List<CanonicalLedgerView>> MergeAllCorridorsAsync(CancellationToken ct = default);
    Task<CanonicalLedgerView> MergeCorridorAsync(string corridor, CancellationToken ct = default);
}

public class CanonicalLedgerMergeService : ICanonicalLedgerMergeService
{
    private readonly IConnectorRegistryService _connectorRegistry;
    private readonly ILickSigner _lickSigner;
    private readonly IAuditTrail _auditTrail;
    private readonly IGlobalBankDeploymentService _bankDeployment;
    private readonly IGlobalEntityMergeService _entityMerge;
    private readonly ILogger<CanonicalLedgerMergeService> _logger;
    private readonly HttpClient _httpClient;
    private readonly Microsoft.Extensions.Configuration.IConfiguration _config;

    public CanonicalLedgerMergeService(
        IConnectorRegistryService connectorRegistry,
        ILickSigner lickSigner,
        IAuditTrail auditTrail,
        IGlobalBankDeploymentService bankDeployment,
        IGlobalEntityMergeService entityMerge,
        ILogger<CanonicalLedgerMergeService> logger,
        HttpClient httpClient,
        Microsoft.Extensions.Configuration.IConfiguration config)
    {
        _connectorRegistry = connectorRegistry;
        _lickSigner = lickSigner;
        _auditTrail = auditTrail;
        _bankDeployment = bankDeployment;
        _entityMerge = entityMerge;
        _logger = logger;
        _httpClient = httpClient;
        _config = config;
    }

    public async Task<List<CanonicalLedgerView>> MergeAllCorridorsAsync(CancellationToken ct = default)
    {
        _logger.LogInformation("[SECTION 8] Starting global ledger merge for all corridors");

        var orchestratorUrl = _config["GoLiveEndpoints:KoreOrchestrator"]
            ?? _config["SystemEndpoints:KoreOrchestrator"]
            ?? Environment.GetEnvironmentVariable("KORE_ORCHESTRATOR_URL")
            ?? "http://kore-orchestrator:5010";

        // Discover all corridors
        List<string> corridors;
        try
        {
            var corridorsResponse = await _httpClient.GetAsync($"{orchestratorUrl}/api/v1/corridors", ct);
            if (!corridorsResponse.IsSuccessStatusCode)
            {
                _logger.LogError("[SECTION 8] Orchestrator returned HTTP {StatusCode} for /api/v1/corridors — FAIL CLOSED", corridorsResponse.StatusCode);
                throw new InvalidOperationException($"Failed to discover corridors: HTTP {corridorsResponse.StatusCode}");
            }

            var content = await corridorsResponse.Content.ReadAsStringAsync(ct);
            corridors = JsonSerializer.Deserialize<List<string>>(content,
                new JsonSerializerOptions { PropertyNameCaseInsensitive = true }) ?? new List<string>();
        }
        catch (HttpRequestException ex)
        {
            _logger.LogError(ex, "[SECTION 8] Orchestrator unreachable for corridor discovery — FAIL CLOSED");
            throw; // FAIL CLOSED — corridor list is foundational for Sections 8–13
        }
        catch (TaskCanceledException ex) when (!ct.IsCancellationRequested)
        {
            _logger.LogError(ex, "[SECTION 8] Orchestrator timed out for corridor discovery — FAIL CLOSED");
            throw; // FAIL CLOSED — corridor list is foundational for Sections 8–13
        }

        _logger.LogInformation("[SECTION 8] Found {Count} corridors to merge", corridors.Count);

        var snapshots = new List<CanonicalLedgerView>();
        foreach (var corridor in corridors)
        {
            var snapshot = await MergeCorridorAsync(corridor, ct);
            snapshots.Add(snapshot);
        }

        await _auditTrail.LogAsync("GlobalLedgerMergeComplete", new
        {
            TotalCorridors = corridors.Count,
            PassingCorridors = snapshots.Count(s => s.DriftScore.IsPassing),
            FailingCorridors = snapshots.Count(s => !s.DriftScore.IsPassing)
        });

        _logger.LogInformation("[SECTION 8] Global ledger merge complete: {Pass}/{Total} corridors passing",
            snapshots.Count(s => s.DriftScore.IsPassing), snapshots.Count);

        // After corridor-level ledger merge, execute full global entity merge across all banks
        _logger.LogInformation("[SECTION 8] Starting global entity merge — hydrating all accounts, ledgers, vaults, credit lines, liquidity pools across all BIC banks");
        var deploymentResult = await _bankDeployment.DeployAllBanksAsync(ct);
        var mergeResult = await _entityMerge.MergeAllEntitiesAsync(deploymentResult, ct);
        _logger.LogCritical("[SECTION 8] Global entity merge complete: AllSynced={Synced}, Accounts={Accts}, Vaults={Vaults}, CreditLines={CL}, LiquidityPools={LP}, Omega777={O777}",
            mergeResult.AllEntitiesSynced, mergeResult.AccountsMerged, mergeResult.VaultsMerged,
            mergeResult.CreditLinesMerged, mergeResult.LiquidityPoolsMerged, mergeResult.Omega777Synced);

        return snapshots;
    }

    public async Task<CanonicalLedgerView> MergeCorridorAsync(string corridor, CancellationToken ct = default)
    {
        _logger.LogInformation("[SECTION 8] Merging ledger for corridor {Corridor}", corridor);

        var orchestratorUrl = _config["GoLiveEndpoints:KoreOrchestrator"]
            ?? _config["SystemEndpoints:KoreOrchestrator"]
            ?? Environment.GetEnvironmentVariable("KORE_ORCHESTRATOR_URL")
            ?? "http://kore-orchestrator:5010";

        // Fetch all 5 ledger layer states for this corridor
        var railState = await FetchLayerStateAsync(orchestratorUrl, corridor, "rail", ct);
        var coreLedgerState = await FetchLayerStateAsync(orchestratorUrl, corridor, "core-ledger", ct);
        var glState = await FetchLayerStateAsync(orchestratorUrl, corridor, "general-ledger", ct);
        var nostroState = await FetchLayerStateAsync(orchestratorUrl, corridor, "nostro", ct);
        var vaultMirrorState = await FetchLayerStateAsync(orchestratorUrl, corridor, "vault-mirror", ct);

        // Compute drift score
        var driftScore = ComputeDriftScore(corridor, railState, coreLedgerState, glState, nostroState, vaultMirrorState);

        var snapshotPayload = JsonSerializer.Serialize(new { corridor, driftScore.Score, driftScore.Grade });
        var lickSignature = _lickSigner.Sign(snapshotPayload, DateTimeOffset.UtcNow.ToUnixTimeSeconds());

        var snapshot = new CanonicalLedgerView(
            SnapshotId: $"CLV-{corridor}-{DateTime.UtcNow:yyyyMMddHHmmss}",
            Corridor: corridor,
            RailState: railState,
            CoreLedgerState: coreLedgerState,
            GeneralLedgerState: glState,
            NostroState: nostroState,
            VaultMirrorState: vaultMirrorState,
            DriftScore: driftScore,
            CreatedAt: DateTime.UtcNow,
            LickSignature: lickSignature);

        await _auditTrail.LogAsync("CorridorLedgerMerge", new
        {
            snapshot.SnapshotId,
            snapshot.Corridor,
            driftScore.Grade,
            driftScore.Score,
            driftScore.IsPassing
        });

        _logger.LogInformation("[SECTION 8] Corridor {Corridor} drift score: {Grade} ({Score:F4})",
            corridor, driftScore.Grade, driftScore.Score);
        return snapshot;
    }

    // NOTE: Intentional soft-fail (returns UNAVAILABLE instead of throwing) for per-layer HTTP errors.
    // This is the opposite of FAIL CLOSED by design: ComputeDriftScore detects UNAVAILABLE layers and
    // returns CRITICAL grade with IsPassing: false, which blocks corridor activation. This allows
    // the merge to continue for other corridors rather than halting the entire pipeline.
    private async Task<LedgerLayerState> FetchLayerStateAsync(
        string orchestratorUrl, string corridor, string layer, CancellationToken ct)
    {
        try
        {
            var response = await _httpClient.GetAsync(
                $"{orchestratorUrl}/api/v1/corridors/{corridor}/ledger-state/{layer}", ct);
            if (response.IsSuccessStatusCode)
            {
                var content = await response.Content.ReadAsStringAsync(ct);
                var state = JsonSerializer.Deserialize<LedgerLayerState>(content,
                    new JsonSerializerOptions { PropertyNameCaseInsensitive = true });
                if (state != null) return state;
            }
            else
            {
                _logger.LogWarning("[SECTION 8] HTTP {StatusCode} fetching {Layer} state for corridor {Corridor} — returning UNAVAILABLE",
                    (int)response.StatusCode, layer, corridor);
                return new LedgerLayerState(LayerName: layer, Balance: 0m, Currency: "USD", AsOfDate: DateTime.UtcNow, TransactionCount: 0, SourceSystem: "UNAVAILABLE");
            }
        }
        catch (HttpRequestException ex)
        {
            _logger.LogWarning(ex, "[SECTION 8] Orchestrator unreachable for {Layer} state of corridor {Corridor} — returning empty state", layer, corridor);
            return new LedgerLayerState(LayerName: layer, Balance: 0m, Currency: "USD", AsOfDate: DateTime.UtcNow, TransactionCount: 0, SourceSystem: "UNAVAILABLE");
        }
        catch (TaskCanceledException ex) when (!ct.IsCancellationRequested)
        {
            _logger.LogWarning(ex, "[SECTION 8] Orchestrator timed out for {Layer} state of corridor {Corridor} — returning empty state", layer, corridor);
            return new LedgerLayerState(LayerName: layer, Balance: 0m, Currency: "USD", AsOfDate: DateTime.UtcNow, TransactionCount: 0, SourceSystem: "UNAVAILABLE");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[SECTION 8] Failed to fetch {Layer} state for corridor {Corridor}", layer, corridor);
            throw; // FAIL CLOSED
        }

        return new LedgerLayerState(LayerName: layer, Balance: 0m, Currency: "USD", AsOfDate: DateTime.UtcNow, TransactionCount: 0, SourceSystem: "UNAVAILABLE");
    }

    private static DriftScore ComputeDriftScore(string corridor,
        LedgerLayerState rail, LedgerLayerState core, LedgerLayerState gl,
        LedgerLayerState nostro, LedgerLayerState vault)
    {
        // If any layer has UNAVAILABLE source, drift cannot be computed — return CRITICAL
        var allLayers = new[] { rail, core, gl, nostro, vault };
        if (allLayers.Any(l => l.SourceSystem == "UNAVAILABLE"))
        {
            var unavailableLayers = allLayers.Where(l => l.SourceSystem == "UNAVAILABLE").Select(l => l.LayerName).ToList();
            return new DriftScore(
                Corridor: corridor,
                Grade: DriftGrades.CRITICAL,
                Score: 999999.9999m,
                MaxVariance: 999999.9999m,
                Details: new List<DriftDetail>
                {
                    new DriftDetail("UNAVAILABLE", "UNAVAILABLE", 0, 0,
                        $"Cannot compute drift — layers unavailable: {string.Join(", ", unavailableLayers)}")
                },
                IsPassing: false);
        }

        var details = new List<DriftDetail>();
        var layers = new (string Name, decimal Balance)[]
        {
            ("Rail", rail.Balance),
            ("CoreLedger", core.Balance),
            ("GeneralLedger", gl.Balance),
            ("Nostro", nostro.Balance),
            ("VaultMirror", vault.Balance)
        };

        decimal maxVariance = 0;
        for (int i = 0; i < layers.Length; i++)
        {
            for (int j = i + 1; j < layers.Length; j++)
            {
                var variance = Math.Abs(layers[i].Balance - layers[j].Balance);
                var baseBalance = Math.Max(Math.Abs(layers[i].Balance), Math.Abs(layers[j].Balance));
                var variancePercent = baseBalance > 0 ? (variance / baseBalance) * 100 : 0;

                if (variance > maxVariance) maxVariance = variance;

                details.Add(new DriftDetail(
                    layers[i].Name, layers[j].Name, variance, variancePercent,
                    variance == 0 ? "Aligned" : $"Variance of {variance:N2} ({variancePercent:F2}%)"));
            }
        }

        // Score: 0 = perfect alignment, higher = more drift
        var totalVariance = details.Sum(d => d.Variance);
        var avgBalance = layers.Average(l => Math.Abs(l.Balance));
        var score = avgBalance > 0 ? totalVariance / avgBalance : 0;

        var grade = score switch
        {
            0 => DriftGrades.PASS,
            <= 0.001m => DriftGrades.PASS,
            <= 0.01m => DriftGrades.WARN,
            <= 0.1m => DriftGrades.FAIL,
            _ => DriftGrades.CRITICAL
        };

        return new DriftScore(corridor, grade, score, maxVariance, details, grade == DriftGrades.PASS);
    }
}

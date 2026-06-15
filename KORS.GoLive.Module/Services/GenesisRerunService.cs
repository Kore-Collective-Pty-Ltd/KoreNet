using Common.Fabric.Audit;
using Common.Fabric.Security;
using KORS.GoLive.Module.Models;
using Microsoft.Extensions.Logging;
using System.Text.Json;

namespace KORS.GoLive.Module.Services;

/// <summary>
/// Section 7 — Genesis Rerun.
/// Recomputes liquidity positions, corridor balances, and vault mirrors.
/// Generates LICK-signed GenesisCompletionReport.
/// </summary>
public interface IGenesisRerunService
{
    Task<GenesisCompletionReport> ExecuteGenesisRerunAsync(DateTime genesisTimestamp, CancellationToken ct = default);
}

public class GenesisRerunService : IGenesisRerunService
{
    private readonly ILickSigner _lickSigner;
    private readonly IAuditTrail _auditTrail;
    private readonly ILogger<GenesisRerunService> _logger;
    private readonly HttpClient _httpClient;
    private readonly Microsoft.Extensions.Configuration.IConfiguration _config;

    public GenesisRerunService(
        ILickSigner lickSigner,
        IAuditTrail auditTrail,
        ILogger<GenesisRerunService> logger,
        HttpClient httpClient,
        Microsoft.Extensions.Configuration.IConfiguration config)
    {
        _lickSigner = lickSigner;
        _auditTrail = auditTrail;
        _logger = logger;
        _httpClient = httpClient;
        _config = config;
    }

    public async Task<GenesisCompletionReport> ExecuteGenesisRerunAsync(
        DateTime genesisTimestamp, CancellationToken ct = default)
    {
        _logger.LogInformation("[SECTION 7] Starting genesis rerun from {Genesis}", genesisTimestamp);

        var orchestratorUrl = _config["GoLiveEndpoints:KoreOrchestrator"]
            ?? _config["SystemEndpoints:KoreOrchestrator"]
            ?? Environment.GetEnvironmentVariable("KORE_ORCHESTRATOR_URL")
            ?? "http://kore-orchestrator:5010";

        var liquidityPositions = new Dictionary<string, decimal>();
        var corridorBalances = new Dictionary<string, decimal>();
        var vaultMirrorStates = new Dictionary<string, decimal>();
        long totalRecomputed = 0;

        // 1. Recompute liquidity positions
        _logger.LogInformation("[SECTION 7] Recomputing liquidity positions");
        try
        {
            var liquidityResponse = await _httpClient.PostAsync(
                $"{orchestratorUrl}/api/v1/genesis/liquidity/recompute",
                new StringContent($"{{\"genesisTimestamp\":\"{genesisTimestamp:O}\"}}", System.Text.Encoding.UTF8, "application/json"), ct);

            if (liquidityResponse.IsSuccessStatusCode)
            {
                var liquidityContent = await liquidityResponse.Content.ReadAsStringAsync(ct);
                liquidityPositions = JsonSerializer.Deserialize<Dictionary<string, decimal>>(liquidityContent,
                    new JsonSerializerOptions { PropertyNameCaseInsensitive = true }) ?? new Dictionary<string, decimal>();
            }
            else
            {
                _logger.LogWarning("[SECTION 7] Liquidity recompute returned HTTP {StatusCode} — proceeding with empty positions", liquidityResponse.StatusCode);
            }
        }
        catch (HttpRequestException ex)
        {
            _logger.LogWarning(ex, "[SECTION 7] Orchestrator unreachable for liquidity recompute — proceeding with empty positions");
        }
        catch (TaskCanceledException ex) when (!ct.IsCancellationRequested)
        {
            _logger.LogWarning(ex, "[SECTION 7] Orchestrator timed out for liquidity recompute — proceeding with empty positions");
        }
        _logger.LogInformation("[SECTION 7] Recomputed {Count} liquidity positions", liquidityPositions.Count);

        // 2. Recompute corridor balances
        _logger.LogInformation("[SECTION 7] Recomputing corridor balances");
        try
        {
            var corridorResponse = await _httpClient.PostAsync(
                $"{orchestratorUrl}/api/v1/genesis/corridors/recompute",
                new StringContent($"{{\"genesisTimestamp\":\"{genesisTimestamp:O}\"}}", System.Text.Encoding.UTF8, "application/json"), ct);

            if (corridorResponse.IsSuccessStatusCode)
            {
                var corridorContent = await corridorResponse.Content.ReadAsStringAsync(ct);
                corridorBalances = JsonSerializer.Deserialize<Dictionary<string, decimal>>(corridorContent,
                    new JsonSerializerOptions { PropertyNameCaseInsensitive = true }) ?? new Dictionary<string, decimal>();
            }
            else
            {
                _logger.LogWarning("[SECTION 7] Corridor balance recompute returned HTTP {StatusCode} — proceeding with empty balances", corridorResponse.StatusCode);
            }
        }
        catch (HttpRequestException ex)
        {
            _logger.LogWarning(ex, "[SECTION 7] Orchestrator unreachable for corridor balance recompute — proceeding with empty balances");
        }
        catch (TaskCanceledException ex) when (!ct.IsCancellationRequested)
        {
            _logger.LogWarning(ex, "[SECTION 7] Orchestrator timed out for corridor balance recompute — proceeding with empty balances");
        }
        _logger.LogInformation("[SECTION 7] Recomputed {Count} corridor balances", corridorBalances.Count);

        // 3. Recompute vault mirrors
        _logger.LogInformation("[SECTION 7] Recomputing vault mirrors");
        try
        {
            var vaultResponse = await _httpClient.PostAsync(
                $"{orchestratorUrl}/api/v1/genesis/vaults/recompute",
                new StringContent($"{{\"genesisTimestamp\":\"{genesisTimestamp:O}\"}}", System.Text.Encoding.UTF8, "application/json"), ct);

            if (vaultResponse.IsSuccessStatusCode)
            {
                var vaultContent = await vaultResponse.Content.ReadAsStringAsync(ct);
                vaultMirrorStates = JsonSerializer.Deserialize<Dictionary<string, decimal>>(vaultContent,
                    new JsonSerializerOptions { PropertyNameCaseInsensitive = true }) ?? new Dictionary<string, decimal>();
            }
            else
            {
                _logger.LogWarning("[SECTION 7] Vault mirror recompute returned HTTP {StatusCode} — proceeding with empty states", vaultResponse.StatusCode);
            }
        }
        catch (HttpRequestException ex)
        {
            _logger.LogWarning(ex, "[SECTION 7] Orchestrator unreachable for vault mirror recompute — proceeding with empty states");
        }
        catch (TaskCanceledException ex) when (!ct.IsCancellationRequested)
        {
            _logger.LogWarning(ex, "[SECTION 7] Orchestrator timed out for vault mirror recompute — proceeding with empty states");
        }
        _logger.LogInformation("[SECTION 7] Recomputed {Count} vault mirror states", vaultMirrorStates.Count);

        // 4. Count total transactions recomputed
        try
        {
            var countResponse = await _httpClient.GetAsync(
                $"{orchestratorUrl}/api/v1/genesis/transaction-count?from={genesisTimestamp:O}", ct);
            if (countResponse.IsSuccessStatusCode)
            {
                var countContent = await countResponse.Content.ReadAsStringAsync(ct);
                long.TryParse(countContent.Trim('"'), out totalRecomputed);
            }
        }
        catch (HttpRequestException ex)
        {
            _logger.LogWarning(ex, "[SECTION 7] Orchestrator unreachable for transaction count — proceeding with zero");
        }
        catch (TaskCanceledException ex) when (!ct.IsCancellationRequested)
        {
            _logger.LogWarning(ex, "[SECTION 7] Orchestrator timed out for transaction count — proceeding with zero");
        }

        // Generate and sign report
        var reportPayload = JsonSerializer.Serialize(new
        {
            liquidityPositions,
            corridorBalances,
            vaultMirrorStates,
            totalRecomputed,
            completionTime = DateTime.UtcNow
        });
        var lickSignature = _lickSigner.Sign(reportPayload, DateTimeOffset.UtcNow.ToUnixTimeSeconds());

        // IsComplete only if ALL three recomputation steps returned data (AND logic)
        var isComplete = liquidityPositions.Count > 0 && corridorBalances.Count > 0 && vaultMirrorStates.Count > 0;

        if (!isComplete)
        {
            _logger.LogError("[SECTION 7] Genesis rerun incomplete — liquidity: {Liq}, corridors: {Cor}, vaults: {Vlt}. FAIL CLOSED",
                liquidityPositions.Count, corridorBalances.Count, vaultMirrorStates.Count);
            throw new InvalidOperationException(
                $"GO-LIVE HALTED: Genesis rerun incomplete — liquidity positions: {liquidityPositions.Count}, corridor balances: {corridorBalances.Count}, vault mirrors: {vaultMirrorStates.Count}");
        }

        var report = new GenesisCompletionReport(
            ReportId: $"GCR-{DateTime.UtcNow:yyyyMMddHHmmss}",
            GenesisTimestamp: genesisTimestamp,
            CompletionTimestamp: DateTime.UtcNow,
            LiquidityPositions: liquidityPositions,
            CorridorBalances: corridorBalances,
            VaultMirrorStates: vaultMirrorStates,
            TotalTransactionsRecomputed: totalRecomputed,
            IsComplete: isComplete,
            LickSignature: lickSignature);

        await _auditTrail.LogAsync("GenesisRerunComplete", new
        {
            report.ReportId,
            report.TotalTransactionsRecomputed,
            LiquidityCount = liquidityPositions.Count,
            CorridorCount = corridorBalances.Count,
            VaultCount = vaultMirrorStates.Count
        });

        _logger.LogInformation("[SECTION 7] Genesis rerun complete: {Total} transactions recomputed", totalRecomputed);
        return report;
    }
}

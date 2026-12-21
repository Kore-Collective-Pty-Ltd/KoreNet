using Common.Fabric.Audit;
using Common.Fabric.Security;
using KORS.GoLive.Module.Models;
using Microsoft.Extensions.Logging;
using System.Text.Json;

namespace KORS.GoLive.Module.Services;

/// <summary>
/// Section 13 — Corridor Re-Activation.
/// For each corridor: if DriftScore == PASS and parity validated and Sentinel approval granted,
/// set Corridor.ExecutionEnabled = TRUE.
/// </summary>
public interface ICorridorActivationService
{
    Task<List<CorridorActivationResult>> ActivateCorridorsAsync(
        List<CanonicalLedgerView> snapshots,
        List<ParityValidationResult> parityResults,
        CancellationToken ct = default);
}

public class CorridorActivationService : ICorridorActivationService
{
    private readonly ILickSigner _lickSigner;
    private readonly IAuditTrail _auditTrail;
    private readonly ILogger<CorridorActivationService> _logger;
    private readonly HttpClient _httpClient;
    private readonly Microsoft.Extensions.Configuration.IConfiguration _config;

    public CorridorActivationService(
        ILickSigner lickSigner,
        IAuditTrail auditTrail,
        ILogger<CorridorActivationService> logger,
        HttpClient httpClient,
        Microsoft.Extensions.Configuration.IConfiguration config)
    {
        _lickSigner = lickSigner;
        _auditTrail = auditTrail;
        _logger = logger;
        _httpClient = httpClient;
        _config = config;
    }

    public async Task<List<CorridorActivationResult>> ActivateCorridorsAsync(
        List<CanonicalLedgerView> snapshots,
        List<ParityValidationResult> parityResults,
        CancellationToken ct = default)
    {
        _logger.LogInformation("[SECTION 13] Starting corridor re-activation for {Count} corridors", snapshots.Count);

        var orchestratorUrl = _config["GoLiveEndpoints:KoreOrchestrator"]
            ?? _config["SystemEndpoints:KoreOrchestrator"]
            ?? Environment.GetEnvironmentVariable("KORE_ORCHESTRATOR_URL")
            ?? "http://kore-orchestrator:5010";

        var sentinelUrl = _config["GoLiveEndpoints:SentinelEngine"]
            ?? _config["SystemEndpoints:SentinelEngine"]
            ?? Environment.GetEnvironmentVariable("SENTINEL_ENGINE_URL")
            ?? "http://sentinel-engine:5004";

        var results = new List<CorridorActivationResult>();
        var parityLookup = parityResults.ToDictionary(p => p.Corridor);

        foreach (var snapshot in snapshots)
        {
            var corridor = snapshot.Corridor;
            var driftPassing = snapshot.DriftScore.IsPassing;
            var driftGrade = snapshot.DriftScore.Grade;

            // Check parity validation
            var parityValidated = parityLookup.TryGetValue(corridor, out var parity) && parity.AllConverged;

            // Request Sentinel approval
            bool sentinelApproved = false;
            try
            {
                var approvalTs = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var approvalPayload = JsonSerializer.Serialize(new
                {
                    corridor,
                    driftGrade,
                    driftPassing,
                    parityValidated,
                    requestType = "CORRIDOR_ACTIVATION",
                    lickSignature = _lickSigner.Sign($"SENTINEL_APPROVAL:{corridor}", approvalTs),
                    lickTimestamp = approvalTs
                });
                var approvalContent = new StringContent(approvalPayload, System.Text.Encoding.UTF8, "application/json");
                var approvalResponse = await _httpClient.PostAsync(
                    $"{sentinelUrl}/api/v1/approvals/corridor-activation", approvalContent, ct);

                if (approvalResponse.IsSuccessStatusCode)
                {
                    var responseContent = await approvalResponse.Content.ReadAsStringAsync(ct);
                    var approval = JsonSerializer.Deserialize<SentinelApprovalResponse>(responseContent,
                        new JsonSerializerOptions { PropertyNameCaseInsensitive = true });
                    sentinelApproved = approval?.Approved ?? false;
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[SECTION 13] Sentinel approval request failed for corridor {Corridor}", corridor);
                // FAIL CLOSED — no Sentinel approval means no activation
            }

            var canActivate = driftPassing && parityValidated && sentinelApproved;
            string? blockReason = null;

            if (!canActivate)
            {
                var reasons = new List<string>();
                if (!driftPassing) reasons.Add($"DriftScore={driftGrade} (not PASS)");
                if (!parityValidated) reasons.Add("Parity not validated");
                if (!sentinelApproved) reasons.Add("Sentinel approval not granted");
                blockReason = string.Join("; ", reasons);
                _logger.LogWarning("[SECTION 13] Corridor {Corridor} BLOCKED: {Reason}", corridor, blockReason);
            }
            else
            {
                // Activate the corridor
                var activateTs = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var activationPayload = JsonSerializer.Serialize(new
                {
                    corridor,
                    executionEnabled = true,
                    lickSignature = _lickSigner.Sign($"CORRIDOR_ACTIVATE:{corridor}", activateTs),
                    lickTimestamp = activateTs
                });
                var activationContent = new StringContent(activationPayload, System.Text.Encoding.UTF8, "application/json");
                var activationResponse = await _httpClient.PostAsync(
                    $"{orchestratorUrl}/api/v1/corridors/{corridor}/activate", activationContent, ct);

                if (!activationResponse.IsSuccessStatusCode)
                {
                    canActivate = false;
                    blockReason = $"Activation API returned HTTP {activationResponse.StatusCode}";
                    _logger.LogError("[SECTION 13] Failed to activate corridor {Corridor}: {Reason}",
                        corridor, blockReason);
                }
                else
                {
                    _logger.LogInformation("[SECTION 13] Corridor {Corridor} ACTIVATED", corridor);
                }
            }

            var resultTs = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var resultSignature = _lickSigner.Sign(
                $"CORRIDOR_RESULT:{corridor}:{canActivate}", resultTs);

            results.Add(new CorridorActivationResult(
                Corridor: corridor,
                ExecutionEnabled: canActivate,
                DriftGrade: driftGrade,
                ParityValidated: parityValidated,
                SentinelApproved: sentinelApproved,
                ActivatedAt: DateTime.UtcNow,
                LickSignature: resultSignature,
                BlockReason: blockReason));
        }

        var activated = results.Count(r => r.ExecutionEnabled);
        await _auditTrail.LogAsync("CorridorActivationComplete", new
        {
            TotalCorridors = results.Count,
            ActivatedCorridors = activated,
            BlockedCorridors = results.Count - activated,
            BlockReasons = results.Where(r => !r.ExecutionEnabled).Select(r => new { r.Corridor, r.BlockReason })
        });

        _logger.LogInformation("[SECTION 13] Corridor activation complete: {Activated}/{Total} activated",
            activated, results.Count);
        return results;
    }

    private record SentinelApprovalResponse(bool Approved, string? Reason);
}

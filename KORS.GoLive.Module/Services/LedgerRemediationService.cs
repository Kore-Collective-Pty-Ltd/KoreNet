using Common.Fabric.Audit;
using Common.Fabric.Security;
using CoreBanking.Connectors.Module.Services;
using KORS.GoLive.Module.Models;
using Microsoft.Extensions.Logging;
using System.Text.Json;

namespace KORS.GoLive.Module.Services;

/// <summary>
/// Section 9 — Ledger Remediation.
/// Resolves detected drift across all repair classes:
/// settled rail not posted, core posted but GL missing, nostro mismatch,
/// suspense accumulation, vault mirror drift, clearing queue failures.
/// Executes repair workflows using adapters.
/// </summary>
public interface ILedgerRemediationService
{
    Task<LedgerRemediationResult> RemediateCorridorAsync(string corridor, DriftScore driftScore, CancellationToken ct = default);
    Task<List<LedgerRemediationResult>> RemediateAllAsync(List<CanonicalLedgerView> snapshots, CancellationToken ct = default);
}

public class LedgerRemediationService : ILedgerRemediationService
{
    private readonly IConnectorRegistryService _connectorRegistry;
    private readonly ILickSigner _lickSigner;
    private readonly IAuditTrail _auditTrail;
    private readonly ILogger<LedgerRemediationService> _logger;
    private readonly HttpClient _httpClient;
    private readonly Microsoft.Extensions.Configuration.IConfiguration _config;

    public LedgerRemediationService(
        IConnectorRegistryService connectorRegistry,
        ILickSigner lickSigner,
        IAuditTrail auditTrail,
        ILogger<LedgerRemediationService> logger,
        HttpClient httpClient,
        Microsoft.Extensions.Configuration.IConfiguration config)
    {
        _connectorRegistry = connectorRegistry;
        _lickSigner = lickSigner;
        _auditTrail = auditTrail;
        _logger = logger;
        _httpClient = httpClient;
        _config = config;
    }

    public async Task<List<LedgerRemediationResult>> RemediateAllAsync(
        List<CanonicalLedgerView> snapshots, CancellationToken ct = default)
    {
        _logger.LogInformation("[SECTION 9] Starting ledger remediation for {Count} corridors", snapshots.Count);

        var results = new List<LedgerRemediationResult>();

        // Remediate ALL corridors — force local posting and global sweep require
        // running repair discovery across every corridor regardless of drift grade.
        // Previously only drifting corridors were remediated, but production genesis
        // requires proactive repair of orphaned settlements, nostro mismatches, etc.
        _logger.LogInformation("[SECTION 9] Running forced remediation on ALL {Count} corridors (force local post + global sweep)", snapshots.Count);

        foreach (var snapshot in snapshots)
        {
            var result = await RemediateCorridorAsync(snapshot.Corridor, snapshot.DriftScore, ct);
            results.Add(result);
        }

        await _auditTrail.LogAsync("LedgerRemediationComplete", new
        {
            TotalCorridors = snapshots.Count,
            TotalRepairs = results.Sum(r => r.TotalRepairs),
            SuccessfulRepairs = results.Sum(r => r.SuccessfulRepairs),
            FailedRepairs = results.Sum(r => r.FailedRepairs)
        });

        return results;
    }

    public async Task<LedgerRemediationResult> RemediateCorridorAsync(
        string corridor, DriftScore driftScore, CancellationToken ct = default)
    {
        _logger.LogInformation("[SECTION 9] Remediating corridor {Corridor} (grade: {Grade})",
            corridor, driftScore.Grade);

        var orchestratorUrl = _config["GoLiveEndpoints:KoreOrchestrator"]
            ?? _config["SystemEndpoints:KoreOrchestrator"]
            ?? Environment.GetEnvironmentVariable("KORE_ORCHESTRATOR_URL")
            ?? "http://kore-orchestrator:5010";

        var repairs = new List<RepairAction>();

        // Execute repairs for each repair class
        var repairClasses = new[]
        {
            RepairClasses.SETTLED_RAIL_NOT_POSTED,
            RepairClasses.CORE_POSTED_GL_MISSING,
            RepairClasses.NOSTRO_MISMATCH,
            RepairClasses.SUSPENSE_ACCUMULATION,
            RepairClasses.VAULT_MIRROR_DRIFT,
            RepairClasses.CLEARING_QUEUE_FAILURE,
            RepairClasses.TRANSACTION_REPAIR,
            RepairClasses.ORPHANED_POSTING,
            RepairClasses.FX_SETTLEMENT_MISMATCH,
            RepairClasses.INFINITY_CREDIT_LINE_UNLOCK,
            RepairClasses.OMEGA_CREDIT_LINE_UNLOCK,
            RepairClasses.INFINITY_LIQUIDITY_CORRIDOR,
            RepairClasses.OMEGA_LIQUIDITY_CORRIDOR,
            RepairClasses.INFINITY_PRESETTLEMENT,
            RepairClasses.OMEGA_PRESETTLEMENT
        };

        foreach (var repairClass in repairClasses)
        {
            try
            {
                // Discover items needing repair for this class
                var discoverResponse = await _httpClient.GetAsync(
                    $"{orchestratorUrl}/api/v1/corridors/{corridor}/remediation/discover/{repairClass}", ct);

                if (!discoverResponse.IsSuccessStatusCode)
                {
                    throw new InvalidOperationException(
                        $"Repair discovery for class {repairClass} in corridor {corridor} returned HTTP {discoverResponse.StatusCode}.");
                }

                var content = await discoverResponse.Content.ReadAsStringAsync(ct);
                var repairItems = JsonSerializer.Deserialize<List<RepairItem>>(content,
                    new JsonSerializerOptions { PropertyNameCaseInsensitive = true }) ?? new List<RepairItem>();

                _logger.LogInformation("[SECTION 9] Found {Count} items for repair class {Class} in corridor {Corridor}",
                    repairItems.Count, repairClass, corridor);

                foreach (var item in repairItems)
                {
                    try
                    {
                        // Execute repair via orchestrator
                        var repairPayload = JsonSerializer.Serialize(new
                        {
                            corridor,
                            repairClass,
                            transactionId = item.TransactionId,
                            accountId = item.AccountId,
                            action = item.SuggestedAction
                        });

                        var repairSignature = _lickSigner.Sign(repairPayload, DateTimeOffset.UtcNow.ToUnixTimeSeconds());
                        var repairContent = new StringContent(
                            JsonSerializer.Serialize(new
                            {
                                corridor,
                                repairClass,
                                transactionId = item.TransactionId,
                                accountId = item.AccountId,
                                action = item.SuggestedAction,
                                lickSignature = repairSignature
                            }),
                            System.Text.Encoding.UTF8, "application/json");

                        var repairResponse = await _httpClient.PostAsync(
                            $"{orchestratorUrl}/api/v1/corridors/{corridor}/remediation/execute", repairContent, ct);

                        if (!repairResponse.IsSuccessStatusCode)
                        {
                            throw new InvalidOperationException(
                                $"Repair execution for class {repairClass} in corridor {corridor} returned HTTP {repairResponse.StatusCode}.");
                        }

                        repairs.Add(new RepairAction(
                            RepairId: $"RPR-{Guid.NewGuid():N}",
                            RepairClass: repairClass,
                            Description: item.Description,
                            TransactionId: item.TransactionId,
                            AccountId: item.AccountId,
                            Success: true,
                            ErrorMessage: null,
                            ExecutedAt: DateTime.UtcNow));
                    }
                    catch (Exception ex)
                    {
                        _logger.LogError(ex, "[SECTION 9] Repair failed for transaction {TransactionId}", item.TransactionId);
                        repairs.Add(new RepairAction(
                            RepairId: $"RPR-{Guid.NewGuid():N}",
                            RepairClass: repairClass,
                            Description: item.Description,
                            TransactionId: item.TransactionId,
                            AccountId: item.AccountId,
                            Success: false,
                            ErrorMessage: ex.Message,
                            ExecutedAt: DateTime.UtcNow));
                        throw;
                    }
                }
            }
            catch (HttpRequestException ex)
            {
                _logger.LogError(ex, "[SECTION 9] Orchestrator unreachable for repair class {Class} in corridor {Corridor} — FAIL CLOSED", repairClass, corridor);
                throw new InvalidOperationException(
                    $"Orchestrator unreachable for repair class {repairClass} in corridor {corridor}.", ex);
            }
            catch (TaskCanceledException ex) when (!ct.IsCancellationRequested)
            {
                _logger.LogError(ex, "[SECTION 9] Orchestrator timed out for repair class {Class} in corridor {Corridor} — FAIL CLOSED", repairClass, corridor);
                throw new InvalidOperationException(
                    $"Orchestrator timed out for repair class {repairClass} in corridor {corridor}.", ex);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[SECTION 9] Failed to process repair class {Class} for corridor {Corridor}",
                    repairClass, corridor);
                throw; // FAIL CLOSED
            }
        }

        var resultPayload = JsonSerializer.Serialize(new { corridor, repairs = repairs.Count });
        var lickSignature = _lickSigner.Sign(resultPayload, DateTimeOffset.UtcNow.ToUnixTimeSeconds());

        var result = new LedgerRemediationResult(
            RemediationId: $"REM-{corridor}-{DateTime.UtcNow:yyyyMMddHHmmss}",
            Corridor: corridor,
            Repairs: repairs,
            TotalRepairs: repairs.Count,
            SuccessfulRepairs: repairs.Count(r => r.Success),
            FailedRepairs: repairs.Count(r => !r.Success),
            ExecutedAt: DateTime.UtcNow,
            LickSignature: lickSignature);

        if (result.FailedRepairs > 0)
        {
            throw new InvalidOperationException(
                $"Ledger remediation failed for corridor {corridor}: {result.FailedRepairs} repairs failed.");
        }

        await _auditTrail.LogAsync("CorridorRemediation", new
        {
            result.RemediationId,
            result.Corridor,
            result.TotalRepairs,
            result.SuccessfulRepairs,
            result.FailedRepairs
        });

        _logger.LogInformation("[SECTION 9] Corridor {Corridor} remediation: {Success}/{Total} repairs successful",
            corridor, result.SuccessfulRepairs, result.TotalRepairs);
        return result;
    }

    private record RepairItem(string TransactionId, string AccountId, string Description, string SuggestedAction);
}

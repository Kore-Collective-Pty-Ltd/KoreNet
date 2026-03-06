using Common.Fabric.Audit;
using Common.Fabric.Security;
using KORS.GoLive.Module.Models;
using Microsoft.Extensions.Logging;
using System.Text.Json;

namespace KORS.GoLive.Module.Services;

/// <summary>
/// Section 10 — Global Payment Recovery Sweep.
/// Locates all unresolved transactions, gathers evidence artifacts,
/// requests missing artifacts from institutions, retries posting workflows,
/// and updates CanonicalLedgerView after repairs.
/// </summary>
public interface IGlobalPaymentRecoveryService
{
    Task<PaymentRecoveryResult> ExecuteRecoverySweepAsync(CancellationToken ct = default);
}

public class GlobalPaymentRecoveryService : IGlobalPaymentRecoveryService
{
    private readonly ILickSigner _lickSigner;
    private readonly IAuditTrail _auditTrail;
    private readonly ILogger<GlobalPaymentRecoveryService> _logger;
    private readonly HttpClient _httpClient;
    private readonly Microsoft.Extensions.Configuration.IConfiguration _config;

    public GlobalPaymentRecoveryService(
        ILickSigner lickSigner,
        IAuditTrail auditTrail,
        ILogger<GlobalPaymentRecoveryService> logger,
        HttpClient httpClient,
        Microsoft.Extensions.Configuration.IConfiguration config)
    {
        _lickSigner = lickSigner;
        _auditTrail = auditTrail;
        _logger = logger;
        _httpClient = httpClient;
        _config = config;
    }

    public async Task<PaymentRecoveryResult> ExecuteRecoverySweepAsync(CancellationToken ct = default)
    {
        _logger.LogInformation("[SECTION 10] Starting global payment recovery sweep");

        var orchestratorUrl = _config["GoLiveEndpoints:KoreOrchestrator"]
            ?? _config["SystemEndpoints:KoreOrchestrator"]
            ?? Environment.GetEnvironmentVariable("KORE_ORCHESTRATOR_URL")
            ?? "http://kore-orchestrator:5010";

        // 1. Locate all unresolved transactions
        List<UnresolvedTransaction> unresolvedItems;
        try
        {
            var unresolvedResponse = await _httpClient.GetAsync(
                $"{orchestratorUrl}/api/v1/recovery/unresolved-transactions", ct);
            if (!unresolvedResponse.IsSuccessStatusCode)
            {
                _logger.LogWarning("[SECTION 10] Orchestrator returned HTTP {StatusCode} for unresolved-transactions — proceeding with empty list", unresolvedResponse.StatusCode);
                unresolvedItems = new List<UnresolvedTransaction>();
            }
            else
            {
                var content = await unresolvedResponse.Content.ReadAsStringAsync(ct);
                unresolvedItems = JsonSerializer.Deserialize<List<UnresolvedTransaction>>(content,
                    new JsonSerializerOptions { PropertyNameCaseInsensitive = true }) ?? new List<UnresolvedTransaction>();
            }
        }
        catch (HttpRequestException ex)
        {
            _logger.LogWarning(ex, "[SECTION 10] Orchestrator unreachable for unresolved-transactions — proceeding with empty list");
            unresolvedItems = new List<UnresolvedTransaction>();
        }

        _logger.LogInformation("[SECTION 10] Found {Count} unresolved transactions", unresolvedItems.Count);

        var actions = new List<RecoveryAction>();
        int recovered = 0, pending = 0, failed = 0;

        foreach (var item in unresolvedItems)
        {
            try
            {
                // 2. Gather evidence artifacts
                var artifactResponse = await _httpClient.GetAsync(
                    $"{orchestratorUrl}/api/v1/recovery/{item.TransactionId}/artifacts", ct);
                bool hasArtifacts = artifactResponse.IsSuccessStatusCode;

                string? artifactRequestId = null;
                if (!hasArtifacts)
                {
                    // 3. Request missing artifacts from institutions
                    var requestPayload = JsonSerializer.Serialize(new
                    {
                        transactionId = item.TransactionId,
                        institutionId = item.InstitutionId,
                        artifactType = item.MissingArtifactType
                    });
                    var requestContent = new StringContent(requestPayload, System.Text.Encoding.UTF8, "application/json");
                    var artifactRequestResponse = await _httpClient.PostAsync(
                        $"{orchestratorUrl}/api/v1/recovery/{item.TransactionId}/request-artifacts", requestContent, ct);

                    if (artifactRequestResponse.IsSuccessStatusCode)
                    {
                        var reqContent = await artifactRequestResponse.Content.ReadAsStringAsync(ct);
                        var reqResult = JsonSerializer.Deserialize<ArtifactRequestResponse>(reqContent,
                            new JsonSerializerOptions { PropertyNameCaseInsensitive = true });
                        artifactRequestId = reqResult?.RequestId;
                    }
                }

                // 4. Retry posting workflows where allowed
                if (item.CanRetryPosting)
                {
                    var retryPayload = JsonSerializer.Serialize(new
                    {
                        transactionId = item.TransactionId,
                        accountId = item.AccountId,
                        lickSignature = _lickSigner.Sign($"RETRY:{item.TransactionId}:{DateTime.UtcNow:O}", DateTimeOffset.UtcNow.ToUnixTimeSeconds())
                    });
                    var retryContent = new StringContent(retryPayload, System.Text.Encoding.UTF8, "application/json");
                    var retryResponse = await _httpClient.PostAsync(
                        $"{orchestratorUrl}/api/v1/recovery/{item.TransactionId}/retry-posting", retryContent, ct);

                    if (retryResponse.IsSuccessStatusCode)
                    {
                        recovered++;
                        actions.Add(new RecoveryAction(
                            $"RCV-{Guid.NewGuid():N}", item.TransactionId, "RETRY_POSTING",
                            true, null, artifactRequestId, DateTime.UtcNow));
                    }
                    else
                    {
                        failed++;
                        actions.Add(new RecoveryAction(
                            $"RCV-{Guid.NewGuid():N}", item.TransactionId, "RETRY_POSTING",
                            false, $"HTTP {retryResponse.StatusCode}", artifactRequestId, DateTime.UtcNow));
                    }
                }
                else
                {
                    pending++;
                    actions.Add(new RecoveryAction(
                        $"RCV-{Guid.NewGuid():N}", item.TransactionId, "ARTIFACT_REQUEST",
                        true, null, artifactRequestId, DateTime.UtcNow));
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[SECTION 10] Recovery failed for transaction {TransactionId}", item.TransactionId);
                failed++;
                actions.Add(new RecoveryAction(
                    $"RCV-{Guid.NewGuid():N}", item.TransactionId, "RECOVERY_FAILED",
                    false, ex.Message, null, DateTime.UtcNow));
            }
        }

        // 5. Update CanonicalLedgerView after repairs
        try
        {
            var updatePayload = JsonSerializer.Serialize(new { recoveredCount = recovered, timestamp = DateTime.UtcNow });
            var updateContent = new StringContent(updatePayload, System.Text.Encoding.UTF8, "application/json");
            await _httpClient.PostAsync($"{orchestratorUrl}/api/v1/recovery/update-ledger-view", updateContent, ct);
        }
        catch (HttpRequestException ex)
        {
            _logger.LogWarning(ex, "[SECTION 10] Orchestrator unreachable for update-ledger-view — continuing");
        }

        var resultPayload = JsonSerializer.Serialize(new { unresolvedItems.Count, recovered, pending, failed });
        var lickSignature = _lickSigner.Sign(resultPayload, DateTimeOffset.UtcNow.ToUnixTimeSeconds());

        var result = new PaymentRecoveryResult(
            RecoveryId: $"GRC-{DateTime.UtcNow:yyyyMMddHHmmss}",
            TotalUnresolved: unresolvedItems.Count,
            RecoveredCount: recovered,
            PendingCount: pending,
            FailedCount: failed,
            Actions: actions,
            ExecutedAt: DateTime.UtcNow,
            LickSignature: lickSignature);

        await _auditTrail.LogAsync("GlobalPaymentRecoveryComplete", new
        {
            result.RecoveryId,
            result.TotalUnresolved,
            result.RecoveredCount,
            result.PendingCount,
            result.FailedCount
        });

        _logger.LogInformation("[SECTION 10] Payment recovery complete: {Recovered} recovered, {Pending} pending, {Failed} failed",
            recovered, pending, failed);
        return result;
    }

    private record UnresolvedTransaction(
        string TransactionId, string AccountId, string InstitutionId,
        string MissingArtifactType, bool CanRetryPosting, string Reason);

    private record ArtifactRequestResponse(string RequestId);
}

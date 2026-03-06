using Common.Fabric.Audit;
using Common.Fabric.Security;
using Common.Fabric.Services.Sentinel;
using KORS.GoLive.Module.Models;
using Microsoft.Extensions.Logging;
using System.Text.Json;

namespace KORS.GoLive.Module.Services;

/// <summary>
/// Section 10 — Global Payment Recovery Sweep.
/// Locates all unresolved transactions, gathers evidence artifacts,
/// requests missing artifacts from institutions, retries posting via
/// ForceLocalPostingService (reconciled force-post + global sweep),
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
    private readonly IForceLocalPostingService _forceLocalPostingService;

    public GlobalPaymentRecoveryService(
        ILickSigner lickSigner,
        IAuditTrail auditTrail,
        ILogger<GlobalPaymentRecoveryService> logger,
        HttpClient httpClient,
        Microsoft.Extensions.Configuration.IConfiguration config,
        IForceLocalPostingService forceLocalPostingService)
    {
        _lickSigner = lickSigner;
        _auditTrail = auditTrail;
        _logger = logger;
        _httpClient = httpClient;
        _config = config;
        _forceLocalPostingService = forceLocalPostingService;
    }

    public async Task<PaymentRecoveryResult> ExecuteRecoverySweepAsync(CancellationToken ct = default)
    {
        _logger.LogInformation("[SECTION 10] Starting global payment recovery sweep (reconciled with ForceLocalPostingService)");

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
        var forcePostResults = new List<ForcePostRecoveryDetail>();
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

                // 4. Retry posting via ForceLocalPostingService (reconciled workflow)
                if (item.CanRetryPosting)
                {
                    _logger.LogInformation(
                        "[SECTION 10] Executing force local posting for transaction {TransactionId} (certificate: {CertificateId})",
                        item.TransactionId, item.CertificateId);

                    var forcePostRequest = new ForceLocalPostingRequest
                    {
                        CertificateId = item.CertificateId,
                        Force = true,
                        Reason = $"Global sweep recovery: {item.Reason}",
                        SlaMinutes = 15,
                        RequestedBy = "GLOBAL_RECOVERY_SWEEP",
                        CorrelationId = $"GRC-{item.TransactionId}",
                        Metadata = new Dictionary<string, object>
                        {
                            ["transactionId"] = item.TransactionId,
                            ["accountId"] = item.AccountId,
                            ["institutionId"] = item.InstitutionId,
                            ["artifactRequestId"] = artifactRequestId ?? "",
                            ["sweepSource"] = "SECTION_10_GLOBAL_RECOVERY"
                        }
                    };

                    var forcePostResult = await _forceLocalPostingService.ExecuteForceLocalPostingAsync(
                        forcePostRequest, "GLOBAL_RECOVERY_SWEEP", ct);

                    forcePostResults.Add(new ForcePostRecoveryDetail(
                        item.TransactionId,
                        item.CertificateId,
                        forcePostResult.ExecutionId,
                        forcePostResult.Success,
                        forcePostResult.State.ToString(),
                        forcePostResult.PostingInstructionId,
                        forcePostResult.SlaBreached,
                        forcePostResult.DispatchedChannels,
                        forcePostResult.ErrorCode,
                        forcePostResult.ErrorMessage));

                    if (forcePostResult.Success)
                    {
                        recovered++;
                        actions.Add(new RecoveryAction(
                            $"RCV-{Guid.NewGuid():N}", item.TransactionId, "FORCE_LOCAL_POST",
                            true, null, artifactRequestId, DateTime.UtcNow));

                        _logger.LogInformation(
                            "[SECTION 10] Force local posting succeeded for {TransactionId} — execution: {ExecutionId}, instruction: {InstructionId}",
                            item.TransactionId, forcePostResult.ExecutionId, forcePostResult.PostingInstructionId);
                    }
                    else
                    {
                        failed++;
                        var errorDetail = forcePostResult.ErrorMessage ?? forcePostResult.State.ToString();
                        actions.Add(new RecoveryAction(
                            $"RCV-{Guid.NewGuid():N}", item.TransactionId, "FORCE_LOCAL_POST",
                            false, $"ForcePost {forcePostResult.State}: {errorDetail}", artifactRequestId, DateTime.UtcNow));

                        _logger.LogWarning(
                            "[SECTION 10] Force local posting failed for {TransactionId} — state: {State}, error: {Error}",
                            item.TransactionId, forcePostResult.State, errorDetail);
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

        // Sign result with consistent LICK body (no embedded DateTime)
        var resultTs = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        var resultBody = $"RECOVERY_SWEEP:{unresolvedItems.Count}:{recovered}:{pending}:{failed}";
        var lickSignature = _lickSigner.Sign(resultBody, resultTs);

        var result = new PaymentRecoveryResult(
            RecoveryId: $"GRC-{DateTime.UtcNow:yyyyMMddHHmmss}",
            TotalUnresolved: unresolvedItems.Count,
            RecoveredCount: recovered,
            PendingCount: pending,
            FailedCount: failed,
            Actions: actions,
            ExecutedAt: DateTime.UtcNow,
            LickSignature: lickSignature,
            ForcePostDetails: forcePostResults);

        await _auditTrail.LogAsync("GlobalPaymentRecoveryComplete", new
        {
            result.RecoveryId,
            result.TotalUnresolved,
            result.RecoveredCount,
            result.PendingCount,
            result.FailedCount,
            ForcePostExecutions = forcePostResults.Count,
            ForcePostSucceeded = forcePostResults.Count(r => r.Success),
            ForcePostFailed = forcePostResults.Count(r => !r.Success)
        });

        _logger.LogInformation(
            "[SECTION 10] Payment recovery complete: {Recovered} recovered, {Pending} pending, {Failed} failed, {ForcePostCount} force-post executions",
            recovered, pending, failed, forcePostResults.Count);
        return result;
    }

    private record UnresolvedTransaction(
        string TransactionId, string AccountId, string InstitutionId,
        string MissingArtifactType, bool CanRetryPosting, string Reason,
        string CertificateId);

    private record ArtifactRequestResponse(string RequestId);
}

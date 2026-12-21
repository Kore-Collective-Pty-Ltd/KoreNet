using Common.Fabric.Audit;
using Common.Fabric.Security;
using KORS.GoLive.Module.Models;
using Microsoft.Extensions.Logging;
using System.Text.Json;

namespace KORS.GoLive.Module.Services;

/// <summary>
/// Section 11 — Bank Artifact Automation.
/// Enables artifact request workflows for bank slips, MT103/MT910 confirmations,
/// settlement confirmations, and nostro statements.
/// Automates request generation, routes to InstitutionalAuthorityProfiles, tracks SLA responses.
/// </summary>
public interface IBankArtifactAutomationService
{
    Task<List<ArtifactRequest>> AutomateArtifactRequestsAsync(CancellationToken ct = default);
    Task<ArtifactRequest> RequestArtifactAsync(string transactionId, string artifactType, string institutionId, CancellationToken ct = default);
}

public class BankArtifactAutomationService : IBankArtifactAutomationService
{
    private readonly IInstitutionalAuthorityService _authorityService;
    private readonly ILickSigner _lickSigner;
    private readonly IAuditTrail _auditTrail;
    private readonly ILogger<BankArtifactAutomationService> _logger;
    private readonly HttpClient _httpClient;
    private readonly Microsoft.Extensions.Configuration.IConfiguration _config;

    public BankArtifactAutomationService(
        IInstitutionalAuthorityService authorityService,
        ILickSigner lickSigner,
        IAuditTrail auditTrail,
        ILogger<BankArtifactAutomationService> logger,
        HttpClient httpClient,
        Microsoft.Extensions.Configuration.IConfiguration config)
    {
        _authorityService = authorityService;
        _lickSigner = lickSigner;
        _auditTrail = auditTrail;
        _logger = logger;
        _httpClient = httpClient;
        _config = config;
    }

    public async Task<List<ArtifactRequest>> AutomateArtifactRequestsAsync(CancellationToken ct = default)
    {
        _logger.LogInformation("[SECTION 11] Starting bank artifact automation");

        var orchestratorUrl = _config["GoLiveEndpoints:KoreOrchestrator"]
            ?? _config["SystemEndpoints:KoreOrchestrator"]
            ?? Environment.GetEnvironmentVariable("KORE_ORCHESTRATOR_URL")
            ?? "http://kore-orchestrator:5010";

        // Discover all transactions missing artifacts
        List<MissingArtifactItem> missingItems;
        try
        {
            var response = await _httpClient.GetAsync(
                $"{orchestratorUrl}/api/v1/artifacts/missing", ct);
            if (!response.IsSuccessStatusCode)
            {
                throw new InvalidOperationException(
                    $"Artifact discovery returned HTTP {response.StatusCode}.");
            }
            else
            {
                var content = await response.Content.ReadAsStringAsync(ct);
                missingItems = JsonSerializer.Deserialize<List<MissingArtifactItem>>(content,
                    new JsonSerializerOptions { PropertyNameCaseInsensitive = true }) ?? new List<MissingArtifactItem>();
            }
        }
        catch (HttpRequestException ex)
        {
            _logger.LogError(ex, "[SECTION 11] Orchestrator unreachable for artifacts/missing — FAIL CLOSED");
            throw new InvalidOperationException("Orchestrator unreachable for missing artifact discovery.", ex);
        }

        _logger.LogInformation("[SECTION 11] Found {Count} missing artifacts to request", missingItems.Count);

        var requests = new List<ArtifactRequest>();
        foreach (var item in missingItems)
        {
            try
            {
                var request = await RequestArtifactAsync(item.TransactionId, item.ArtifactType, item.InstitutionId, ct);
                requests.Add(request);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[SECTION 11] Failed to request artifact for transaction {TransactionId}",
                    item.TransactionId);
                throw; // FAIL CLOSED
            }
        }

        await _auditTrail.LogAsync("BankArtifactAutomationComplete", new
        {
            TotalRequests = requests.Count,
            PendingRequests = requests.Count(r => r.Status == ArtifactRequestStatuses.SENT),
            Timestamp = DateTime.UtcNow
        });

        _logger.LogInformation("[SECTION 11] Bank artifact automation complete: {Count} requests generated", requests.Count);
        return requests;
    }

    public async Task<ArtifactRequest> RequestArtifactAsync(
        string transactionId, string artifactType, string institutionId, CancellationToken ct = default)
    {
        var orchestratorUrl = _config["GoLiveEndpoints:KoreOrchestrator"]
            ?? _config["SystemEndpoints:KoreOrchestrator"]
            ?? Environment.GetEnvironmentVariable("KORE_ORCHESTRATOR_URL")
            ?? "http://kore-orchestrator:5010";

        // Get the institutional authority profile to route the request
        var profile = await _authorityService.GetProfileAsync(institutionId, ct);
        var profileId = profile?.ProfileId ?? $"UNKNOWN-{institutionId}";

        // Calculate SLA deadline (48 hours for standard artifacts)
        var slaDeadline = DateTime.UtcNow.AddHours(48);

        var requestId = $"ART-{Guid.NewGuid():N}";

        // Send the artifact request via orchestrator
        var payload = JsonSerializer.Serialize(new
        {
            requestId,
            transactionId,
            artifactType,
            institutionId,
            routedToProfileId = profileId,
            slaDeadline,
            lickSignature = _lickSigner.Sign($"ARTIFACT_REQUEST:{requestId}:{transactionId}", DateTimeOffset.UtcNow.ToUnixTimeSeconds())
        });

        var requestContent = new StringContent(payload, System.Text.Encoding.UTF8, "application/json");
        var response = await _httpClient.PostAsync(
            $"{orchestratorUrl}/api/v1/artifacts/request", requestContent, ct);

        if (!response.IsSuccessStatusCode)
        {
            throw new InvalidOperationException(
                $"Artifact request {requestId} returned HTTP {response.StatusCode}.");
        }

        var status = ArtifactRequestStatuses.SENT;
        var errorMessage = (string?)null;

        var request = new ArtifactRequest(
            RequestId: requestId,
            TransactionId: transactionId,
            ArtifactType: artifactType,
            InstitutionId: institutionId,
            RoutedToProfileId: profileId,
            Status: status,
            RequestedAt: DateTime.UtcNow,
            SlaDeadline: slaDeadline,
            FulfilledAt: null,
            ErrorMessage: errorMessage);

        await _auditTrail.LogAsync("ArtifactRequested", new
        {
            request.RequestId,
            request.TransactionId,
            request.ArtifactType,
            request.InstitutionId,
            request.Status,
            request.SlaDeadline
        });

        return request;
    }

    private record MissingArtifactItem(string TransactionId, string ArtifactType, string InstitutionId);
}

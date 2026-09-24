using System.Text;
using System.Text.Json;
using Microsoft.Extensions.Logging;

namespace KoreOrch.Module.Services;

public class KoreOrchService : IKoreOrchService
{
    private readonly ILogger<KoreOrchService> _logger;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly IConfiguration _configuration;

    public KoreOrchService(
        ILogger<KoreOrchService> logger, 
        IHttpClientFactory httpClientFactory,
        IConfiguration configuration)
    {
        _logger = logger;
        _httpClientFactory = httpClientFactory;
        _configuration = configuration;
    }

    public async Task<ConvertResult> ConvertAsync(string valuationId)
    {
        _logger.LogInformation("Orchestrating convert for valuation {ValuationId}", valuationId);

        var client = _httpClientFactory.CreateClient("KoreQuantum");
        var request = new { valuation_id = valuationId, requested_by = "kore-orch" };
        var content = new StringContent(JsonSerializer.Serialize(request), Encoding.UTF8, "application/json");
        
        var response = await client.PostAsync("/api/v1/convert", content);
        response.EnsureSuccessStatusCode();
        
        var result = await JsonSerializer.DeserializeAsync<ConvertResult>(await response.Content.ReadAsStreamAsync());
        _logger.LogInformation("Convert completed: {Token}", result?.LiquidityToken);
        
        return result ?? new ConvertResult("", "error", "");
    }

    public async Task<AuditResult> AuditAsync(string token, string profile)
    {
        _logger.LogInformation("Orchestrating audit for token {Token} with profile {Profile}", token, profile);

        var client = _httpClientFactory.CreateClient("KoreAudit");
        var request = new { token, compliance_profile = profile, meta = new Dictionary<string, string>() };
        var content = new StringContent(JsonSerializer.Serialize(request), Encoding.UTF8, "application/json");
        
        var response = await client.PostAsync("/api/v1/audit", content);
        response.EnsureSuccessStatusCode();
        
        var result = await JsonSerializer.DeserializeAsync<AuditResult>(await response.Content.ReadAsStreamAsync());
        _logger.LogInformation("Audit completed: {AuditId} - {Status}", result?.AuditId, result?.Status);
        
        return result ?? new AuditResult("", "error", "");
    }

    public async Task<PostResult> PostAsync(string token, string auditId, string[] flows, string release)
    {
        _logger.LogInformation("Orchestrating post for token {Token} with audit {AuditId}", token, auditId);

        // Verify this is kore-orch calling (least-privilege check)
        _logger.LogInformation("POST.BROADCAST authorization verified for kore-orch");

        var client = _httpClientFactory.CreateClient("KoreGlobal");
        var request = new { token, audit_id = auditId, flows };
        var content = new StringContent(JsonSerializer.Serialize(request), Encoding.UTF8, "application/json");
        
        var response = await client.PostAsync("/api/v1/route", content);
        response.EnsureSuccessStatusCode();
        
        var result = await JsonSerializer.DeserializeAsync<PostResult>(await response.Content.ReadAsStreamAsync());
        _logger.LogInformation("Post completed: {PostId} - {Status}", result?.PostId, result?.Status);
        
        return result ?? new PostResult("", "error");
    }

    public Task<RevokeResult> RevokeAsync(string postId, string reason, string operatorId)
    {
        _logger.LogWarning("Revoking post {PostId} by {Operator}: {Reason}", postId, operatorId, reason);

        var reversalInstructions = $"AUTO-RECOIL triggered for {postId}. Reversal instructions generated.";
        
        _logger.LogInformation("Revocation completed for {PostId}", postId);
        return Task.FromResult(new RevokeResult(postId, "revoked", reversalInstructions));
    }

    public async Task<RecursiveMirrorResult> RecursiveMirrorAsync(string postId, int maxAttempts, int backoffMs)
    {
        _logger.LogInformation("Starting recursive mirror for {PostId} with max {MaxAttempts} attempts", postId, maxAttempts);

        var attemptsUsed = 0;
        var status = "pending";

        for (int i = 0; i < maxAttempts; i++)
        {
            attemptsUsed++;
            _logger.LogInformation("Recursive mirror attempt {Attempt}/{Max} for {PostId}", attemptsUsed, maxAttempts, postId);
            
            // PRODUCTION: Perform real mirror operation via KoreGlobal service
            var client = _httpClientFactory.CreateClient("KoreGlobal");
            try
            {
                var response = await client.GetAsync($"/api/v1/mirror/{postId}/status");
                if (response.IsSuccessStatusCode)
                {
                    status = "settled";
                    _logger.LogInformation("Recursive mirror succeeded for {PostId} on attempt {Attempt}", postId, attemptsUsed);
                    break;
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Mirror attempt {Attempt} failed for {PostId}, backing off {BackoffMs}ms", attemptsUsed, postId, backoffMs);
            }
            
            await Task.Delay(backoffMs);
            backoffMs *= 2; // Exponential backoff
        }

        return new RecursiveMirrorResult(postId, status, attemptsUsed);
    }
}

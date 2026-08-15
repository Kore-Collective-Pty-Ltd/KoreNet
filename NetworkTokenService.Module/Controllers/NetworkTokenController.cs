using KoreNet.API.Services.AssetLifecycle;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace NetworkTokenService.Module.Controllers;

/// <summary>
/// HTTP surface over the real <see cref="INetworkTokenService"/> (source-linked from KoreNet.API).
/// Reads are open to authenticated callers; every mutation requires authorization and is
/// attributed to the caller identity, never to a caller-supplied actor string.
/// </summary>
[ApiController]
[Route("api/network-tokens")]
[Authorize]
public sealed class NetworkTokenController : ControllerBase
{
    private readonly INetworkTokenService _tokens;

    public NetworkTokenController(INetworkTokenService tokens) => _tokens = tokens;

    private string Actor => User?.Identity?.Name ?? "unknown";
    private string ActorRole => User?.FindFirst("role")?.Value ?? "unknown";
    private string Ip => HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown";
    private string CorrelationId =>
        Request.Headers["x-correlation-id"].FirstOrDefault() ?? Guid.NewGuid().ToString();

    // ---------- Reads ----------

    [HttpGet("{networkTokenId}")]
    public async Task<IActionResult> Get(string networkTokenId) =>
        Ok(await _tokens.GetTokenAsync(networkTokenId));

    [HttpGet("by-asset/{assetId}")]
    public async Task<IActionResult> GetByAsset(string assetId) =>
        Ok(await _tokens.GetTokensByAssetAsync(assetId));

    [HttpGet("{networkTokenId}/lineage")]
    public async Task<IActionResult> Lineage(string networkTokenId) =>
        Ok(await _tokens.GetTokenLineageAsync(networkTokenId));

    [HttpGet("{networkTokenId}/lifecycle-events")]
    public async Task<IActionResult> LifecycleEvents(string networkTokenId) =>
        Ok(await _tokens.GetLifecycleEventsAsync(networkTokenId));

    [HttpGet("{networkTokenId}/health")]
    public async Task<IActionResult> TokenHealth(string networkTokenId) =>
        Ok(await _tokens.EvaluateTokenHealthAsync(networkTokenId));

    [HttpGet("statistics/{assetId}")]
    public async Task<IActionResult> Statistics(string assetId) =>
        Ok(await _tokens.GetTokenStatisticsAsync(assetId));

    [HttpGet("expiring/{assetId}")]
    public async Task<IActionResult> Expiring(string assetId, [FromQuery] int withinDays = 30) =>
        Ok(await _tokens.GetExpiringTokensAsync(assetId, withinDays));

    [HttpGet("{networkTokenId}/audit-trail")]
    public async Task<IActionResult> AuditTrail(
        string networkTokenId, [FromQuery] DateTime? from, [FromQuery] DateTime? to) =>
        Ok(await _tokens.ExportTokenAuditTrailAsync(networkTokenId, from, to));

    [HttpGet("compliance-report/{assetId}")]
    public async Task<IActionResult> ComplianceReport(string assetId) =>
        Ok(await _tokens.GenerateComplianceReportAsync(assetId, Actor, ActorRole));

    [HttpPost("search")]
    public async Task<IActionResult> Search([FromBody] TokenSearchRequest request)
    {
        var (items, totalCount) = await _tokens.SearchTokensAsync(request);
        return Ok(new { items, totalCount });
    }

    // ---------- Lifecycle ----------

    [HttpPost("provision")]
    public async Task<IActionResult> Provision([FromBody] ProvisionNetworkTokenRequest request) =>
        Ok(await _tokens.ProvisionTokenAsync(request));

    [HttpPost("{networkTokenId}/activate")]
    public async Task<IActionResult> Activate(string networkTokenId) =>
        Ok(await _tokens.ActivateTokenAsync(networkTokenId, Actor, ActorRole, Ip, CorrelationId));

    [HttpPost("{networkTokenId}/suspend")]
    public async Task<IActionResult> Suspend(string networkTokenId, [FromBody] SuspendNetworkTokenRequest request) =>
        Ok(await _tokens.SuspendTokenAsync(networkTokenId, request.Reason, Actor, ActorRole, Ip, CorrelationId));

    [HttpPost("{networkTokenId}/resume")]
    public async Task<IActionResult> Resume(string networkTokenId) =>
        Ok(await _tokens.ResumeTokenAsync(networkTokenId, Actor, ActorRole, Ip, CorrelationId));

    [HttpDelete("{networkTokenId}")]
    public async Task<IActionResult> Delete(string networkTokenId, [FromQuery] string reason) =>
        Ok(await _tokens.DeleteTokenAsync(networkTokenId, reason, Actor, ActorRole, Ip, CorrelationId));

    [HttpPost("{networkTokenId}/renew")]
    public async Task<IActionResult> Renew(string networkTokenId, [FromBody] TokenRenewalRequest request) =>
        Ok(await _tokens.RenewTokenAsync(networkTokenId, request.AdditionalDays, Actor, ActorRole, Ip, CorrelationId));

    [HttpPost("{networkTokenId}/clone")]
    public async Task<IActionResult> Clone(string networkTokenId, [FromBody] TokenCloneRequest request) =>
        Ok(await _tokens.CloneTokenAsync(networkTokenId, request.TargetNetwork, request.TargetTier, Actor, ActorRole, Ip, CorrelationId));

    [HttpPost("{networkTokenId}/migrate")]
    public async Task<IActionResult> Migrate(string networkTokenId, [FromBody] TokenMigrationRequest request) =>
        Ok(await _tokens.MigrateTokenAsync(networkTokenId, request.TargetNetwork, request.PreserveState, Actor, ActorRole, Ip, CorrelationId));

    [HttpPost("{networkTokenId}/bridge")]
    public async Task<IActionResult> Bridge(
        string networkTokenId,
        [FromQuery] string targetSovereignEntityId,
        [FromQuery] string targetJurisdiction) =>
        Ok(await _tokens.BridgeTokenAsync(networkTokenId, targetSovereignEntityId, targetJurisdiction, Actor, ActorRole, Ip, CorrelationId));

    // ---------- Restrictions / metadata ----------

    [HttpPut("{networkTokenId}/domain-restrictions")]
    public async Task<IActionResult> UpdateDomains(string networkTokenId, [FromBody] UpdateDomainRestrictionsRequest request) =>
        Ok(await _tokens.UpdateDomainRestrictionsAsync(networkTokenId, request.DomainRestrictions, Actor, ActorRole, Ip, CorrelationId));

    [HttpPut("{networkTokenId}/geographic-restrictions")]
    public async Task<IActionResult> UpdateGeo(string networkTokenId, [FromBody] List<string> restrictions) =>
        Ok(await _tokens.UpdateGeographicRestrictionsAsync(networkTokenId, restrictions, Actor, ActorRole, Ip, CorrelationId));

    [HttpPut("{networkTokenId}/metadata")]
    public async Task<IActionResult> UpdateMetadata(string networkTokenId, [FromBody] Dictionary<string, object> metadata) =>
        Ok(await _tokens.UpdateMetadataAsync(networkTokenId, metadata, Actor, ActorRole, Ip, CorrelationId));

    // ---------- Cryptograms ----------

    [HttpPost("{networkTokenId}/cryptogram")]
    public async Task<IActionResult> GenerateCryptogram(
        string networkTokenId,
        [FromQuery] string transactionId,
        [FromQuery] decimal amount,
        [FromQuery] string currency) =>
        Ok(await _tokens.GenerateCryptogramAsync(networkTokenId, transactionId, amount, currency));

    [HttpPost("cryptograms/batch")]
    public async Task<IActionResult> BatchCryptograms([FromBody] BatchCryptogramRequest request) =>
        Ok(await _tokens.GenerateBatchCryptogramsAsync(request.Transactions));

    [HttpPost("{networkTokenId}/cryptogram/verify")]
    public async Task<IActionResult> VerifyCryptogram(string networkTokenId, [FromBody] CryptogramVerificationRequest request) =>
        Ok(await _tokens.VerifyCryptogramAsync(networkTokenId, request));

    // ---------- Delegation ----------

    [HttpPost("{networkTokenId}/delegate")]
    public async Task<IActionResult> Delegate(string networkTokenId, [FromBody] TokenDelegationRequest request) =>
        Ok(await _tokens.DelegateTokenAsync(networkTokenId, request, Actor, ActorRole, Ip, CorrelationId));

    [HttpDelete("{networkTokenId}/delegate/{delegateEntityId}")]
    public async Task<IActionResult> RevokeDelegation(string networkTokenId, string delegateEntityId) =>
        Ok(await _tokens.RevokeDelegationAsync(networkTokenId, delegateEntityId, Actor, ActorRole, Ip, CorrelationId));

    // ---------- Risk ----------

    [HttpPost("{networkTokenId}/evaluate-risk")]
    public async Task<IActionResult> EvaluateRisk(string networkTokenId) =>
        Ok(await _tokens.EvaluateTokenRiskAsync(networkTokenId, Actor, ActorRole, Ip, CorrelationId));

    // ---------- Batch / emergency ----------

    [HttpPost("batch/provision")]
    public async Task<IActionResult> BatchProvision([FromBody] List<ProvisionNetworkTokenRequest> requests) =>
        Ok(await _tokens.BatchProvisionAsync(requests));

    [HttpPost("batch/suspend")]
    public async Task<IActionResult> BatchSuspend([FromBody] List<string> tokenIds, [FromQuery] string reason) =>
        Ok(await _tokens.BatchSuspendAsync(tokenIds, reason, Actor, ActorRole, Ip, CorrelationId));

    [HttpPost("emergency-freeze/{assetId}")]
    public async Task<IActionResult> EmergencyFreeze(string assetId, [FromBody] EmergencyFreezeRequest request) =>
        Ok(new { frozen = await _tokens.EmergencyFreezeByAssetAsync(assetId, request.Reason, Actor, ActorRole, Ip, CorrelationId) });

    [HttpPost("emergency-unfreeze/{assetId}")]
    public async Task<IActionResult> EmergencyUnfreeze(string assetId) =>
        Ok(new { unfrozen = await _tokens.EmergencyUnfreezeByAssetAsync(assetId, Actor, ActorRole, Ip, CorrelationId) });

    [HttpPost("auto-suspend-expired/{assetId}")]
    public async Task<IActionResult> AutoSuspendExpired(string assetId) =>
        Ok(new { suspended = await _tokens.AutoSuspendExpiredTokensAsync(assetId, Actor, ActorRole, Ip, CorrelationId) });
}

using System.Net.Http.Headers;
using System.Text.Json;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace CardManagementPortal.Module.Controllers;

/// <summary>
/// KCM2 independent reconciliation and oversight surface for the Treasury Token
/// Control Plane (handoff KORENET-DLT-VAULT-KCM-DEPLOYMENT-001).
///
/// READ-ONLY by design: KCM2 compares KCM1/control-plane balances with the
/// authoritative ledgers and surfaces exceptions, backing ratios and audit
/// history. It has no endpoint that can create, mint, override or mutate an
/// authoritative balance — enforced structurally (GET-only actions).
/// </summary>
[ApiController]
[Authorize]
[Route("api/treasury-oversight")]
public sealed class TreasuryOversightController : ControllerBase
{
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly ILogger<TreasuryOversightController> _logger;

    public TreasuryOversightController(
        IHttpClientFactory httpClientFactory,
        ILogger<TreasuryOversightController> logger)
    {
        _httpClientFactory = httpClientFactory;
        _logger = logger;
    }

    /// <summary>M1-M4 classifications with authoritative underlying balances.</summary>
    [HttpGet("funds/aggregates")]
    public async Task<IActionResult> FundsAggregates(CancellationToken ct)
    {
        return await ProxyAsync("/v1/funds/aggregates", ct);
    }

    /// <summary>One monetary classification (M1|M2|M3|M4).</summary>
    [HttpGet("funds/aggregates/{classification}")]
    public async Task<IActionResult> FundsAggregate(string classification, CancellationToken ct)
    {
        var cls = classification.ToUpperInvariant();
        if (cls is not ("M1" or "M2" or "M3" or "M4"))
        {
            return BadRequest(new { error = "UNKNOWN_CLASSIFICATION" });
        }
        return await ProxyAsync($"/v1/funds/aggregates/{cls}", ct);
    }

    /// <summary>Unresolved reconciliation/financial exceptions.</summary>
    [HttpGet("reconciliation/exceptions")]
    public async Task<IActionResult> ReconciliationExceptions(
        [FromQuery] string state = "OPEN", CancellationToken ct = default)
    {
        return await ProxyAsync($"/v1/reconciliation/exceptions?state={Uri.EscapeDataString(state)}", ct);
    }

    /// <summary>Release workflow status read (mint/burn/transfer/redemption exceptions).</summary>
    [HttpGet("vault/releases")]
    public async Task<IActionResult> ListReleases(
        [FromQuery] string? state, CancellationToken ct = default)
    {
        var path = "/v1/vault/releases" + (string.IsNullOrEmpty(state) ? "" : $"?state={Uri.EscapeDataString(state)}");
        return await ProxyAsync(path, ct);
    }

    /// <summary>Single release status + immutable audit trail reference.</summary>
    [HttpGet("vault/releases/{requestId}")]
    public async Task<IActionResult> GetRelease(string requestId, CancellationToken ct)
    {
        return await ProxyAsync($"/v1/vault/releases/{Uri.EscapeDataString(requestId)}", ct);
    }

    [HttpGet("vault/releases/{requestId}/audit")]
    public async Task<IActionResult> ReleaseAudit(string requestId, CancellationToken ct)
    {
        return await ProxyAsync($"/v1/vault/releases/{Uri.EscapeDataString(requestId)}/audit", ct);
    }

    private async Task<IActionResult> ProxyAsync(string path, CancellationToken ct)
    {
        var correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault()
            ?? Guid.NewGuid().ToString("N");
        try
        {
            var client = _httpClientFactory.CreateClient("TreasuryControlPlane");
            using var request = new HttpRequestMessage(HttpMethod.Get, path);
            request.Headers.Add("X-Correlation-Id", correlationId);
            if (Request.Headers.Authorization.Count > 0)
            {
                request.Headers.Authorization =
                    AuthenticationHeaderValue.Parse(Request.Headers.Authorization.ToString());
            }
            var response = await client.SendAsync(request, ct);
            var body = await response.Content.ReadAsStringAsync(ct);
            Response.Headers["X-Correlation-Id"] = correlationId;
            return new ContentResult
            {
                Content = body,
                ContentType = "application/json",
                StatusCode = (int)response.StatusCode,
            };
        }
        catch (Exception ex)
        {
            // KCM2 oversight must never fabricate a balance — surface the failure.
            _logger.LogError(ex, "Treasury control plane unreachable for {Path}", path);
            return StatusCode(502, new
            {
                error = "CONTROL_PLANE_UNREACHABLE",
                message = "Treasury Token Control Plane is unreachable; balances cannot be verified.",
                correlation_id = correlationId,
            });
        }
    }
}

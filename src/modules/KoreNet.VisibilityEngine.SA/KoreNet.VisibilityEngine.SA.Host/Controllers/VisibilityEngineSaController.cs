using KoreNet.VisibilityEngine.SA.Core.Enums;
using KoreNet.VisibilityEngine.SA.Core.Interfaces;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using System.Text.Json;

namespace KoreNet.VisibilityEngine.SA.Host.Controllers;

[ApiController]
[Route("api/visibility")]
public class VisibilityEngineSaController : ControllerBase
{
    private readonly IApoPipeline _pipeline;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly IConfiguration _configuration;
    private readonly ILogger<VisibilityEngineSaController> _log;

    public VisibilityEngineSaController(
        IApoPipeline pipeline,
        IHttpClientFactory httpClientFactory,
        IConfiguration configuration,
        ILogger<VisibilityEngineSaController> log)
    {
        _pipeline = pipeline;
        _httpClientFactory = httpClientFactory;
        _configuration = configuration;
        _log = log;
    }

    [HttpGet("status")]
    [AllowAnonymous]
    public async Task<IActionResult> Status(CancellationToken ct) => Ok(new
    {
        module  = "visibility-engine-sa",
        status  = await ProbeKoreNetApiAsync("/health/live", ct) is null ? "degraded" : "operational",
        version = "7.7.7",
        pipeline = new[] { "VISIBLE", "DEPENDABLE", "AVAILABLE", "SPENDABLE" },
        nodeDeskCrossingRequired = true,
        sentinelEndpoint = _configuration["SENTINEL_ENDPOINT"] ?? Environment.GetEnvironmentVariable("SENTINEL_ENDPOINT")
    });

    [HttpGet("info")]
    [Authorize]
    public async Task<IActionResult> Info(CancellationToken ct) => Ok(new
    {
        module = "visibility-engine-sa",
        description = "APO pipeline state engine for SARB RTGS + PASA universal settlement. Fail-closed.",
        rails  = new[] { "SARB_RTGS_SAMOS", "PASA_UNIVERSAL" },
        governance = await ProbeKoreNetApiAsync("/api/v1/governance/sovereign/status", ct)
    });

    public record RecordVisibilityDto(Guid TenantId, Guid TransactionId, string Uetr,
        SettlementRail Rail, decimal Amount, string Currency, string? NodeDeskId, string? Actor);

    [HttpPost("record")]
    [Authorize]
    public async Task<IActionResult> Record([FromBody] RecordVisibilityDto dto, CancellationToken ct)
    {
        try
        {
            var snap = await _pipeline.RecordVisibilityAsync(new RecordVisibilityRequest(
                dto.TenantId, dto.TransactionId, dto.Uetr, dto.Rail, dto.Amount, dto.Currency,
                dto.NodeDeskId, dto.Actor ?? User?.Identity?.Name ?? "system"), ct);
            return Ok(snap);
        }
        catch (ArgumentException ex) { return BadRequest(new { error = ex.Message }); }
        catch (Exception ex)
        {
            _log.LogError(ex, "record visibility error");
            return StatusCode(502, new { error = ex.Message, failClosed = true });
        }
    }

    public record AdvanceDto(ApoState TargetState, string? RailReference, string EvidenceJson, string? Actor);

    [HttpPost("{uetr}/advance")]
    [Authorize]
    public async Task<IActionResult> Advance(string uetr, [FromBody] AdvanceDto dto, CancellationToken ct)
    {
        try
        {
            var snap = await _pipeline.AdvanceAsync(new AdvanceVisibilityRequest(
                uetr, dto.TargetState, dto.RailReference, dto.EvidenceJson,
                dto.Actor ?? User?.Identity?.Name ?? "system"), ct);
            return Ok(snap);
        }
        catch (InvalidOperationException ex) { return Conflict(new { error = ex.Message, failClosed = true }); }
        catch (Exception ex) { return StatusCode(502, new { error = ex.Message, failClosed = true }); }
    }

    [HttpPost("{uetr}/verify-node-desk")]
    [Authorize]
    public async Task<IActionResult> VerifyNodeDesk(string uetr, CancellationToken ct)
    {
        try
        {
            var snap = await _pipeline.VerifyAndPromoteToSpendableAsync(uetr, ct);
            return Ok(snap);
        }
        catch (InvalidOperationException ex) { return Conflict(new { error = ex.Message, failClosed = true }); }
        catch (Exception ex)
        {
            _log.LogError(ex, "verify node desk error for UETR {uetr}", uetr);
            return StatusCode(502, new { error = ex.Message, failClosed = true });
        }
    }

    public record BlockDto(BlockerClassification Reason, string EvidenceJson, string? Actor);

    [HttpPost("{uetr}/block")]
    [Authorize]
    public async Task<IActionResult> Block(string uetr, [FromBody] BlockDto dto, CancellationToken ct)
    {
        try
        {
            var snap = await _pipeline.BlockAsync(uetr, dto.Reason, dto.EvidenceJson,
                dto.Actor ?? User?.Identity?.Name ?? "system", ct);
            return Ok(snap);
        }
        catch (Exception ex) { return StatusCode(502, new { error = ex.Message, failClosed = true }); }
    }

    [HttpGet("{uetr}")]
    [Authorize]
    public async Task<IActionResult> Get(string uetr, CancellationToken ct)
    {
        var snap = await _pipeline.GetAsync(uetr, ct);
        return snap is null ? NotFound(new { uetr, error = "not found" }) : Ok(snap);
    }

    [HttpGet("by-state/{state}")]
    [Authorize]
    public async Task<IActionResult> ListByState(ApoState state, [FromQuery] int limit = 200, CancellationToken ct = default)
        => Ok(await _pipeline.ListByStateAsync(state, Math.Min(limit, 1000), ct));

    private async Task<object?> ProbeKoreNetApiAsync(string relativePath, CancellationToken ct)
    {
        var baseUrl = _configuration["KORENET_API_URL"] ?? Environment.GetEnvironmentVariable("KORENET_API_URL");
        if (string.IsNullOrWhiteSpace(baseUrl))
            return null;

        try
        {
            var client = _httpClientFactory.CreateClient();
            var timeoutSeconds = int.TryParse(
                _configuration["KORENET_API_TIMEOUT_SECONDS"] ?? Environment.GetEnvironmentVariable("KORENET_API_TIMEOUT_SECONDS"),
                out var parsed) ? Math.Clamp(parsed, 1, 30) : 5;
            client.Timeout = TimeSpan.FromSeconds(timeoutSeconds);
            var uri = new Uri(new Uri(baseUrl.TrimEnd('/') + "/"), relativePath.TrimStart('/'));
            using var response = await client.GetAsync(uri, ct);
            if (!response.IsSuccessStatusCode) return new { connected = false, statusCode = (int)response.StatusCode };
            var payload = await response.Content.ReadAsStringAsync(ct);
            return JsonSerializer.Deserialize<object>(payload);
        }
        catch (Exception ex)
        {
            _log.LogWarning(ex, "Failed to query KoreNet API for {Path}", relativePath);
            return new { connected = false, error = ex.Message };
        }
    }
}

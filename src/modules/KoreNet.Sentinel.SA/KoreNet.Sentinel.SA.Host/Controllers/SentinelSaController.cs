using KoreNet.Sentinel.SA.Core.Runbooks;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using System.Text.Json;

namespace KoreNet.Sentinel.SA.Host.Controllers;

[ApiController]
[Route("api/sentinel-sa")]
public sealed class SentinelSaController : ControllerBase
{
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly IConfiguration _configuration;
    private readonly ILogger<SentinelSaController> _logger;

    public SentinelSaController(
        IHttpClientFactory httpClientFactory,
        IConfiguration configuration,
        ILogger<SentinelSaController> logger)
    {
        _httpClientFactory = httpClientFactory;
        _configuration = configuration;
        _logger = logger;
    }

    [HttpGet("runbooks")]
    [AllowAnonymous]
    public IActionResult GetRunbooks() => Ok(new
    {
        source = "sentinel-sa-core",
        count = SaRunbookDefinitions.All.Count,
        items = SaRunbookDefinitions.All
    });

    [HttpGet("status")]
    [AllowAnonymous]
    public async Task<IActionResult> Status(CancellationToken ct)
    {
        var upstream = await ProbeKoreNetApiAsync("/api/v1/governance/sovereign/status", ct);
        return Ok(new
        {
            module = "sentinel-sa",
            status = upstream is null ? "degraded" : "operational",
            version = "7.7.7",
            upstream
        });
    }

    [HttpGet("mode")]
    [AllowAnonymous]
    public async Task<IActionResult> Mode(CancellationToken ct)
    {
        var mode = await ProbeKoreNetApiAsync("/api/v1/sentinel/mode", ct);
        return mode is null
            ? StatusCode(StatusCodes.Status503ServiceUnavailable, new { error = "KORENET_API_UNAVAILABLE" })
            : Ok(mode);
    }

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
            _logger.LogWarning(ex, "Failed to query KoreNet API for {Path}", relativePath);
            return new { connected = false, error = ex.Message };
        }
    }
}

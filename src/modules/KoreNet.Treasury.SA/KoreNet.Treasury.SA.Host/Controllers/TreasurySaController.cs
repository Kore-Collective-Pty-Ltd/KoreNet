using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using System.Text.Json;

namespace KoreNet.Treasury.SA.Host.Controllers;

[ApiController]
[Route("api/[controller]")]
public class TreasurySaController : ControllerBase
{
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly IConfiguration _configuration;
    private readonly ILogger<TreasurySaController> _logger;

    public TreasurySaController(
        IHttpClientFactory httpClientFactory,
        IConfiguration configuration,
        ILogger<TreasurySaController> logger)
    {
        _httpClientFactory = httpClientFactory;
        _configuration = configuration;
        _logger = logger;
    }

    [HttpGet("status")]
    [AllowAnonymous]
    public async Task<IActionResult> Status(CancellationToken ct)
    {
        var upstream = await ProbeKoreNetApiAsync("/health/live", ct);
        return Ok(new
        {
            module = "treasury-sa",
            status = upstream is null ? "degraded" : "operational",
            version = "7.7.7",
            upstream = upstream ?? new { connected = false },
            endpoints = new
            {
                treasury = _configuration["TREASURY_ENDPOINT"] ?? Environment.GetEnvironmentVariable("TREASURY_ENDPOINT"),
                sentinel = _configuration["SENTINEL_ENDPOINT"] ?? Environment.GetEnvironmentVariable("SENTINEL_ENDPOINT")
            }
        });
    }

    [HttpGet("info")]
    [Authorize]
    public async Task<IActionResult> Info(CancellationToken ct)
    {
        var governance = await ProbeKoreNetApiAsync("/api/v1/governance/sovereign/status", ct);
        return Ok(new
        {
            module = "treasury-sa",
            description = "Treasury SA host with live KoreNet.API governance linkage",
            rails = new[] { "SARB_RTGS", "PASA" },
            governance
        });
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

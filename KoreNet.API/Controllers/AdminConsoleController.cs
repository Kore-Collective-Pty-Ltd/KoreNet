using KoreNet.API.Services.Admin;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers;

/// <summary>
/// Admin console live API \x97 Primeval Grandmaster Omega Ultra tier, M365 certification,
/// metrics, clusters, orchestration status, and security rights.
/// </summary>
[ApiController]
[Route("api/v1/admin")]
[Authorize]
public class AdminConsoleController : ControllerBase
{
    private readonly IAdminConsoleService _adminConsole;
    private readonly ILogger<AdminConsoleController> _logger;

    public AdminConsoleController(IAdminConsoleService adminConsole, ILogger<AdminConsoleController> logger)
    {
        _adminConsole = adminConsole;
        _logger = logger;
    }

    [HttpGet("console")]
    [AllowAnonymous]
    public IActionResult GetConsoleProfile() =>
        Ok(_adminConsole.GetConsoleProfile());

    [HttpGet("metrics")]
    public async Task<IActionResult> GetMetrics(CancellationToken ct) =>
        Ok(await _adminConsole.GetMetricsAsync(ct));

    [HttpGet("clusters")]
    public async Task<IActionResult> GetClusters(CancellationToken ct) =>
        Ok(await _adminConsole.GetClustersAsync(ct));

    [HttpGet("activity")]
    public async Task<IActionResult> GetActivity([FromQuery] int limit = 20, CancellationToken ct = default) =>
        Ok(await _adminConsole.GetActivityAsync(limit, ct));

    [HttpGet("orchestration/status")]
    public async Task<IActionResult> GetOrchestrationStatus(CancellationToken ct) =>
        Ok(await _adminConsole.GetOrchestrationStatusAsync(ct));

    [HttpGet("m365-certification")]
    public async Task<IActionResult> GetM365Certification(CancellationToken ct) =>
        Ok(await _adminConsole.GetM365CertificationAsync(ct));

    [HttpGet("ml/predictions")]
    public async Task<IActionResult> GetMlPredictions(CancellationToken ct) =>
        Ok(await _adminConsole.GetMlPredictionsAsync(ct));

    [HttpGet("ai/triage")]
    public async Task<IActionResult> GetAiTriage(CancellationToken ct) =>
        Ok(await _adminConsole.GetAiTriageAsync(ct));

    [HttpGet("system-health")]
    public async Task<IActionResult> GetSystemHealth(CancellationToken ct)
    {
        var payload = await _adminConsole.GetSystemHealthAsync(ct);
        return Ok(new
        {
            services = payload.Services.Select(s => new
            {
                name = s.Name,
                status = s.Status,
                uptime = s.Uptime,
                responseTime = s.ResponseTime,
                lastCheck = s.LastCheck
            }),
            metrics = payload.Metrics,
            generatedAt = payload.GeneratedAt
        });
    }

    [HttpGet("security/rights")]
    public async Task<IActionResult> GetSecurityRights(CancellationToken ct) =>
        Ok(await _adminConsole.GetSecurityRightsAsync(ct));

    [HttpGet("users")]
    public async Task<IActionResult> GetUsers(CancellationToken ct) =>
        Ok(new { users = await _adminConsole.GetDirectoryUsersAsync(ct) });
}

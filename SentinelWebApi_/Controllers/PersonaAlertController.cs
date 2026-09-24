using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using Sentinel.Core.Services;
using Sentinel.Core.Models;

namespace SentinelWebApi.Controllers;

[ApiController]
[Route("api/[controller]")]
[Authorize]
public class PersonaAlertController : ControllerBase
{
    private readonly IPersonaAlertService _personaAlertService;
    private readonly ILogger<PersonaAlertController> _logger;

    public PersonaAlertController(
        IPersonaAlertService personaAlertService,
        ILogger<PersonaAlertController> logger)
    {
        _personaAlertService = personaAlertService;
        _logger = logger;
    }

    /// <summary>
    /// Trigger Alert.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("trigger")]
    public async Task<IActionResult> TriggerAlert([FromBody] TriggerAlertRequest request)
    {
        try
        {
            await _personaAlertService.TriggerPersonaAlert(
                request.PersonaName,
                request.AlertType,
                request.Message,
                request.Context
            );

            return Ok(new { success = true, message = "Alert triggered successfully" });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error triggering persona alert");
            return StatusCode(500, new { error = "Failed to trigger alert" });
        }
    }

    /// <summary>
    /// Get Autonomous Alerts.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("autonomous")]
    public async Task<IActionResult> GetAutonomousAlerts()
    {
        try
        {
            var alerts = await _personaAlertService.GetRecentAutonomousAlerts();
            return Ok(alerts);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving autonomous alerts");
            return StatusCode(500, new { error = "Failed to retrieve alerts" });
        }
    }

    /// <summary>
    /// Enable Autonomous Alerting.
    /// </summary>
    /// <param name="personaName">The name value.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("enable-autonomous/{personaName}")]
    public async Task<IActionResult> EnableAutonomousAlerting(string personaName)
    {
        try
        {
            await _personaAlertService.EnableAutonomousAlerting(personaName);
            return Ok(new { success = true, message = $"Autonomous alerting enabled for {personaName}" });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error enabling autonomous alerting for {PersonaName}", personaName);
            return StatusCode(500, new { error = "Failed to enable autonomous alerting" });
        }
    }

    public class TriggerAlertRequest
    {
        public string PersonaName { get; set; } = string.Empty;
        public string AlertType { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public object? Context { get; set; }
    }
}

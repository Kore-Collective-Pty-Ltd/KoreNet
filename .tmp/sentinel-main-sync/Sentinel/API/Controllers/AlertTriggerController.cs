using Microsoft.AspNetCore.Mvc;
using Sentinel.Core.Services;

namespace SentinelWebApi.Controllers;

[ApiController]
[Route("api/[controller]")]
public class AlertTriggerController : ControllerBase
{
    private readonly ILogger<AlertTriggerController> _logger;
    private readonly IAlertTriggerMonitoringService _alertTriggerService;

    public AlertTriggerController(
        ILogger<AlertTriggerController> logger,
        IAlertTriggerMonitoringService alertTriggerService)
    {
        _logger = logger;
        _alertTriggerService = alertTriggerService;
    }

    /// <summary>
    /// Get All Alerts.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("alerts")]
    public async Task<IActionResult> GetAllAlerts()
    {
        try
        {
            var alerts = await _alertTriggerService.GetAllAlerts();
            return Ok(alerts);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving alerts");
            return StatusCode(500, new { error = "Failed to retrieve alerts", details = ex.Message });
        }
    }

    /// <summary>
    /// Get Active Alerts.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("alerts/active")]
    public async Task<IActionResult> GetActiveAlerts()
    {
        try
        {
            var alerts = await _alertTriggerService.GetActiveAlerts();
            return Ok(alerts);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving active alerts");
            return StatusCode(500, new { error = "Failed to retrieve active alerts", details = ex.Message });
        }
    }

    /// <summary>
    /// Create Alert.
    /// </summary>
    /// <param name="alert">The alert parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("alerts")]
    public async Task<IActionResult> CreateAlert([FromBody] AlertDefinition alert)
    {
        try
        {
            var result = await _alertTriggerService.CreateAlert(alert);
            return CreatedAtAction(nameof(GetAllAlerts), new { id = result.Id }, result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error creating alert");
            return StatusCode(500, new { error = "Failed to create alert", details = ex.Message });
        }
    }

    /// <summary>
    /// Update Alert.
    /// </summary>
    /// <param name="id">The unique identifier.</param>
    /// <param name="alert">The alert parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPut("alerts/{id}")]
    public async Task<IActionResult> UpdateAlert(Guid id, [FromBody] AlertDefinition alert)
    {
        try
        {
            alert.Id = id;
            var result = await _alertTriggerService.UpdateAlert(alert);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error updating alert");
            return StatusCode(500, new { error = "Failed to update alert", details = ex.Message });
        }
    }

    /// <summary>
    /// Delete Alert.
    /// </summary>
    /// <param name="id">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpDelete("alerts/{id}")]
    public async Task<IActionResult> DeleteAlert(Guid id)
    {
        try
        {
            var success = await _alertTriggerService.DeleteAlert(id);
            if (!success)
                return NotFound(new { error = "Alert not found" });

            return NoContent();
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error deleting alert");
            return StatusCode(500, new { error = "Failed to delete alert", details = ex.Message });
        }
    }

    /// <summary>
    /// Get All Triggers.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("triggers")]
    public async Task<IActionResult> GetAllTriggers()
    {
        try
        {
            var triggers = await _alertTriggerService.GetAllTriggers();
            return Ok(triggers);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving triggers");
            return StatusCode(500, new { error = "Failed to retrieve triggers", details = ex.Message });
        }
    }

    /// <summary>
    /// Create Trigger.
    /// </summary>
    /// <param name="trigger">The trigger parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("triggers")]
    public async Task<IActionResult> CreateTrigger([FromBody] TriggerDefinition trigger)
    {
        try
        {
            var result = await _alertTriggerService.CreateTrigger(trigger);
            return CreatedAtAction(nameof(GetAllTriggers), new { id = result.Id }, result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error creating trigger");
            return StatusCode(500, new { error = "Failed to create trigger", details = ex.Message });
        }
    }

    /// <summary>
    /// Execute Trigger.
    /// </summary>
    /// <param name="id">The unique identifier.</param>
    /// <param name="context">The context parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("triggers/{id}/execute")]
    public async Task<IActionResult> ExecuteTrigger(Guid id, [FromBody] Dictionary<string, object> context)
    {
        try
        {
            var success = await _alertTriggerService.ExecuteTrigger(id, context);
            if (!success)
                return NotFound(new { error = "Trigger not found or inactive" });

            return Ok(new { message = "Trigger executed successfully" });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error executing trigger");
            return StatusCode(500, new { error = "Failed to execute trigger", details = ex.Message });
        }
    }

    /// <summary>
    /// Get Alert History.
    /// </summary>
    /// <param name="null">The null parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("alerts/history")]
    public async Task<IActionResult> GetAlertHistory([FromQuery] Guid? alertId = null)
    {
        try
        {
            var history = await _alertTriggerService.GetAlertHistory(alertId);
            return Ok(history);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving alert history");
            return StatusCode(500, new { error = "Failed to retrieve alert history", details = ex.Message });
        }
    }

    /// <summary>
    /// Get Watchlist.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("watchlist")]
    public async Task<IActionResult> GetWatchlist()
    {
        try
        {
            var watchlist = await _alertTriggerService.GetWatchlist();
            return Ok(watchlist);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving watchlist");
            return StatusCode(500, new { error = "Failed to retrieve watchlist", details = ex.Message });
        }
    }

    /// <summary>
    /// Add To Watchlist.
    /// </summary>
    /// <param name="entity">The entity parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("watchlist")]
    public async Task<IActionResult> AddToWatchlist([FromBody] WatchlistEntity entity)
    {
        try
        {
            var result = await _alertTriggerService.AddToWatchlist(entity);
            return CreatedAtAction(nameof(GetWatchlist), new { id = result.Id }, result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error adding to watchlist");
            return StatusCode(500, new { error = "Failed to add to watchlist", details = ex.Message });
        }
    }

    /// <summary>
    /// Remove From Watchlist.
    /// </summary>
    /// <param name="id">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpDelete("watchlist/{id}")]
    public async Task<IActionResult> RemoveFromWatchlist(Guid id)
    {
        try
        {
            var success = await _alertTriggerService.RemoveFromWatchlist(id);
            if (!success)
                return NotFound(new { error = "Watchlist entity not found" });

            return NoContent();
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error removing from watchlist");
            return StatusCode(500, new { error = "Failed to remove from watchlist", details = ex.Message });
        }
    }
}

using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using OmniView.Module.Interfaces;
using OmniView.Module.Models;

namespace OmniView.Module.Controllers
{
    [ApiController]
    [Route("api/v1/omniview/krpt")]
    [Produces("application/json")]
    public class OmniViewKRPTController : ControllerBase
    {
        private readonly ILogger<OmniViewKRPTController> _logger;
        private readonly IOmniViewKRPTTriggerService _krptService;

        public OmniViewKRPTController(
            ILogger<OmniViewKRPTController> logger,
            IOmniViewKRPTTriggerService krptService)
        {
            _logger = logger;
            _krptService = krptService;
        }

        /// <summary>
        /// Get All Triggers.
        /// </summary>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("triggers")]
        public async Task<ActionResult<List<KRPTTrigger>>> GetAllTriggers(CancellationToken ct)
        {
            _logger.LogInformation("API: Getting all KRPT triggers");
            var triggers = await _krptService.GetAllTriggersAsync(ct);
            return Ok(triggers);
        }

        /// <summary>
        /// Get Trigger By Id.
        /// </summary>
        /// <param name="triggerId">The unique identifier.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("triggers/{triggerId}")]
        public async Task<ActionResult<KRPTTrigger>> GetTriggerById(
            string triggerId,
            CancellationToken ct)
        {
            _logger.LogInformation("API: Getting KRPT trigger {TriggerId}", triggerId);
            var trigger = await _krptService.GetTriggerByIdAsync(triggerId, ct);
            return Ok(trigger);
        }

        /// <summary>
        /// Create Trigger.
        /// </summary>
        /// <param name="trigger">The trigger parameter.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("triggers")]
        public async Task<ActionResult<KRPTTrigger>> CreateTrigger(
            [FromBody] KRPTTrigger trigger,
            CancellationToken ct)
        {
            _logger.LogInformation("API: Creating KRPT trigger");
            var result = await _krptService.CreateTriggerAsync(trigger, ct);
            return Ok(result);
        }

        /// <summary>
        /// Update Trigger.
        /// </summary>
        /// <param name="triggerId">The unique identifier.</param>
        /// <param name="trigger">The trigger parameter.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPut("triggers/{triggerId}")]
        public async Task<ActionResult<KRPTTrigger>> UpdateTrigger(
            string triggerId,
            [FromBody] KRPTTrigger trigger,
            CancellationToken ct)
        {
            _logger.LogInformation("API: Updating KRPT trigger {TriggerId}", triggerId);
            trigger.TriggerId = triggerId;
            var result = await _krptService.UpdateTriggerAsync(trigger, ct);
            return Ok(result);
        }

        /// <summary>
        /// Delete Trigger.
        /// </summary>
        /// <param name="triggerId">The unique identifier.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpDelete("triggers/{triggerId}")]
        public async Task<ActionResult<bool>> DeleteTrigger(
            string triggerId,
            CancellationToken ct)
        {
            _logger.LogInformation("API: Deleting KRPT trigger {TriggerId}", triggerId);
            var result = await _krptService.DeleteTriggerAsync(triggerId, ct);
            return Ok(result);
        }

        /// <summary>
        /// Execute Trigger.
        /// </summary>
        /// <param name="triggerId">The unique identifier.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("triggers/{triggerId}/execute")]
        public async Task<ActionResult<bool>> ExecuteTrigger(
            string triggerId,
            CancellationToken ct)
        {
            _logger.LogInformation("API: Executing KRPT trigger {TriggerId}", triggerId);
            var result = await _krptService.ExecuteTriggerAsync(triggerId, ct);
            return Ok(result);
        }

        /// <summary>
        /// Enable Trigger.
        /// </summary>
        /// <param name="triggerId">The unique identifier.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("triggers/{triggerId}/enable")]
        public async Task<ActionResult<bool>> EnableTrigger(
            string triggerId,
            CancellationToken ct)
        {
            _logger.LogInformation("API: Enabling KRPT trigger {TriggerId}", triggerId);
            var result = await _krptService.EnableTriggerAsync(triggerId, ct);
            return Ok(result);
        }

        /// <summary>
        /// Disable Trigger.
        /// </summary>
        /// <param name="triggerId">The unique identifier.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("triggers/{triggerId}/disable")]
        public async Task<ActionResult<bool>> DisableTrigger(
            string triggerId,
            CancellationToken ct)
        {
            _logger.LogInformation("API: Disabling KRPT trigger {TriggerId}", triggerId);
            var result = await _krptService.DisableTriggerAsync(triggerId, ct);
            return Ok(result);
        }

        /// <summary>
        /// Get Active Alerts.
        /// </summary>
        /// <param name="severity">The severity parameter.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("alerts")]
        public async Task<ActionResult<List<OperatorAlert>>> GetActiveAlerts(
            [FromQuery] AlertSeverity? severity,
            CancellationToken ct)
        {
            _logger.LogInformation("API: Getting active alerts with severity filter {Severity}", severity);
            var alerts = await _krptService.GetActiveAlertsAsync(severity, ct);
            return Ok(alerts);
        }

        /// <summary>
        /// Create Alert.
        /// </summary>
        /// <param name="alert">The alert parameter.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("alerts")]
        public async Task<ActionResult<OperatorAlert>> CreateAlert(
            [FromBody] OperatorAlert alert,
            CancellationToken ct)
        {
            _logger.LogInformation("API: Creating operator alert");
            var result = await _krptService.CreateOperatorAlertAsync(alert, ct);
            return Ok(result);
        }

        /// <summary>
        /// Acknowledge Alert.
        /// </summary>
        /// <param name="alertId">The unique identifier.</param>
        /// <param name="acknowledgedBy">The acknowledgedBy parameter.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("alerts/{alertId}/acknowledge")]
        public async Task<ActionResult<bool>> AcknowledgeAlert(
            string alertId,
            [FromQuery] string acknowledgedBy,
            CancellationToken ct)
        {
            _logger.LogInformation("API: Acknowledging alert {AlertId} by {AcknowledgedBy}", alertId, acknowledgedBy);
            var result = await _krptService.AcknowledgeAlertAsync(alertId, acknowledgedBy, ct);
            return Ok(result);
        }

        /// <summary>
        /// Resolve Alert.
        /// </summary>
        /// <param name="alertId">The unique identifier.</param>
        /// <param name="resolvedBy">The resolvedBy parameter.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("alerts/{alertId}/resolve")]
        public async Task<ActionResult<bool>> ResolveAlert(
            string alertId,
            [FromQuery] string resolvedBy,
            CancellationToken ct)
        {
            _logger.LogInformation("API: Resolving alert {AlertId} by {ResolvedBy}", alertId, resolvedBy);
            var result = await _krptService.ResolveAlertAsync(alertId, resolvedBy, ct);
            return Ok(result);
        }
    }
}

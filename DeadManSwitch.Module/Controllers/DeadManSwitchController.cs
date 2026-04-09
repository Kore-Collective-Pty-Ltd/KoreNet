using System;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.DeadManSwitch.Models;
using KoreNet.DeadManSwitch.Services;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;

namespace KoreNet.DeadManSwitch.Controllers
{
    [ApiController]
    [Route("api/dead-man-switch")]
    public class DeadManSwitchController : ControllerBase
    {
        private readonly ILogger<DeadManSwitchController> _logger;
        private readonly IDeadManSwitchService _deadManSwitchService;
        private readonly IDeadManSwitchWithdrawalService _withdrawalService;

        public DeadManSwitchController(
            ILogger<DeadManSwitchController> logger,
            IDeadManSwitchService deadManSwitchService,
            IDeadManSwitchWithdrawalService withdrawalService)
        {
            _logger = logger;
            _deadManSwitchService = deadManSwitchService;
            _withdrawalService = withdrawalService;
        }

        /// <summary>
        /// Record a check-in to prevent dead man switch trigger
        /// </summary>
        [HttpPost("checkin")]
        public async Task<IActionResult> CheckIn([FromBody] CheckInRequest request, CancellationToken ct = default)
        {
            try
            {
                var sourceIp = HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown";
                var userAgent = Request.Headers["User-Agent"].ToString();

                _logger.LogInformation("Check-in request received from user: {UserId}, IP: {Ip}",
                    request.UserId, sourceIp);

                var record = await _deadManSwitchService.RecordCheckInAsync(
                    request.UserId,
                    request.Codeword,
                    sourceIp,
                    userAgent,
                    ct);

                if (record.Status == "SUCCESS")
                {
                    _logger.LogInformation("✅ Check-in successful for user: {UserId}, Window: {WindowId}",
                        request.UserId, record.WindowId);

                    return Ok(new
                    {
                        success = true,
                        message = "Check-in recorded successfully",
                        checkInId = record.CheckInId,
                        checkInTime = record.CheckInTime,
                        windowId = record.WindowId,
                        nextCheckInDue = await GetNextCheckInTimeAsync(request.UserId, ct)
                    });
                }
                else if (record.Status == "INVALID_CODEWORD")
                {
                    _logger.LogWarning("❌ Invalid codeword for user: {UserId}", request.UserId);
                    return Unauthorized(new
                    {
                        success = false,
                        message = "Invalid codeword",
                        checkInId = record.CheckInId
                    });
                }
                else
                {
                    _logger.LogWarning("❌ Check-in failed for user: {UserId}, Status: {Status}",
                        request.UserId, record.Status);
                    return BadRequest(new
                    {
                        success = false,
                        message = "Check-in failed",
                        status = record.Status
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing check-in for user: {UserId}", request.UserId);
                return StatusCode(500, new
                {
                    success = false,
                    message = "Internal server error",
                    error = ex.Message
                });
            }
        }

        /// <summary>
        /// Get dead man switch status for a user
        /// </summary>
        [HttpGet("status/{userId}")]
        public async Task<IActionResult> GetStatus(string userId, CancellationToken ct = default)
        {
            try
            {
                var status = await _deadManSwitchService.GetStatusAsync(userId, ct);
                return Ok(status);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting status for user: {UserId}", userId);
                return StatusCode(500, new { error = ex.Message });
            }
        }

        /// <summary>
        /// Get dead man switch configuration
        /// </summary>
        [HttpGet("config/{userId}")]
        public async Task<IActionResult> GetConfig(string userId, CancellationToken ct = default)
        {
            try
            {
                var config = await _deadManSwitchService.GetConfigAsync(userId, ct);
                if (config == null)
                {
                    return NotFound(new { message = "Configuration not found for user" });
                }

                // Return config without exposing the codeword
                return Ok(new
                {
                    userId = config.UserId,
                    enabled = config.Enabled,
                    checkInWindows = config.CheckInWindows,
                    missedCheckInThresholdHours = config.MissedCheckInThresholdHours,
                    warningThresholdHours = config.WarningThresholdHours,
                    destinationsCount = config.Destinations.Count,
                    notificationContacts = config.NotificationContacts,
                    createdAt = config.CreatedAt,
                    updatedAt = config.UpdatedAt
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting config for user: {UserId}", userId);
                return StatusCode(500, new { error = ex.Message });
            }
        }

        /// <summary>
        /// Update dead man switch configuration (requires codeword)
        /// </summary>
        [HttpPut("config")]
        public async Task<IActionResult> UpdateConfig([FromBody] UpdateConfigRequest request, CancellationToken ct = default)
        {
            try
            {
                var existingConfig = await _deadManSwitchService.GetConfigAsync(request.UserId, ct);
                if (existingConfig == null)
                {
                    return NotFound(new { message = "Configuration not found for user" });
                }

                // Verify codeword
                if (request.Codeword != existingConfig.Codeword)
                {
                    _logger.LogWarning("Invalid codeword for config update: {UserId}", request.UserId);
                    return Unauthorized(new { message = "Invalid codeword" });
                }

                // Update configuration
                if (request.Enabled.HasValue)
                    existingConfig.Enabled = request.Enabled.Value;

                if (request.MissedCheckInThresholdHours.HasValue)
                    existingConfig.MissedCheckInThresholdHours = request.MissedCheckInThresholdHours.Value;

                if (request.WarningThresholdHours.HasValue)
                    existingConfig.WarningThresholdHours = request.WarningThresholdHours.Value;

                var updatedConfig = await _deadManSwitchService.UpdateConfigAsync(existingConfig, ct);

                _logger.LogInformation("Configuration updated for user: {UserId}", request.UserId);

                return Ok(new
                {
                    success = true,
                    message = "Configuration updated successfully",
                    userId = updatedConfig.UserId,
                    enabled = updatedConfig.Enabled,
                    updatedAt = updatedConfig.UpdatedAt
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error updating config for user: {UserId}", request.UserId);
                return StatusCode(500, new { error = ex.Message });
            }
        }

        /// <summary>
        /// Manually trigger emergency withdrawals (requires codeword + special trigger code)
        /// </summary>
        [HttpPost("trigger")]
        public async Task<IActionResult> ManualTrigger([FromBody] ManualTriggerRequest request, CancellationToken ct = default)
        {
            try
            {
                var config = await _deadManSwitchService.GetConfigAsync(request.UserId, ct);
                if (config == null)
                {
                    return NotFound(new { message = "Configuration not found for user" });
                }

                // Verify codeword
                if (request.Codeword != config.Codeword)
                {
                    _logger.LogWarning("Invalid codeword for manual trigger: {UserId}", request.UserId);
                    return Unauthorized(new { message = "Invalid codeword" });
                }

                _logger.LogCritical("🚨 MANUAL TRIGGER initiated by user: {UserId}, Reason: {Reason}",
                    request.UserId, request.Reason);

                var triggerEvent = await _withdrawalService.ExecuteEmergencyWithdrawalsAsync(
                    request.UserId,
                    $"MANUAL TRIGGER: {request.Reason}",
                    ct);

                return Ok(new
                {
                    success = true,
                    message = "Emergency withdrawals initiated",
                    eventId = triggerEvent.EventId,
                    status = triggerEvent.Status,
                    withdrawalsCount = triggerEvent.Withdrawals.Count,
                    triggeredAt = triggerEvent.TriggeredAt
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error during manual trigger for user: {UserId}", request.UserId);
                return StatusCode(500, new { error = ex.Message });
            }
        }

        private async Task<DateTime?> GetNextCheckInTimeAsync(string userId, CancellationToken ct)
        {
            var status = await _deadManSwitchService.GetStatusAsync(userId, ct);
            return status.NextCheckInDue;
        }
    }

    public class CheckInRequest
    {
        public string UserId { get; set; } = "bryan-maiden";
        public string Codeword { get; set; } = string.Empty;
    }

    public class UpdateConfigRequest
    {
        public string UserId { get; set; } = string.Empty;
        public string Codeword { get; set; } = string.Empty;
        public bool? Enabled { get; set; }
        public int? MissedCheckInThresholdHours { get; set; }
        public int? WarningThresholdHours { get; set; }
    }

    public class ManualTriggerRequest
    {
        public string UserId { get; set; } = string.Empty;
        public string Codeword { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
    }
}

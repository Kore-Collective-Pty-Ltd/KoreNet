using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using System;
using System.Collections.Generic;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Sentinel API Controller - Provides observation and monitoring endpoints
    /// </summary>
    [ApiController]
    [AllowAnonymous]
    public class SentinelApiController : ControllerBase
    {
        private readonly ILogger<SentinelApiController> _logger;

        public SentinelApiController(ILogger<SentinelApiController> logger)
        {
            _logger = logger;
        }

        [HttpGet("api/sentinel/observations")]
        [HttpGet("api/v1/sentinel/observations")]
        public IActionResult GetObservations([FromQuery] string transactionId = null, [FromQuery] string status = null, [FromQuery] int limit = 100)
        {
            _logger.LogInformation("Sentinel observations request - TransactionId: {TransactionId}, Status: {Status}", transactionId, status);

            return Ok(new
            {
                status = "operational",
                observations = new List<object>(),
                filters = new
                {
                    transactionId = transactionId ?? "all",
                    status = status ?? "all",
                    limit
                },
                timestamp = DateTime.UtcNow
            });
        }

        [HttpPost("api/sentinel/observations")]
        [HttpPost("api/v1/sentinel/observations")]
        public IActionResult CreateObservation([FromBody] SentinelObservationRequest request)
        {
            _logger.LogInformation("Sentinel observation created - TransactionId: {TransactionId}, Type: {Type}", 
                request?.TransactionId, request?.ObservationType);

            var observationId = $"OBS-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N").Substring(0, 8).ToUpper()}";

            return Ok(new
            {
                status = "created",
                observation_id = observationId,
                transaction_id = request?.TransactionId,
                observation_type = request?.ObservationType,
                severity = request?.Severity ?? "INFO",
                timestamp = DateTime.UtcNow
            });
        }

        [HttpGet("api/sentinel/alerts")]
        [HttpGet("api/v1/sentinel/alerts")]
        public IActionResult GetAlerts([FromQuery] string severity = null, [FromQuery] bool active = true)
        {
            return Ok(new
            {
                status = "operational",
                alerts = new List<object>(),
                filters = new
                {
                    severity = severity ?? "all",
                    active
                },
                timestamp = DateTime.UtcNow
            });
        }

        [HttpGet("api/sentinel/status")]
        [HttpGet("api/v1/sentinel/status")]
        public IActionResult GetStatus()
        {
            return Ok(new
            {
                service = "Sentinel",
                status = "operational",
                version = "7.7.7",
                timestamp = DateTime.UtcNow,
                capabilities = new[]
                {
                    "transaction_monitoring",
                    "observation_tracking",
                    "alert_management",
                    "compliance_reporting",
                    "sla_monitoring"
                }
            });
        }

        /// <summary>
        /// Report a condition to Sentinel for monitoring and alerting.
        /// Used for detecting non-posting conditions and other anomalies.
        /// </summary>
        [HttpPost("api/Sentinel/report-condition")]
        [HttpPost("api/v1/Sentinel/report-condition")]
        public IActionResult ReportCondition([FromBody] SentinelConditionRequest request)
        {
            _logger.LogInformation(
                "SENTINEL_REPORT: Condition {Condition} reported for transaction {TransactionId}",
                request?.Condition, request?.TransactionId);

            var alertId = $"ALERT-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N").Substring(0, 8).ToUpper()}";

            // Determine if alert should be emitted based on condition
            var alertEmitted = request?.Condition?.ToUpper() switch
            {
                "ARRIVAL_CONFIRMED_NOT_POSTED" => true,
                "SETTLEMENT_DELAYED" => true,
                "COMPLIANCE_HOLD" => true,
                "BALANCE_MISMATCH" => true,
                _ => false
            };

            // Determine escalation tier based on condition severity
            var escalationTier = request?.Condition?.ToUpper() switch
            {
                "ARRIVAL_CONFIRMED_NOT_POSTED" => 0, // OBSERVATION
                "SETTLEMENT_DELAYED" => 1, // TECHNICAL_NUDGE
                "COMPLIANCE_HOLD" => 2, // OPERATIONS_ESCALATION
                "BALANCE_MISMATCH" => 3, // COMPLIANCE_NOTICE
                _ => 0
            };

            return Ok(new
            {
                success = true,
                alertId = alertId,
                alertEmitted = alertEmitted,
                transactionId = request?.TransactionId,
                condition = request?.Condition,
                correlationId = request?.CorrelationId,
                escalationTier = escalationTier,
                escalationTierName = escalationTier switch
                {
                    0 => "OBSERVATION",
                    1 => "TECHNICAL_NUDGE",
                    2 => "OPERATIONS_ESCALATION",
                    3 => "COMPLIANCE_NOTICE",
                    4 => "EXECUTIVE_NOTICE",
                    5 => "REGULATORY_READINESS",
                    _ => "OBSERVATION"
                },
                reportedAt = DateTime.UtcNow,
                status = alertEmitted ? "ALERT_EMITTED" : "LOGGED",
                nextAction = alertEmitted ? "MONITOR_FOR_RESOLUTION" : "NO_ACTION_REQUIRED"
            });
        }
    }

    public class SentinelObservationRequest
    {
        public string TransactionId { get; set; }
        public string ObservationType { get; set; }
        public string Severity { get; set; }
        public string Description { get; set; }
        public object Metadata { get; set; }
    }

    public class SentinelConditionRequest
    {
        public string? TransactionId { get; set; }
        public string? CorrelationId { get; set; }
        public string? BankProfile { get; set; }
        public string? Condition { get; set; }
        public string? ArrivalTimestamp { get; set; }
        public decimal Amount { get; set; }
        public string? Currency { get; set; }
        public string? SourceAccount { get; set; }
        public string? DestinationVault { get; set; }
        public object? Metadata { get; set; }
    }
}

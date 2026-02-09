using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Threading.Tasks;
using System.Collections.Generic;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public class SentinelController : ControllerBase
    {
        [HttpPost("event")]
        public async Task<IActionResult> EmitEvent([FromBody] SentinelEventRequest request)
        {
            return Ok(new
            {
                success = true,
                eventId = $"SEV-{Guid.NewGuid().ToString()[..8].ToUpper()}",
                eventType = request.EventType,
                severity = request.Severity ?? "INFO",
                source = request.Source,
                acknowledged = false,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpPost("trigger")]
        public async Task<IActionResult> FireTrigger([FromBody] SentinelTriggerRequest request)
        {
            return Ok(new
            {
                success = true,
                triggerId = $"STR-{Guid.NewGuid().ToString()[..8].ToUpper()}",
                triggerName = request.TriggerName,
                triggerType = request.TriggerType ?? "ESCALATION",
                conditions = request.Conditions,
                actions = request.Actions,
                fired = true,
                firedAt = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpPost("escalation")]
        public async Task<IActionResult> Escalate([FromBody] SentinelEscalationRequest request)
        {
            return Ok(new
            {
                success = true,
                escalationId = $"ESC-{Guid.NewGuid().ToString()[..8].ToUpper()}",
                tier = request.Tier ?? "A",
                reason = request.Reason,
                notifiedParties = new[] { "Treasury", "Compliance", "Executive" },
                requiresHumanAck = request.Tier == "A",
                status = request.Tier == "A" ? "AWAITING_ACK" : "AUTO_RESOLVED",
                escalatedAt = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpGet("events")]
        public async Task<IActionResult> ListEvents([FromQuery] string? severity, [FromQuery] int limit = 50)
        {
            return Ok(new
            {
                success = true,
                events = Array.Empty<object>(),
                totalCount = 0,
                filter = new { severity, limit },
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpGet("triggers")]
        public async Task<IActionResult> ListTriggers()
        {
            return Ok(new
            {
                success = true,
                triggers = new[]
                {
                    new { name = "HIGH_VALUE_TRANSFER", type = "THRESHOLD", status = "ACTIVE", threshold = "10000000" },
                    new { name = "AML_FLAG", type = "COMPLIANCE", status = "ACTIVE", threshold = "N/A" },
                    new { name = "SETTLEMENT_TIMEOUT", type = "TIMEOUT", status = "ACTIVE", threshold = "120m" },
                    new { name = "VAULT_BREACH", type = "SECURITY", status = "ACTIVE", threshold = "N/A" },
                    new { name = "PASA_RAIL_DELAY", type = "SETTLEMENT", status = "ACTIVE", threshold = "30m" },
                    new { name = "UETR_MISMATCH", type = "RECONCILIATION", status = "ACTIVE", threshold = "N/A" },
                    new { name = "DUPLICATE_POSTING", type = "INTEGRITY", status = "ACTIVE", threshold = "N/A" }
                },
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpPost("events/{eventId}/acknowledge")]
        public async Task<IActionResult> AcknowledgeEvent(string eventId)
        {
            return Ok(new
            {
                success = true,
                eventId,
                acknowledged = true,
                acknowledgedAt = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpGet("health")]
        [AllowAnonymous]
        public async Task<IActionResult> Health()
        {
            return Ok(new
            {
                service = "Sentinel",
                status = "HEALTHY",
                version = "7.7.7",
                activeTriggers = 7,
                pendingEscalations = 0,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
    }

    public class SentinelEventRequest
    {
        public string EventType { get; set; } = string.Empty;
        public string? Severity { get; set; }
        public string Source { get; set; } = string.Empty;
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class SentinelTriggerRequest
    {
        public string TriggerName { get; set; } = string.Empty;
        public string? TriggerType { get; set; }
        public string[] Conditions { get; set; } = Array.Empty<string>();
        public string[] Actions { get; set; } = Array.Empty<string>();
    }

    public class SentinelEscalationRequest
    {
        public string? Tier { get; set; }
        public string Reason { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
    }
}

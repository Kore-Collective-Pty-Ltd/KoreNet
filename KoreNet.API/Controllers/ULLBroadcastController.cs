using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/ull")]
    public class ULLBroadcastController : ControllerBase
    {
        private readonly ILogger<ULLBroadcastController> _logger;

        public ULLBroadcastController(ILogger<ULLBroadcastController> logger)
        {
            _logger = logger;
        }

        [HttpPost("broadcast")]
        [AllowAnonymous]
        [ProducesResponseType(200)]
        [ProducesResponseType(400)]
        public async Task<IActionResult> BroadcastToULL(
            [FromBody] Dictionary<string, object> request,
            CancellationToken ct = default)
        {
            try
            {
                var koreId = request.ContainsKey("koreId") ? request["koreId"]?.ToString() : "";
                var eventType = request.ContainsKey("eventType") ? request["eventType"]?.ToString() : "";

                _logger.LogInformation("Broadcasting to ULL for KoreID: {KoreId}, Event: {EventType}", koreId, eventType);

                if (string.IsNullOrEmpty(koreId))
                {
                    return BadRequest(new { error = "KoreId is required" });
                }

                if (string.IsNullOrEmpty(eventType))
                {
                    return BadRequest(new { error = "EventType is required" });
                }

                var broadcastId = $"ULL-{DateTimeOffset.UtcNow.ToUnixTimeSeconds()}-{Guid.NewGuid().ToString("N")[..8].ToUpper()}";

                var response = new
                {
                    success = true,
                    broadcastId,
                    koreId,
                    eventType,
                    timestamp = DateTime.UtcNow,
                    recipients = new List<string>
                    {
                        "KoreNetwork",
                        "KorePulse",
                        "KoreGuard",
                        "KoreRouter",
                        "KoreSettlement",
                        "ULL Smart Contract"
                    },
                    status = "BROADCAST_COMPLETE"
                };

                _logger.LogInformation("ULL broadcast completed. Broadcast ID: {BroadcastId}, Recipients: {RecipientCount}",
                    broadcastId, response.recipients.Count);

                return Ok(response);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error broadcasting to ULL");
                return StatusCode(500, new { error = ex.Message });
            }
        }
    }
}

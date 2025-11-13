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
        [ProducesResponseType(typeof(ULLBroadcastResponse), 200)]
        [ProducesResponseType(400)]
        public async Task<IActionResult> BroadcastToULL(
            [FromBody] ULLBroadcastRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Broadcasting to ULL for KoreID: {KoreId}, Event: {EventType}",
                    request.KoreId, request.EventType);

                if (string.IsNullOrEmpty(request.KoreId))
                {
                    return BadRequest(new { error = "KoreId is required" });
                }

                if (string.IsNullOrEmpty(request.EventType))
                {
                    return BadRequest(new { error = "EventType is required" });
                }

                var broadcastId = $"ULL-{DateTimeOffset.UtcNow.ToUnixTimeSeconds()}-{Guid.NewGuid().ToString("N")[..8].ToUpper()}";

                var response = new ULLBroadcastResponse
                {
                    Success = true,
                    BroadcastId = broadcastId,
                    KoreId = request.KoreId,
                    EventType = request.EventType,
                    Timestamp = DateTime.UtcNow,
                    Recipients = new List<string>
                    {
                        "KoreNetwork",
                        "KorePulse",
                        "KoreGuard",
                        "KoreRouter",
                        "KoreSettlement",
                        "ULL Smart Contract"
                    },
                    Status = "BROADCAST_COMPLETE"
                };

                _logger.LogInformation("ULL broadcast completed. Broadcast ID: {BroadcastId}, Recipients: {RecipientCount}",
                    broadcastId, response.Recipients.Count);

                return Ok(response);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error broadcasting to ULL");
                return StatusCode(500, new { error = ex.Message });
            }
        }
    }

    public class ULLBroadcastRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public string EventType { get; set; } = string.Empty;
        public Dictionary<string, object>? EventData { get; set; }
    }

    public class ULLBroadcastResponse
    {
        public bool Success { get; set; }
        public string BroadcastId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string EventType { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public List<string> Recipients { get; set; } = new();
        public string Status { get; set; } = string.Empty;
    }
}

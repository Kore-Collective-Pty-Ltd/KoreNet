using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Linq;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public class OpsController : ControllerBase
    {
        [HttpPost("update")]
        public async Task<IActionResult> UpdateOpsConfiguration([FromBody] OpsUpdateRequest request)
        {
            try
            {
                // PRODUCTION: ID generation requires real KoreID service integration
                _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
                throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
                
                var channelStatuses = request.NotificationChannels.Select(channel => new
                {
                    channel,
                    status = "CONFIGURED",
                    webhookUrl = $"https://hooks.{channel.ToLower()}.com/configured",
                    enabled = true
                }).ToList();

                return Ok(new
                {
                    success = true,
                    updateId,
                    notificationChannels = channelStatuses,
                    escalationTime = request.EscalationTime ?? "30m",
                    alertTypes = request.AlertTypes,
                    updatedAt = DateTime.UtcNow.ToString("O"),
                    message = $"Operations configuration updated with {channelStatuses.Count} notification channels"
                });
            }
            catch (Exception ex)
            {
                return BadRequest(new { success = false, error = ex.Message });
            }
        }
    }

    public class OpsUpdateRequest
    {
        public string[] NotificationChannels { get; set; }
        public string EscalationTime { get; set; }
        public string[] AlertTypes { get; set; }
    }
}

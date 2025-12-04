using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using Microsoft.Extensions.Logging;
using System;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Models;
using KoreNet.API.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public class UllController : ControllerBase
    {
        private readonly ILogger<UllController> _logger;
        private readonly IUllBroadcastOrchestrator _ullBroadcastOrchestrator;

        public UllController(ILogger<UllController> logger, IUllBroadcastOrchestrator ullBroadcastOrchestrator)
        {
            _logger = logger;
            _ullBroadcastOrchestrator = ullBroadcastOrchestrator;
        }

        [HttpPost("broadcast")]
        [AllowAnonymous]
        public async Task<IActionResult> Broadcast([FromBody] UllBroadcastRequest request, CancellationToken ct = default)
        {
            try
            {
                if (string.IsNullOrEmpty(request.KoreId))
                {
                    return BadRequest(new
                    {
                        success = false,
                        error = "KoreId is required"
                    });
                }

                _logger.LogInformation("Broadcasting to ULL: {KoreId}", request.KoreId);

                var result = await _ullBroadcastOrchestrator.BroadcastAsync(request, ct);

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error broadcasting to ULL");
                return StatusCode(500, new
                {
                    success = false,
                    error = ex.Message
                });
            }
        }
    }
}

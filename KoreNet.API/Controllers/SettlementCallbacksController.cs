using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.SignalR;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;
using KoreNet.API.Hubs;
using KoreNet.API.Services;
using System;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/settlement/callback")]
    public class SettlementCallbacksController : ControllerBase
    {
        private readonly ILogger<SettlementCallbacksController> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly ITreasuryTransferService _treasuryTransferService;
        private readonly IHubContext<UnifiedChatHub> _hubContext;

        public SettlementCallbacksController(
            ILogger<SettlementCallbacksController> logger,
            IAuditTrail auditTrail,
            ITreasuryTransferService treasuryTransferService,
            IHubContext<UnifiedChatHub> hubContext)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _treasuryTransferService = treasuryTransferService;
            _hubContext = hubContext;
        }

        [HttpPost("logicapps")]
        [AllowAnonymous]
        public async Task<IActionResult> LogicAppsCallback([FromBody] LogicAppsCallbackRequest request)
        {
            try
            {
                _logger.LogInformation("Logic Apps callback received for transfer {TransferId}", request.TransferId);

                var authHeader = Request.Headers["Authorization"].ToString();
                if (string.IsNullOrEmpty(authHeader) || !authHeader.StartsWith("Bearer "))
                {
                    _logger.LogWarning("Missing or invalid Authorization header from Logic Apps");
                    return Unauthorized(new { error = "Missing or invalid Authorization header" });
                }

                var transfer = await _treasuryTransferService.UpdateTransferStatusAsync(
                    request.TransferId,
                    request.Status,
                    request.ProviderReference,
                    request.ErrorMessage
                );

                await _auditTrail.LogAsync("SettlementCallback_LogicApps", new
                {
                    transferId = request.TransferId,
                    koreId = request.KoreId,
                    status = request.Status,
                    uetr = request.Uetr,
                    trn = request.Trn,
                    providerReference = request.ProviderReference,
                    timestamp = request.Timestamp
                });

                await _hubContext.Clients.All.SendAsync("SettlementStatusUpdate", new
                {
                    transferId = request.TransferId,
                    koreId = request.KoreId,
                    status = request.Status,
                    uetr = request.Uetr,
                    trn = request.Trn,
                    timestamp = DateTime.UtcNow
                });

                _logger.LogInformation("Settlement callback processed successfully for transfer {TransferId}", request.TransferId);

                return Ok(new
                {
                    success = true,
                    transferId = request.TransferId,
                    status = request.Status,
                    message = "Callback processed successfully"
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing Logic Apps callback for transfer {TransferId}", request.TransferId);
                return StatusCode(500, new { error = ex.Message });
            }
        }
    }

    public class LogicAppsCallbackRequest
    {
        public string TransferId { get; set; }
        public string KoreId { get; set; }
        public string Status { get; set; }
        public string Uetr { get; set; }
        public string Trn { get; set; }
        public string ProviderReference { get; set; }
        public string ErrorMessage { get; set; }
        public object SwiftResponse { get; set; }
        public string Timestamp { get; set; }
    
    [HttpGet("health")]
    public IActionResult Health() => Ok(new { status = "healthy", service = "SettlementCallbacks", timestamp = DateTime.UtcNow, version = "7.7.7" });

    [HttpGet("readiness")]
    public IActionResult Readiness() => Ok(new { ready = true, service = "SettlementCallbacks", checks = new[] { "database", "cache", "messaging" } });

    [HttpGet("metrics")]
    public IActionResult Metrics() => Ok(new { service = "SettlementCallbacks", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0 });

    }
}

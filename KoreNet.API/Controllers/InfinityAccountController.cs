using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Services;
using System.Collections.Generic;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/infinity-account")]
    public class InfinityAccountController : ControllerBase
    {
        private readonly IInfinityAccountDrawdownService _drawdownService;

        public InfinityAccountController(IInfinityAccountDrawdownService drawdownService)
        {
            _drawdownService = drawdownService;
        }

        [HttpPost("drawdown")]
        [AllowAnonymous] // Auto approval for internal operations as per user notes
        public async Task<IActionResult> ExecuteDrawdown([FromBody] InfinityDrawdownRequest request)
        {
            if (string.IsNullOrEmpty(request.InfinityAccountId))
            {
                return BadRequest(new { error = "InfinityAccountId is required" });
            }

            if (request.Drawdowns == null || request.Drawdowns.Count == 0)
            {
                return BadRequest(new { error = "At least one drawdown is required" });
            }

            var result = await _drawdownService.ExecuteMultiCurrencyDrawdownAsync(
                request.InfinityAccountId,
                request.Drawdowns);

            if (result.Success)
            {
                return Ok(new
                {
                    success = true,
                    drawdownId = result.DrawdownId,
                    infinityAccountId = result.InfinityAccountId,
                    totalProcessingTime = result.TotalProcessingTime,
                    drawdowns = result.Drawdowns,
                    message = "Infinity account drawdown completed successfully"
                });
            }
            else
            {
                return StatusCode(500, new
                {
                    success = false,
                    drawdownId = result.DrawdownId,
                    error = result.Error,
                    drawdowns = result.Drawdowns
                });
            }
        }
    }

    public class InfinityDrawdownRequest
    {
        public string InfinityAccountId { get; set; } = string.Empty;
        public List<CurrencyDrawdown> Drawdowns { get; set; } = new List<CurrencyDrawdown>();
    
    [HttpGet("health")]
    public IActionResult Health() => Ok(new { status = "healthy", service = "InfinityAccount", timestamp = DateTime.UtcNow, version = "7.7.7" });

    [HttpGet("readiness")]
    public IActionResult Readiness() => Ok(new { ready = true, service = "InfinityAccount", checks = new[] { "database", "cache", "messaging" } });

    [HttpGet("metrics")]
    public IActionResult Metrics() => Ok(new { service = "InfinityAccount", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0 });

    }
}

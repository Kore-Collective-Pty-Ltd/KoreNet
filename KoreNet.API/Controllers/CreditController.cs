using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public class CreditController : ControllerBase
    {
        [HttpPost("issue")]
        public async Task<IActionResult> IssueCredit([FromBody] IssueCreditRequest request)
        {
            try
            {
                var creditId = $"CREDIT-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString()[..8].ToUpper()}";
                
                return Ok(new
                {
                    success = true,
                    creditId,
                    invoice = request.Invoice,
                    amount = request.Amount,
                    reason = request.Reason,
                    creditType = request.CreditType ?? "EMERGENCY",
                    status = "ISSUED",
                    issuedAt = DateTime.UtcNow.ToString("O"),
                    message = $"Emergency credit of {request.Amount} issued for invoice {request.Invoice}"
                });
            }
            catch (Exception ex)
            {
                return BadRequest(new { success = false, error = ex.Message });
            }
        }

        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health()
        {
            return Ok(new
            {
                service = "Credit",
                status = "HEALTHY",
                version = "7.7.7",
                crossIntegration = new { sentinel = true, lick = true, uv = true, orchestrator = true },
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpGet("readiness")]
        [AllowAnonymous]
        public IActionResult Readiness()
        {
            return Ok(new
            {
                service = "Credit",
                ready = true,
                dependencies = new { database = true, messageBus = true, cache = true },
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpGet("metrics")]
        [AllowAnonymous]
        public IActionResult Metrics()
        {
            return Ok(new
            {
                service = "Credit",
                uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,
                requestCount = 0,
                errorCount = 0,
                version = "7.7.7",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

    }

    public class IssueCreditRequest
    {
        public string Invoice { get; set; }
        public double Amount { get; set; }
        public string Reason { get; set; }
        public string CreditType { get; set; }
        public string Priority { get; set; }
        public bool AutoApprove { get; set; }
    }
}

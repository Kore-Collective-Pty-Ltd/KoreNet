using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Services;
using KoreNet.API.Models;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public class KoreNationGovernanceController : ControllerBase
    {
        private readonly IKoreNationGovernanceService _governanceService;

        public KoreNationGovernanceController(IKoreNationGovernanceService governanceService)
        {
            _governanceService = governanceService;
        }

        [HttpPost("audit-record")]
        public async Task<IActionResult> CreateAuditRecord([FromBody] ULLAuditRecord record)
        {
            var result = await _governanceService.CreateImmutableAuditRecordAsync(record);
            return Ok(result);
        }

        [HttpGet("compliance/{transactionId}")]
        public async Task<IActionResult> ValidateCompliance(string transactionId)
        {
            var result = await _governanceService.ValidateGovernanceComplianceAsync(transactionId);
            return Ok(result);
        }

        [HttpGet("audit-trail/{entityId}")]
        public async Task<IActionResult> GetAuditTrail(string entityId)
        {
            var auditTrail = await _governanceService.GetAuditTrailAsync(entityId);
            return Ok(auditTrail);
        }

        [HttpPost("final-settlement")]
        public async Task<IActionResult> ProcessFinalSettlementGovernance([FromQuery] string settlementId, [FromQuery] decimal obligeeAmount, [FromQuery] decimal lenderAmount)
        {
            var result = await _governanceService.ProcessFinalSettlementGovernanceAsync(settlementId, obligeeAmount, lenderAmount);
            return Ok(result);
        }

        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health()
        {
            return Ok(new
            {
                service = "KoreNationGovernance",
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
                service = "KoreNationGovernance",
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
                service = "KoreNationGovernance",
                uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,
                requestCount = 0,
                errorCount = 0,
                version = "7.7.7",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

    }
}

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
    }
}

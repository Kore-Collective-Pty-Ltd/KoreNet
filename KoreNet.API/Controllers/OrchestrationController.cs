using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Orchestration.Interfaces;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/orchestration")]
    [Authorize]
    public partial class OrchestrationController : ControllerBase
    {
        private readonly IOrchestrationEngine _orchestrationEngine;
        private readonly global::Common.Fabric.Audit.IAuditTrail _auditTrail;
        
        public OrchestrationController(
            IOrchestrationEngine orchestrationEngine,
            global::Common.Fabric.Audit.IAuditTrail auditTrail)
        {
            _orchestrationEngine = orchestrationEngine;
            _auditTrail = auditTrail;
        }
        
        [HttpPost("execute")]
        public async Task<IActionResult> Execute([FromBody] OrchestrationCommand command)
        {
            await _auditTrail.LogAsync("OrchestrationExecute", new
            {
                commandType = command.CommandType,
                securityLevel = command.SecurityLevel,
                timestamp = DateTime.UtcNow
            });
            
            var result = await _orchestrationEngine.ExecuteAsync(command);
            
            return Ok(result);
        }
        
        [HttpGet("status/{orchestrationId}")]
        public async Task<IActionResult> GetStatus(string orchestrationId)
        {
            var status = await _orchestrationEngine.GetStatusAsync(orchestrationId);
            return Ok(status);
        }
        
        [HttpGet("health")]
        public IActionResult Health()
        {
            return Ok(new
            {
                status = "healthy",
                integrations = new[]
                {
                    "Benjii AI",
                    "Sentinel Personas",
                    "Nvidia AI Foundry",
                    "Kore Services (Router, Treasury, Governance, Compliance, KoreNow, KoreId, KorePulse, KoreHQ, Quest)",
                    "LICK & Universal LICK",
                    "Blockchain & Escrow Smart Contracts",
                    "ML Data Integration",
                    "Kore Orchestrator"
                },
                securityLevels = new[] { "Basic", "Advanced", "Expert", "Master", "Enterprise", "WorldExpert", "Military" },
                timestamp = DateTime.UtcNow
            });
        }
    
    }
}

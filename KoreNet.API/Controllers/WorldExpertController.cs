using Microsoft.AspNetCore.Mvc;
using System.Threading.Tasks;
using KoreNet.API.Services;
using System.Collections.Generic;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/world-expert")]
    public class WorldExpertController : ControllerBase
    {
        private readonly WorldExpertService _worldExpertService;
        private readonly ILogger<WorldExpertController> _logger;

        public WorldExpertController(WorldExpertService worldExpertService, ILogger<WorldExpertController> logger)
        {
            _worldExpertService = worldExpertService;
            _logger = logger;
        }

        [HttpPost("workflow/execute")]
        public async Task<IActionResult> ExecuteWorldExpertWorkflow([FromBody] WorldExpertRequest request)
        {
            var result = await _worldExpertService.ExecuteWorldExpertWorkflow(request);
            return Ok(new
            {
                success = result.Success,
                expertLevel = result.ExpertLevel,
                workflowId = result.WorkflowId,
                workflowName = result.WorkflowName,
                duration = (result.EndTime - result.StartTime).TotalSeconds,
                message = result.Message,
                data = result
            });
        }

        [HttpGet("metrics")]
        public async Task<IActionResult> GetWorldExpertMetrics()
        {
            var metrics = await _worldExpertService.GetWorldExpertMetrics();
            return Ok(new
            {
                success = true,
                expertiseLevel = metrics.OverallExpertiseLevel,
                modulesIntegrated = metrics.ModulesIntegrated,
                totalCapabilities = metrics.TotalCapabilities,
                performanceScore = metrics.PerformanceScore,
                innovationIndex = metrics.InnovationIndex,
                quantumReadiness = metrics.QuantumReadiness,
                metrics = metrics
            });
        }
    }
}

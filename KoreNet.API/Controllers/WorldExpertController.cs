using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Services;
using KoreNet.API.Models;
using System.Collections.Generic;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    public class WorldExpertController : ControllerBase
    {
        private readonly IWorldExpertFeaturesService _worldExpertService;
        private readonly ILogger<WorldExpertController> _logger;

        public WorldExpertController(
            IWorldExpertFeaturesService worldExpertService,
            ILogger<WorldExpertController> logger)
        {
            _worldExpertService = worldExpertService;
            _logger = logger;
        }

        [HttpPost("analyze")]
        public async Task<IActionResult> ExecuteAnalysis([FromBody] AnalysisRequest request)
        {
            _logger.LogInformation("World Expert analysis requested: {AnalysisType}", request.AnalysisType);
            var result = await _worldExpertService.ExecuteWorldExpertAnalysisAsync(
                request.AnalysisType,
                request.Parameters ?? new Dictionary<string, object>());
            return Ok(result);
        }

        [HttpPost("optimize-infrastructure")]
        public async Task<IActionResult> OptimizeInfrastructure([FromBody] InfrastructureRequest request)
        {
            _logger.LogInformation("Infrastructure optimization requested for region: {Region}", request.Region);
            var result = await _worldExpertService.OptimizeGlobalInfrastructureAsync(request.Region);
            return Ok(result);
        }

        [HttpPost("quantum-analysis")]
        public async Task<IActionResult> QuantumAnalysis([FromBody] Dictionary<string, object> data)
        {
            _logger.LogInformation("Quantum analysis requested");
            var result = await _worldExpertService.PerformQuantumAnalysisAsync(data);
            return Ok(result);
        }

        [HttpPost("optimize-ai-model")]
        public async Task<IActionResult> OptimizeAIModel([FromBody] AIModelRequest request)
        {
            _logger.LogInformation("AI model optimization requested: {ModelType}", request.ModelType);
            var result = await _worldExpertService.ExecuteAIModelOptimizationAsync(request.ModelType);
            return Ok(result);
        }
    }

    public class AnalysisRequest
    {
        public string AnalysisType { get; set; }
        public Dictionary<string, object> Parameters { get; set; }
    }

    public class InfrastructureRequest
    {
        public string Region { get; set; }
    }

    public class AIModelRequest
    {
        public string ModelType { get; set; }
    }
}

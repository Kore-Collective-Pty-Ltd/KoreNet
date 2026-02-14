using System;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using KoreNet.API.Models.CorePlatform;
using KoreNet.API.Services.CorePlatform;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/optimization")]
    public class OptimizationController : ControllerBase
    {
        private readonly IOptimizationEngineService _service;
        private readonly ILogger<OptimizationController> _logger;

        public OptimizationController(IOptimizationEngineService service, ILogger<OptimizationController> logger)
        {
            _service = service;
            _logger = logger;
        }

        [HttpPost("recommendations")]
        public async Task<IActionResult> CreateRecommendation([FromBody] CreateRecommendationRequest request)
        {
            if (!ModelState.IsValid) return BadRequest(ModelState);
            var rec = await _service.CreateRecommendationAsync(request.TenantId, request.Category, request.Title, request.Description, request.Impact, request.Effort, request.Priority);
            return Ok(new { success = true, recommendationId = rec.RecommendationId, status = rec.Status });
        }

        [HttpPost("recommendations/{recommendationId}/resolve")]
        public async Task<IActionResult> ResolveRecommendation(string recommendationId)
        {
            var rec = await _service.ResolveRecommendationAsync(recommendationId);
            return Ok(new { success = true, recommendationId = rec.RecommendationId, status = rec.Status });
        }

        [HttpGet("recommendations")]
        public async Task<IActionResult> GetRecommendations([FromQuery] string tenantId, [FromQuery] string? category = null, [FromQuery] string? status = null)
        {
            var recs = await _service.GetRecommendationsAsync(tenantId, category, status);
            return Ok(new { recommendations = recs, totalCount = recs.Length });
        }

        [HttpPost("analyze")]
        public async Task<IActionResult> RunAnalysis([FromBody] RunAnalysisRequest request)
        {
            if (!ModelState.IsValid) return BadRequest(ModelState);
            var result = await _service.RunAnalysisAsync(request.TenantId);
            return Ok(result);
        }

        [HttpGet("dashboard")]
        public async Task<IActionResult> GetDashboard([FromQuery] string tenantId)
        {
            var dashboard = await _service.GetOptimizationDashboardAsync(tenantId);
            return Ok(dashboard);
        }
    }
}

using System;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using KoreNet.API.Models.CorePlatform;
using KoreNet.API.Services.CorePlatform;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/risk-engine")]
    public class RiskEngineController : ControllerBase
    {
        private readonly IRiskEngineService _service;
        private readonly ILogger<RiskEngineController> _logger;

        public RiskEngineController(IRiskEngineService service, ILogger<RiskEngineController> logger)
        {
            _service = service;
            _logger = logger;
        }

        [HttpPost("assess")]
        public async Task<IActionResult> AssessRisk([FromBody] RiskAssessmentRequest request)
        {
            if (!ModelState.IsValid) return BadRequest(ModelState);
            var assessment = await _service.AssessRiskAsync(request.TenantId, request.SubjectType, request.SubjectId, request.JurisdictionScore, request.BehaviorScore, request.AnomalyScore, request.DocumentScore, request.IpReputationScore);
            return Ok(new { success = true, assessmentId = assessment.AssessmentId, overallScore = assessment.OverallRiskScore, decision = assessment.Decision });
        }

        [HttpGet("assessments/{assessmentId}")]
        public async Task<IActionResult> GetAssessment(string assessmentId)
        {
            var assessment = await _service.GetAssessmentAsync(assessmentId);
            if (assessment == null) return NotFound(new { message = $"Assessment {assessmentId} not found" });
            return Ok(assessment);
        }

        [HttpGet("assessments")]
        public async Task<IActionResult> GetAssessments([FromQuery] string tenantId, [FromQuery] string? decision = null)
        {
            var assessments = await _service.GetAssessmentsAsync(tenantId, decision);
            return Ok(new { assessments, totalCount = assessments.Length });
        }

        [HttpGet("dashboard")]
        public async Task<IActionResult> GetDashboard([FromQuery] string tenantId)
        {
            var dashboard = await _service.GetRiskDashboardAsync(tenantId);
            return Ok(dashboard);
        }
    }
}

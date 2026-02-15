using System;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using KoreNet.API.Models.CorePlatform;
using KoreNet.API.Services.CorePlatform;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/validation-gate")]
    public class ValidationGateController : ControllerBase
    {
        private readonly IValidationGateService _service;
        private readonly ILogger<ValidationGateController> _logger;

        public ValidationGateController(IValidationGateService service, ILogger<ValidationGateController> logger)
        {
            _service = service;
            _logger = logger;
        }

        [HttpPost("run")]
        public async Task<IActionResult> RunGate([FromBody] RunValidationGateRequest request)
        {
            if (!ModelState.IsValid) return BadRequest(ModelState);
            var result = await _service.RunValidationGateAsync(request.TenantId, request.GateName, request.ValidatedBy);
            return Ok(new { success = true, resultId = result.ResultId, result = result.Result, blockers = result.Blockers });
        }

        [HttpGet("results/{resultId}")]
        public async Task<IActionResult> GetResult(string resultId)
        {
            var result = await _service.GetGateResultAsync(resultId);
            if (result == null) return NotFound(new { message = $"Result {resultId} not found" });
            return Ok(result);
        }

        [HttpGet("results")]
        public async Task<IActionResult> GetResults([FromQuery] string tenantId)
        {
            var results = await _service.GetGateResultsAsync(tenantId);
            return Ok(new { results, totalCount = results.Length });
        }

        [HttpGet("readiness")]
        public async Task<IActionResult> GetReadinessReport([FromQuery] string tenantId)
        {
            var report = await _service.GetReadinessReportAsync(tenantId);
            return Ok(report);
        }
    }
}

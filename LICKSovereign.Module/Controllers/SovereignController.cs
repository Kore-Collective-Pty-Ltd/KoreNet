using LICKSovereign.Module.Abstractions;
using LICKSovereign.Module.Models;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using System;
using System.Collections.Generic;
using System.Threading.Tasks;

namespace LICKSovereign.Module.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public class SovereignController : ControllerBase
    {
        private readonly ILogger<SovereignController> _logger;
        private readonly ISovereignOnboardingService _onboardingService;
        private readonly IPostmanGeneratorService _postmanGenerator;

        public SovereignController(
            ILogger<SovereignController> logger,
            ISovereignOnboardingService onboardingService,
            IPostmanGeneratorService postmanGenerator)
        {
            _logger = logger;
            _onboardingService = onboardingService;
            _postmanGenerator = postmanGenerator;
        }

        /// <summary>
        /// Register Sovereign.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("register")]
        public async Task<ActionResult<SovereignRegistrationResponse>> RegisterSovereign(
            [FromBody] SovereignRegistrationRequest request)
        {
            _logger.LogInformation("Sovereign registration request received: {SovereignName}", request.SovereignName);

            try
            {
                var response = await _onboardingService.RegisterSovereignAsync(request);

                if (response.Status == "Failed")
                {
                    return BadRequest(response);
                }

                return Ok(response);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error registering sovereign: {SovereignName}", request.SovereignName);
                return StatusCode(500, new { error = "Internal server error", message = ex.Message });
            }
        }

        /// <summary>
        /// Validate Documents.
        /// </summary>
        /// <param name="sovereignId">The unique identifier.</param>
        /// <param name="documents">The documents parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{sovereignId}/documents/validate")]
        public async Task<ActionResult<bool>> ValidateDocuments(
            string sovereignId,
            [FromBody] List<SovereignDocument> documents)
        {
            _logger.LogInformation("Document validation request for sovereign: {SovereignId}", sovereignId);

            try
            {
                var isValid = await _onboardingService.ValidateDocumentsAsync(sovereignId, documents);
                return Ok(new { sovereignId, isValid, timestamp = DateTime.UtcNow });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error validating documents for sovereign: {SovereignId}", sovereignId);
                return StatusCode(500, new { error = "Internal server error", message = ex.Message });
            }
        }

        /// <summary>
        /// Get SLA Metrics.
        /// </summary>
        /// <param name="sovereignId">The unique identifier.</param>
        /// <param name="startDate">The date value.</param>
        /// <param name="endDate">The date value.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{sovereignId}/sla/metrics")]
        public async Task<ActionResult<SLAMetrics>> GetSLAMetrics(
            string sovereignId,
            [FromQuery] DateTime? startDate,
            [FromQuery] DateTime? endDate)
        {
            _logger.LogInformation("SLA metrics request for sovereign: {SovereignId}", sovereignId);

            try
            {
                var metrics = await _onboardingService.GetSLAMetricsAsync(sovereignId, startDate, endDate);
                return Ok(metrics);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting SLA metrics for sovereign: {SovereignId}", sovereignId);
                return StatusCode(500, new { error = "Internal server error", message = ex.Message });
            }
        }

        /// <summary>
        /// Generate Postman Collection.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("postman/collection")]
        public async Task<ActionResult<string>> GeneratePostmanCollection(
            [FromBody] Dictionary<string, string> request)
        {
            _logger.LogInformation("Postman collection generation request");

            try
            {
                // PRODUCTION ENFORCEMENT: Sovereign domain must be provided - no example fallback
                var sovereignDomain = request.GetValueOrDefault("sovereignDomain") 
                    ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: sovereignDomain must be provided in request."); // Production: operation guard
                var collection = await _postmanGenerator.GenerateCollectionAsync(sovereignDomain);
                var json = await _postmanGenerator.ExportCollectionAsync(collection);

                return Ok(new { collection = json, timestamp = DateTime.UtcNow });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error generating Postman collection");
                return StatusCode(500, new { error = "Internal server error", message = ex.Message });
            }
        }

        /// <summary>
        /// Generate Postman Environment.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("postman/environment")]
        public async Task<ActionResult<string>> GeneratePostmanEnvironment(
            [FromBody] Dictionary<string, string> request)
        {
            _logger.LogInformation("Postman environment generation request");

            try
            {
                // PRODUCTION ENFORCEMENT: Sovereign domain must be provided - no example fallback
                var sovereignDomain = request.GetValueOrDefault("sovereignDomain") 
                    ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: sovereignDomain must be provided in request."); // Production: operation guard
                var jwtToken = request.GetValueOrDefault("jwtToken", "<INSERT-JWT>");
                var jwksUrl = request.GetValueOrDefault("jwksUrl", $"https://{sovereignDomain}/.well-known/jwks.json");

                var environment = await _postmanGenerator.GenerateEnvironmentAsync(sovereignDomain, jwtToken, jwksUrl);
                var json = await _postmanGenerator.ExportEnvironmentAsync(environment);

                return Ok(new { environment = json, timestamp = DateTime.UtcNow });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error generating Postman environment");
                return StatusCode(500, new { error = "Internal server error", message = ex.Message });
            }
        }
    }
}

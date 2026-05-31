using LICKSovereign.Module.Abstractions;
using LICKSovereign.Module.Models;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using System;
using System.Threading.Tasks;

namespace LICKSovereign.Module.Controllers
{
    [ApiController]
    [Route("api/jwt")]
    [Authorize]
    public class JwtRevocationController : ControllerBase
    {
        private readonly ILogger<JwtRevocationController> _logger;
        private readonly ISovereignOnboardingService _onboardingService;

        public JwtRevocationController(
            ILogger<JwtRevocationController> logger,
            ISovereignOnboardingService onboardingService)
        {
            _logger = logger;
            _onboardingService = onboardingService;
        }

        /// <summary>
        /// Check Revocation.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("check-revocation")]
        public async Task<ActionResult<JwtRevocationCheckResponse>> CheckRevocation(
            [FromBody] JwtRevocationCheckRequest request)
        {
            _logger.LogInformation("JWT revocation check request");

            try
            {
                var response = await _onboardingService.CheckJwtRevocationAsync(request);
                return Ok(response);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error checking JWT revocation");
                return StatusCode(500, new { error = "Internal server error", message = ex.Message });
            }
        }
    }
}

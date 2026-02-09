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
    [Route("api/[controller]")]
    [Authorize]
    public class CertificateController : ControllerBase
    {
        private readonly ILogger<CertificateController> _logger;
        private readonly ISovereignOnboardingService _onboardingService;

        public CertificateController(
            ILogger<CertificateController> logger,
            ISovereignOnboardingService onboardingService)
        {
            _logger = logger;
            _onboardingService = onboardingService;
        }

        [HttpGet("status")]
        [HttpGet("{sovereignId}/status")]
        public async Task<ActionResult<CertificateHealthResponse>> GetCertificateStatus(string? sovereignId = null)
        {
            sovereignId ??= "default";
            _logger.LogInformation("Certificate status check for sovereign: {SovereignId}", sovereignId);

            try
            {
                var response = await _onboardingService.GetCertificateHealthAsync(sovereignId);
                return Ok(response);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error checking certificate status for sovereign: {SovereignId}", sovereignId);
                return StatusCode(500, new { error = "Internal server error", message = ex.Message });
            }
        }

        [HttpPost("{sovereignId}/renew")]
        public async Task<ActionResult<bool>> RenewCertificate(string sovereignId)
        {
            _logger.LogInformation("Certificate renewal request for sovereign: {SovereignId}", sovereignId);

            try
            {
                var success = await _onboardingService.RenewCertificateAsync(sovereignId);
                
                if (success)
                {
                    return Ok(new { success = true, message = "Certificate renewed successfully", timestamp = DateTime.UtcNow });
                }

                return BadRequest(new { success = false, message = "Certificate renewal failed" });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error renewing certificate for sovereign: {SovereignId}", sovereignId);
                return StatusCode(500, new { error = "Internal server error", message = ex.Message });
            }
        }
    }
}

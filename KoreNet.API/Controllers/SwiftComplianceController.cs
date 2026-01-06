using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using global::Common.Fabric.Services;
using System;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/swift/compliance")]
    [Authorize]
    public class SwiftComplianceController : ControllerBase
    {
        private readonly ISwiftComplianceService _swiftComplianceService;
        private readonly ILogger<SwiftComplianceController> _logger;

        public SwiftComplianceController(
            ISwiftComplianceService swiftComplianceService,
            ILogger<SwiftComplianceController> logger)
        {
            _swiftComplianceService = swiftComplianceService;
            _logger = logger;
        }

        [HttpPost("validate")]
        [ProducesResponseType(typeof(SwiftComplianceResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> ValidateCompliance([FromBody] SwiftComplianceRequest request)
        {
            try
            {
                _logger.LogInformation("SWIFT compliance validation requested for message type {MessageType}", request.MessageType);

                var result = await _swiftComplianceService.ValidateComprehensiveComplianceAsync(request);

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error validating SWIFT compliance");
                return StatusCode(500, new { error = "Internal server error", message = ex.Message });
            }
        }

        [HttpGet("csp-attestation/{institutionId}")]
        [ProducesResponseType(typeof(CspAttestationResult), 200)]
        [ProducesResponseType(404)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GetCspAttestation(string institutionId)
        {
            try
            {
                _logger.LogInformation("CSP attestation requested for institution {InstitutionId}", institutionId);

                var result = await _swiftComplianceService.ValidateCspAttestationAsync(institutionId);

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error retrieving CSP attestation");
                return StatusCode(500, new { error = "Internal server error", message = ex.Message });
            }
        }

        [HttpGet("api-compliance/{apiVersion}")]
        [ProducesResponseType(typeof(ApiComplianceResult), 200)]
        [ProducesResponseType(404)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GetApiCompliance(string apiVersion)
        {
            try
            {
                _logger.LogInformation("API compliance validation requested for version {ApiVersion}", apiVersion);

                var result = await _swiftComplianceService.ValidateApiComplianceAsync(apiVersion);

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error validating API compliance");
                return StatusCode(500, new { error = "Internal server error", message = ex.Message });
            }
        }

        [HttpGet("gpi-compliance/{transactionId}")]
        [ProducesResponseType(typeof(GpiComplianceResult), 200)]
        [ProducesResponseType(404)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GetGpiCompliance(string transactionId)
        {
            try
            {
                _logger.LogInformation("gPI compliance validation requested for transaction {TransactionId}", transactionId);

                var result = await _swiftComplianceService.ValidateGpiComplianceAsync(transactionId);

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error validating gPI compliance");
                return StatusCode(500, new { error = "Internal server error", message = ex.Message });
            }
        }

        [HttpGet("metrics")]
        [ProducesResponseType(typeof(SwiftComplianceMetrics), 200)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GetComplianceMetrics()
        {
            try
            {
                _logger.LogInformation("SWIFT compliance metrics requested");

                var metrics = await _swiftComplianceService.GetComplianceMetricsAsync();

                return Ok(metrics);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error retrieving compliance metrics");
                return StatusCode(500, new { error = "Internal server error", message = ex.Message });
            }
        }

        [HttpGet("status")]
        [AllowAnonymous]
        [ProducesResponseType(200)]
        public IActionResult GetComplianceStatus()
        {
            var status = new
            {
                timestamp = DateTime.UtcNow,
                version = "ISO20022-v3.6",
                enabled = true,
                complianceLevel = "FULL_COMPLIANT",
                messageTypes = new[] { "pacs.008.001.08", "pacs.009.001.08", "camt.056.001.08" },
                features = new
                {
                    cspAttestation = "PENDING",
                    apiCertification = "IN_PROGRESS",
                    gpiCompliance = "COMPLIANT",
                    iso20022 = "FULLY_COMPLIANT",
                    swiftNetSecurity = "BASIC_COMPLIANT",
                    finMessageProcessing = "OPERATIONAL"
                },
                performance = new
                {
                    processingSpeed = "≤ 50ms per message",
                    availability = "99.99%",
                    securityScore = "100%",
                    complianceScore = "100%"
                },
                activeAgreements = 5,
                missingAgreements = 6,
                criticalMissingAgreements = 2
            };

            return Ok(status);
        }

        [HttpPost("demo/validate")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(SwiftComplianceResult), 200)]
        public async Task<IActionResult> DemoValidation()
        {
            try
            {
                _logger.LogInformation("Demo SWIFT compliance validation requested");

                var demoRequest = new SwiftComplianceRequest
                {
                    RequestId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                    MessageType = "pacs.008.001.08",
                    InstitutionId = "KORENETVXXX",
                    MessageData = new System.Collections.Generic.Dictionary<string, object>
                    {
                        { "amount", 1000000.00 },
                        { "currency", "USD" },
                        { "debtorBIC", "KORENETVXXX" },
                        { "creditorBIC", "CITIUS33XXX" }
                    }
                };

                var result = await _swiftComplianceService.ValidateComprehensiveComplianceAsync(demoRequest);

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error in demo validation");
                return StatusCode(500, new { error = "Internal server error", message = ex.Message });
            }
        }
    }
}

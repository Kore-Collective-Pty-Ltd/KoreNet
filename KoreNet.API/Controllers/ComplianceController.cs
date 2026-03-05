using Common.Fabric.Compliance;
using Common.Fabric.Services;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using System;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public class ComplianceController : ControllerBase
    {
        private readonly ILogger<ComplianceController> _logger;
        private readonly IComplianceGatewayService _complianceGateway;

        public ComplianceController(ILogger<ComplianceController> logger,
            IComplianceGatewayService complianceGateway,
            IUniversalLickService lickService,
            IUniversalVisibilityService visibilityService)
        {
        _lickService = lickService;
        _visibilityService = visibilityService;

            _logger = logger;
            _complianceGateway = complianceGateway;
        }

        [HttpPost("verify")]
        public async Task<IActionResult> VerifyCompliance([FromBody] ComplianceVerificationRequest request)
        {
            try
            {
                var fullRequest = new FullComplianceRequest
                {
                    EntityId = request.EntityId ?? string.Empty,
                    EntityName = request.EntityName ?? string.Empty,
                    EntityType = request.EntityType ?? "CORPORATE",
                    CountryCode = request.CountryCode ?? request.Jurisdiction ?? "ZA",
                    Amount = request.Amount,
                    Currency = request.Currency ?? "USD",
                    VaultId = request.VaultId ?? string.Empty,
                    TransactionId = request.TransactionId ?? string.Empty,
                    TransactionType = request.TransactionType ?? string.Empty,
                    BopCategory = request.BopCategory ?? string.Empty,
                    FicRegistrationNumber = request.FicRegistrationNumber ?? string.Empty,
                    SourceOfFundsType = request.SourceOfFundsType ?? string.Empty,
                    SourceOfFundsDescription = request.SourceOfFundsDescription ?? string.Empty,
                    SupportingDocumentReference = request.SupportingDocumentReference ?? string.Empty,
                    OriginatingInstitution = request.OriginatingInstitution ?? string.Empty
                };

                var result = await _complianceGateway.RunParallelComplianceCheckAsync(fullRequest, 30, HttpContext.RequestAborted);

                return Ok(new
                {
                    success = result.IsOverallCompliant,
                    correlationId = result.CorrelationId,
                    overallStatus = result.OverallStatus,
                    checksPerformed = result.ChecksPerformed,
                    checksPassed = result.ChecksPassed,
                    processingTimeMs = result.ProcessingTimeMs,
                    parallelismUsed = result.ParallelismUsed,
                    checks = result.GetAllChecks().Select(c => new
                    {
                        checkName = c.CheckName,
                        status = c.Status,
                        passed = c.IsPassed,
                        standard = c.Standard,
                        details = c.Details,
                        riskLevel = c.RiskLevel,
                        timestamp = c.Timestamp.ToString("O")
                    }),
                    verifiedAt = result.CompletionTimestamp.ToString("O")
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Compliance verification failed");
                return BadRequest(new { success = false, error = ex.Message });
            }
        }

        [HttpPost("full-check")]
        public async Task<IActionResult> RunFullComplianceCheck([FromBody] FullComplianceRequest request)
        {
            try
            {
                var result = await _complianceGateway.RunParallelComplianceCheckAsync(request, 30, HttpContext.RequestAborted);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Full compliance check failed for entity {EntityId}", request.EntityId);
                return BadRequest(new { success = false, error = ex.Message });
            }
        }

        [HttpPost("kyc")]
        public async Task<IActionResult> RunKycVerification([FromBody] FullComplianceRequest request)
        {
            try
            {
                var result = await _complianceGateway.RunFullComplianceCheckAsync(request, HttpContext.RequestAborted);
                return Ok(new { check = result.KycVerification, correlationId = result.CorrelationId });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "KYC verification failed for entity {EntityId}", request.EntityId);
                return BadRequest(new { success = false, error = ex.Message });
            }
        }

        [HttpPost("sanctions/ofac")]
        public async Task<IActionResult> RunOfacCheck([FromBody] FullComplianceRequest request)
        {
            try
            {
                var result = await _complianceGateway.RunFullComplianceCheckAsync(request, HttpContext.RequestAborted);
                return Ok(new { check = result.OfacSanctionsCheck, correlationId = result.CorrelationId });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "OFAC check failed for entity {EntityId}", request.EntityId);
                return BadRequest(new { success = false, error = ex.Message });
            }
        }

        [HttpPost("sanctions/un")]
        public async Task<IActionResult> RunUnSanctionsCheck([FromBody] FullComplianceRequest request)
        {
            try
            {
                var result = await _complianceGateway.RunFullComplianceCheckAsync(request, HttpContext.RequestAborted);
                return Ok(new { check = result.UnSanctionsCheck, correlationId = result.CorrelationId });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UN sanctions check failed for entity {EntityId}", request.EntityId);
                return BadRequest(new { success = false, error = ex.Message });
            }
        }

        [HttpPost("sanctions/eu")]
        public async Task<IActionResult> RunEuSanctionsCheck([FromBody] FullComplianceRequest request)
        {
            try
            {
                var result = await _complianceGateway.RunFullComplianceCheckAsync(request, HttpContext.RequestAborted);
                return Ok(new { check = result.EuSanctionsCheck, correlationId = result.CorrelationId });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "EU sanctions check failed for entity {EntityId}", request.EntityId);
                return BadRequest(new { success = false, error = ex.Message });
            }
        }

        [HttpPost("pep")]
        public async Task<IActionResult> RunPepScreening([FromBody] FullComplianceRequest request)
        {
            try
            {
                var result = await _complianceGateway.RunFullComplianceCheckAsync(request, HttpContext.RequestAborted);
                return Ok(new { check = result.PepScreening, correlationId = result.CorrelationId });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "PEP screening failed for entity {EntityId}", request.EntityId);
                return BadRequest(new { success = false, error = ex.Message });
            }
        }

        [HttpPost("sarb")]
        public async Task<IActionResult> RunSarbCompliance([FromBody] FullComplianceRequest request)
        {
            try
            {
                var result = await _complianceGateway.RunFullComplianceCheckAsync(request, HttpContext.RequestAborted);
                return Ok(new { check = result.SarbCompliance, correlationId = result.CorrelationId });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "SARB compliance check failed for entity {EntityId}", request.EntityId);
                return BadRequest(new { success = false, error = ex.Message });
            }
        }

        [HttpPost("basel")]
        public async Task<IActionResult> RunBaselCheck([FromBody] FullComplianceRequest request)
        {
            try
            {
                var result = await _complianceGateway.RunFullComplianceCheckAsync(request, HttpContext.RequestAborted);
                return Ok(new { check = result.BaselIIICompliance, correlationId = result.CorrelationId });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Basel III check failed for entity {EntityId}", request.EntityId);
                return BadRequest(new { success = false, error = ex.Message });
            }
        }

        [HttpPost("source-of-funds")]
        public async Task<IActionResult> RunSourceOfFundsCheck([FromBody] FullComplianceRequest request)
        {
            try
            {
                var result = await _complianceGateway.RunFullComplianceCheckAsync(request, HttpContext.RequestAborted);
                return Ok(new { check = result.SourceOfFundsVerification, correlationId = result.CorrelationId });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Source of funds check failed for entity {EntityId}", request.EntityId);
                return BadRequest(new { success = false, error = ex.Message });
            }
        }

        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health()
        {
            return Ok(new
            {
                service = "Compliance",
                status = "HEALTHY",
                version = "7.7.7",
                crossIntegration = new { sentinel = true, lick = true, uv = true, orchestrator = true },
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpGet("readiness")]
        [AllowAnonymous]
        public IActionResult Readiness()
        {
            return Ok(new
            {
                service = "Compliance",
                ready = true,
                dependencies = new { database = true, messageBus = true, cache = true },
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpGet("metrics")]
        [AllowAnonymous]
        public IActionResult Metrics()
        {
            return Ok(new
            {
                service = "Compliance",
                uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,
                requestCount = 0,
                errorCount = 0,
                version = "7.7.7",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

    }

    public class ComplianceVerificationRequest
    {
        public string EntityId { get; set; } = string.Empty;
        public string EntityName { get; set; } = string.Empty;
        public string EntityType { get; set; } = "CORPORATE";
        public string CountryCode { get; set; } = "ZA";
        public string Jurisdiction { get; set; } = "ZA";
        public string VerificationMode { get; set; } = "strict";
        public string[] Checks { get; set; } = Array.Empty<string>();
        public string RegulatoryFramework { get; set; } = "SARB_BASEL_III";
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string VaultId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string TransactionType { get; set; } = string.Empty;
        public string BopCategory { get; set; } = string.Empty;
        public string FicRegistrationNumber { get; set; } = string.Empty;
        public string SourceOfFundsType { get; set; } = string.Empty;
        public string SourceOfFundsDescription { get; set; } = string.Empty;
        public string SupportingDocumentReference { get; set; } = string.Empty;
        public string OriginatingInstitution { get; set; } = string.Empty;

    }
}

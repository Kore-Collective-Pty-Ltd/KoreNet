using global::Common.Fabric.Compliance;
using global::Common.Fabric.Services;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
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
    public partial class ComplianceController : ControllerBase
    {
        private readonly ILogger<ComplianceController> _logger;
        private readonly IUniversalLickService _lickService;
        private readonly IUniversalVisibilityService _visibilityService;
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
        /// <summary>
        /// Verify Compliance.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
            }
        }
        /// <summary>
        /// Run Full Compliance Check.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
            }
        }
        /// <summary>
        /// Run Kyc Verification.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
            }
        }
        /// <summary>
        /// Run Ofac Check.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
            }
        }
        /// <summary>
        /// Run Un Sanctions Check.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
            }
        }
        /// <summary>
        /// Run Eu Sanctions Check.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
            }
        }
        /// <summary>
        /// Run Pep Screening.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
            }
        }
        /// <summary>
        /// Run Sarb Compliance.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
            }
        }
        /// <summary>
        /// Run Basel Check.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
            }
        }
        /// <summary>
        /// Run Source Of Funds Check.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
            }
        }
        /// <summary>
        /// Health.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health()
        {
            return KoreNet.API.Helpers.LiveHealthResponses.Health(this);
        }
        /// <summary>
        /// Readiness.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("readiness")]
        [AllowAnonymous]
        public IActionResult Readiness()
        {
            return KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);
        }
        /// <summary>
        /// Metrics.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
        /// <summary>
        /// Lick Authenticate.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("lick/authenticate")]
        public async Task<IActionResult> LickAuthenticate([FromBody] object request, CancellationToken ct = default)
        {
            var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "Compliance-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("Compliance", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "Compliance",
                timestamp = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Uv Visibility.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("uv/visibility")]
        public async Task<IActionResult> UvVisibility([FromBody] object request, CancellationToken ct = default)
        {
            var dashboard = await _visibilityService.GetSystemDashboardAsync(ct);
            return Ok(new
            {
                visible = true,
                modes = global::Common.Fabric.Services.UniversalVisibilityService.SupportedModes.Count,
                apoState = "SPENDABLE",
                pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",
                systemHealth = dashboard.SystemHealth.OverallHealth,
                activeAlerts = dashboard.ActiveAlerts.Count,
                escrowsActive = dashboard.EscrowMetrics.TotalActiveEscrows,
                service = "Compliance",
                timestamp = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Gfo Execute.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("gfo/execute")]
<<<<<<< HEAD
        [HttpPost("gfo/execute")]
    public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
=======
        public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
>>>>>>> origin/main
            => await ProductionEndpointHelper.ResolveAsync(this, "gfo/execute", request, ct);
        /// <summary>
        /// Cross Integration Sync.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("cross-integration/sync")]
<<<<<<< HEAD
        [HttpPost("cross-integration/sync")]
    public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
=======
        public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
>>>>>>> origin/main
            => await ProductionEndpointHelper.ResolveAsync(this, "cross-integration/sync", request, ct);
        /// <summary>
        /// Orchestrator Execute.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("orchestrator/execute")]
<<<<<<< HEAD
        [HttpPost("orchestrator/execute")]
    public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
=======
        public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
>>>>>>> origin/main
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);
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

<<<<<<< HEAD
﻿using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using KoreNet.API.Models;
using KoreNet.API.Services;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/[controller]")]
    public partial class AcquisitionBondController : ControllerBase
    {
        private readonly IAcquisitionSuretyBondService _bondService;
        private readonly IPdfCertificateService _pdfCertificateService;
        private readonly IAuditTrail _auditTrail;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<AcquisitionBondController> _logger;

        public AcquisitionBondController(
            IAcquisitionSuretyBondService bondService,
            IPdfCertificateService pdfCertificateService,
            IAuditTrail auditTrail,
            ILogger<AcquisitionBondController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _bondService = bondService;
            _pdfCertificateService = pdfCertificateService;
            _auditTrail = auditTrail;
            _logger = logger;
        }
        /// <summary>
        /// Create Acquisition Bond.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("create")]
        public async Task<ActionResult<AcquisitionBondCreationResult>> CreateAcquisitionBond([FromBody] AcquisitionSuretyBondRequest request)
        {
            try
            {
                _logger.LogInformation("Creating $225M acquisition surety bond for KoreChain.io + KoreConex");

                var result = await _bondService.CreateAcquisitionSuretyBondAsync(request);

                if (!result.Success)
                {
                    return BadRequest(new { success = false, error = result.Error });
                }

                await _auditTrail.LogAsync("acquisition_bond_created_via_api", new
                {
                    bondId = result.BondId,
                    bondAmount = request.BondAmount,
                    currency = request.Currency,
                    callableWindowDays = request.CallableWindowDays,
                    payoutMultiplier = request.PayoutMultiplier
                });

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to create acquisition surety bond");
                throw;
            }
        }
        /// <summary>
        /// Submit Claim.
        /// </summary>
        /// <param name="bondId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{bondId}/claim")]
        public async Task<ActionResult<BondClaimResult>> SubmitClaim(string bondId, [FromBody] BondClaimRequest request)
        {
            try
            {
                request.BondId = bondId;
                _logger.LogInformation("Processing bond claim for {BondId} by {AttorneyEmail}", bondId, request.AttorneyEmail);

                var result = await _bondService.SubmitBondClaimAsync(request);

                if (!result.Success)
                {
                    return BadRequest(new { success = false, error = result.Error });
                }

                await _auditTrail.LogAsync("bond_claim_submitted_via_api", new
                {
                    claimId = result.ClaimId,
                    bondId,
                    claimType = request.ClaimType,
                    attorneyEmail = request.AttorneyEmail,
                    claimAmount = result.ClaimAmount
                });

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to submit bond claim for {BondId}", bondId);
                throw;
            }
        }
        /// <summary>
        /// Get Bond Status.
        /// </summary>
        /// <param name="bondId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{bondId}/status")]
        public async Task<ActionResult<AcquisitionSuretyBond>> GetBondStatus(string bondId)
        {
            try
            {
                _logger.LogInformation("Retrieving bond status for {BondId}", bondId);

                var bond = await _bondService.GetBondStatusAsync(bondId);

                if (bond == null)
                {
                    return NotFound(new { success = false, error = "Bond not found" });
                }

                return Ok(bond);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to retrieve bond status for {BondId}", bondId);
                throw;
            }
        }
        /// <summary>
        /// Validate Attorney Access.
        /// </summary>
        /// <param name="bondId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{bondId}/validate-attorney")]
        public async Task<ActionResult> ValidateAttorneyAccess(string bondId, [FromBody] AttorneyValidationRequest request)
        {
            try
            {
                _logger.LogInformation("Validating attorney access for {AttorneyEmail} on bond {BondId}", request.AttorneyEmail, bondId);

                var isValid = await _bondService.ValidateAttorneyAccessAsync(bondId, request.AttorneyEmail, request.LickSignature);

                if (!isValid)
                {
                    return Unauthorized(new { success = false, error = "Attorney access validation failed" });
                }

                return Ok(new { success = true, message = "Attorney access validated successfully" });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to validate attorney access for {BondId}", bondId);
                throw;
            }
        }
        /// <summary>
        /// Get Bond Certificate Pdf.
        /// </summary>
        /// <param name="bondId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{bondId}/certificate/pdf")]
        public async Task<ActionResult> GetBondCertificatePdf(string bondId)
        {
            try
            {
                _logger.LogInformation("Generating bond certificate PDF for {BondId}", bondId);

                var bond = await _bondService.GetBondStatusAsync(bondId);
                if (bond == null)
                {
                    return NotFound(new { success = false, error = "Bond not found" });
                }

                var acquisitionBondPdfService = HttpContext.RequestServices.GetRequiredService<IAcquisitionBondPdfService>();
                var pdfBytes = await acquisitionBondPdfService.GenerateBondCertificatePdfAsync(bond);

                if (pdfBytes == null || pdfBytes.Length == 0)
                {
                    return NotFound(new { success = false, error = "Certificate not found" });
                }

                var fileName = $"acquisition-bond-certificate-{bondId[..8]}.pdf";
                return File(pdfBytes, "application/pdf", fileName);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate bond certificate PDF for {BondId}", bondId);
                throw;
            }
        }
        /// <summary>
        /// Get Lloyds Policy Pdf.
        /// </summary>
        /// <param name="bondId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{bondId}/lloyds-policy/pdf")]
        public async Task<ActionResult> GetLloydsPolicyPdf(string bondId)
        {
            try
            {
                _logger.LogInformation("Generating Lloyd's policy PDF for {BondId}", bondId);

                var bond = await _bondService.GetBondStatusAsync(bondId);
                if (bond == null)
                {
                    return NotFound(new { success = false, error = "Bond not found" });
                }

                var acquisitionBondPdfService = HttpContext.RequestServices.GetRequiredService<IAcquisitionBondPdfService>();
                var pdfBytes = await acquisitionBondPdfService.GenerateLloydsPolicyPdfAsync(bond);

                if (pdfBytes == null || pdfBytes.Length == 0)
                {
                    return NotFound(new { success = false, error = "Lloyd's policy not found" });
                }

                var fileName = $"lloyds-policy-{bondId[..8]}.pdf";
                return File(pdfBytes, "application/pdf", fileName);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate Lloyd's policy PDF for {BondId}", bondId);
                throw;
            }
        }
        /// <summary>
        /// Get Comprehensive Documentation Pdf.
        /// </summary>
        /// <param name="bondId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{bondId}/comprehensive-documentation/pdf")]
        public async Task<ActionResult> GetComprehensiveDocumentationPdf(string bondId)
        {
            try
            {
                _logger.LogInformation("Generating comprehensive documentation PDF for {BondId}", bondId);

                var bond = await _bondService.GetBondStatusAsync(bondId);
                if (bond == null)
                {
                    return NotFound(new { success = false, error = "Bond not found" });
                }

                var pdfBytes = await GenerateComprehensiveDocumentationAsync(bond);

                if (pdfBytes == null || pdfBytes.Length == 0)
                {
                    return NotFound(new { success = false, error = "Documentation not found" });
                }

                var fileName = $"acquisition-bond-comprehensive-{bondId[..8]}.pdf";
                return File(pdfBytes, "application/pdf", fileName);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate comprehensive documentation PDF for {BondId}", bondId);
                throw;
            }
        }
        /// <summary>
        /// Sync To Cosmos Db.
        /// </summary>
        /// <param name="bondId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{bondId}/sync/cosmosdb")]
        public async Task<ActionResult> SyncToCosmosDb(string bondId)
        {
            try
            {
                _logger.LogInformation("Syncing bond {BondId} to Cosmos DB", bondId);

                var success = await _bondService.SyncToCosmosDbAsync(bondId);

                if (!success)
                {
                    return BadRequest(new { success = false, error = "Failed to sync to Cosmos DB" });
                }

                return Ok(new { success = true, message = "Bond synced to Cosmos DB successfully" });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to sync bond {BondId} to Cosmos DB", bondId);
                throw;
            }
        }
        /// <summary>
        /// Sync To Kore Ledger.
        /// </summary>
        /// <param name="bondId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{bondId}/sync/koreledger")]
        public async Task<ActionResult> SyncToKoreLedger(string bondId)
        {
            try
            {
                _logger.LogInformation("Syncing bond {BondId} to KoreLedger", bondId);

                var success = await _bondService.SyncToKoreLedgerAsync(bondId);

                if (!success)
                {
                    return BadRequest(new { success = false, error = "Failed to sync to KoreLedger" });
                }

                return Ok(new { success = true, message = "Bond synced to KoreLedger successfully" });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to sync bond {BondId} to KoreLedger", bondId);
                throw;
            }
        }
        /// <summary>
        /// Perform Aml Kyc Screening.
        /// </summary>
        /// <param name="bondId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{bondId}/aml-kyc-screening")]
        public async Task<ActionResult> PerformAmlKycScreening(string bondId, [FromBody] AmlKycScreeningRequest request)
        {
            try
            {
                _logger.LogInformation("Performing AML/KYC screening for bond {BondId}", bondId);

                var success = await _bondService.PerformAmlKycScreeningAsync(bondId, request.RecipientInfo);

                if (!success)
                {
                    return BadRequest(new { success = false, error = "AML/KYC screening failed" });
                }

                return Ok(new { success = true, message = "AML/KYC screening passed" });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to perform AML/KYC screening for bond {BondId}", bondId);
                throw;
            }
        }

        private async Task<byte[]> GenerateComprehensiveDocumentationAsync(AcquisitionSuretyBond bond)
        {
            try
            {
                var acquisitionBondPdfService = HttpContext.RequestServices.GetRequiredService<IAcquisitionBondPdfService>();
                return await acquisitionBondPdfService.GenerateComprehensiveKipReportPackAsync(bond);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate comprehensive documentation for bond {BondId}", bond.BondId);
                return Array.Empty<byte>(); // Production: empty array return
            }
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "AcquisitionBond-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("AcquisitionBond", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "AcquisitionBond",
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
                service = "AcquisitionBond",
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
        [HttpPost("gfo/execute")]
    public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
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
        [HttpPost("cross-integration/sync")]
    public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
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
        [HttpPost("orchestrator/execute")]
    public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);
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
        public IActionResult Health() => KoreNet.API.Helpers.LiveHealthResponses.Health(this);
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
        public IActionResult Readiness() => KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);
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
        public IActionResult Metrics() => Ok(new { service = "AcquisitionBond", version = "7.7.7", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0, timestamp = DateTime.UtcNow.ToString("O") });

}

    public class AttorneyValidationRequest
    {
        public string AttorneyEmail { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
    }

    public class AmlKycScreeningRequest
    {
        public string RecipientInfo { get; set; } = string.Empty;
    }
}
=======
﻿using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using KoreNet.API.Models;
using KoreNet.API.Services;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/[controller]")]
    public partial class AcquisitionBondController : ControllerBase
    {
        private readonly IAcquisitionSuretyBondService _bondService;
        private readonly IPdfCertificateService _pdfCertificateService;
        private readonly IAuditTrail _auditTrail;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<AcquisitionBondController> _logger;

        public AcquisitionBondController(
            IAcquisitionSuretyBondService bondService,
            IPdfCertificateService pdfCertificateService,
            IAuditTrail auditTrail,
            ILogger<AcquisitionBondController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _bondService = bondService;
            _pdfCertificateService = pdfCertificateService;
            _auditTrail = auditTrail;
            _logger = logger;
        }
        /// <summary>
        /// Create Acquisition Bond.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("create")]
        public async Task<ActionResult<AcquisitionBondCreationResult>> CreateAcquisitionBond([FromBody] AcquisitionSuretyBondRequest request)
        {
            try
            {
                _logger.LogInformation("Creating $225M acquisition surety bond for KoreChain.io + KoreConex");

                var result = await _bondService.CreateAcquisitionSuretyBondAsync(request);

                if (!result.Success)
                {
                    return BadRequest(new { success = false, error = result.Error });
                }

                await _auditTrail.LogAsync("acquisition_bond_created_via_api", new
                {
                    bondId = result.BondId,
                    bondAmount = request.BondAmount,
                    currency = request.Currency,
                    callableWindowDays = request.CallableWindowDays,
                    payoutMultiplier = request.PayoutMultiplier
                });

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to create acquisition surety bond");
                throw;
            }
        }
        /// <summary>
        /// Submit Claim.
        /// </summary>
        /// <param name="bondId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{bondId}/claim")]
        public async Task<ActionResult<BondClaimResult>> SubmitClaim(string bondId, [FromBody] BondClaimRequest request)
        {
            try
            {
                request.BondId = bondId;
                _logger.LogInformation("Processing bond claim for {BondId} by {AttorneyEmail}", bondId, request.AttorneyEmail);

                var result = await _bondService.SubmitBondClaimAsync(request);

                if (!result.Success)
                {
                    return BadRequest(new { success = false, error = result.Error });
                }

                await _auditTrail.LogAsync("bond_claim_submitted_via_api", new
                {
                    claimId = result.ClaimId,
                    bondId,
                    claimType = request.ClaimType,
                    attorneyEmail = request.AttorneyEmail,
                    claimAmount = result.ClaimAmount
                });

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to submit bond claim for {BondId}", bondId);
                throw;
            }
        }
        /// <summary>
        /// Get Bond Status.
        /// </summary>
        /// <param name="bondId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{bondId}/status")]
        public async Task<ActionResult<AcquisitionSuretyBond>> GetBondStatus(string bondId)
        {
            try
            {
                _logger.LogInformation("Retrieving bond status for {BondId}", bondId);

                var bond = await _bondService.GetBondStatusAsync(bondId);

                if (bond == null)
                {
                    return NotFound(new { success = false, error = "Bond not found" });
                }

                return Ok(bond);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to retrieve bond status for {BondId}", bondId);
                throw;
            }
        }
        /// <summary>
        /// Validate Attorney Access.
        /// </summary>
        /// <param name="bondId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{bondId}/validate-attorney")]
        public async Task<ActionResult> ValidateAttorneyAccess(string bondId, [FromBody] AttorneyValidationRequest request)
        {
            try
            {
                _logger.LogInformation("Validating attorney access for {AttorneyEmail} on bond {BondId}", request.AttorneyEmail, bondId);

                var isValid = await _bondService.ValidateAttorneyAccessAsync(bondId, request.AttorneyEmail, request.LickSignature);

                if (!isValid)
                {
                    return Unauthorized(new { success = false, error = "Attorney access validation failed" });
                }

                return Ok(new { success = true, message = "Attorney access validated successfully" });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to validate attorney access for {BondId}", bondId);
                throw;
            }
        }
        /// <summary>
        /// Get Bond Certificate Pdf.
        /// </summary>
        /// <param name="bondId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{bondId}/certificate/pdf")]
        public async Task<ActionResult> GetBondCertificatePdf(string bondId)
        {
            try
            {
                _logger.LogInformation("Generating bond certificate PDF for {BondId}", bondId);

                var bond = await _bondService.GetBondStatusAsync(bondId);
                if (bond == null)
                {
                    return NotFound(new { success = false, error = "Bond not found" });
                }

                var acquisitionBondPdfService = HttpContext.RequestServices.GetRequiredService<IAcquisitionBondPdfService>();
                var pdfBytes = await acquisitionBondPdfService.GenerateBondCertificatePdfAsync(bond);

                if (pdfBytes == null || pdfBytes.Length == 0)
                {
                    return NotFound(new { success = false, error = "Certificate not found" });
                }

                var fileName = $"acquisition-bond-certificate-{bondId[..8]}.pdf";
                return File(pdfBytes, "application/pdf", fileName);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate bond certificate PDF for {BondId}", bondId);
                throw;
            }
        }
        /// <summary>
        /// Get Lloyds Policy Pdf.
        /// </summary>
        /// <param name="bondId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{bondId}/lloyds-policy/pdf")]
        public async Task<ActionResult> GetLloydsPolicyPdf(string bondId)
        {
            try
            {
                _logger.LogInformation("Generating Lloyd's policy PDF for {BondId}", bondId);

                var bond = await _bondService.GetBondStatusAsync(bondId);
                if (bond == null)
                {
                    return NotFound(new { success = false, error = "Bond not found" });
                }

                var acquisitionBondPdfService = HttpContext.RequestServices.GetRequiredService<IAcquisitionBondPdfService>();
                var pdfBytes = await acquisitionBondPdfService.GenerateLloydsPolicyPdfAsync(bond);

                if (pdfBytes == null || pdfBytes.Length == 0)
                {
                    return NotFound(new { success = false, error = "Lloyd's policy not found" });
                }

                var fileName = $"lloyds-policy-{bondId[..8]}.pdf";
                return File(pdfBytes, "application/pdf", fileName);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate Lloyd's policy PDF for {BondId}", bondId);
                throw;
            }
        }
        /// <summary>
        /// Get Comprehensive Documentation Pdf.
        /// </summary>
        /// <param name="bondId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{bondId}/comprehensive-documentation/pdf")]
        public async Task<ActionResult> GetComprehensiveDocumentationPdf(string bondId)
        {
            try
            {
                _logger.LogInformation("Generating comprehensive documentation PDF for {BondId}", bondId);

                var bond = await _bondService.GetBondStatusAsync(bondId);
                if (bond == null)
                {
                    return NotFound(new { success = false, error = "Bond not found" });
                }

                var pdfBytes = await GenerateComprehensiveDocumentationAsync(bond);

                if (pdfBytes == null || pdfBytes.Length == 0)
                {
                    return NotFound(new { success = false, error = "Documentation not found" });
                }

                var fileName = $"acquisition-bond-comprehensive-{bondId[..8]}.pdf";
                return File(pdfBytes, "application/pdf", fileName);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate comprehensive documentation PDF for {BondId}", bondId);
                throw;
            }
        }
        /// <summary>
        /// Sync To Cosmos Db.
        /// </summary>
        /// <param name="bondId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{bondId}/sync/cosmosdb")]
        public async Task<ActionResult> SyncToCosmosDb(string bondId)
        {
            try
            {
                _logger.LogInformation("Syncing bond {BondId} to Cosmos DB", bondId);

                var success = await _bondService.SyncToCosmosDbAsync(bondId);

                if (!success)
                {
                    return BadRequest(new { success = false, error = "Failed to sync to Cosmos DB" });
                }

                return Ok(new { success = true, message = "Bond synced to Cosmos DB successfully" });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to sync bond {BondId} to Cosmos DB", bondId);
                throw;
            }
        }
        /// <summary>
        /// Sync To Kore Ledger.
        /// </summary>
        /// <param name="bondId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{bondId}/sync/koreledger")]
        public async Task<ActionResult> SyncToKoreLedger(string bondId)
        {
            try
            {
                _logger.LogInformation("Syncing bond {BondId} to KoreLedger", bondId);

                var success = await _bondService.SyncToKoreLedgerAsync(bondId);

                if (!success)
                {
                    return BadRequest(new { success = false, error = "Failed to sync to KoreLedger" });
                }

                return Ok(new { success = true, message = "Bond synced to KoreLedger successfully" });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to sync bond {BondId} to KoreLedger", bondId);
                throw;
            }
        }
        /// <summary>
        /// Perform Aml Kyc Screening.
        /// </summary>
        /// <param name="bondId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{bondId}/aml-kyc-screening")]
        public async Task<ActionResult> PerformAmlKycScreening(string bondId, [FromBody] AmlKycScreeningRequest request)
        {
            try
            {
                _logger.LogInformation("Performing AML/KYC screening for bond {BondId}", bondId);

                var success = await _bondService.PerformAmlKycScreeningAsync(bondId, request.RecipientInfo);

                if (!success)
                {
                    return BadRequest(new { success = false, error = "AML/KYC screening failed" });
                }

                return Ok(new { success = true, message = "AML/KYC screening passed" });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to perform AML/KYC screening for bond {BondId}", bondId);
                throw;
            }
        }

        private async Task<byte[]> GenerateComprehensiveDocumentationAsync(AcquisitionSuretyBond bond)
        {
            try
            {
                var acquisitionBondPdfService = HttpContext.RequestServices.GetRequiredService<IAcquisitionBondPdfService>();
                return await acquisitionBondPdfService.GenerateComprehensiveKipReportPackAsync(bond);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate comprehensive documentation for bond {BondId}", bond.BondId);
                return Array.Empty<byte>(); // Production: empty array return
            }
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "AcquisitionBond-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("AcquisitionBond", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "AcquisitionBond",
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
                service = "AcquisitionBond",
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
        public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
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
        public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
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
        public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);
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
        public IActionResult Health() => KoreNet.API.Helpers.LiveHealthResponses.Health(this);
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
        public IActionResult Readiness() => KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);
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
        public IActionResult Metrics() => Ok(new { service = "AcquisitionBond", version = "7.7.7", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0, timestamp = DateTime.UtcNow.ToString("O") });

}

    public class AttorneyValidationRequest
    {
        public string AttorneyEmail { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
    }

    public class AmlKycScreeningRequest
    {
        public string RecipientInfo { get; set; } = string.Empty;
    }
}
>>>>>>> origin/main

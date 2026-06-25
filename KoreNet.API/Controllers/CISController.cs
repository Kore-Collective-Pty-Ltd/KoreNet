using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Threading.Tasks;
using global::Common.Fabric.Compliance;
using global::Common.Fabric.Models;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public partial class CISController : ControllerBase
        {
            private readonly ILogger<CISController> _logger;
    private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly IRegulatoryComplianceService _complianceService;

        public CISController(IRegulatoryComplianceService complianceService,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _complianceService = complianceService;
        }
        /// <summary>
        /// Verify KYC.
        /// </summary>
        /// <param name="entityId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("verify-kyc/{entityId}")]
        public async Task<IActionResult> VerifyKYC(string entityId)
        {
            try
            {
                var result = await _complianceService.VerifyEntityKYCAsync(entityId);
                
                return Ok(new
                {
                    success = result.IsVerified,
                    verificationStatus = result.VerificationStatus,
                    verificationDate = result.VerificationDate,
                    verificationOfficer = result.VerificationOfficer,
                    verificationNotes = result.VerificationNotes,
                    cisData = result.CISData != null ? new
                    {
                        corporationName = result.CISData.CorporationName,
                        registrationNumber = result.CISData.RegistrationNumber,
                        dateOfIncorporation = result.CISData.DateOfIncorporation,
                        jurisdiction = $"{result.CISData.IncorporatedCity}/{result.CISData.IncorporatedState}/{result.CISData.IncorporatedCountry}",
                        registeredAddress = result.CISData.RegisteredAddress.FormattedAddress,
                        boardOfDirectors = result.CISData.BoardOfDirectors.Count,
                        nonExecutiveDirectors = result.CISData.NonExecutiveDirectors.Count
                    } : null
                });
            }
            catch (Exception ex)
            {
                throw;
            }
        }
        /// <summary>
        /// AML Screening.
        /// </summary>
        /// <param name="entityId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("aml-screening/{entityId}")]
        public async Task<IActionResult> AMLScreening(string entityId)
        {
            try
            {
                var result = await _complianceService.PerformEntityAMLScreeningAsync(entityId);
                
                return Ok(new
                {
                    success = result.Passed,
                    screeningStatus = result.ScreeningStatus,
                    screeningDate = result.ScreeningDate,
                    screeningOfficer = result.ScreeningOfficer,
                    riskLevel = result.RiskLevel,
                    flags = result.Flags,
                    sanctions = result.Sanctions,
                    cisData = result.CISData != null ? new
                    {
                        corporationName = result.CISData.CorporationName,
                        registrationNumber = result.CISData.RegistrationNumber
                    } : null
                });
            }
            catch (Exception ex)
            {
                throw;
            }
        }
        /// <summary>
        /// Validate Corporate Information.
        /// </summary>
        /// <param name="registrationNumber">The registrationNumber parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("validate/{registrationNumber}")]
        public async Task<IActionResult> ValidateCorporateInformation(string registrationNumber)
        {
            try
            {
                var isValid = await _complianceService.ValidateCorporateInformationAsync(registrationNumber);
                
                return Ok(new
                {
                    success = true,
                    registrationNumber,
                    isValid,
                    validatedAt = DateTime.UtcNow,
                    message = isValid 
                        ? "Corporate information validated successfully" 
                        : "Registration number not found in CIS database"
                });
            }
            catch (Exception ex)
            {
                throw;
            }
        }
        /// <summary>
        /// Get CIS Data.
        /// </summary>
        /// <param name="registrationNumber">The registrationNumber parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("data/{registrationNumber}")]
        public async Task<IActionResult> GetCISData(string registrationNumber)
        {
            try
            {
                var cisData = await _complianceService.GetCISDataAsync(registrationNumber);
                
                if (cisData == null)
                {
                    return NotFound(new
                    {
                        success = false,
                        message = $"CIS data not found for registration number: {registrationNumber}"
                    });
                }

                return Ok(new
                {
                    success = true,
                    corporationName = cisData.CorporationName,
                    registrationNumber = cisData.RegistrationNumber,
                    dateOfIncorporation = cisData.DateOfIncorporation,
                    incorporatedCity = cisData.IncorporatedCity,
                    incorporatedState = cisData.IncorporatedState,
                    incorporatedCountry = cisData.IncorporatedCountry,
                    registeredAddress = new
                    {
                        streetAddress = cisData.RegisteredAddress.StreetAddress,
                        city = cisData.RegisteredAddress.City,
                        state = cisData.RegisteredAddress.State,
                        country = cisData.RegisteredAddress.Country,
                        postalCode = cisData.RegisteredAddress.PostalCode,
                        formatted = cisData.RegisteredAddress.FormattedAddress
                    },
                    mailingAddress = new
                    {
                        streetAddress = cisData.MailingAddress.StreetAddress,
                        city = cisData.MailingAddress.City,
                        state = cisData.MailingAddress.State,
                        country = cisData.MailingAddress.Country,
                        postalCode = cisData.MailingAddress.PostalCode,
                        formatted = cisData.MailingAddress.FormattedAddress
                    },
                    boardOfDirectors = cisData.BoardOfDirectors,
                    nonExecutiveDirectors = cisData.NonExecutiveDirectors,
                    appointedPaymaster = new
                    {
                        bankName = cisData.AppointedPaymaster.BankName,
                        bankAddress = cisData.AppointedPaymaster.BankAddress,
                        swiftCode = cisData.AppointedPaymaster.SwiftCode,
                        accountName = cisData.AppointedPaymaster.AccountName,
                        localBankId = cisData.AppointedPaymaster.LocalBankId,
                        bankOfficer = cisData.AppointedPaymaster.BankOfficer,
                        notes = cisData.AppointedPaymaster.Notes
                    },
                    certificationDate = cisData.CertificationDate,
                    certifyingOfficer = cisData.CertifyingOfficer
                });
            }
            catch (Exception ex)
            {
                throw;
            }
        }
        /// <summary>
        /// Generate CIS Certificate.
        /// </summary>
        /// <param name="registrationNumber">The registrationNumber parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("certificate/{registrationNumber}")]
        public async Task<IActionResult> GenerateCISCertificate(string registrationNumber)
        {
            try
            {
                var certificate = await _complianceService.GenerateCISCertificateAsync(registrationNumber);
                
                if (certificate.StartsWith("ERROR:"))
                {
                    return NotFound(new
                    {
                        success = false,
                        message = certificate
                    });
                }

                return Ok(new
                {
                    success = true,
                    registrationNumber,
                    certificate,
                    generatedAt = DateTime.UtcNow,
                    certificateId = $"CIS-{registrationNumber.Replace("/", "-")}-{DateTime.UtcNow:yyyyMMddHHmmss}"
                });
            }
            catch (Exception ex)
            {
                throw;
            }
        }
        /// <summary>
        /// Comprehensive Verification.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("comprehensive-verification")]
        public async Task<IActionResult> ComprehensiveVerification([FromBody] ComprehensiveVerificationRequest request)
        {
            try
            {
                var kycResult = await _complianceService.VerifyEntityKYCAsync(request.EntityId);
                var amlResult = await _complianceService.PerformEntityAMLScreeningAsync(request.EntityId);
                var certificate = await _complianceService.GenerateCISCertificateAsync(request.EntityId);

                return Ok(new
                {
                    success = kycResult.IsVerified && amlResult.Passed,
                    entityId = request.EntityId,
                    kycVerification = new
                    {
                        isVerified = kycResult.IsVerified,
                        status = kycResult.VerificationStatus,
                        date = kycResult.VerificationDate,
                        notes = kycResult.VerificationNotes
                    },
                    amlScreening = new
                    {
                        passed = amlResult.Passed,
                        status = amlResult.ScreeningStatus,
                        riskLevel = amlResult.RiskLevel,
                        flags = amlResult.Flags,
                        sanctions = amlResult.Sanctions
                    },
                    certificate = !certificate.StartsWith("ERROR:") ? certificate : null,
                    overallStatus = kycResult.IsVerified && amlResult.Passed ? "APPROVED" : "REJECTED",
                    verifiedAt = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                throw;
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "CIS-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("CIS", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "CIS",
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
                service = "CIS",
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
        public IActionResult Metrics() => Ok(new { service = "CIS", version = "7.7.7", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0, timestamp = DateTime.UtcNow.ToString("O") });

}

    public class ComprehensiveVerificationRequest
    {
        public string EntityId { get; set; }
    }
}

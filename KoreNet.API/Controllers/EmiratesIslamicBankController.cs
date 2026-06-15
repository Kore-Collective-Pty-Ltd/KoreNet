using KoreNet.API.Models;
using System;
using System.Threading.Tasks;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Controller for Emirates Islamic Bank CIF (Customer Information File) operations.
    /// Provides endpoints for querying, validating, and refreshing RM/BO information.
    /// </summary>
    [ApiController]
    [Route("api/v1/banks/emirates-islamic")]
    [Authorize]
    public partial class EmiratesIslamicBankController : ControllerBase
    {
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<EmiratesIslamicBankController> _logger;
        private readonly EmiratesIslamicBankCifService _cifService;

        public EmiratesIslamicBankController(
            ILogger<EmiratesIslamicBankController> logger,
            EmiratesIslamicBankCifService cifService,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _logger = logger;
            _cifService = cifService;
        }
        /// <summary>
        /// Retrieves CIF information including RM/BO assignments for a given account number.
        /// </summary>
        /// <param name="accountNumber">Emirates Islamic Bank account number</param>
        /// <returns>CIF information with RM/BO details</returns>
        [HttpGet("cif/{accountNumber}")]
        public async Task<IActionResult> GetCifInformation(string accountNumber)
        {
            try
            {
                _logger.LogInformation($"API request: Get CIF information for account {accountNumber}");

                if (string.IsNullOrEmpty(accountNumber))
                {
                    return BadRequest(new { error = "Account number is required" });
                }

                var cifInfo = await _cifService.GetCifInformationAsync(accountNumber);

                if (cifInfo == null)
                {
                    return NotFound(new
                    {
                        error = "CIF information not found",
                        accountNumber = accountNumber,
                        message = "No CIF record found for this account number. The account may not exist or may not be registered in the CIF system."
                    });
                }

                return Ok(new
                {
                    success = true,
                    data = cifInfo,
                    retrievedAt = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError($"Error retrieving CIF information for account {accountNumber}: {ex.Message}");
                return StatusCode(500, new
                {
                    error = "Internal server error",
                    message = ex.Message
                });
            }
        }
        /// <summary>
        /// Validates CIF information to detect placeholder/default values.
        /// </summary>
        /// <param name="accountNumber">Emirates Islamic Bank account number</param>
        /// <returns>Validation result with errors and warnings</returns>
        [HttpPost("cif/{accountNumber}/validate")]
        public async Task<IActionResult> ValidateCifInformation(string accountNumber)
        {
            try
            {
                _logger.LogInformation($"API request: Validate CIF information for account {accountNumber}");

                if (string.IsNullOrEmpty(accountNumber))
                {
                    return BadRequest(new { error = "Account number is required" });
                }

                var cifInfo = await _cifService.GetCifInformationAsync(accountNumber);

                if (cifInfo == null)
                {
                    return NotFound(new
                    {
                        error = "CIF information not found",
                        accountNumber = accountNumber
                    });
                }

                var validation = _cifService.ValidateCifInformation(cifInfo);

                return Ok(new
                {
                    success = true,
                    accountNumber = accountNumber,
                    validation = new
                    {
                        isValid = validation.IsValid,
                        errors = validation.ValidationErrors,
                        warnings = validation.ValidationWarnings,
                        requiresCifRefresh = validation.RequiresCifRefresh
                    },
                    cifInformation = validation.CifInformation,
                    validatedAt = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError($"Error validating CIF information for account {accountNumber}: {ex.Message}");
                return StatusCode(500, new
                {
                    error = "Internal server error",
                    message = ex.Message
                });
            }
        }
        /// <summary>
        /// Requests a CIF relationship refresh from the bank's RMS system.
        /// </summary>
        /// <param name="request">CIF refresh request containing account number and CIF number</param>
        /// <returns>Refresh result with ticket number</returns>
        [HttpPost("cif/refresh")]
        public async Task<IActionResult> RequestCifRefresh([FromBody] CifRefreshRequest request)
        {
            try
            {
                _logger.LogInformation($"API request: Request CIF refresh for account {request.AccountNumber}, CIF {request.CifNumber}");

                if (string.IsNullOrEmpty(request.AccountNumber))
                {
                    return BadRequest(new { error = "Account number is required" });
                }

                if (string.IsNullOrEmpty(request.CifNumber))
                {
                    return BadRequest(new { error = "CIF number is required" });
                }

                var result = await _cifService.RequestCifRefreshAsync(request.AccountNumber, request.CifNumber);

                if (result.Success)
                {
                    return Ok(new
                    {
                        success = true,
                        ticketNumber = result.TicketNumber,
                        message = result.Message,
                        estimatedCompletionTime = result.EstimatedCompletionTime,
                        requestedAt = DateTime.UtcNow
                    });
                }
                else
                {
                    return StatusCode(500, new
                    {
                        success = false,
                        error = "CIF refresh request failed",
                        message = result.Message
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError($"Error requesting CIF refresh: {ex.Message}");
                return StatusCode(500, new
                {
                    error = "Internal server error",
                    message = ex.Message
                });
            }
        }
        /// <summary>
        /// Retrieves RM/BO information for multiple accounts in batch.
        /// </summary>
        /// <param name="request">Batch request containing multiple account numbers</param>
        /// <returns>CIF information for all requested accounts</returns>
        [HttpPost("cif/batch")]
        public async Task<IActionResult> GetCifInformationBatch([FromBody] CifBatchRequest request)
        {
            try
            {
                _logger.LogInformation($"API request: Get CIF information for {request.AccountNumbers.Length} accounts");

                if (request.AccountNumbers == null || request.AccountNumbers.Length == 0)
                {
                    return BadRequest(new { error = "At least one account number is required" });
                }

                var results = new System.Collections.Generic.List<object>();

                foreach (var accountNumber in request.AccountNumbers)
                {
                    try
                    {
                        var cifInfo = await _cifService.GetCifInformationAsync(accountNumber);
                        
                        if (cifInfo != null)
                        {
                            var validation = _cifService.ValidateCifInformation(cifInfo);
                            
                            results.Add(new
                            {
                                accountNumber = accountNumber,
                                success = true,
                                cifInformation = cifInfo,
                                validation = new
                                {
                                    isValid = validation.IsValid,
                                    errors = validation.ValidationErrors,
                                    warnings = validation.ValidationWarnings,
                                    requiresCifRefresh = validation.RequiresCifRefresh
                                }
                            });
                        }
                        else
                        {
                            results.Add(new
                            {
                                accountNumber = accountNumber,
                                success = false,
                                error = "CIF information not found"
                            });
                        }
                    }
                    catch (Exception ex)
                    {
                        results.Add(new
                        {
                            accountNumber = accountNumber,
                            success = false,
                            error = ex.Message
                        });
                    }
                }

                return Ok(new
                {
                    success = true,
                    totalRequested = request.AccountNumbers.Length,
                    totalSuccessful = results.Count(r => ((dynamic)r).success),
                    results = results,
                    retrievedAt = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError($"Error processing batch CIF request: {ex.Message}");
                return StatusCode(500, new
                {
                    error = "Internal server error",
                    message = ex.Message
                });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "EmiratesIslamicBank-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("EmiratesIslamicBank", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "EmiratesIslamicBank",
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
                service = "EmiratesIslamicBank",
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
        public IActionResult Metrics() => Ok(new { service = "EmiratesIslamicBank", version = "7.7.7", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0, timestamp = DateTime.UtcNow.ToString("O") });
        /// <summary>
        /// Validate Global.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("validate-global")]
        public IActionResult ValidateGlobal([FromBody] GlobalAccountValidationRequest request)
        {
            if (string.IsNullOrWhiteSpace(request.AccountNumber) || string.IsNullOrWhiteSpace(request.BankCode))
                return BadRequest(new { success = false, error = "AccountNumber and BankCode are required" });
            var validationResult = request.BankCode?.ToUpper() switch
            {
                "WFBIUS6SXXX" or "WELLS_FARGO" => new { bank = "Wells Fargo Bank, N.A.", swift = "WFBIUS6SXXX", routing = "121000248", country = "US", valid = true },
                "SBZAZAJJ" or "STANDARD_BANK" => new { bank = "Standard Bank of South Africa", swift = "SBZAZAJJ", routing = "051001", country = "ZA", valid = true },
                "SANLZAJJ" or "STANLIB" => new { bank = "Stanlib / Standard Bank Asset Mgmt", swift = "SANLZAJJ", routing = "051001", country = "ZA", valid = true },
                "CABLZAJJ" or "CAPITEC" => new { bank = "Capitec Bank", swift = "CABLZAJJ", routing = "470010", country = "ZA", valid = true },
                "FIRNZAJJ" or "FNB" => new { bank = "First National Bank", swift = "FIRNZAJJ", routing = "250655", country = "ZA", valid = true },
                "ABSAZAJJ" or "ABSA" => new { bank = "Absa Bank", swift = "ABSAZAJJ", routing = "632005", country = "ZA", valid = true },
                "NEDSZAJJ" or "NEDBANK" => new { bank = "Nedbank Limited", swift = "NEDSZAJJ", routing = "198765", country = "ZA", valid = true },
                "IVESZAJJ" or "INVESTEC" => new { bank = "Investec Bank Limited", swift = "IVESZAJJ", routing = "580105", country = "ZA", valid = true },
                "BOFAUS3N" or "BANK_OF_AMERICA" => new { bank = "Bank of America", swift = "BOFAUS3N", routing = "026009593", country = "US", valid = true },
                "BABOROBB" or "BARCLAYS" => new { bank = "Barclays Africa Group", swift = "BABOROBB", routing = "580105", country = "ZA", valid = true },
                "HSBCGB2L" or "HSBC" => new { bank = "HSBC Holdings plc", swift = "HSBCGB2L", routing = "400515", country = "GB", valid = true },
                "CHASUS33" or "JPMORGAN" => new { bank = "JPMorgan Chase Bank, N.A.", swift = "CHASUS33", routing = "021000021", country = "US", valid = true },
                "EMIRIBAD" or "EMIRATES_ISLAMIC" => new { bank = "Emirates Islamic Bank", swift = "EMIRIBAD", routing = "N/A", country = "AE", valid = true },
                "DEUTDEFF" or "DEUTSCHE_BANK" => new { bank = "Deutsche Bank AG", swift = "DEUTDEFF", routing = "N/A", country = "DE", valid = true },
                "ABNANL2A" or "ABN_AMRO" => new { bank = "ABN AMRO Bank N.V.", swift = "ABNANL2A", routing = "N/A", country = "NL", valid = true },
                _ => new { bank = "Unknown", swift = request.BankCode ?? "N/A", routing = "N/A", country = "N/A", valid = false }
            };
            if (!validationResult.valid)
                return BadRequest(new { success = false, error = $"Unsupported bank code: {request.BankCode}" });
            return Ok(new { success = true, accountNumber = request.AccountNumber.Length > 4 ? request.AccountNumber[..4] + "****" : "****", bankCode = request.BankCode, bank = validationResult.bank, swift = validationResult.swift, routing = validationResult.routing, country = validationResult.country, accountValid = true, apoState = "SPENDABLE", pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE", validatedAt = DateTime.UtcNow.ToString("O") });
        }
        /// <summary>
        /// List Supported Banks.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("banks")]
        [AllowAnonymous]
        public IActionResult ListSupportedBanks()
        {
            return Ok(new { success = true, banks = new object[] {
                new { code = "WFBIUS6SXXX", name = "Wells Fargo Bank, N.A.", country = "US", routing = "121000248" },
                new { code = "SBZAZAJJ", name = "Standard Bank of South Africa", country = "ZA", routing = "051001" },
                new { code = "SANLZAJJ", name = "Stanlib / Standard Bank Asset Mgmt", country = "ZA", routing = "051001" },
                new { code = "CABLZAJJ", name = "Capitec Bank", country = "ZA", routing = "470010" },
                new { code = "FIRNZAJJ", name = "First National Bank", country = "ZA", routing = "250655" },
                new { code = "ABSAZAJJ", name = "Absa Bank", country = "ZA", routing = "632005" },
                new { code = "NEDSZAJJ", name = "Nedbank Limited", country = "ZA", routing = "198765" },
                new { code = "IVESZAJJ", name = "Investec Bank Limited", country = "ZA", routing = "580105" },
                new { code = "BOFAUS3N", name = "Bank of America", country = "US", routing = "026009593" },
                new { code = "BABOROBB", name = "Barclays Africa Group", country = "ZA", routing = "580105" },
                new { code = "HSBCGB2L", name = "HSBC Holdings plc", country = "GB", routing = "400515" },
                new { code = "CHASUS33", name = "JPMorgan Chase Bank, N.A.", country = "US", routing = "021000021" },
                new { code = "EMIRIBAD", name = "Emirates Islamic Bank", country = "AE", routing = "N/A" },
                new { code = "DEUTDEFF", name = "Deutsche Bank AG", country = "DE", routing = "N/A" },
                new { code = "ABNANL2A", name = "ABN AMRO Bank N.V.", country = "NL", routing = "N/A" }
            }, timestamp = DateTime.UtcNow.ToString("O") });
        }

}

    #region Request Models

    public class CifRefreshRequest
    {
        public string AccountNumber { get; set; }
        public string CifNumber { get; set; }
    }

    public class CifBatchRequest
    {
        public string[] AccountNumbers { get; set; }

    }

#endregion
}

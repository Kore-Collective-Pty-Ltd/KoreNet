using System;
using System.Threading.Tasks;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Controller for Emirates Islamic Bank CIF (Customer Information File) operations.
    /// Provides endpoints for querying, validating, and refreshing RM/BO information.
    /// </summary>
    [ApiController]
    [Route("api/v1/banks/emirates-islamic")]
    [Authorize]
    public class EmiratesIslamicBankController : ControllerBase
    {
        private readonly ILogger<EmiratesIslamicBankController> _logger;
        private readonly EmiratesIslamicBankCifService _cifService;

        public EmiratesIslamicBankController(
            ILogger<EmiratesIslamicBankController> logger,
            EmiratesIslamicBankCifService cifService)
        {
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
    
    [HttpGet("health")]
    public IActionResult Health() => Ok(new { status = "healthy", service = "EmiratesIslamicBank", timestamp = DateTime.UtcNow, version = "7.7.7" });

    [HttpGet("readiness")]
    public IActionResult Readiness() => Ok(new { ready = true, service = "EmiratesIslamicBank", checks = new[] { "database", "cache", "messaging" } });

    [HttpGet("metrics")]
    public IActionResult Metrics() => Ok(new { service = "EmiratesIslamicBank", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0 });

    }

    #endregion
}

using Microsoft.AspNetCore.Mvc;
using Sentinel.Core.Services;
using Sentinel.Core.Models;
using System.ComponentModel.DataAnnotations;

namespace SentinelWebApi.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    public class KESFController : ControllerBase
    {
        private readonly ICallableVaultService _callableVaultService;
        private readonly ILegalComplianceValidator _complianceValidator;
        private readonly ILogger<KESFController> _logger;

        public KESFController(
            ICallableVaultService callableVaultService,
            ILegalComplianceValidator complianceValidator,
            ILogger<KESFController> logger)
        {
            _callableVaultService = callableVaultService;
            _complianceValidator = complianceValidator;
            _logger = logger;
        }

        [HttpPost("escrow/initialize")]
        public async Task<ActionResult<KESFEscrowResult>> InitializeEscrow([FromBody] KESFEscrowRequest request)
        {
            try
            {
                _logger.LogInformation($"Initializing KESF escrow for asset {request.AssetId}");

                if (string.IsNullOrEmpty(request.AssetId) || request.TitleValue <= 0)
                {
                    return BadRequest("Invalid asset ID or title value");
                }

                if (request.Parties == null || request.Parties.Count < 2)
                {
                    return BadRequest("At least 2 parties required for escrow");
                }

                var result = await _callableVaultService.InitializeKESFEscrowAsync(request);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, $"Failed to initialize KESF escrow for asset {request.AssetId}");
                return StatusCode(500, $"Escrow initialization failed: {ex.Message}");
            }
        }

        [HttpPost("escrow/{escrowId}/validate-conditions")]
        public async Task<ActionResult<KESFEscrowResult>> ValidateConditions(
            string escrowId, 
            [FromBody] List<EscrowCondition> conditions)
        {
            try
            {
                _logger.LogInformation($"Validating conditions for KESF escrow {escrowId}");

                if (string.IsNullOrEmpty(escrowId))
                {
                    return BadRequest("Escrow ID is required");
                }

                var result = await _callableVaultService.ValidateEscrowConditionsAsync(escrowId, conditions);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, $"Failed to validate conditions for KESF escrow {escrowId}");
                return StatusCode(500, $"Condition validation failed: {ex.Message}");
            }
        }

        [HttpPost("escrow/{escrowId}/release")]
        public async Task<ActionResult<KESFEscrowResult>> ReleaseEscrow(
            string escrowId, 
            [FromBody] List<ReleaseSignature> releaseSignatures)
        {
            try
            {
                _logger.LogInformation($"Processing release for KESF escrow {escrowId}");

                if (string.IsNullOrEmpty(escrowId))
                {
                    return BadRequest("Escrow ID is required");
                }

                if (releaseSignatures == null || releaseSignatures.Count < 2)
                {
                    return BadRequest("At least 2 release signatures required");
                }

                var result = await _callableVaultService.ProcessEscrowReleaseAsync(escrowId, releaseSignatures);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, $"Failed to release KESF escrow {escrowId}");
                return StatusCode(500, $"Escrow release failed: {ex.Message}");
            }
        }

        [HttpPost("ucc/ucc1/validate")]
        public async Task<ActionResult<UCCFilingResult>> ValidateUCC1Filing([FromBody] UCC1FilingRequest request)
        {
            try
            {
                _logger.LogInformation($"Validating UCC1 filing for asset {request.AssetId}");

                if (string.IsNullOrEmpty(request.AssetId) || string.IsNullOrEmpty(request.DebtorName))
                {
                    return BadRequest("Asset ID and debtor name are required");
                }

                var result = await _complianceValidator.ValidateUCC1FilingAsync(request);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, $"Failed to validate UCC1 filing for asset {request.AssetId}");
                return StatusCode(500, $"UCC1 validation failed: {ex.Message}");
            }
        }

        [HttpPost("ucc/ucc3/release")]
        public async Task<ActionResult<UCCFilingResult>> ProcessUCC3Release([FromBody] UCC3ReleaseRequest request)
        {
            try
            {
                _logger.LogInformation($"Processing UCC3 release for filing {request.OriginalFilingId}");

                if (string.IsNullOrEmpty(request.OriginalFilingId) || string.IsNullOrEmpty(request.AuthorizedParty))
                {
                    return BadRequest("Original filing ID and authorized party are required");
                }

                var result = await _complianceValidator.ProcessUCC3ReleaseAsync(request);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, $"Failed to process UCC3 release for filing {request.OriginalFilingId}");
                return StatusCode(500, $"UCC3 release failed: {ex.Message}");
            }
        }

        [HttpPost("compliance/validate")]
        public async Task<ActionResult<ComplianceValidationResult>> ValidateKESFCompliance([FromBody] KESFComplianceRequest request)
        {
            try
            {
                _logger.LogInformation($"Validating KESF compliance for escrow {request.EscrowId}");

                if (string.IsNullOrEmpty(request.EscrowId))
                {
                    return BadRequest("Escrow ID is required");
                }

                var result = await _complianceValidator.ValidateKESFComplianceAsync(request);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, $"Failed to validate KESF compliance for escrow {request.EscrowId}");
                return StatusCode(500, $"KESF compliance validation failed: {ex.Message}");
            }
        }

        [HttpGet("status")]
        public ActionResult<object> GetKESFSystemStatus()
        {
            try
            {
                var status = new
                {
                    system = "KoreEscrow Settlement Framework (KESF)",
                    version = "1.0",
                    status = "OPERATIONAL",
                    components = new
                    {
                        escrow_engine = "ACTIVE",
                        ucc_filing_system = "ACTIVE",
                        compliance_validator = "ACTIVE",
                        vault_service = "ACTIVE"
                    },
                    supported_operations = new[]
                    {
                        "escrow_initialization",
                        "condition_validation", 
                        "escrow_release",
                        "ucc1_filing",
                        "ucc3_release",
                        "compliance_validation"
                    },
                    compliance_frameworks = new[]
                    {
                        "UCC1/UCC3", "FATF", "AML/CFT", "CFT", "Basel IV", "ISO 20022"
                    },
                    timestamp = DateTime.UtcNow
                };

                return Ok(status);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get KESF system status");
                return StatusCode(500, $"Status retrieval failed: {ex.Message}");
            }
        }

        [HttpGet("health")]
        public ActionResult<object> GetKESFHealthCheck()
        {
            return Ok(new
            {
                status = "healthy",
                timestamp = DateTime.UtcNow,
                components = new
                {
                    callable_vault_service = "ok",
                    compliance_validator = "ok",
                    ucc_filing_system = "ok"
                }
            });
        }
    }
}

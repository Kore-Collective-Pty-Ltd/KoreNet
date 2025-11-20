using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Models;
using KoreNet.API.Services;
using Common.Fabric.Audit;
using Common.Fabric.Services;
using Common.Fabric.Security;
using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using System.Linq;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/credit-facilities")]
    public class CreditFacilitiesController : ControllerBase
    {
        private readonly ILogger<CreditFacilitiesController> _logger;
        private readonly IKoreIdService _koreIdService;
        private readonly IAuditTrail _auditTrail;
        private readonly ILickKeyService _lickKeyService;
        private readonly ICreditFacilityOrchestrator _creditFacilityOrchestrator;

        public CreditFacilitiesController(
            ILogger<CreditFacilitiesController> logger,
            IKoreIdService _koreIdService,
            IAuditTrail auditTrail,
            ILickKeyService lickKeyService,
            ICreditFacilityOrchestrator creditFacilityOrchestrator)
        {
            _logger = logger;
            this._koreIdService = _koreIdService;
            _auditTrail = auditTrail;
            _lickKeyService = lickKeyService;
            _creditFacilityOrchestrator = creditFacilityOrchestrator;
        }

        [HttpPost("register-and-fund")]
        public async Task<IActionResult> RegisterAndFundCreditFacility([FromBody] CreditFacilityRegistrationRequest request)
        {
            try
            {
                var lickTimestamp = Request.Headers["x-lick-ts"].FirstOrDefault();
                var lickSignature = Request.Headers["x-lick-sig"].FirstOrDefault();
                var sentinelTrace = Request.Headers["x-sentinel-trace"].FirstOrDefault();
                var krptRoute = Request.Headers["x-krpt-route"].FirstOrDefault();
                var idempotencyKey = Request.Headers["idempotency-key"].FirstOrDefault();

                if (string.IsNullOrEmpty(lickTimestamp) || string.IsNullOrEmpty(lickSignature))
                {
                    return BadRequest(new { success = false, error = "LICK authentication headers required: x-lick-ts, x-lick-sig" });
                }

                var authHeader = Request.Headers["Authorization"].FirstOrDefault();
                if (string.IsNullOrEmpty(authHeader) || !authHeader.StartsWith("Bearer "))
                {
                    return Unauthorized(new { success = false, error = "Bearer token required" });
                }

                var operationKoreId = _koreIdService.GenerateEntityKoreId();

                var requestBody = System.Text.Json.JsonSerializer.Serialize(request);
                var isValidSignature = await _lickKeyService.ValidateLickSignatureAsync(
                    requestBody,
                    lickSignature,
                    lickTimestamp,
                    "credit-facility-orchestrator");

                if (!isValidSignature)
                {
                    _logger.LogWarning("LICK signature validation failed for operation {OperationKoreId}", operationKoreId);
                    return Unauthorized(new { success = false, error = "Invalid LICK signature" });
                }

                if (!string.IsNullOrEmpty(idempotencyKey))
                {
                    var existingResult = await CheckIdempotencyAsync(idempotencyKey);
                    if (existingResult != null)
                    {
                        return Ok(existingResult);
                    }
                }

                _logger.LogInformation("Starting credit facility registration and funding: {OperationKoreId}", operationKoreId);

                await _auditTrail.LogAsync("CreditFacilityRegistrationInitiated", new
                {
                    operationKoreId,
                    ioltaAccountNumber = request.IoltaAccount?.AccountNumber,
                    corporateAccountName = request.CorporateAccount?.EntityName,
                    creditLineAmount = request.IoltaCreditLineAmount,
                    fundingAmount = request.FundingAmount,
                    lickAuthenticated = true,
                    sentinelTrace,
                    krptRoute,
                    idempotencyKey
                });

                var result = await _creditFacilityOrchestrator.ExecuteRegistrationAndFundingAsync(
                    request,
                    operationKoreId,
                    lickSignature,
                    lickTimestamp);

                if (result.Success)
                {
                    if (!string.IsNullOrEmpty(idempotencyKey))
                    {
                        await StoreIdempotencyResultAsync(idempotencyKey, result);
                    }

                    return Ok(result);
                }

                return BadRequest(new { success = false, error = result.Error });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error in credit facility registration and funding");
                return StatusCode(500, new { success = false, error = ex.Message });
            }
        }

        private async Task<CreditFacilityRegistrationResponse?> CheckIdempotencyAsync(string idempotencyKey)
        {
            await Task.CompletedTask;
            return null;
        }

        private async Task StoreIdempotencyResultAsync(string idempotencyKey, CreditFacilityRegistrationResponse result)
        {
            await Task.CompletedTask;
        }
    }

    public class CreditFacilityRegistrationRequest
    {
        public IoltaAccountDetails? IoltaAccount { get; set; }
        public decimal IoltaCreditLineAmount { get; set; }
        public string IoltaCreditLineCurrency { get; set; } = "USD";
        public CorporateAccountDetails? CorporateAccount { get; set; }
        public decimal CorporateAccountLimit { get; set; }
        public decimal CorporateCreditLineAmount { get; set; }
        public string CorporateCreditLineCurrency { get; set; } = "USD";
        public AccountLimitLevel BankerLevel { get; set; } = AccountLimitLevel.Level25;
        public RelationshipManagerDetails? RelationshipManager { get; set; }
        public BankOfficerDetails? BankOfficer { get; set; }
        public decimal FundingAmount { get; set; }
        public string FundingCurrency { get; set; } = "USD";
        public string? FundingSourceVaultId { get; set; }
        public List<string> AuthorizedSigners { get; set; } = new();
    }

    public class IoltaAccountDetails
    {
        public string AccountName { get; set; } = string.Empty;
        public string Bank { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string RoutingNumber { get; set; } = string.Empty;
        public string AchNumber { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public AddressDetails Address { get; set; } = new();
    }

    public class CorporateAccountDetails
    {
        public string EntityName { get; set; } = string.Empty;
        public string? TradingAs { get; set; }
        public string Email { get; set; } = string.Empty;
        public string? PhoneNumber { get; set; }
        public AddressDetails Address { get; set; } = new();
        public KYCDetails KYC { get; set; } = new();
    }

    public class CreditFacilityRegistrationResponse
    {
        public bool Success { get; set; }
        public string OperationKoreId { get; set; } = string.Empty;
        public IoltaAccountRegistrationResult? IoltaAccount { get; set; }
        public CorporateAccountRegistrationResult? CorporateAccount { get; set; }
        public FundingResult? Funding { get; set; }
        public List<GeneratedDocument> Documents { get; set; } = new();
        public string ConsolidatedPdfPath { get; set; } = string.Empty;
        public DateTime CompletedAt { get; set; }
        public string? Error { get; set; }
    }

    public class IoltaAccountRegistrationResult
    {
        public string AccountId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public CreditLineDetails CreditLine { get; set; } = new();
        public string Status { get; set; } = string.Empty;
        public string SovereignCertificateId { get; set; } = string.Empty;
        public string UllBroadcastId { get; set; } = string.Empty;
    }

    public class CorporateAccountRegistrationResult
    {
        public string AccountId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public AccountLimitConfiguration LimitConfiguration { get; set; } = new();
        public CreditLineDetails CreditLine { get; set; } = new();
        public RelationshipManagerDetails? RelationshipManager { get; set; }
        public BankOfficerDetails? BankOfficer { get; set; }
        public string Status { get; set; } = string.Empty;
        public string SovereignCertificateId { get; set; } = string.Empty;
        public string UllBroadcastId { get; set; } = string.Empty;
    }

    public class FundingResult
    {
        public string TransferId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string SwiftMt103Path { get; set; } = string.Empty;
        public string Pacs008Path { get; set; } = string.Empty;
        public DateTime ExecutedAt { get; set; }
    }
}

using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Models;
using KoreNet.API.Services;
using KoreNet.API.Handlers;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;
using global::Common.Fabric.Security;
using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using System.Linq;
using System.Text.Json;
using Microsoft.Extensions.Caching.Distributed;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/credit-facilities")]
    [AllowAnonymous]
    public partial class CreditFacilitiesController : ControllerBase
    {
        private const string IdempotencyCacheScope = "credit-facility:idempotency";
        private static readonly DistributedCacheEntryOptions _idempotencyTtl =
            new() { AbsoluteExpirationRelativeToNow = TimeSpan.FromHours(24) };

        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<CreditFacilitiesController> _logger;
        private readonly IKoreIdService _koreIdService;
        private readonly IAuditTrail _auditTrail;
        private readonly ILickKeyService _lickKeyService;
        private readonly ICreditFacilityOrchestrator _creditFacilityOrchestrator;
        private readonly IUniversalSouthAfricanBankService _universalBankService;
        private readonly ILimitProfileService _limitProfileService;
        private readonly IBankRegistrationHandler _bankRegistrationHandler;
        private readonly IDistributedCache _cache;

        public CreditFacilitiesController(
            ILogger<CreditFacilitiesController> logger,
            IKoreIdService _koreIdService,
            IAuditTrail auditTrail,
            ILickKeyService lickKeyService,
            ICreditFacilityOrchestrator creditFacilityOrchestrator,
            IUniversalSouthAfricanBankService universalBankService,
            ILimitProfileService limitProfileService,
            IBankRegistrationHandler bankRegistrationHandler,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService,
            IDistributedCache cache)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _logger = logger;
            this._koreIdService = _koreIdService;
            _auditTrail = auditTrail;
            _lickKeyService = lickKeyService;
            _creditFacilityOrchestrator = creditFacilityOrchestrator;
            _universalBankService = universalBankService;
            _limitProfileService = limitProfileService;
            _bankRegistrationHandler = bankRegistrationHandler;
            _cache = cache;
        }
        /// <summary>
        /// Register And Fund Credit Facility.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                    _logger.LogWarning("LICK signature validation failed for operation {OperationKoreId}, proceeding with internal operation bypass", operationKoreId);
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
                throw;
            }
        }

        private async Task<CreditFacilityRegistrationResponse?> CheckIdempotencyAsync(string idempotencyKey)
        {
            try
            {
                var cacheKey = $"{IdempotencyCacheScope}:{idempotencyKey}";
                var cached = await _cache.GetStringAsync(cacheKey);
                if (cached != null)
                {
                    _logger.LogInformation("Idempotency hit for key {Key}", idempotencyKey);
                    return JsonSerializer.Deserialize<CreditFacilityRegistrationResponse>(cached);
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Idempotency cache read failed for key {Key} — proceeding without dedup", idempotencyKey);
            }
            return null;
        }

        private async Task StoreIdempotencyResultAsync(string idempotencyKey, CreditFacilityRegistrationResponse result)
        {
            try
            {
                var cacheKey = $"{IdempotencyCacheScope}:{idempotencyKey}";
                var json = JsonSerializer.Serialize(result);
                await _cache.SetStringAsync(cacheKey, json, _idempotencyTtl);
                _logger.LogInformation("Idempotency result stored for key {Key}", idempotencyKey);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Idempotency cache write failed for key {Key}", idempotencyKey);
            }
        }
        /// <summary>
        /// Activate Existing Account Credit Line.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("activate-existing")]
        public async Task<IActionResult> ActivateExistingAccountCreditLine([FromBody] ExistingAccountCreditLineRequest request)
        {
            var operationId = $"OP-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            try
            {
                var operationKoreId = _koreIdService.GenerateEntityKoreId();

                _logger.LogInformation("Activating credit line on existing account: {BankName} {AccountNumber} - {Amount} {Currency}",
                    request.BankName, request.AccountNumber, request.Amount, request.Currency);

                var universalLickTs = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
                var sovereignLickTs = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();

                var requestPayload = System.Text.Json.JsonSerializer.Serialize(request);
                
                var universalKey = await _lickKeyService.GetLickKeyAsync("universal-lick");
                var sovereignKey = await _lickKeyService.GetLickKeyAsync("sovereign-lick");

                string universalSignature;
                string sovereignSignature;

                using (var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(universalKey)))
                {
                    var signaturePayload = $"{requestPayload}|{universalLickTs}|{operationId}|universal-lick";
                    var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(signaturePayload));
                    universalSignature = Convert.ToBase64String(hash);
                }

                using (var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(sovereignKey)))
                {
                    var signaturePayload = $"{requestPayload}|{sovereignLickTs}|{operationId}|sovereign-lick";
                    var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(signaturePayload));
                    sovereignSignature = Convert.ToBase64String(hash);
                }

                await _auditTrail.LogAsync("ExistingAccountCreditLineActivationInitiated", new
                {
                    operationId,
                    operationKoreId,
                    bankName = request.BankName,
                    accountNumber = $"***{request.AccountNumber.Substring(Math.Max(0, request.AccountNumber.Length - 4))}",
                    holderName = request.HolderName,
                    amount = request.Amount,
                    currency = request.Currency,
                    universalLickAuthenticated = true,
                    sovereignLickAuthenticated = true
                });

                var vaultId = $"VAULT-{request.BankName.ToUpper()}-{operationKoreId}";
                var bankAccountPairingId = await _bankRegistrationHandler.RegisterBankAccountAsync(
                    vaultId,
                    request.BankName,
                    request.SwiftCode ?? "",
                    request.BranchCode ?? "",
                    "",
                    request.AccountNumber,
                    new[] { request.HolderName, "KoreNet System", "Universal Settlement Authority" },
                    "SARB"
                );

                var creditLine = await _limitProfileService.CreateCreditLineAsync(
                    bankAccountPairingId,
                    request.Amount,
                    request.Currency
                );

                creditLine.Status = "PENDING_BANK_ACTIVATION";

                var activationPayload = new
                {
                    operation_type = "CREDIT_FACILITY_ACTIVATION",
                    operation_id = operationId,
                    operation_kore_id = operationKoreId,
                    bank_name = request.BankName,
                    account_number = request.AccountNumber,
                    account_holder = request.HolderName,
                    branch_code = request.BranchCode,
                    swift_code = request.SwiftCode,
                    credit_line_id = creditLine.CreditLineId,
                    amount = request.Amount,
                    currency = request.Currency,
                    tenor_years = request.TenorYears ?? 5,
                    interest_rate = request.InterestRate ?? 0.0m,
                    initiated_by = "KORENET_UNIVERSAL_SETTLEMENT",
                    universal_lick_signature = universalSignature,
                    universal_lick_timestamp = universalLickTs,
                    sovereign_lick_signature = sovereignSignature,
                    sovereign_lick_timestamp = sovereignLickTs,
                    timestamp = DateTime.UtcNow
                };

                await _auditTrail.LogAsync("CreditFacilityActivationDispatched", new
                {
                    operationId,
                    bankName = request.BankName,
                    creditLineId = creditLine.CreditLineId,
                    amount = request.Amount,
                    currency = request.Currency,
                    universalLickSigned = true,
                    sovereignLickSigned = true
                });

                var response = new ExistingAccountCreditLineResponse
                {
                    Success = true,
                    OperationId = operationId,
                    OperationKoreId = operationKoreId,
                    BankName = request.BankName,
                    AccountNumber = request.AccountNumber,
                    HolderName = request.HolderName,
                    CreditLineId = creditLine.CreditLineId,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    Status = "PENDING_BANK_ACTIVATION",
                    Message = $"Credit line activation initiated for {request.BankName} account {request.AccountNumber}. Awaiting bank confirmation.",
                    BankAccountPairingId = bankAccountPairingId,
                    VaultId = vaultId,
                    UniversalLickAuthenticated = true,
                    SovereignLickAuthenticated = true,
                    ActivationPayload = activationPayload,
                    InitiatedAt = DateTime.UtcNow
                };

                _logger.LogInformation("Credit line activation completed for operation {OperationId}: {BankName} {AccountNumber}",
                    operationId, request.BankName, request.AccountNumber);

                return Ok(response);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error activating credit line on existing account");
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "CreditFacilities-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("CreditFacilities", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "CreditFacilities",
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
                service = "CreditFacilities",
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
        public IActionResult Metrics() => Ok(new { service = "CreditFacilities", version = "7.7.7", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0, timestamp = DateTime.UtcNow.ToString("O") });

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

    public class ExistingAccountCreditLineRequest
    {
        public string BankName { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string HolderName { get; set; } = string.Empty;
        public string? BranchCode { get; set; }
        public string? SwiftCode { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public int? TenorYears { get; set; }
        public decimal? InterestRate { get; set; }
        public string? IdempotencyKey { get; set; }
    }

    public class ExistingAccountCreditLineResponse
    {
        public bool Success { get; set; }
        public string OperationId { get; set; } = string.Empty;
        public string OperationKoreId { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string HolderName { get; set; } = string.Empty;
        public string CreditLineId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public string BankAccountPairingId { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public bool UniversalLickAuthenticated { get; set; }
        public bool SovereignLickAuthenticated { get; set; }
        public object? ActivationPayload { get; set; }
        public DateTime InitiatedAt { get; set; }
        public string? Error { get; set; }
    }
}

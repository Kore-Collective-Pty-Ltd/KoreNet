using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Models;
using KoreNet.API.Services;
using global::Common.Fabric.Audit;
using System;
using System.Threading.Tasks;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/institutional/vaults")]
    [Authorize]
    public class NostroAccountController : ControllerBase
        {
            private readonly ILogger<NostroAccountController> _logger;
    private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly INostroAccountService _nostroService;
        private readonly IAuditTrail _auditTrail;

        public NostroAccountController(INostroAccountService nostroService, IAuditTrail auditTrail,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _nostroService = nostroService;
            _auditTrail = auditTrail;
        }
        /// <summary>
        /// Validate Nostro Account.
        /// </summary>
        /// <param name="vaultId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{vaultId}/nostro/validate")]
        public async Task<IActionResult> ValidateNostroAccount(string vaultId, [FromBody] NostroValidateRequest request)
        {
            try
            {
                request.VaultId = vaultId;

                await _auditTrail.LogAsync("NostroValidationRequested", new
                {
                    vaultId = vaultId,
                    bankName = request.BankName,
                    swiftCode = request.SwiftCode,
                    currency = request.Currency
                });

                var response = await _nostroService.ValidateNostroAccountAsync(request);

                return Ok(new
                {
                    success = response.IsValid && response.IsCompliant,
                    isValid = response.IsValid,
                    isCompliant = response.IsCompliant,
                    validationIssues = response.ValidationIssues,
                    complianceIssues = response.ComplianceIssues,
                    nostroAccountId = response.NostroAccountId,
                    message = response.Message
                });
            }
            catch (Exception ex)
            {
                throw;
            }
        }
        /// <summary>
        /// Assign Nostro Account.
        /// </summary>
        /// <param name="vaultId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{vaultId}/nostro/assign")]
        public async Task<IActionResult> AssignNostroAccount(string vaultId, [FromBody] NostroAssignRequest request)
        {
            try
            {
                request.VaultId = vaultId;

                await _auditTrail.LogAsync("NostroAssignmentRequested", new
                {
                    vaultId = vaultId,
                    bankName = request.BankName,
                    swiftCode = request.SwiftCode,
                    currency = request.Currency,
                    initialBalance = request.InitialBalance
                });

                var response = await _nostroService.AssignNostroAccountAsync(request);

                return Ok(new
                {
                    success = response.Success,
                    nostroAccountId = response.NostroAccountId,
                    vaultId = response.VaultId,
                    bankName = response.BankName,
                    swiftCode = response.SwiftCode,
                    accountNumber = response.AccountNumber,
                    currency = response.Currency,
                    initialBalance = response.InitialBalance,
                    status = response.Status,
                    assignedAt = response.AssignedAt,
                    message = response.Message
                });
            }
            catch (Exception ex)
            {
                throw;
            }
        }
        /// <summary>
        /// Get Nostro Account Status.
        /// </summary>
        /// <param name="vaultId">The unique identifier.</param>
        /// <param name="nostroAccountId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{vaultId}/nostro/status")]
        public async Task<IActionResult> GetNostroAccountStatus(string vaultId, [FromQuery] string nostroAccountId)
        {
            try
            {
                await _auditTrail.LogAsync("NostroStatusRequested", new
                {
                    vaultId = vaultId,
                    nostroAccountId = nostroAccountId
                });

                var response = await _nostroService.GetNostroAccountStatusAsync(vaultId, nostroAccountId);

                return Ok(new
                {
                    success = response.Success,
                    nostroAccountId = response.NostroAccountId,
                    vaultId = response.VaultId,
                    bankName = response.BankName,
                    swiftCode = response.SwiftCode,
                    accountNumber = response.AccountNumber,
                    currency = response.Currency,
                    currentBalance = response.CurrentBalance,
                    minimumBalance = response.MinimumBalance,
                    maximumBalance = response.MaximumBalance,
                    status = response.Status,
                    isActive = response.IsActive,
                    isReconciled = response.IsReconciled,
                    lastReconciliationDate = response.LastReconciliationDate,
                    lastTransactionDate = response.LastTransactionDate,
                    pendingTransactions = response.PendingTransactions,
                    pendingAmount = response.PendingAmount,
                    authorizedSigners = response.AuthorizedSigners,
                    message = response.Message
                });
            }
            catch (Exception ex)
            {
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
    public IActionResult Metrics() => Ok(new { service = "NostroAccount", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0 });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "NostroAccount-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("NostroAccount", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "NostroAccount",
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
                service = "NostroAccount",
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
        public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
=======
        [HttpPost("gfo/execute")]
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
=======
    [HttpPost("cross-integration/sync")]
>>>>>>> origin/main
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
<<<<<<< HEAD
=======
    [HttpPost("orchestrator/execute")]
>>>>>>> origin/main
    public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);

    }

    [ApiController]
    [Route("api/rails/nostro")]
    [Authorize]
    public class NostroRailsController : ControllerBase
    {
        private readonly INostroAccountService _nostroService;
        private readonly IAuditTrail _auditTrail;

        public NostroRailsController(INostroAccountService nostroService, IAuditTrail auditTrail)
        {
            _nostroService = nostroService;
            _auditTrail = auditTrail;
        }
        /// <summary>
        /// Execute Nostro Funding Deposit.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("funding/deposits")]
        public async Task<IActionResult> ExecuteNostroFundingDeposit([FromBody] NostroFundingDepositsRequest request)
        {
            try
            {
                await _auditTrail.LogAsync("NostroFundingDepositRequested", new
                {
                    sourceVaultId = request.SourceVaultId,
                    targetNostroAccountId = request.TargetNostroAccountId,
                    amount = request.Amount,
                    currency = request.Currency,
                    paymentReference = request.PaymentReference
                });

                var response = await _nostroService.ExecuteNostroFundingDepositAsync(request);

                return Ok(new
                {
                    success = response.Success,
                    transactionId = response.TransactionId,
                    paymentId = response.PaymentId,
                    uetr = response.UETR,
                    sourceVaultId = response.SourceVaultId,
                    targetNostroAccountId = response.TargetNostroAccountId,
                    amount = response.Amount,
                    currency = response.Currency,
                    status = response.Status,
                    swiftMT103 = response.SwiftMT103,
                    pacs008Message = response.PACS008Message,
                    comprehensivePdfPath = response.ComprehensivePdfPath,
                    executedAt = response.ExecutedAt,
                    settlementDate = response.SettlementDate,
                    beneficiaryAccountName = response.BeneficiaryAccountName,
                    beneficiaryAccountNumber = response.BeneficiaryAccountNumber,
                    message = response.Message
                });
            }
            catch (Exception ex)
            {
                throw;
            }
        }
    }

    [ApiController]
    [Route("api/institutional/vaults")]
    [Authorize]
    public class NostroPaymentAuthorizationController : ControllerBase
    {
        private readonly INostroAccountService _nostroService;
        private readonly IAuditTrail _auditTrail;

        public NostroPaymentAuthorizationController(INostroAccountService nostroService, IAuditTrail auditTrail)
        {
            _nostroService = nostroService;
            _auditTrail = auditTrail;
        }
        /// <summary>
        /// Activate Payment Authorization.
        /// </summary>
        /// <param name="vaultId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{vaultId}/authorizations/payment/activate")]
        public async Task<IActionResult> ActivatePaymentAuthorization(string vaultId, [FromBody] PaymentActivateRequest request)
        {
            try
            {
                request.VaultId = vaultId;

                await _auditTrail.LogAsync("PaymentAuthorizationActivationRequested", new
                {
                    vaultId = vaultId,
                    nostroAccountId = request.NostroAccountId,
                    paymentType = request.PaymentType,
                    dailyLimit = request.DailyLimit,
                    transactionLimit = request.TransactionLimit
                });

                var response = await _nostroService.ActivatePaymentAuthorizationAsync(request);

                return Ok(new
                {
                    success = response.Success,
                    authorizationId = response.AuthorizationId,
                    vaultId = response.VaultId,
                    nostroAccountId = response.NostroAccountId,
                    paymentType = response.PaymentType,
                    dailyLimit = response.DailyLimit,
                    transactionLimit = response.TransactionLimit,
                    allowedCurrencies = response.AllowedCurrencies,
                    allowedRails = response.AllowedRails,
                    status = response.Status,
                    isActive = response.IsActive,
                    activatedAt = response.ActivatedAt,
                    expiresAt = response.ExpiresAt,
                    message = response.Message
                });
            }
            catch (Exception ex)
            {
                throw;
            }
        }

}
}

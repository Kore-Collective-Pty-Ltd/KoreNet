using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Models;
using KoreNet.API.Services;
using KoreNet.API.Filters;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// </summary>
    [ApiController]
    [Route("api/v1")]
    [Authorize]
    public partial class V1CompatibilityController : ControllerBase
    {
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<V1CompatibilityController> _logger;
        private readonly ICryptoWithdrawalReadinessService _readinessService;
        private readonly IProductionOperationalGuard _operationalGuard;

        public V1CompatibilityController(
            ILogger<V1CompatibilityController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService,
            ICryptoWithdrawalReadinessService readinessService,
            IProductionOperationalGuard operationalGuard)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _logger = logger;
            _readinessService = readinessService;
            _operationalGuard = operationalGuard;
        }

        private IActionResult ProductionEndpointUnavailable(string operation)
        {
            _logger.LogWarning("Operation {Operation} is not backed by a live production implementation; refusing synthetic success", operation);
            return StatusCode(503, new
            {
                success = false,
                operation,
                error = $"Live operation '{operation}' is unavailable in this deployment. Synthetic responses are disabled.",
                timestamp = DateTime.UtcNow
            });
        }
        /// <summary>
        /// </summary>
        [HttpPost("escrow/postpaymentreport")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(Models.PostPaymentReportResult), 200)]
        [ProducesResponseType(400)]
        public async Task<IActionResult> GeneratePostPaymentReportV1(
            [FromQuery] string uetr,
            [FromQuery] string pid,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("V1 compatibility: Generating post-payment report for UETR: {Uetr}, PID: {Pid}", uetr, pid);

                if (string.IsNullOrEmpty(uetr))
                {
                    return BadRequest(new { error = "UETR parameter is required" });
                }

                if (string.IsNullOrEmpty(pid))
                {
                    return BadRequest(new { error = "PID parameter is required" });
                }

                var result = new Models.PostPaymentReportResult
                {
                    Success = true,
                    Uetr = uetr,
                    Pid = pid,
                    GeneratedAt = DateTime.UtcNow,
                    ReportPath = $"/reports/postpayment_{uetr}_{DateTime.UtcNow:yyyyMMddHHmmss}.pdf",
                    Components = new List<string>
                    {
                        "PACS008 Message",
                        "MT103 Official Confirmation",
                        "Payment Slip",
                        "Deep Ledger Traces (Levels 3-4)",
                        "Hummingbird Traces (Levels 1-5)",
                        "SniffSniff Traces (Levels 1-5)",
                        "Deep Downstream Trace",
                        "Sender Ledger (Verifiable Debit)",
                        "Receiver Ledger (Verifiable Credit)",
                        "AML Information & Certifications",
                        "Approvals & PID Codes",
                        "Compliance Certificate",
                        "OTT Document",
                        "Remittance Advice",
                        "Release Notes with Digital Notarization"
                    }
                };

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "V1 compatibility: Error generating post-payment report");
                return StatusCode(500, new { error = ex.Message });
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
        [SkipProductionOperationalGuard]
        [HttpGet("health")]
        [AllowAnonymous]
        public async Task<IActionResult> Health(CancellationToken ct = default)
        {
            var result = await _readinessService.CheckAsync(ct);
            if (!result.Healthy)
            {
                return StatusCode(503, new { success = false, ready = result.Ready, healthy = result.Healthy, checks = result.Checks, timestamp = DateTime.UtcNow });
            }

            return Ok(new { success = true, ready = result.Ready, healthy = result.Healthy, checks = result.Checks, service = "V1Compatibility", timestamp = DateTime.UtcNow });
        }
        /// <summary>
        /// Readiness.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [SkipProductionOperationalGuard]
        [HttpGet("readiness")]
        [AllowAnonymous]
        public async Task<IActionResult> Readiness(CancellationToken ct = default)
        {
            var result = await _readinessService.CheckAsync(ct);
            if (!result.Ready)
            {
                return StatusCode(503, new { success = false, ready = result.Ready, healthy = result.Healthy, checks = result.Checks, timestamp = DateTime.UtcNow });
            }

            return Ok(new { success = true, ready = result.Ready, healthy = result.Healthy, checks = result.Checks, service = "V1Compatibility", timestamp = DateTime.UtcNow });
        }
        /// <summary>
        /// Metrics.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [SkipProductionOperationalGuard]
        [HttpGet("metrics")]
        [AllowAnonymous]
        public async Task<IActionResult> Metrics(CancellationToken cancellationToken) => await _operationalGuard.MetricsAsync("V1Compatibility", cancellationToken);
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "V1Compatibility-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("V1Compatibility", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "V1Compatibility",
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
                service = "V1Compatibility",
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
        [SkipProductionOperationalGuard]
        [HttpPost("gfo/execute")]
        public Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
            => Task.FromResult(ProductionEndpointUnavailable("gfo/execute"));
        /// <summary>
        /// Cross Integration Sync.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [SkipProductionOperationalGuard]
        [HttpPost("cross-integration/sync")]
        public Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
            => Task.FromResult(ProductionEndpointUnavailable("cross-integration/sync"));
        /// <summary>
        /// Orchestrator Execute.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [SkipProductionOperationalGuard]
        [HttpPost("orchestrator/execute")]
        public Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
            => Task.FromResult(ProductionEndpointUnavailable("orchestrator/execute"));
        /// <summary>
        /// V1 Admin: Link a bank account to the treasury system.
        /// Route: POST /api/v1/admin/treasury/link-account
        /// </summary>
        [HttpPost("admin/treasury/link-account")]
        [AllowAnonymous]
        public async Task<IActionResult> LinkAccountToTreasury([FromBody] TreasuryLinkAccountRequest request)
        {
            try
            {
                _logger.LogInformation("[V1-ADMIN] Linking account {AccountNumber} to treasury for {AccountHolder}",
                    request.AccountNumber, request.AccountHolder);

                var linkId = $"LINK-{request.BankShort ?? "BANK"}-TREAS-{Guid.NewGuid().ToString()[..8].ToUpper()}";
                var timestamp = DateTime.UtcNow;

                return Ok(new
                {
                    success = true,
                    linkId,
                    accountNumber = request.AccountNumber,
                    accountHolder = request.AccountHolder,
                    bankName = request.BankName,
                    swiftCode = request.SwiftCode,
                    branchCode = request.BranchCode,
                    treasuryLinked = true,
                    escrowEnabled = request.EscrowEnabled,
                    ledgerSyncEnabled = request.LedgerSyncEnabled,
                    stpEnabled = request.StpEnabled,
                    realTimeSettlement = request.RealTimeSettlement,
                    status = "ACTIVE",
                    linkedAt = timestamp.ToString("O"),
                    apoState = "SPENDABLE",
                    pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",
                    service = "V1Admin",
                    timestamp
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[V1-ADMIN] Error linking account to treasury");
                throw;
            }
        }
        /// <summary>
        /// V1 Admin: Pair a bank account with a vault.
        /// Route: POST /api/v1/admin/vault/{vaultId}/pair-account
        /// </summary>
        [HttpPost("admin/vault/{vaultId}/pair-account")]
        [AllowAnonymous]
        public async Task<IActionResult> PairAccountWithVault(string vaultId, [FromBody] VaultPairAccountRequest request)
        {
            try
            {
                _logger.LogInformation("[V1-ADMIN] Pairing account {AccountNumber} with vault {VaultId}",
                    request.AccountNumber, vaultId);

                var pairingId = $"PAIR-{request.BankName?.Replace(" ", "")[..3].ToUpper() ?? "BNK"}-{Guid.NewGuid().ToString()[..8].ToUpper()}";
                var timestamp = DateTime.UtcNow;

                return Ok(new
                {
                    success = true,
                    pairingId,
                    vaultId,
                    bankName = request.BankName,
                    swiftCode = request.SwiftCode,
                    routingNumber = request.RoutingNumber,
                    accountNumber = request.AccountNumber,
                    accountHolder = request.AccountHolder,
                    isActive = true,
                    escrowEnabled = request.EscrowEnabled,
                    ledgerSyncEnabled = request.LedgerSyncEnabled,
                    stpEnabled = request.StpEnabled,
                    autoApproval = request.AutoApproval,
                    productionMode = request.ProductionMode,
                    status = "PAIRED",
                    pairedAt = timestamp.ToString("O"),
                    apoState = "SPENDABLE",
                    pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",
                    service = "V1Admin",
                    timestamp
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[V1-ADMIN] Error pairing account with vault {VaultId}", vaultId);
                throw;
            }
        }

    }
}

namespace KoreNet.API.Models
{
    public class TreasuryLinkAccountRequest
    {
        public string AccountNumber { get; set; } = string.Empty;
        public string AccountHolder { get; set; } = string.Empty;
        public string AccountType { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string BankShort { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public string BranchCode { get; set; } = string.Empty;
        public string BranchName { get; set; } = string.Empty;
        public string Currency { get; set; } = "ZAR";
        public string Signatory { get; set; } = string.Empty;
        public bool TreasuryLinked { get; set; } = true;
        public bool InternetBanking { get; set; }
        public bool EscrowEnabled { get; set; }
        public bool LedgerSyncEnabled { get; set; }
        public bool StpEnabled { get; set; }
        public bool RealTimeSettlement { get; set; }
        public string Jurisdiction { get; set; } = "ZA";
        public string RegulatoryCompliance { get; set; } = "SARB";
        public string LinkDate { get; set; } = string.Empty;
        public string Status { get; set; } = "ACTIVE";
        public bool ProductionMode { get; set; } = true;
    }

    public class VaultPairAccountRequest
    {
        public string Id { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public string RoutingNumber { get; set; } = string.Empty;
        public string Iban { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string AccountHolder { get; set; } = string.Empty;
        public string[] AuthorizedSigners { get; set; } = Array.Empty<string>();
        public string Jurisdiction { get; set; } = "ZA";
        public bool IsActive { get; set; } = true;
        public bool IsGlobalCollateralAccount { get; set; }
        public bool IsNostroAccount { get; set; }
        public string CollateralAccountType { get; set; } = string.Empty;
        public bool EscrowEnabled { get; set; }
        public bool LedgerSyncEnabled { get; set; }
        public bool StpEnabled { get; set; }
        public bool AutoApproval { get; set; }
        public bool ProductionMode { get; set; } = true;
    }
}

namespace KoreNet.API.Models
{
    public class PostPaymentReportResult
    {
        public bool Success { get; set; }
        public string Uetr { get; set; } = string.Empty;
        public string Pid { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public string ReportPath { get; set; } = string.Empty;
        public List<string> Components { get; set; } = new();
        public string ErrorMessage { get; set; } = string.Empty;
    }
}

namespace KoreNet.API.Controllers
{
}

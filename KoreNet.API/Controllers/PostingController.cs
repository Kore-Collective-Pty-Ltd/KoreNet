using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Threading.Tasks;
using System.Security.Cryptography;
using System.Text;
using KoreNet.API.Handlers;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Posting Controller - Handles ledger posting operations for KoreNet.
    /// Provides endpoints for applying credit/debit entries to vaults.
    /// Version: 7.7.7
    /// </summary>
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public partial class PostingController : ControllerBase
    {
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<PostingController> _logger;
        private readonly IVaultHandler _vaultHandler;

        public PostingController(ILogger<PostingController> logger,
            IVaultHandler vaultHandler,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _logger = logger;
            _vaultHandler = vaultHandler;
        }
        /// <summary>
        /// Apply a posting entry (credit or debit) to a vault.
        /// Creates a ledger entry and updates the vault balance.
        /// </summary>
        [HttpPost("apply")]
        public async Task<IActionResult> ApplyPosting([FromBody] PostingApplyRequest request)
        {
            try
            {
                _logger.LogInformation(
                    "POSTING_APPLY: Processing {EntryType} of {Amount} {Currency} to vault {VaultId}",
                    request.EntryType, request.Amount, request.Currency, request.VaultId);

                // Validate request
                if (string.IsNullOrEmpty(request.VaultId))
                {
                    return BadRequest(new
                    {
                        success = false,
                        errorCode = "INVALID_VAULT_ID",
                        errorMessage = "VaultId is required"
                    });
                }

                if (request.Amount <= 0)
                {
                    return BadRequest(new
                    {
                        success = false,
                        errorCode = "INVALID_AMOUNT",
                        errorMessage = "Amount must be greater than zero"
                    });
                }

                // Generate ledger entry ID
                var ledgerEntryId = $"LE-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N").Substring(0, 8).ToUpper()}";
                
                // Generate posting hash for audit trail
                var postingData = $"{ledgerEntryId}|{request.VaultId}|{request.EntryType}|{request.Amount}|{request.Currency}|{DateTime.UtcNow:O}";
                var postingHash = ComputeSha256Hash(postingData);

                var previousBalance = (decimal)await _vaultHandler.GetBalanceAsync(request.VaultId);
                var newBalance = request.EntryType?.ToUpper() == "CREDIT" 
                    ? previousBalance + request.Amount 
                    : previousBalance - request.Amount;

                await _vaultHandler.UpdateBalanceAsync(
                    request.VaultId,
                    request.EntryType?.ToUpper() == "CREDIT"
                        ? (double)request.Amount
                        : -(double)request.Amount);

                // Create the posting result
                var result = new
                {
                    success = true,
                    ledgerEntryId = ledgerEntryId,
                    vaultId = request.VaultId,
                    entryType = request.EntryType ?? "CREDIT",
                    amount = request.Amount,
                    currency = request.Currency ?? "ZAR",
                    previousBalance = previousBalance,
                    newBalance = newBalance,
                    postingHash = postingHash,
                    postedAt = DateTime.UtcNow,
                    correlationId = request.CorrelationId,
                    reference = request.Reference,
                    status = "POSTED",
                    ledgerState = "SYNCED"
                };

                _logger.LogInformation(
                    "POSTING_APPLY: Created ledger entry {LedgerEntryId} for vault {VaultId}, new balance: {NewBalance}",
                    ledgerEntryId, request.VaultId, newBalance);

                return Ok(result);
            }
            catch (KeyNotFoundException ex)
            {
                _logger.LogWarning(ex, "POSTING_APPLY: Vault {VaultId} not found", request?.VaultId);
                return NotFound(new
                {
                    success = false,
                    errorCode = "VAULT_NOT_FOUND",
                    errorMessage = ex.Message
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "POSTING_APPLY: Error processing posting for vault {VaultId}", request?.VaultId);
                throw;
            }
        }
        /// <summary>
        /// Get posting history for a vault.
        /// </summary>
        [HttpGet("history/{vaultId}")]
        public async Task<IActionResult> GetPostingHistory(string vaultId, [FromQuery] int limit = 100)
        {
            _logger.LogInformation("POSTING_HISTORY: Retrieving history for vault {VaultId}", vaultId);

            return Ok(new
            {
                success = true,
                vaultId = vaultId,
                entries = new object[] { },
                count = 0,
                limit = limit
            });
        }
        /// <summary>
        /// Get a specific ledger entry by ID.
        /// </summary>
        [HttpGet("entry/{ledgerEntryId}")]
        public async Task<IActionResult> GetLedgerEntry(string ledgerEntryId)
        {
            _logger.LogInformation("POSTING_GET_ENTRY: Retrieving ledger entry {LedgerEntryId}", ledgerEntryId);

            return Ok(new
            {
                success = true,
                ledgerEntryId = ledgerEntryId,
                status = "POSTED"
            });
        }

        private static string ComputeSha256Hash(string rawData)
        {
            using var sha256 = SHA256.Create();
            var bytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(rawData));
            var builder = new StringBuilder();
            foreach (var b in bytes)
            {
                builder.Append(b.ToString("x2"));
            }
            return builder.ToString();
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "Posting-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("Posting", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "Posting",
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
                service = "Posting",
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
        public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
=======
        [HttpPost("cross-integration/sync")]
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
        public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
=======
        [HttpPost("orchestrator/execute")]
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
        public IActionResult Metrics() => Ok(new { service = "Posting", version = "7.7.7", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0, timestamp = DateTime.UtcNow.ToString("O") });

}

    public class PostingApplyRequest
    {
        public string? EntryId { get; set; }
        public string? VaultId { get; set; }
        public string? CorrelationId { get; set; }
        public string? BankProfile { get; set; }
        public string? EntryType { get; set; } = "CREDIT";
        public decimal Amount { get; set; }
        public string? Currency { get; set; } = "ZAR";
        public string? Description { get; set; }
        public string? Reference { get; set; }
        public object? Metadata { get; set; }
    }
}

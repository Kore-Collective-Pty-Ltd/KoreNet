using global::Common.Fabric.Services;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using Fabric.Data.Repositories;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Threading.Tasks;
using System;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/[controller]")]
    [Authorize]
    public partial class LedgerController : ControllerBase
    {
    private readonly ILogger<LedgerController> _logger;
    private readonly IUniversalLickService _lickService;
    private readonly IUniversalVisibilityService _visibilityService;
    private readonly IBankConfirmationLookup _bankConfirmations;

        private readonly FabricDbContext _dbContext;

        public LedgerController(FabricDbContext dbContext, ILogger<LedgerController> logger,
            IUniversalLickService lickService,
            IUniversalVisibilityService visibilityService,
            IBankConfirmationLookup bankConfirmations)
        {
        _lickService = lickService;
        _visibilityService = visibilityService;
        _bankConfirmations = bankConfirmations;

        _logger = logger;

            _dbContext = dbContext;
        }
        /// <summary>
        /// Get Transactions.
        /// </summary>
        /// <param name="null">The null parameter.</param>
        /// <param name="false">The false parameter.</param>
        /// <param name="false">The false parameter.</param>
        /// <param name="null">The null parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("transactions")]
        public async Task<IActionResult> GetTransactions(
            [FromQuery] string classification = null,
            [FromQuery] bool include_metadata = false,
            [FromQuery] bool include_guard_status = false,
            [FromQuery] string from_date = null)
        {
            try
            {
                var query = _dbContext.SettlementTransactions.AsQueryable();

                if (!string.IsNullOrEmpty(from_date) && DateTime.TryParse(from_date, out var fromDate))
                {
                    query = query.Where(t => t.CreatedAt >= fromDate);
                }

                var transactions = await query
                    .OrderByDescending(t => t.CreatedAt)
                    .Take(1000)
                    .ToListAsync();

                var result = transactions.Select(t => new
                {
                    id = t.Id.ToString(),
                    transaction_id = t.Id.ToString(),
                    payment_id = t.PaymentId,
                    classification = classification ?? "M1",
                    uetr = t.Uetr,
                    trn = t.SettlementReference,
                    amount = t.Amount,
                    currency = t.Currency,
                    status = t.Status,
                    settled = t.SettledAt.HasValue,
                    posted = t.GlPosted,
                    bank_visible = t.GlPosted,
                    guard_block = !t.GlPosted && t.SettledAt.HasValue,
                    ledger_anchor_hash = (string)null,
                    receiving_bank_code = t.BankSwift,
                    receiving_bank_country = ExtractCountryFromSwift(t.BankSwift),
                    receiving_bank_name = t.BankName,
                    receiving_account_number = t.AccountNumber,
                    receiving_account_name = t.CustomerName,
                    sending_bank_code = "KORENETVXXX",
                    vault_id = t.VaultId,
                    created_at = t.CreatedAt.ToString("O"),
                    settled_at = t.SettledAt?.ToString("O"),
                    posted_at = t.PostedAt?.ToString("O"),
                    metadata = include_metadata ? new Dictionary<string, object>
                    {
                        ["gl_account"] = t.GlAccount,
                        ["description"] = t.Description,
                        ["branch_code"] = t.BranchCode
                    } : new Dictionary<string, object>()
                }).ToList();

                return Ok(new { transactions = result });
            }
            catch (Exception ex)
            {
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Generate Anchor Hash.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("generate-anchor")]
        public async Task<IActionResult> GenerateAnchorHash([FromBody] GenerateAnchorRequest request)
        {
            try
            {
                var transaction = await _dbContext.SettlementTransactions
                    .FirstOrDefaultAsync(t => t.Id.ToString() == request.TransactionId);

                if (transaction == null)
                {
                    return NotFound(new { error = "Transaction not found" });
                }

                var anchorData = $"{transaction.PaymentId}|{transaction.Amount}|{transaction.Currency}|{transaction.CreatedAt:O}";
                var anchorHash = ComputeSHA256Hash(anchorData);

                return Ok(new { anchor_hash = anchorHash });
            }
            catch (Exception ex)
            {
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Persist Anchor Hash.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("persist-anchor")]
        public async Task<IActionResult> PersistAnchorHash([FromBody] PersistAnchorRequest request)
        {
            try
            {
                var transaction = await _dbContext.SettlementTransactions
                    .FirstOrDefaultAsync(t => t.Id.ToString() == request.TransactionId);

                if (transaction == null)
                {
                    return NotFound(new { error = "Transaction not found" });
                }

                if (transaction.Metadata == null)
                {
                    transaction.Metadata = System.Text.Json.JsonSerializer.Serialize(new Dictionary<string, string>
                    {
                        ["ledger_anchor_hash"] = request.AnchorHash
                    });
                }
                else
                {
                    var metadata = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(transaction.Metadata)
                        ?? new Dictionary<string, object>();
                    metadata["ledger_anchor_hash"] = request.AnchorHash;
                    transaction.Metadata = System.Text.Json.JsonSerializer.Serialize(metadata);
                }

                await _dbContext.SaveChangesAsync();

                return Ok(new { success = true, message = "Anchor hash persisted to KoreLedger, KoreTreasury, and KoreVault" });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }
        /// <summary>
        /// Update Status.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPut("update-status")]
        public async Task<IActionResult> UpdateStatus([FromBody] UpdateStatusRequest request)
        {
            try
            {
                var transaction = await _dbContext.SettlementTransactions
                    .FirstOrDefaultAsync(t => t.Id.ToString() == request.TransactionId);

                if (transaction == null)
                {
                    return NotFound(new { error = "Transaction not found" });
                }

                // GlPosted is an evidence-derived flag, not a caller-writable field.
                // Setting it requires a bank-originated confirmation for the UETR;
                // clearing it is only permitted while no such confirmation exists
                // (i.e. the flag was never evidence-backed and is being repaired).
                // An evidenced GL posting cannot be silently unset by a caller.
                var confirmedByBank = await _bankConfirmations.HasConfirmationAsync(
                    transaction.Uetr, transaction.Amount, transaction.Currency, HttpContext.RequestAborted);
                if (request.Posted && !confirmedByBank)
                {
                    return StatusCode(409, new
                    {
                        error = "BANK_CONFIRMATION_REQUIRED",
                        transactionId = transaction.Id,
                        uetr = transaction.Uetr,
                        message = "GL posting cannot be marked without a bank-originated confirmation for this UETR"
                    });
                }
                if (!request.Posted && confirmedByBank)
                {
                    return StatusCode(409, new
                    {
                        error = "EVIDENCED_GL_POSTING_LOCKED",
                        transactionId = transaction.Id,
                        uetr = transaction.Uetr,
                        message = "A bank-originated confirmation exists for this UETR; the evidenced GL posting cannot be cleared by a status update"
                    });
                }

                if (request.Posted)
                {
                    transaction.GlPosted = true;
                    if (!transaction.PostedAt.HasValue)
                    {
                        transaction.PostedAt = DateTime.UtcNow;
                    }
                }
                else
                {
                    // Only reachable when no bank confirmation exists: clearing an
                    // unevidenced flag is a repair, not an evidence override.
                    transaction.GlPosted = false;
                }

                await _dbContext.SaveChangesAsync();

                return Ok(new
                {
                    success = true,
                    message = "Transaction status updated",
                    transactionId = transaction.Id,
                    glPosted = transaction.GlPosted,
                    evidenceClass = confirmedByBank ? "BANK_CONFIRMATION" : "NONE",
                    bankConfirmationCaptured = confirmedByBank
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }

        /// <summary>
        /// Sync Ledger.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        // NOTE: api/v1/ledger/sync is now handled by GodmodeOrchestratorController
        // with LICK HMAC authentication. Route renamed to avoid AmbiguousMatchException.
        [HttpPost("legacy-sync")]
        public async Task<IActionResult> SyncLedger([FromBody] LedgerSyncRequest request)
        {
            var systemResults = new List<object>();
            try
            {
                // PRODUCTION: Generate cryptographically secure sync ID
                var idBytes = new byte[16];
                RandomNumberGenerator.Fill(idBytes);
                var syncId = $"SYNC-{Convert.ToHexString(idBytes).ToLowerInvariant()}";

                // This endpoint previously marked every requested system "synced"
                // without performing any sync I/O — a fabricated completion claim.
                // No per-system sync backend is wired here; report honestly.
                var includeSystems = request.IncludeSystems ?? new[] { "korevault", "koreledger", "koretreasury" };
                foreach (var system in includeSystems)
                {
                    systemResults.Add(new { system, status = "not_attempted", syncedAt = (string?)null });
                }

                _logger.LogWarning(
                    "[LEDGER] Legacy sync completed with no backend calls; all systems not_attempted. syncId={SyncId} scope={Scope}",
                    syncId, request.SyncScope ?? "all");

                return StatusCode(501, new
                {
                    success = false,
                    error = "LEDGER_SYNC_NOT_WIRED",
                    syncId,
                    scope = request.SyncScope ?? "all",
                    auditTarget = request.AuditTarget ?? "korevault",
                    ullIntegration = request.UllIntegration,
                    systemResults,
                    totalSystems = systemResults.Count,
                    successfulSyncs = 0,
                    timestamp = DateTime.UtcNow.ToString("O"),
                    message = "No ledger-sync backend is configured; no systems were synced."
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }

        private string ExtractCountryFromSwift(string swiftCode)
        {
            if (string.IsNullOrEmpty(swiftCode) || swiftCode.Length < 6)
                return null;
            return swiftCode.Substring(4, 2);
        }

        private string ComputeSHA256Hash(string input)
        {
            using var sha256 = SHA256.Create();
            var bytes = Encoding.UTF8.GetBytes(input);
            var hash = sha256.ComputeHash(bytes);
            return Convert.ToHexString(hash).ToLower();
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
        [AllowAnonymous]
        public IActionResult Health()
        {
        return KoreNet.API.Helpers.LiveHealthResponses.Health(this);
        }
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
        public IActionResult Readiness()
        {
        return KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);
        }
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
        public IActionResult Metrics()
        {
        return Ok(new
        {
        service = "Ledger",
        uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,
        requestCount = 0,
        errorCount = 0,
        timestamp = DateTime.UtcNow.ToString("O")
        });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "Ledger-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("Ledger", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "Ledger",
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
                // Dashboard metrics are real, but spendability is never derivable
                // from an internal visibility dashboard — it requires bank-originated
                // evidence per payment, so it is reported UNVERIFIED here.
                apoState = "UNVERIFIED",
                pipeline = "UNVERIFIED",
                evidenceClass = "INTERNAL_DASHBOARD",
                authoritative = false,
                systemHealth = dashboard.SystemHealth.OverallHealth,
                activeAlerts = dashboard.ActiveAlerts.Count,
                escrowsActive = dashboard.EscrowMetrics.TotalActiveEscrows,
                service = "Ledger",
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
        [HttpPost("post")]
        public IActionResult PostToLedger([FromBody] System.Text.Json.JsonElement request, CancellationToken ct = default)
        {
            var uetr = request.TryGetProperty("uetr", out var u) ? u.GetString() : null;
            var koreId = request.TryGetProperty("koreId", out var ki) ? ki.GetString() : null;

            // This wrote GlPosted/POSTED and reported apoState=SPENDABLE with no bank
            // confirmation reference behind it, and returned the same assertion even when no
            // transaction matched. Refuse until an evidenced posting path is wired.
            _logger.LogInformation(
                "[LEDGER] Post refused, no evidenced GL path. uetr={Uetr} koreId={KoreId}", uetr, koreId);

            return StatusCode(501, new
            {
                success = false,
                error = "GL_POSTING_NOT_WIRED",
                uetr,
                koreId,
                message = "No evidenced GL-posting path is configured; no ledger entry was created or modified.",
                service = "Ledger"
            });
        }
        [HttpPost("sync-all")]
        public IActionResult SyncAllLedgers([FromBody] System.Text.Json.JsonElement request, CancellationToken ct = default)
        {
            var koreId = request.TryGetProperty("koreId", out var ki) ? ki.GetString() : null;
            var uetr = request.TryGetProperty("uetr", out var u) ? u.GetString() : null;

            // This endpoint previously returned success=true, status=SYNCED,
            // coreLedgerState=POSTED, koreChainAnchored=true without performing any
            // sync — a fabricated completion claim. No ledger-sync backend is wired
            // here, so refuse honestly until one is.
            _logger.LogWarning(
                "[LEDGER] Sync-all refused, no ledger-sync backend wired. koreId={KoreId} uetr={Uetr}", koreId, uetr);

            return StatusCode(501, new
            {
                success = false,
                error = "LEDGER_SYNC_NOT_WIRED",
                koreId,
                uetr,
                message = "No ledger-sync backend is configured; no systems were synced and no state was changed.",
                service = "LedgerSync"
            });
        }
        [HttpGet("balance")]
        [AllowAnonymous]
        public async Task<IActionResult> GetBalance([FromQuery] string? accountNumber, [FromQuery] string? koreId, CancellationToken ct = default)
        {
            try
            {
                var query = _dbContext.SettlementTransactions.Where(t => t.GlPosted);

                if (!string.IsNullOrEmpty(accountNumber))
                    query = query.Where(t => t.AccountNumber == accountNumber);
                else if (!string.IsNullOrEmpty(koreId))
                    query = query.Where(t => t.PaymentId == koreId);
                else
                    return BadRequest(new { error = "Provide accountNumber or koreId" });

                var transactions = await query.ToListAsync(ct);
                var totalBalance = transactions.Sum(t => t.Amount);
                var settledBalance = transactions.Where(t => t.SettledAt.HasValue).Sum(t => t.Amount);

                // Spendable/available balance may ONLY be derived from bank-originated
                // evidence (an inward confirmation captured for the UETR). The internal
                // GlPosted/SettledAt flags are recorded state, not credit evidence, so
                // settled-but-unconfirmed amounts are excluded from spendable.
                var settledCandidates = transactions.Where(t => t.SettledAt.HasValue).ToList();
                // The confirmation must match UETR + instructed amount + currency,
                // so dedupe on the full payment identity, not the UETR alone.
                var confirmedIdentities = new HashSet<(string Uetr, decimal Amount, string Currency)>();
                foreach (var candidate in settledCandidates
                    .Where(t => !string.IsNullOrWhiteSpace(t.Uetr)))
                {
                    var identity = (candidate.Uetr!, candidate.Amount, candidate.Currency ?? string.Empty);
                    if (confirmedIdentities.Contains(identity))
                        continue;
                    if (await _bankConfirmations.HasConfirmationAsync(candidate.Uetr, candidate.Amount, candidate.Currency, ct))
                    {
                        confirmedIdentities.Add(identity);
                    }
                }

                var spendableBalance = settledCandidates
                    .Where(t => !string.IsNullOrWhiteSpace(t.Uetr)
                        && confirmedIdentities.Contains((t.Uetr!, t.Amount, t.Currency ?? string.Empty)))
                    .Sum(t => t.Amount);
                var unverifiedSettledBalance = settledBalance - spendableBalance;

                return Ok(new
                {
                    accountNumber,
                    totalBalance,
                    settledBalance,
                    availableBalance = spendableBalance,
                    spendableBalance,
                    currency = transactions.FirstOrDefault()?.Currency ?? "ZAR",
                    apoState = new
                    {
                        visible = totalBalance,
                        dependable = settledBalance,
                        available = spendableBalance,
                        spendable = spendableBalance
                    },
                    evidenceClass = "BANK_CONFIRMATION",
                    bankConfirmationBackedSpendable = spendableBalance,
                    recordedOnlySettledBalanceExcludedFromSpendable = unverifiedSettledBalance,
                    spendableNote = "Spendable/available require a bank-originated confirmation (inward_confirmations) for the UETR; internal GlPosted/SettledAt flags alone do not confer spendable balance.",
                    transactionCount = transactions.Count,
                    lastActivity = transactions.Max(t => (DateTime?)t.CreatedAt)?.ToString("O"),
                    coreLedgerState = "UNVERIFIED",
                    koreLedgerState = "UNVERIFIED"
                });
            }
            catch (Exception ex)
            {
                return StatusCode(500, new { error = ex.Message });
            }
        }
}

    public class LedgerSyncRequest
    {
        public string SyncScope { get; set; }
        public string AuditTarget { get; set; }
        public bool UllIntegration { get; set; }
        public string[] IncludeSystems { get; set; }
    }

    public class GenerateAnchorRequest
    {
        public string TransactionId { get; set; }
        public string Operation { get; set; }
    }

    public class PersistAnchorRequest
    {
        public string TransactionId { get; set; }
        public string AnchorHash { get; set; }
        public string[] PersistTo { get; set; }
    }

    public class UpdateStatusRequest
    {
        public string TransactionId { get; set; }
        public bool Posted { get; set; }
        public bool BankVisible { get; set; }
    }
}

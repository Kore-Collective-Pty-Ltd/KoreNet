using Microsoft.Extensions.Logging;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public partial class KoreLedgerController : ControllerBase
        {
    
        private readonly ILogger<KoreLedgerController> _logger;
    private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
    private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
    private readonly KoreLedger.Module.Services.IKoreLedgerService _ledger;

        public KoreLedgerController(
        ILogger<KoreLedgerController> logger,
        global::Common.Fabric.Services.IUniversalLickService lickService,
        global::Common.Fabric.Services.IUniversalVisibilityService visibilityService,
        KoreLedger.Module.Services.IKoreLedgerService ledger)
        {
            _logger = logger;
        _lickService = lickService ?? throw new ArgumentNullException(nameof(lickService));
        _visibilityService = visibilityService ?? throw new ArgumentNullException(nameof(visibilityService));
        _ledger = ledger ?? throw new ArgumentNullException(nameof(ledger));
        }
        /// <summary>
        /// Create Entry.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("entry")]
        public async Task<IActionResult> CreateEntry([FromBody] LedgerEntryRequest request, CancellationToken ct = default)
        {
            if (string.IsNullOrWhiteSpace(request?.AccountId))
            {
                return BadRequest(new { success = false, error = "ACCOUNT_ID_REQUIRED" });
            }

            var result = await _ledger.CreateLedgerEntryAsync(new KoreLedger.Module.Services.CreateLedgerEntryRequest(
                EntryType: request.EntryType ?? "DEBIT",
                AccountId: request.AccountId,
                Amount: request.Amount,
                Currency: request.Currency ?? "ZAR",
                DebitAccount: request.DebitAccount ?? string.Empty,
                CreditAccount: request.CreditAccount ?? string.Empty,
                Reference: request.Reference ?? string.Empty,
                Description: request.Description ?? string.Empty,
                Metadata: new System.Collections.Generic.Dictionary<string, string>()), ct);

            if (!result.Success)
            {
                return StatusCode(502, new { success = false, error = result.ErrorMessage ?? "LEDGER_ENTRY_FAILED" });
            }

            // EntryId and LedgerHash are produced by the ledger, never minted here.
            return Ok(new
            {
                success = true,
                entryId = result.EntryId,
                accountId = request.AccountId,
                entryType = request.EntryType ?? "DEBIT",
                amount = request.Amount,
                currency = request.Currency ?? "ZAR",
                ledgerHash = result.LedgerHash,
                createdAt = result.CreatedAt.ToString("O")
            });
        }
        /// <summary>
        /// Get Entry.
        /// </summary>
        /// <param name="entryId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("entry/{entryId}")]
        public async Task<IActionResult> GetEntry(string entryId, CancellationToken ct = default)
        {
            var result = await _ledger.GetLedgerEntryAsync(entryId, ct);
            if (!result.Success)
            {
                return NotFound(new { success = false, entryId, error = result.ErrorMessage ?? "ENTRY_NOT_FOUND" });
            }

            return Ok(new
            {
                success = true,
                entryId = result.EntryId,
                entryType = result.EntryType,
                accountId = result.AccountId,
                amount = result.Amount,
                currency = result.Currency,
                debitAccount = result.DebitAccount,
                creditAccount = result.CreditAccount,
                reference = result.Reference,
                description = result.Description,
                ledgerHash = result.LedgerHash,
                createdAt = result.CreatedAt.ToString("O")
            });
        }
        /// <summary>
        /// Get Account Entries.
        /// </summary>
        /// <param name="accountId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("account/{accountId}/entries")]
        public async Task<IActionResult> GetAccountEntries(string accountId, [FromQuery] int limit = 100, CancellationToken ct = default)
        {
            var result = await _ledger.QueryLedgerEntriesAsync(new KoreLedger.Module.Services.QueryLedgerEntriesRequest(
                AccountId: accountId,
                StartDate: null,
                EndDate: null,
                EntryType: null,
                PageSize: limit <= 0 ? 100 : limit,
                PageToken: null), ct);

            if (!result.Success)
            {
                return StatusCode(502, new { success = false, accountId, error = result.ErrorMessage ?? "LEDGER_QUERY_FAILED" });
            }

            return Ok(new
            {
                success = true,
                accountId,
                entries = result.Entries,
                totalCount = result.TotalCount,
                nextPageToken = result.NextPageToken,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Reconcile.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("reconcile")]
        public async Task<IActionResult> Reconcile([FromBody] LedgerReconcileRequest request, CancellationToken ct = default)
        {
            var start = DateTime.TryParse(request?.FromDate, out var s) ? s : DateTime.UtcNow.AddDays(-30);
            var end = DateTime.TryParse(request?.ToDate, out var e) ? e : DateTime.UtcNow;

            var result = await _ledger.ReconcileLedgerAsync(new KoreLedger.Module.Services.ReconcileLedgerRequest(
                SourceLedger: request?.SourceLedger ?? "CORE",
                TargetLedger: request?.TargetLedger ?? "KORE",
                StartDate: start,
                EndDate: end), ct);

            if (!result.Success)
            {
                return StatusCode(502, new { success = false, error = result.ErrorMessage ?? "RECONCILIATION_FAILED" });
            }

            // Match counts and discrepancies are the reconciler's findings.
            return Ok(new
            {
                success = true,
                reconciliationId = result.ReconciliationId,
                matchedEntries = result.MatchedEntries,
                unmatchedEntries = result.UnmatchedEntries,
                discrepancies = result.Discrepancies,
                reconciledAt = result.ReconciledAt.ToString("O")
            });
        }
        /// <summary>
        /// Anchor Entry.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("anchor")]
        public async Task<IActionResult> AnchorEntry([FromBody] LedgerAnchorRequest request, CancellationToken ct = default)
        {
            if (string.IsNullOrWhiteSpace(request?.EntryId))
            {
                return BadRequest(new { success = false, error = "ENTRY_ID_REQUIRED" });
            }

            // Anchor the entry's real ledger hash; never a synthesised one.
            var entry = await _ledger.GetLedgerEntryAsync(request.EntryId, ct);
            if (!entry.Success)
            {
                return NotFound(new { success = false, entryId = request.EntryId, error = entry.ErrorMessage ?? "ENTRY_NOT_FOUND" });
            }

            var result = await _ledger.AnchorToBlockchainAsync(new KoreLedger.Module.Services.AnchorToBlockchainRequest(
                DataHash: entry.LedgerHash,
                Chain: request.Chain ?? "KORECHAIN",
                AnchorType: "LEDGER_ENTRY",
                Metadata: new System.Collections.Generic.Dictionary<string, string> { ["entryId"] = request.EntryId }), ct);

            if (!result.Success)
            {
                return StatusCode(502, new { success = false, entryId = request.EntryId, error = result.ErrorMessage ?? "ANCHOR_FAILED" });
            }

            return Ok(new
            {
                success = true,
                anchorId = result.AnchorId,
                entryId = request.EntryId,
                dataHash = entry.LedgerHash,
                transactionHash = result.TransactionHash,
                blockNumber = result.BlockNumber,
                anchoredAt = result.AnchoredAt.ToString("O")
            });
        }
        /// <summary>
        /// Verify Entry.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("verify")]
        public async Task<IActionResult> VerifyEntry([FromBody] LedgerVerifyRequest request, CancellationToken ct = default)
        {
            if (string.IsNullOrWhiteSpace(request?.AnchorId))
            {
                return BadRequest(new { success = false, error = "ANCHOR_ID_REQUIRED" });
            }

            var entry = await _ledger.GetLedgerEntryAsync(request.EntryId, ct);
            if (!entry.Success)
            {
                return NotFound(new { success = false, entryId = request.EntryId, error = entry.ErrorMessage ?? "ENTRY_NOT_FOUND" });
            }

            // IsValid is the anchor verifier's verdict against the stored hash.
            var result = await _ledger.VerifyAnchorAsync(request.AnchorId, entry.LedgerHash, ct);

            return Ok(new
            {
                success = result.Success,
                entryId = request.EntryId,
                anchorId = result.AnchorId,
                verified = result.IsValid,
                dataHash = entry.LedgerHash,
                transactionHash = result.TransactionHash,
                blockNumber = result.BlockNumber,
                verifiedAt = result.VerifiedAt.ToString("O"),
                error = result.ErrorMessage
            });
        }
        /// <summary>
        /// Get Ledger Status.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("status")]
        public async Task<IActionResult> GetLedgerStatus([FromQuery] string ledgerId = "KORE", CancellationToken ct = default)
        {
            var state = await _ledger.GetLedgerStateAsync(ledgerId, ct);
            if (!state.Success)
            {
                return StatusCode(502, new { success = false, ledgerId, error = state.ErrorMessage ?? "LEDGER_STATE_UNAVAILABLE" });
            }

            return Ok(new
            {
                success = true,
                ledgerId = state.LedgerId,
                currentHash = state.CurrentHash,
                entryCount = state.EntryCount,
                lastEntryAt = state.LastEntryAt?.ToString("O"),
                state = state.State,
                timestamp = DateTime.UtcNow.ToString("O")
            });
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
        public IActionResult Metrics() => Ok(new { service = "KoreLedger", version = "7.7.7", uptime = "operational", requestCount = 0, errorCount = 0, averageLatencyMs = 0, timestamp = DateTime.UtcNow.ToString("O") });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "KoreLedger-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("KoreLedger", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "KoreLedger",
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
                service = "KoreLedger",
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
        /// <summary>
        /// Get Sync Status.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("sync-status")]
        public async Task<IActionResult> GetSyncStatus([FromQuery] string ledgerId = "KORE", CancellationToken ct = default)
        {
            var state = await _ledger.GetLedgerStateAsync(ledgerId, ct);
            if (!state.Success)
            {
                return StatusCode(502, new { success = false, ledgerId, error = state.ErrorMessage ?? "LEDGER_STATE_UNAVAILABLE" });
            }

            // Sync state is read from the ledger; IN_SYNC is never assumed.
            return Ok(new
            {
                success = true,
                ledgerId = state.LedgerId,
                state = state.State,
                currentHash = state.CurrentHash,
                entryCount = state.EntryCount,
                lastEntryAt = state.LastEntryAt?.ToString("O"),
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Bulk Anchor.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("bulk-anchor")]
        public async Task<IActionResult> BulkAnchor([FromBody] BulkAnchorRequest request, CancellationToken ct = default)
        {
            if (request?.EntryIds == null || request.EntryIds.Length == 0)
            {
                return BadRequest(new { success = false, error = "ENTRY_IDS_REQUIRED" });
            }

            var anchored = new System.Collections.Generic.List<object>();
            var failed = new System.Collections.Generic.List<object>();

            // Each entry is anchored individually so a partial failure is reported
            // honestly instead of collapsing into one synthetic batch hash.
            foreach (var entryId in request.EntryIds)
            {
                var entry = await _ledger.GetLedgerEntryAsync(entryId, ct);
                if (!entry.Success)
                {
                    failed.Add(new { entryId, error = entry.ErrorMessage ?? "ENTRY_NOT_FOUND" });
                    continue;
                }

                var res = await _ledger.AnchorToBlockchainAsync(new KoreLedger.Module.Services.AnchorToBlockchainRequest(
                    DataHash: entry.LedgerHash,
                    Chain: request.Chain ?? "KORECHAIN",
                    AnchorType: "LEDGER_ENTRY",
                    Metadata: new System.Collections.Generic.Dictionary<string, string> { ["entryId"] = entryId }), ct);

                if (res.Success)
                {
                    anchored.Add(new { entryId, anchorId = res.AnchorId, transactionHash = res.TransactionHash, blockNumber = res.BlockNumber });
                }
                else
                {
                    failed.Add(new { entryId, error = res.ErrorMessage ?? "ANCHOR_FAILED" });
                }
            }

            return Ok(new
            {
                success = failed.Count == 0,
                requested = request.EntryIds.Length,
                entriesAnchored = anchored.Count,
                entriesFailed = failed.Count,
                anchored,
                failed,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Get Progression Report.
        /// </summary>
        /// <param name="null">The null parameter.</param>
        /// <param name="null">The null parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("progression-report")]
        public async Task<IActionResult> GetProgressionReport([FromQuery] string? fromDate = null, [FromQuery] string? toDate = null, [FromQuery] string? accountId = null, CancellationToken ct = default)
        {
            var start = DateTime.TryParse(fromDate, out var s) ? s : DateTime.UtcNow.AddDays(-30);
            var end = DateTime.TryParse(toDate, out var e) ? e : DateTime.UtcNow;

            var result = await _ledger.QueryLedgerEntriesAsync(new KoreLedger.Module.Services.QueryLedgerEntriesRequest(
                AccountId: accountId,
                StartDate: start,
                EndDate: end,
                EntryType: null,
                PageSize: 1000,
                PageToken: null), ct);

            if (!result.Success)
            {
                return StatusCode(502, new { success = false, error = result.ErrorMessage ?? "LEDGER_QUERY_FAILED" });
            }

            // Counts are derived from the entries actually returned, not declared.
            var byType = result.Entries
                .GroupBy(x => string.IsNullOrWhiteSpace(x.EntryType) ? "UNSPECIFIED" : x.EntryType)
                .ToDictionary(g => g.Key, g => g.Count());

            return Ok(new
            {
                success = true,
                fromDate = start.ToString("yyyy-MM-dd"),
                toDate = end.ToString("yyyy-MM-dd"),
                accountId,
                totalEntries = result.TotalCount,
                entriesInWindow = result.Entries.Count,
                byEntryType = byType,
                truncated = !string.IsNullOrEmpty(result.NextPageToken),
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

}

    public class LedgerEntryRequest { public string AccountId { get; set; } = string.Empty; public string? EntryType { get; set; } public decimal Amount { get; set; } public string? Currency { get; set; } public string? DebitAccount { get; set; } public string? CreditAccount { get; set; } public string? Reference { get; set; } public string? Description { get; set; } }
    public class LedgerReconcileRequest { public string AccountId { get; set; } = string.Empty; public string? FromDate { get; set; } public string? ToDate { get; set; } public string? SourceLedger { get; set; } public string? TargetLedger { get; set; } }
    public class LedgerAnchorRequest { public string EntryId { get; set; } = string.Empty; public string? Chain { get; set; } }
    public class LedgerVerifyRequest { public string EntryId { get; set; } = string.Empty; public string? ExpectedHash { get; set; } public string? AnchorId { get; set; } }

    public class BulkAnchorRequest { public string[] EntryIds { get; set; } = Array.Empty<string>(); public string? Chain { get; set; } }

}

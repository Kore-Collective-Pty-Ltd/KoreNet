using Fabric.Data.Data;
using KoreReconcile.Core.Validation;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using System;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Unified UETR Search Controller — exposes search-uetr endpoints for all 9 subsystems.
    /// Each endpoint performs a real database lookup against the SettlementTransactions table
    /// using the FabricDbContext.
    /// Version: 7.7.7
    /// </summary>
    [ApiController]
    [Authorize]
    public class UetrSearchController : ControllerBase
    {
        private readonly FabricDbContext _dbContext;
        private readonly ILogger<UetrSearchController> _logger;

        public UetrSearchController(
            FabricDbContext dbContext,
            ILogger<UetrSearchController> logger)
        {
            _dbContext = dbContext;
            _logger = logger;
        }

        /// <summary>
        /// GET /api/v1/uetr/search/{uetr} — canonical UETR lookup (SettlementTransactions).
        /// Anonymous so payroll / GPI probes match TransferExecutionController track.
        /// </summary>
        [HttpGet("/api/v1/uetr/search/{uetr}")]
        [AllowAnonymous]
        public Task<IActionResult> SearchUetrByPath(string uetr, CancellationToken ct)
            => SearchUetrInternal(new UetrSearchRequest { Uetr = uetr }, "KoreSettlement", ct);

        /// <summary>
        /// GET /api/v1/uetr/search/koreid/{koreId} — lookup by Kore payment id.
        /// </summary>
        [HttpGet("/api/v1/uetr/search/koreid/{koreId}")]
        [AllowAnonymous]
        public async Task<IActionResult> SearchUetrByKoreId(string koreId, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(koreId))
                return BadRequest(new { error = "koreId is required" });

            _logger.LogInformation("UETR search by KoreId: {KoreId}", koreId);

            try
            {
                var transaction = await _dbContext.SettlementTransactions
                    .Where(t => t.PaymentId == koreId)
                    .OrderByDescending(t => t.CreatedAt)
                    .FirstOrDefaultAsync(ct);

                if (transaction == null)
                {
                    return Ok(new
                    {
                        success = true,
                        found = false,
                        koreId,
                        uetr = (string?)null,
                        source = "KoreSettlement",
                        timestamp = DateTime.UtcNow.ToString("O"),
                        message = "No transaction found for the given KoreId"
                    });
                }

                return Ok(new
                {
                    success = true,
                    found = true,
                    uetr = transaction.Uetr,
                    koreId = transaction.PaymentId,
                    coreStatus = transaction.Status,
                    koreStatus = transaction.GlPosted ? "POSTED" : (transaction.SettledAt.HasValue ? "SETTLED" : "PENDING"),
                    amount = transaction.Amount,
                    currency = transaction.Currency,
                    beneficiaryName = transaction.CustomerName,
                    beneficiaryAccount = transaction.AccountNumber,
                    senderBic = "FIRNZAJJ",
                    beneficiaryBic = transaction.BankSwift,
                    source = "KoreSettlement",
                    timestamp = DateTime.UtcNow.ToString("O"),
                    settlementReference = transaction.SettlementReference,
                    glPosted = transaction.GlPosted,
                    settledAt = transaction.SettledAt?.ToString("O"),
                    createdAt = transaction.CreatedAt.ToString("O")
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UETR search by KoreId failed: {KoreId}", koreId);
                return StatusCode(500, new { error = "UETR search by KoreId failed" });
            }
        }

        /// <summary>
        /// Search UETR in Ledger subsystem.
        /// POST /api/v1/ledger/search-uetr
        /// </summary>
        [HttpPost("/api/v1/ledger/search-uetr")]
        [Authorize]
        public async Task<IActionResult> SearchUetrLedger(
            [FromBody] UetrSearchRequest request, CancellationToken ct)
            => await SearchUetrInternal(request, "KoreLedger", ct);
        /// <summary>
        /// Search UETR in Escrow subsystem.
        /// POST /api/v1/escrow/search-uetr
        /// </summary>
        [HttpPost("/api/v1/escrow/search-uetr")]
        [Authorize]
        public async Task<IActionResult> SearchUetrEscrow(
            [FromBody] UetrSearchRequest request, CancellationToken ct)
            => await SearchUetrInternal(request, "Escrow", ct);
        /// <summary>
        /// Search UETR in ULL subsystem.
        /// POST /api/v1/ull/search-uetr
        /// </summary>
        [HttpPost("/api/v1/ull/search-uetr")]
        [Authorize]
        public async Task<IActionResult> SearchUetrUll(
            [FromBody] UetrSearchRequest request, CancellationToken ct)
            => await SearchUetrInternal(request, "ULL", ct);
        /// <summary>
        /// Search UETR in KoreChain subsystem.
        /// POST /api/v1/korechain/search-uetr
        /// </summary>
        [HttpPost("/api/v1/korechain/search-uetr")]
        [Authorize]
        public async Task<IActionResult> SearchUetrKoreChain(
            [FromBody] UetrSearchRequest request, CancellationToken ct)
            => await SearchUetrInternal(request, "KoreChain", ct);
        /// <summary>
        /// Search UETR in PostPaymentReport subsystem.
        /// POST /api/v1/postpaymentreport/search-uetr
        /// </summary>
        [HttpPost("/api/v1/postpaymentreport/search-uetr")]
        [Authorize]
        public async Task<IActionResult> SearchUetrPostPaymentReport(
            [FromBody] UetrSearchRequest request, CancellationToken ct)
            => await SearchUetrInternal(request, "PostPaymentReport", ct);
        /// <summary>
        /// Search UETR in Settlement subsystem.
        /// POST /api/v1/settlement/search-uetr
        /// </summary>
        [HttpPost("/api/v1/settlement/search-uetr")]
        [Authorize]
        public async Task<IActionResult> SearchUetrSettlement(
            [FromBody] UetrSearchRequest request, CancellationToken ct)
            => await SearchUetrInternal(request, "KoreSettlement", ct);
        /// <summary>
        /// Search UETR in Compliance subsystem.
        /// POST /api/v1/compliance/search-uetr
        /// </summary>
        [HttpPost("/api/v1/compliance/search-uetr")]
        [Authorize]
        public async Task<IActionResult> SearchUetrCompliance(
            [FromBody] UetrSearchRequest request, CancellationToken ct)
            => await SearchUetrInternal(request, "Compliance", ct);
        /// <summary>
        /// Search UETR in Treasury subsystem.
        /// POST /api/treasury/transfer/search-uetr
        /// </summary>
        [HttpPost("/api/treasury/transfer/search-uetr")]
        [Authorize]
        public async Task<IActionResult> SearchUetrTreasury(
            [FromBody] UetrSearchRequest request, CancellationToken ct)
            => await SearchUetrInternal(request, "Treasury", ct);
        /// <summary>
        /// Search UETR in Orchestrator subsystem.
        /// POST /api/v1/orchestrator/search-uetr
        /// </summary>
        [HttpPost("/api/v1/orchestrator/search-uetr")]
        [Authorize]
        public async Task<IActionResult> SearchUetrOrchestrator(
            [FromBody] UetrSearchRequest request, CancellationToken ct)
            => await SearchUetrInternal(request, "KoreOrchestrator", ct);

        /// <summary>
        /// Core UETR search implementation — queries SettlementTransactions by UETR.
        /// Returns full transaction details including amount, currency, beneficiary,
        /// settlement status, and cross-integration metadata.
        /// </summary>
        private async Task<IActionResult> SearchUetrInternal(
            UetrSearchRequest request, string subsystem, CancellationToken ct)
        {
            var uetr = request?.Uetr;
            if (string.IsNullOrEmpty(uetr))
            {
                return BadRequest(new { error = "UETR is required", source = subsystem });
            }

            _logger.LogInformation(
                "UETR search in {Subsystem} for UETR: {Uetr}",
                subsystem, uetr);

            try
            {
                // UETRs persist in several equivalent spellings (dashed UUID,
                // dashless 32-hex, urn:uuid:, case variants) and some legs carry
                // the UETR in SettlementReference instead of the uetr column —
                // match all forms across both fields.
                var uetrForms = UetrValidator.MatchForms(uetr);
                var transaction = await _dbContext.SettlementTransactions
                    .Where(t => uetrForms.Contains(t.Uetr) || uetrForms.Contains(t.SettlementReference))
                    .OrderByDescending(t => t.CreatedAt)
                    .FirstOrDefaultAsync(ct);

                if (transaction != null)
                {
                    _logger.LogInformation(
                        "UETR {Uetr} found in {Subsystem}: PaymentId={PaymentId}, Status={Status}",
                        uetr, subsystem, transaction.PaymentId, transaction.Status);

                    return Ok(new
                    {
                        success = true,
                        found = true,
                        uetr = transaction.Uetr,
                        koreId = transaction.PaymentId,
                        coreStatus = transaction.Status,
                        koreStatus = transaction.GlPosted ? "POSTED" : (transaction.SettledAt.HasValue ? "SETTLED" : "PENDING"),
                        amount = transaction.Amount,
                        currency = transaction.Currency,
                        beneficiaryName = transaction.CustomerName,
                        beneficiaryAccount = transaction.AccountNumber,
                        senderBic = "SBZAZAJJ",
                        beneficiaryBic = transaction.BankSwift,
                        source = subsystem,
                        timestamp = DateTime.UtcNow.ToString("O"),
                        settlementReference = transaction.SettlementReference,
                        vaultId = transaction.VaultId,
                        glPosted = transaction.GlPosted,
                        settledAt = transaction.SettledAt?.ToString("O"),
                        createdAt = transaction.CreatedAt.ToString("O"),
                        additionalData = new
                        {
                            branchCode = transaction.BranchCode,
                            glAccount = transaction.GlAccount,
                            description = transaction.Description,
                            bankName = transaction.BankName,
                            retryCount = transaction.RetryCount
                        }
                    });
                }

                _logger.LogInformation(
                    "UETR {Uetr} not found in {Subsystem} settlement transactions",
                    uetr, subsystem);

                return Ok(new
                {
                    success = true,
                    found = false,
                    uetr = uetr,
                    koreId = (string?)null,
                    coreStatus = (string?)null,
                    koreStatus = (string?)null,
                    source = subsystem,
                    timestamp = DateTime.UtcNow.ToString("O"),
                    message = $"No transaction found for the given UETR in {subsystem}"
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UETR search failed in {Subsystem} for UETR: {Uetr}", subsystem, uetr);
                return StatusCode(500, new { error = $"UETR search failed in {subsystem}" });
            }
        }
    }

    public class UetrSearchRequest
    {
        public string? Uetr { get; set; }
        public string? Format { get; set; }
        public string? KoreId { get; set; }
    }
}

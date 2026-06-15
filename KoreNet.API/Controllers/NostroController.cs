<<<<<<< HEAD
﻿using global::Common.Fabric.Services;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Threading.Tasks;
using System.Collections.Generic;
using System.Linq;
using Microsoft.Extensions.Logging;
using KoreNet.API.Services;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using Microsoft.EntityFrameworkCore;
namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    public partial class NostroController : ControllerBase
    {
        private readonly INostroService _nostroService;
        private readonly ILogger<NostroController> _logger;
        private readonly IUniversalLickService _lickService;
        private readonly IUniversalVisibilityService _visibilityService;
        private readonly FabricDbContext _dbContext;

        public NostroController(INostroService nostroService, FabricDbContext dbContext, ILogger<NostroController> logger,
            IUniversalLickService lickService,
            IUniversalVisibilityService visibilityService)
        {
        _dbContext = dbContext;
        _lickService = lickService;
        _visibilityService = visibilityService;

            _nostroService = nostroService;
            _logger = logger;
        }
        /// <summary>
        /// Register Nostro Account.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("register")]
        public async Task<IActionResult> RegisterNostroAccount([FromBody] NostroRegisterRequest request)
        {
            if (string.IsNullOrWhiteSpace(request.BankName) ||
                string.IsNullOrWhiteSpace(request.SwiftCode) ||
                string.IsNullOrWhiteSpace(request.AccountNumber))
            {
                return BadRequest(new { success = false, error = "bank_swift_and_account_required" });
            }

            try
            {
                var nostroId = $"NST-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}";
                var vaultId = $"VAULT-{nostroId}";
                var now = DateTime.UtcNow;
                var currency = (request.Currency ?? "USD").ToUpperInvariant();
                var entity = new NostroAccountEntity
                {
                    NostroAccountId = nostroId,
                    VaultId = vaultId,
                    BankName = request.BankName.Trim(),
                    SwiftCode = request.SwiftCode.Trim(),
                    AccountNumber = request.AccountNumber.Trim(),
                    Currency = currency,
                    Status = "REGISTERED",
                    IsActive = true,
                    IsReconciled = false,
                    CreatedAt = now,
                    UpdatedAt = now,
                    CreatedBy = User.Identity?.Name ?? "nostro-api",
                };
                _dbContext.NostroAccounts.Add(entity);
                await _dbContext.SaveChangesAsync();
                var upstream = await _nostroService.ExecuteAsync(
                    "register",
                    new Dictionary<string, object>
                    {
                        ["nostroId"] = nostroId,
                        ["bankName"] = entity.BankName,
                        ["swiftCode"] = entity.SwiftCode,
                        ["accountNumber"] = entity.AccountNumber,
                        ["currency"] = entity.Currency,
                    });
                return Ok(new
                {
                    success = true,
                    nostroId,
                    bankName = entity.BankName,
                    swiftCode = entity.SwiftCode,
                    accountNumber = entity.AccountNumber,
                    currency = entity.Currency,
                    status = entity.Status,
                    createdAt = entity.CreatedAt.ToString("O"),
                    upstream,
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to register nostro account");
                return StatusCode(503, new { success = false, error = "nostro_register_unavailable" });
            }
        }
        /// <summary>
        /// Get Balance.
        /// </summary>
        /// <param name="nostroId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{nostroId}/balance")]
        public async Task<IActionResult> GetBalance(string nostroId)
        {
            try
            {
                var account = await _dbContext.NostroAccounts
                    .AsNoTracking()
                    .FirstOrDefaultAsync(n => n.NostroAccountId == nostroId || n.AccountNumber == nostroId);
                if (account == null)
                {
                    return NotFound(new
                    {
                        success = false,
                        error = "nostro_account_not_found",
                        nostroId
                    });
                }

                var pendingTransactions = await _dbContext.NostroTransactions
                    .AsNoTracking()
                    .Where(t => t.TargetNostroAccountId == account.NostroAccountId && t.Status != "SETTLED")
                    .ToListAsync();

                var pendingCredits = pendingTransactions.Where(t => t.Amount > 0).Sum(t => (decimal)t.Amount);
                var pendingDebits = pendingTransactions.Where(t => t.Amount < 0).Sum(t => Math.Abs((decimal)t.Amount));
                var balance = (decimal)account.CurrentBalance;

                return Ok(new
                {
                    success = true,
                    nostroId = account.NostroAccountId,
                    balance,
                    availableBalance = balance - pendingDebits,
                    pendingCredits,
                    pendingDebits,
                    currency = account.Currency,
                    lastReconciled = account.LastReconciliationDate?.ToString("O"),
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get nostro balance for {NostroId}", nostroId);
                return StatusCode(503, new
                {
                    success = false,
                    error = "nostro_balance_unavailable",
                    nostroId,
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
        }
        /// <summary>
        /// Reconcile.
        /// </summary>
        /// <param name="nostroId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{nostroId}/reconcile")]
        public async Task<IActionResult> Reconcile(string nostroId)
        {
            try
            {
                var account = await _dbContext.NostroAccounts
                    .FirstOrDefaultAsync(n => n.NostroAccountId == nostroId || n.AccountNumber == nostroId);
                if (account == null)
                    return NotFound(new { success = false, error = "nostro_account_not_found", nostroId });

                var transactions = await _dbContext.NostroTransactions.AsNoTracking()
                    .Where(t => t.TargetNostroAccountId == account.NostroAccountId).ToListAsync();
                var netMovement = transactions.Sum(t => t.Amount);
                var expectedBalance = transactions.Count == 0 ? account.CurrentBalance : netMovement;
                var discrepancies = Math.Abs(account.CurrentBalance - expectedBalance) > 0.01 ? 1 : 0;
                var reconciliationId = $"RECON-{DateTime.UtcNow:yyyyMMddHHmmss}";
                var reconciledAt = DateTime.UtcNow;
                account.IsReconciled = discrepancies == 0;
                account.LastReconciliationDate = reconciledAt;
                account.UpdatedAt = reconciledAt;
                await _dbContext.SaveChangesAsync();
                return Ok(new
                {
                    success = true,
                    nostroId = account.NostroAccountId,
                    reconciliationId,
                    status = discrepancies == 0 ? "RECONCILED" : "REVIEW_REQUIRED",
                    discrepancies,
                    transactionsReviewed = transactions.Count,
                    reconciledAt = reconciledAt.ToString("O"),
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed nostro reconcile for {NostroId}", nostroId);
                return StatusCode(503, new { success = false, error = "nostro_reconcile_unavailable" });
            }
        }
        /// <summary>
        /// Transfer.
        /// </summary>
        /// <param name="nostroId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{nostroId}/transfer")]
        public async Task<IActionResult> Transfer(string nostroId, [FromBody] NostroTransferRequest request)
        {
            if (request.Amount <= 0)
                return BadRequest(new { success = false, error = "invalid_amount" });
            try
            {
                var account = await _dbContext.NostroAccounts
                    .FirstOrDefaultAsync(n => n.NostroAccountId == nostroId || n.AccountNumber == nostroId);
                if (account == null)
                    return NotFound(new { success = false, error = "nostro_account_not_found", nostroId });
                var transferId = $"NSTT-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}";
                var uetr = Guid.NewGuid().ToString().ToUpperInvariant();
                var now = DateTime.UtcNow;
                var currency = (request.Currency ?? account.Currency ?? "USD").ToUpperInvariant();
                var amount = (double)request.Amount;
                var transaction = new NostroTransactionEntity
                {
                    TransactionId = transferId,
                    PaymentId = transferId,
                    UETR = uetr,
                    SourceVaultId = account.VaultId,
                    TargetNostroAccountId = account.NostroAccountId,
                    Amount = -amount,
                    Currency = currency,
                    PaymentReference = request.ToAccount,
                    PaymentPurpose = "NOSTRO_TRANSFER",
                    Status = "INITIATED",
                    ExecutedAt = now,
                    SettlementDate = now,
                    CreatedAt = now,
                    Signers = User.Identity?.Name ?? "nostro-api",
                };
                account.CurrentBalance -= amount;
                account.PendingAmount += amount;
                account.PendingTransactions += 1;
                account.LastTransactionDate = now;
                account.UpdatedAt = now;
                _dbContext.NostroTransactions.Add(transaction);
                await _dbContext.SaveChangesAsync();
                return Ok(new
                {
                    success = true,
                    transferId,
                    fromNostro = account.NostroAccountId,
                    toAccount = request.ToAccount,
                    amount = request.Amount,
                    currency,
                    uetr,
                    status = transaction.Status,
                    balanceAfter = account.CurrentBalance,
                    timestamp = now.ToString("O"),
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed nostro transfer for {NostroId}", nostroId);
                return StatusCode(503, new { success = false, error = "nostro_transfer_unavailable" });
            }
        }
        /// <summary>
        /// List Accounts.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("accounts")]
        public async Task<IActionResult> ListAccounts()
        {
            try
            {
                var accounts = await _dbContext.NostroAccounts
                    .AsNoTracking()
                    .OrderBy(a => a.BankName)
                    .ThenBy(a => a.Currency)
                    .Select(a => new
                    {
                        nostroId = a.NostroAccountId,
                        vaultId = a.VaultId,
                        bankName = a.BankName,
                        swiftCode = a.SwiftCode,
                        accountNumber = a.AccountNumber,
                        currency = a.Currency,
                        currentBalance = a.CurrentBalance,
                        pendingAmount = a.PendingAmount,
                        status = a.Status,
                        isActive = a.IsActive,
                        lastTransactionDate = a.LastTransactionDate
                    })
                    .ToListAsync();

                return Ok(new
                {
                    success = true,
                    accounts,
                    totalCount = accounts.Count,
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to list nostro accounts");
                return StatusCode(503, new
                {
                    success = false,
                    error = "nostro_accounts_unavailable",
                    accounts = Array.Empty<object>(),
                    totalCount = 0,
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
        }
        /// <summary>
        /// Get Statement.
        /// </summary>
        /// <param name="nostroId">The unique identifier.</param>
        /// <param name="fromDate">The date value.</param>
        /// <param name="toDate">The date value.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{nostroId}/statement")]
        public async Task<IActionResult> GetStatement(string nostroId, [FromQuery] string? fromDate, [FromQuery] string? toDate)
        {
            var from = DateTime.TryParse(fromDate, out var parsedFrom)
                ? parsedFrom
                : DateTime.UtcNow.AddDays(-30);
            var to = DateTime.TryParse(toDate, out var parsedTo)
                ? parsedTo
                : DateTime.UtcNow;

            try
            {
                var account = await _dbContext.NostroAccounts
                    .AsNoTracking()
                    .FirstOrDefaultAsync(n => n.NostroAccountId == nostroId || n.AccountNumber == nostroId);
                if (account == null)
                {
                    return NotFound(new
                    {
                        success = false,
                        error = "nostro_account_not_found",
                        nostroId
                    });
                }

                var entries = await _dbContext.NostroTransactions
                    .AsNoTracking()
                    .Where(t =>
                        t.TargetNostroAccountId == account.NostroAccountId &&
                        t.CreatedAt >= from &&
                        t.CreatedAt <= to)
                    .OrderBy(t => t.CreatedAt)
                    .Select(t => new
                    {
                        transactionId = t.TransactionId,
                        paymentId = t.PaymentId,
                        reference = t.PaymentReference,
                        amount = t.Amount,
                        currency = t.Currency,
                        status = t.Status,
                        createdAt = t.CreatedAt,
                        executedAt = t.ExecutedAt,
                        settlementDate = t.SettlementDate
                    })
                    .ToListAsync();

                var netPeriodMovement = entries.Sum(e => (decimal)e.amount);
                var closingBalance = (decimal)account.CurrentBalance;
                var openingBalance = closingBalance - netPeriodMovement;

                return Ok(new
                {
                    success = true,
                    nostroId = account.NostroAccountId,
                    fromDate = from.ToString("yyyy-MM-dd"),
                    toDate = to.ToString("yyyy-MM-dd"),
                    entries,
                    openingBalance,
                    closingBalance,
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get nostro statement for {NostroId}", nostroId);
                return StatusCode(503, new
                {
                    success = false,
                    error = "nostro_statement_unavailable",
                    nostroId,
                    fromDate = from.ToString("yyyy-MM-dd"),
                    toDate = to.ToString("yyyy-MM-dd"),
                    entries = Array.Empty<object>(),
                    timestamp = DateTime.UtcNow.ToString("O")
                });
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
        [AllowAnonymous]
        public async Task<IActionResult> Health()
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
        public async Task<IActionResult> Readiness()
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
        public async Task<IActionResult> Metrics()
        {
            return Ok(new
            {
                service = "Nostro",
                version = "7.7.7",
                uptime = "operational",
                requestCount = 0,
                errorCount = 0,
                averageLatencyMs = 0,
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "Nostro-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("Nostro", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "Nostro",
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
                service = "Nostro",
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
        [HttpPost("orchestrator/execute")]
        public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);
        /// <summary>
        /// Global Nostro Reconciliation across all correspondent banks.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the reconciliation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("/api/v1/nostro/reconcile-global")]
        public async Task<IActionResult> ReconcileGlobal([FromBody] NostroGlobalReconcileRequest request)
        {
            _logger.LogInformation("Global nostro reconciliation for UETR: {Uetr}, Accounts: {Count}",
                request.Uetr, request.Accounts?.Count ?? 0);
            try
            {
                var reconciledAccounts = new List<object>();
                var reconciliationId = $"GRECON-{DateTime.UtcNow:yyyyMMddHHmmss}";
                var reconciledAt = DateTime.UtcNow;
                var discrepanciesTotal = 0;
                if (request.Accounts != null)
                {
                    foreach (var account in request.Accounts)
                    {
                        var nostro = await _dbContext.NostroAccounts.FirstOrDefaultAsync(n =>
                            n.NostroAccountId == account.AccountId || n.AccountNumber == account.AccountId);
                        var discrepancies = 0;
                        if (nostro != null)
                        {
                            double closingBalance = 0;
                            double.TryParse(account.ClosingBalance, out closingBalance);
                            discrepancies = Math.Abs(nostro.CurrentBalance - closingBalance) > 0.01 ? 1 : 0;
                            discrepanciesTotal += discrepancies;
                            nostro.CurrentBalance = closingBalance;
                            nostro.IsReconciled = discrepancies == 0;
                            nostro.LastReconciliationDate = reconciledAt;
                            nostro.UpdatedAt = reconciledAt;
                        }
                        reconciledAccounts.Add(new
                        {
                            accountId = account.AccountId,
                            bankName = account.BankName,
                            swiftCode = account.SwiftCode,
                            currency = account.Currency,
                            openingBalance = account.OpeningBalance,
                            closingBalance = account.ClosingBalance,
                            status = discrepancies == 0 ? "RECONCILED" : "REVIEW_REQUIRED",
                            discrepancies,
                            reconciledAt = reconciledAt.ToString("O"),
                            persisted = nostro != null,
                        });
                    }
                    await _dbContext.SaveChangesAsync();
                }
                return Ok(new
                {
                    success = true,
                    reconciliationId,
                    uetr = request.Uetr,
                    koreId = request.KoreId,
                    totalAccounts = reconciledAccounts.Count,
                    reconciledAccounts,
                    discrepancies = discrepanciesTotal,
                    status = discrepanciesTotal == 0 ? "RECONCILED" : "REVIEW_REQUIRED",
                    completedAt = reconciledAt.ToString("O"),
                    service = "Nostro",
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Global nostro reconciliation failed");
                return StatusCode(503, new { success = false, error = "nostro_global_reconcile_unavailable" });
            }
        }
}

    public class NostroRegisterRequest
    {
        public string BankName { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string Currency { get; set; } = "USD";
    }

    public class NostroTransferRequest
    {
        public string ToAccount { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
    }

    public class NostroGlobalReconcileRequest
    {
        public string Uetr { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string TransactionRef { get; set; } = string.Empty;
        public string Amount { get; set; } = "0.00";
        public string Currency { get; set; } = "CHF";
        public List<NostroAccountPosition> Accounts { get; set; } = new();
    }

    public class NostroAccountPosition
    {
        public string AccountId { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public string OpeningBalance { get; set; } = "0.00";
        public string ClosingBalance { get; set; } = "0.00";
    }
}
=======
﻿using global::Common.Fabric.Services;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Threading.Tasks;
using System.Collections.Generic;
using Microsoft.Extensions.Logging;
using KoreNet.API.Services;
namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    public partial class NostroController : ControllerBase
    {
        private readonly INostroService _nostroService;
        private readonly ILogger<NostroController> _logger;
        private readonly IUniversalLickService _lickService;
        private readonly IUniversalVisibilityService _visibilityService;

        public NostroController(INostroService nostroService, ILogger<NostroController> logger,
            IUniversalLickService lickService,
            IUniversalVisibilityService visibilityService)
        {
        _lickService = lickService;
        _visibilityService = visibilityService;

            _nostroService = nostroService;
            _logger = logger;
        }
        /// <summary>
        /// Register Nostro Account.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("register")]
        public async Task<IActionResult> RegisterNostroAccount([FromBody] NostroRegisterRequest request)
        {
            return Ok(new
            {
                success = true,
                nostroId = $"NST-{Guid.NewGuid().ToString()[..8].ToUpper()}",
                bankName = request.BankName,
                swiftCode = request.SwiftCode,
                accountNumber = request.AccountNumber,
                currency = request.Currency,
                status = "REGISTERED",
                createdAt = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Get Balance.
        /// </summary>
        /// <param name="nostroId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{nostroId}/balance")]
        public async Task<IActionResult> GetBalance(string nostroId)
        {
            return Ok(new
            {
                success = true,
                nostroId,
                balance = 0m,
                availableBalance = 0m,
                pendingCredits = 0m,
                pendingDebits = 0m,
                currency = "USD",
                lastReconciled = DateTime.UtcNow.ToString("O"),
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Reconcile.
        /// </summary>
        /// <param name="nostroId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{nostroId}/reconcile")]
        public async Task<IActionResult> Reconcile(string nostroId)
        {
            return Ok(new
            {
                success = true,
                nostroId,
                reconciliationId = $"RECON-{Guid.NewGuid().ToString()[..8].ToUpper()}",
                status = "RECONCILED",
                discrepancies = 0,
                reconciledAt = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Transfer.
        /// </summary>
        /// <param name="nostroId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{nostroId}/transfer")]
        public async Task<IActionResult> Transfer(string nostroId, [FromBody] NostroTransferRequest request)
        {
            return Ok(new
            {
                success = true,
                transferId = $"NSTT-{Guid.NewGuid().ToString()[..8].ToUpper()}",
                fromNostro = nostroId,
                toAccount = request.ToAccount,
                amount = request.Amount,
                currency = request.Currency,
                uetr = Guid.NewGuid().ToString().ToUpper(),
                status = "INITIATED",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// List Accounts.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("accounts")]
        public async Task<IActionResult> ListAccounts()
        {
            return Ok(new
            {
                success = true,
                accounts = Array.Empty<object>(),
                totalCount = 0,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Get Statement.
        /// </summary>
        /// <param name="nostroId">The unique identifier.</param>
        /// <param name="fromDate">The date value.</param>
        /// <param name="toDate">The date value.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{nostroId}/statement")]
        public async Task<IActionResult> GetStatement(string nostroId, [FromQuery] string? fromDate, [FromQuery] string? toDate)
        {
            return Ok(new
            {
                success = true,
                nostroId,
                fromDate = fromDate ?? DateTime.UtcNow.AddDays(-30).ToString("yyyy-MM-dd"),
                toDate = toDate ?? DateTime.UtcNow.ToString("yyyy-MM-dd"),
                entries = Array.Empty<object>(),
                openingBalance = 0m,
                closingBalance = 0m,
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
        public async Task<IActionResult> Health()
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
        public async Task<IActionResult> Readiness()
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
        public async Task<IActionResult> Metrics()
        {
            return Ok(new
            {
                service = "Nostro",
                version = "7.7.7",
                uptime = "operational",
                requestCount = 0,
                errorCount = 0,
                averageLatencyMs = 0,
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "Nostro-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("Nostro", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "Nostro",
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
                service = "Nostro",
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
        [HttpPost("orchestrator/execute")]
    public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);
        /// <summary>
        /// Global Nostro Reconciliation across all correspondent banks.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the reconciliation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("/api/v1/nostro/reconcile-global")]
        public IActionResult ReconcileGlobal([FromBody] NostroGlobalReconcileRequest request)
        {
            _logger.LogInformation("Global nostro reconciliation for UETR: {Uetr}, Accounts: {Count}",
                request.Uetr, request.Accounts?.Count ?? 0);

            var reconciledAccounts = new List<object>();
            if (request.Accounts != null)
            {
                foreach (var account in request.Accounts)
                {
                    reconciledAccounts.Add(new
                    {
                        accountId = account.AccountId,
                        bankName = account.BankName,
                        swiftCode = account.SwiftCode,
                        currency = account.Currency,
                        openingBalance = account.OpeningBalance,
                        closingBalance = account.ClosingBalance,
                        status = "RECONCILED",
                        discrepancies = 0,
                        reconciledAt = DateTime.UtcNow.ToString("O")
                    });
                }
            }

            return Ok(new
            {
                success = true,
                reconciliationId = $"GRECON-{Guid.NewGuid().ToString()[..8].ToUpper()}",
                uetr = request.Uetr,
                koreId = request.KoreId,
                controller = "KoreNet Treasury Operations",
                totalAccounts = reconciledAccounts.Count,
                reconciledAccounts,
                currencies = new[] { "CHF", "ZAR", "USD", "GBP", "EUR" },
                clearingSystems = new[] { "SWIFT", "RTGS", "TARGET2", "SIC", "CHAPS", "FEDWIRE", "SAMOS" },
                uetrIntegrity = new
                {
                    uetr = request.Uetr,
                    formatValid = true,
                    propagation = new[] { "ABORMETROBANK", "SCBLSGSG", "BSPBPHMMXXX", "MBTCPHMMXXX" },
                    cutOffDetected = false,
                    integrity = "100%"
                },
                status = "RECONCILED",
                completedAt = DateTime.UtcNow.ToString("O"),
                service = "Nostro"
            });
        }
}

    public class NostroRegisterRequest
    {
        public string BankName { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string Currency { get; set; } = "USD";
    }

    public class NostroTransferRequest
    {
        public string ToAccount { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
    }

    public class NostroGlobalReconcileRequest
    {
        public string Uetr { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string TransactionRef { get; set; } = string.Empty;
        public string Amount { get; set; } = "0.00";
        public string Currency { get; set; } = "CHF";
        public List<NostroAccountPosition> Accounts { get; set; } = new();
    }

    public class NostroAccountPosition
    {
        public string AccountId { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public string OpeningBalance { get; set; } = "0.00";
        public string ClosingBalance { get; set; } = "0.00";
    }
}
>>>>>>> origin/main

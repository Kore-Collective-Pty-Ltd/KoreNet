using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using KoreVault.CreditReconciliation.Models;
using KoreVault.CreditReconciliation.Infrastructure;
using KoreVault.CreditReconciliation.Services;

namespace KoreVault.CreditReconciliation.Controllers;

[ApiController]
[Route("api/[controller]")]
public class EmergencyOverrideController : ControllerBase
{
    private readonly CreditReconciliationDbContext _dbContext;
    private readonly AuditTrailService _auditService;
    private readonly VaultManagementService _vaultService;
    private readonly ILogger<EmergencyOverrideController> _logger;

    public EmergencyOverrideController(
        CreditReconciliationDbContext dbContext,
        AuditTrailService auditService,
        VaultManagementService vaultService,
        ILogger<EmergencyOverrideController> logger)
    {
        _dbContext = dbContext;
        _auditService = auditService;
        _vaultService = vaultService;
        _logger = logger;
    }

    /// <summary>
    /// Manual Credit.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("manual-credit")]
    public async Task<IActionResult> ManualCredit([FromBody] ManualCreditRequest request)
    {
        try
        {
            var transaction = await _dbContext.BlockchainTransactions
                .FirstOrDefaultAsync(t => t.TxHash == request.TxHash);

            if (transaction == null)
            {
                return NotFound(new { error = "Transaction not found" });
            }

            if (transaction.IsCredited)
            {
                return BadRequest(new { error = "Transaction already credited" });
            }

            var vault = await _vaultService.GetOrCreateVaultAsync(
                request.UserId ?? transaction.UserId ?? "MANUAL_OVERRIDE",
                transaction.Currency,
                CancellationToken.None);

            vault.Balance += transaction.Amount;
            vault.LastUpdated = DateTime.UtcNow;
            vault.Version++;

            transaction.IsCredited = true;
            transaction.CreditedAt = DateTime.UtcNow;
            transaction.Status = "MANUAL_CREDIT";
            transaction.UserId = request.UserId ?? transaction.UserId;
            transaction.VaultId = vault.VaultId;

            await _dbContext.SaveChangesAsync();

            await _auditService.LogAuditAsync(
                transaction,
                "MANUAL_CREDIT",
                "SUCCESS",
                $"Manual credit by {request.AdminUserId} - Reason: {request.Reason}");

            _logger.LogWarning("Manual credit executed: {TxHash} - {Amount} {Currency} by admin {AdminId}",
                transaction.TxHash, transaction.Amount, transaction.Currency, request.AdminUserId);

            return Ok(new
            {
                success = true,
                transactionId = transaction.Id,
                amount = transaction.Amount,
                currency = transaction.Currency,
                vaultId = vault.VaultId,
                creditedAt = transaction.CreditedAt
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error executing manual credit for transaction {TxHash}", request.TxHash);
            return StatusCode(500, new { error = "Failed to execute manual credit", details = ex.Message });
        }
    }

    /// <summary>
    /// Retry Failed Credits.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("retry-failed")]
    public async Task<IActionResult> RetryFailedCredits([FromBody] RetryFailedRequest request)
    {
        try
        {
            var failedTransactions = await _dbContext.BlockchainTransactions
                .Where(t => !t.IsCredited &&
                           (t.Status == "CREDIT_FAILED" || t.Status == "PROCESSING_ERROR") &&
                           t.RetryCount < request.MaxRetries)
                .ToListAsync();

            var results = new List<object>();

            foreach (var transaction in failedTransactions)
            {
                transaction.Status = "PENDING_RETRY";
                transaction.ErrorMessage = null;
                results.Add(new
                {
                    txHash = transaction.TxHash,
                    status = "QUEUED_FOR_RETRY"
                });
            }

            await _dbContext.SaveChangesAsync();

            _logger.LogInformation("Queued {Count} failed transactions for retry by admin {AdminId}",
                failedTransactions.Count, request.AdminUserId);

            return Ok(new
            {
                success = true,
                queuedCount = failedTransactions.Count,
                transactions = results
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrying failed credits");
            return StatusCode(500, new { error = "Failed to retry credits", details = ex.Message });
        }
    }

    /// <summary>
    /// Lock Vault.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("lock-vault")]
    public async Task<IActionResult> LockVault([FromBody] LockVaultRequest request)
    {
        try
        {
            var success = await _vaultService.LockVaultAsync(
                request.VaultId,
                $"{request.Reason} - Locked by {request.AdminUserId}",
                CancellationToken.None);

            if (success)
            {
                _logger.LogWarning("Vault {VaultId} locked by admin {AdminId}: {Reason}",
                    request.VaultId, request.AdminUserId, request.Reason);

                return Ok(new { success = true, message = "Vault locked successfully" });
            }

            return NotFound(new { error = "Vault not found" });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error locking vault {VaultId}", request.VaultId);
            return StatusCode(500, new { error = "Failed to lock vault", details = ex.Message });
        }
    }

    /// <summary>
    /// Unlock Vault.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("unlock-vault")]
    public async Task<IActionResult> UnlockVault([FromBody] UnlockVaultRequest request)
    {
        try
        {
            var success = await _vaultService.UnlockVaultAsync(
                request.VaultId,
                CancellationToken.None);

            if (success)
            {
                _logger.LogInformation("Vault {VaultId} unlocked by admin {AdminId}",
                    request.VaultId, request.AdminUserId);

                return Ok(new { success = true, message = "Vault unlocked successfully" });
            }

            return NotFound(new { error = "Vault not found" });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error unlocking vault {VaultId}", request.VaultId);
            return StatusCode(500, new { error = "Failed to unlock vault", details = ex.Message });
        }
    }

    /// <summary>
    /// Get Uncredited Transactions.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("uncredited-transactions")]
    public async Task<IActionResult> GetUncreditedTransactions([FromQuery] int limit = 100)
    {
        try
        {
            var transactions = await _dbContext.BlockchainTransactions
                .Where(t => !t.IsCredited && t.Status == "CONFIRMED")
                .OrderByDescending(t => t.DetectedAt)
                .Take(limit)
                .Select(t => new
                {
                    t.Id,
                    t.TxHash,
                    t.Currency,
                    t.Amount,
                    t.FromAddress,
                    t.ToAddress,
                    t.Confirmations,
                    t.DetectedAt,
                    t.Status
                })
                .ToListAsync();

            return Ok(new
            {
                count = transactions.Count,
                transactions
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching uncredited transactions");
            return StatusCode(500, new { error = "Failed to fetch transactions", details = ex.Message });
        }
    }
}

public record ManualCreditRequest(string TxHash, string? UserId, string AdminUserId, string Reason);
public record RetryFailedRequest(string AdminUserId, int MaxRetries = 3);
public record LockVaultRequest(string VaultId, string AdminUserId, string Reason);
public record UnlockVaultRequest(string VaultId, string AdminUserId);

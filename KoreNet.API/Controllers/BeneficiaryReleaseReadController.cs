using Fabric.Data.Repositories;
using System.Text.Json;
using System.Security.Claims;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.API.Controllers;

// Keep these reads independent of settlement execution and booking dispatch.
[ApiController]
[Authorize(Policy = "TransfersRead")]
[Route("api/treasury/booking")]
public sealed class BeneficiaryReleaseReadController(
    FabricDbContext db, IVaultEntitlementStore grants,
    ILogger<BeneficiaryReleaseReadController> logger) : ControllerBase
{
    public const string Released = "RELEASED_TO_BENEFICIARY_LEDGER";

    [HttpGet("released-to-beneficiary")]
    public Task<IActionResult> ReleasedToBeneficiary(
        [FromQuery] string vaultId, [FromQuery] decimal amount, [FromQuery] string currency,
        [FromQuery] int limit = 100, [FromQuery] Guid? uetr = null, CancellationToken ct = default)
        => Read(vaultId, amount, currency, limit, true, uetr, ct);

    // Also include pre-release, posted and terminal records when tracing an existing instruction.
    [HttpGet("beneficiary-reconciliation")]
    public Task<IActionResult> Reconcile(
        [FromQuery] string vaultId, [FromQuery] decimal amount, [FromQuery] string currency,
        [FromQuery] Guid? uetr = null, CancellationToken ct = default)
        => Read(vaultId, amount, currency, 2, false, uetr, ct);

    private async Task<IActionResult> Read(string vaultId, decimal amount, string currency,
        int limit, bool releasedOnly, Guid? uetr, CancellationToken ct)
    {
        if (string.IsNullOrWhiteSpace(vaultId) || vaultId.Length > 100 || vaultId != vaultId.Trim()
            || amount <= 0 || amount != decimal.Round(amount, 2) || limit is < 1 or > 500
            || currency is not { Length: 3 } || !currency.All(char.IsAsciiLetterUpper)
            || uetr == Guid.Empty)
            return BadRequest(new { error = "INVALID_RECONCILIATION_SCOPE" });

        var tenant = User.FindFirst("tenant")?.Value ?? User.FindFirst("tenantId")?.Value;
        var caller = User.FindFirst(ClaimTypes.NameIdentifier)?.Value ?? User.Identity?.Name;
        if (User.Identity?.IsAuthenticated != true || string.IsNullOrWhiteSpace(tenant)
            || string.IsNullOrWhiteSpace(caller)) return Forbid();

        try
        {
            if (!await grants.IsEntitledAsync(tenant, caller, vaultId, amount, currency, ct))
                return Forbid();

            var query = db.SettlementTransactions.AsNoTracking()
                .Where(t => t.VaultId == vaultId && t.Amount == amount && t.Currency == currency);
            if (releasedOnly)
                query = OutstandingReleases(query);
            if (uetr.HasValue)
            {
                var key = uetr.Value.ToString("D");
                query = query.Where(t => t.Uetr == key);
            }

            var rows = await query.OrderByDescending(t => t.CreatedAt).ThenBy(t => t.Id)
                .Take(limit).Select(t => new { t.PaymentId, t.Uetr, t.Status, t.GlPosted,
                    t.PostedAt, t.Amount, t.Currency, t.AccountNumber, t.SettlementReference })
                .ToListAsync(ct);

            if (IsAmbiguous(releasedOnly, rows.Count))
                return Conflict(new { error = "AMBIGUOUS_SETTLEMENT", correlationId = HttpContext.TraceIdentifier });

            // An amount or a name alone must never link an escrow to a payment.
            object? escrow = null;
            bool? destinationAllowed = null;
            if (!releasedOnly && rows.Count == 1)
            {
                var row = rows[0];
                if (!string.IsNullOrWhiteSpace(row.AccountNumber) && row.AccountNumber.All(char.IsAsciiDigit))
                {
                    destinationAllowed = await grants.IsBeneficiaryAllowedAsync(
                        tenant, vaultId, row.AccountNumber, currency, ct);
                    if (Guid.TryParseExact(row.Uetr, "D", out var reference) && reference != Guid.Empty)
                    {
                        var matches = await db.EscrowSettlements.AsNoTracking()
                            .Where(e => e.Uetr == row.Uetr && e.Currency == currency && e.Amount == amount
                                && e.BeneficiaryAccountNumber == row.AccountNumber)
                            .Select(e => new { e.EscrowId, e.FinalStatus, e.CompletedAt,
                                e.BeneficiaryAccountNumber, e.Uetr })
                            .Take(2).ToListAsync(ct);
                        if (matches.Count > 1)
                            return Conflict(new { error = "AMBIGUOUS_ESCROW", correlationId = HttpContext.TraceIdentifier });
                        if (matches.Count == 1 && matches[0].BeneficiaryAccountNumber == row.AccountNumber
                            && Guid.TryParseExact(matches[0].Uetr, "D", out var linked) && linked == reference)
                        {
                            var match = matches[0];
                            escrow = new { match.EscrowId, match.FinalStatus, match.CompletedAt };
                        }
                    }
                }
            }

            logger.LogInformation("Scoped settlement read {CorrelationId} returned {Count} rows",
                HttpContext.TraceIdentifier, rows.Count);
            return Ok(new
            {
                source = "settlement_transactions", count = rows.Count,
                transactions = rows.Select(t => new { t.PaymentId, t.Uetr, t.Status, t.Amount,
                    t.Currency, t.SettlementReference, t.GlPosted, t.PostedAt }),
                escrow, destinationAllowed, bankCreditVerified = (bool?)null,
                correlationId = HttpContext.TraceIdentifier
            });
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested) { throw; }
        catch (Exception ex)
        {
            logger.LogError("Beneficiary reconciliation unavailable ({ErrorType}, {CorrelationId})",
                ex.GetType().Name, HttpContext.TraceIdentifier);
            return StatusCode(503, new { error = "RECONCILIATION_UNAVAILABLE", correlationId = HttpContext.TraceIdentifier });
        }
    }

    [NonAction]
    public static bool IsAmbiguous(bool releasedOnly, int count) => !releasedOnly && count > 1;

    [NonAction]
    public static IQueryable<SettlementTransactionEntity> OutstandingReleases(
        IQueryable<SettlementTransactionEntity> rows) =>
        rows.Where(t => t.Status == Released && !t.GlPosted && t.PostedAt == null);
}

[ApiController]
[Authorize]
public sealed class PendingSettlementReadController(ILogger<PendingSettlementReadController> logger) : ControllerBase
{
    /// <summary>
    /// Get Pending For Post.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("/v1/settlement/pending_for_post")]
    public async Task<IActionResult> GetPendingForPost([FromServices] ISettlementTransactionRepository repository,
        [FromQuery] int limit = 100, CancellationToken ct = default)
    {
        try
        {
            if (limit is < 1 or > 500) return BadRequest(new { error = "INVALID_LIMIT" });
            var pendingTransactions = await repository.GetPendingForPostAsync(limit, ct);

            var response = pendingTransactions.Select(t => new
            {
                id = t.Id,
                paymentId = t.PaymentId,
                status = t.Status,
                glPosted = t.GlPosted,
                amount = t.Amount,
                currency = t.Currency,
                customerId = t.CustomerId,
                customerName = t.CustomerName,
                bankName = t.BankName,
                bankSwift = t.BankSwift,
                vaultId = t.VaultId,
                settlementReference = t.SettlementReference,
                uetr = t.Uetr,
                accountNumber = t.AccountNumber,
                branchCode = t.BranchCode,
                glAccount = t.GlAccount,
                description = t.Description,
                metadata = t.Metadata != null ? JsonSerializer.Deserialize<object>(t.Metadata) : null,
                createdAt = t.CreatedAt,
                settledAt = t.SettledAt,
                retryCount = t.RetryCount
            }).ToList();

            logger.LogInformation("Retrieved {Count} pending settlements for GL posting", response.Count);
            return Ok(response);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested) { throw; }
        catch (Exception ex)
        {
            logger.LogError(ex, "Error retrieving pending settlements");
            return StatusCode(500, new { error = "Failed to retrieve pending settlements" });
        }
    }
}

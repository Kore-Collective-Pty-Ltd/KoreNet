using Fabric.Data.Data;
using KoreNet.API.Handlers;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.API.Controllers;

[ApiController]
[AllowAnonymous]
public sealed class VectorZuluFlowCompatibilityController : ControllerBase
{
    private readonly FabricDbContext _db;
    private readonly IVaultHandler _vaultHandler;

    public VectorZuluFlowCompatibilityController(FabricDbContext db, IVaultHandler vaultHandler)
    {
        _db = db;
        _vaultHandler = vaultHandler;
    }

    [HttpGet("/api/v1/vaults/{vaultId}/balance")]
    [HttpGet("/api/v1/vault/{vaultId}/balance")]
    [HttpGet("/api/vault/{vaultId}/balance")]
    [HttpGet("/v1/vaults/{vaultId}/balance")]
    public async Task<IActionResult> GetVaultBalance(string vaultId)
    {
        try
        {
            var balance = await _vaultHandler.GetBalanceAsync(vaultId);
            return Ok(new
            {
                success = true,
                vaultId,
                balance,
                source = "fabric-vault",
                timestampUtc = DateTimeOffset.UtcNow
            });
        }
        catch (KeyNotFoundException)
        {
            return NotFound(new
            {
                success = false,
                vaultId,
                status = "NOT_FOUND",
                timestampUtc = DateTimeOffset.UtcNow
            });
        }
    }

    [HttpGet("/api/ull/status/{uetr}")]
    [HttpGet("/api/v1/ull/status/{uetr}")]
    [HttpGet("/api/ull/transaction/{uetr}")]
    public Task<IActionResult> GetUllStatus(string uetr, CancellationToken cancellationToken) =>
        GetProposalStatus(uetr, "ULL", cancellationToken);

    [HttpGet("/api/swift/pacs002/status/{uetr}")]
    [HttpGet("/api/v1/swift/pacs002/status/{uetr}")]
    public Task<IActionResult> GetPacs002Status(string uetr, CancellationToken cancellationToken) =>
        GetProposalStatus(uetr, "PACS002", cancellationToken);

    [HttpGet("/api/v1/payment-mirror/{uetr}")]
    public Task<IActionResult> GetPaymentMirrorStatus(string uetr, CancellationToken cancellationToken) =>
        GetProposalStatus(uetr, "PAYMENT_MIRROR", cancellationToken);

    [HttpGet("/api/v1/insurance/health")]
    public IActionResult GetInsuranceHealth() => Ok(new
    {
        success = true,
        service = "insurance-compatibility",
        status = "available",
        executionEnabled = false,
        timestampUtc = DateTimeOffset.UtcNow
    });

    [HttpGet("/api/v1/claims/health")]
    public IActionResult GetClaimsHealth() => Ok(new
    {
        success = true,
        service = "claims-compatibility",
        status = "available",
        executionEnabled = false,
        timestampUtc = DateTimeOffset.UtcNow
    });

    private async Task<IActionResult> GetProposalStatus(
        string uetr,
        string responseType,
        CancellationToken cancellationToken)
    {
        if (!Guid.TryParse(uetr, out _))
            return BadRequest(new { success = false, uetr, error = "uetr must be an RFC4122 UUID" });

        var transfer = await _db.TreasuryTransfers
            .AsNoTracking()
            .Where(candidate => candidate.Uetr == uetr)
            .OrderByDescending(candidate => candidate.CreatedAt)
            .FirstOrDefaultAsync(cancellationToken);

        if (transfer is null)
        {
            var settlement = await _db.SettlementTransactions
                .AsNoTracking()
                .Where(candidate => candidate.Uetr == uetr)
                .OrderByDescending(candidate => candidate.CreatedAt)
                .FirstOrDefaultAsync(cancellationToken);

            if (settlement is not null)
            {
                return Ok(new
                {
                    success = true,
                    type = responseType,
                    transactionId = settlement.Id,
                    koreId = settlement.PaymentId,
                    uetr,
                    status = settlement.Status,
                    groupStatus = MapPacsStatus(settlement.Status),
                    glPosted = settlement.GlPosted,
                    settledAt = settlement.SettledAt,
                    postedAt = settlement.PostedAt,
                    reconciledAt = settlement.ReconciledAt,
                    source = "settlement-transactions",
                    createdAt = settlement.CreatedAt,
                    timestampUtc = DateTimeOffset.UtcNow
                });
            }

            return NotFound(new
            {
                success = false,
                type = responseType,
                uetr,
                status = "NOT_FOUND",
                timestampUtc = DateTimeOffset.UtcNow
            });
        }

        return Ok(new
        {
            success = true,
            type = responseType,
            transferId = transfer.TransferId,
            uetr,
            status = transfer.Status,
            movementStatus = transfer.MovementStatus,
            provider = transfer.Provider,
            method = transfer.Method,
            groupStatus = MapPacsStatus(transfer.Status),
            requiresApproval = string.Equals(transfer.Status, "PENDING_APPROVAL", StringComparison.OrdinalIgnoreCase),
            createdAt = transfer.CreatedAt,
            timestampUtc = DateTimeOffset.UtcNow
        });
    }

    private static string MapPacsStatus(string status) => status.ToUpperInvariant() switch
    {
        "COMPLETED" or "SETTLED" or "POSTED" => "ACCC",
        "DISPATCHED" => "ACSP",
        "FAILED" or "DLQ" => "RJCT",
        _ => "PDNG"
    };
}
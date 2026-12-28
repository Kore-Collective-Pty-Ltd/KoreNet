using System;
using System.Linq;
using System.Security.Claims;
using System.Threading;
using System.Threading.Tasks;
using Fabric.Data.Data;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Controllers;

[ApiController]
[Authorize(Policy = "TransfersRead")]
[ResponseCache(NoStore = true, Location = ResponseCacheLocation.None)]
[Route("api/payments")]
public sealed class PostSettlementEvidenceReadController(
    FabricDbContext db, IVaultEntitlementStore grants, ILogger<PostSettlementEvidenceReadController> logger)
    : ControllerBase
{
    [HttpGet("{koreId}/history")]
    public Task<IActionResult> GetPaymentHistory(string koreId, CancellationToken ct) =>
        Read(koreId, history: true, ct);

    [HttpGet("{koreId}/evidences")]
    public Task<IActionResult> GetPaymentEvidences(string koreId, CancellationToken ct) =>
        Read(koreId, history: false, ct);

    private async Task<IActionResult> Read(string koreId, bool history, CancellationToken ct)
    {
        if (!Guid.TryParseExact(koreId, "D", out var key) || key == Guid.Empty)
            return BadRequest(new { error = "INVALID_PAYMENT_KEY" });

        var tenant = User.FindFirst("tenant")?.Value ?? User.FindFirst("tenantId")?.Value;
        var caller = User.FindFirst(ClaimTypes.NameIdentifier)?.Value ?? User.Identity?.Name;
        if (User.Identity?.IsAuthenticated != true || string.IsNullOrWhiteSpace(tenant)
            || string.IsNullOrWhiteSpace(caller)) return Forbid();

        try
        {
            // These are separate keys. Never join on an amount, beneficiary name,
            // the settlement row's primary key or an unregistered tracking ID.
            var payments = await db.Payments.AsNoTracking()
                .Where(p => p.KoreId == key || p.Id == key || p.UETR == key)
                .Select(p => new { p.Id, p.KoreId, p.UETR, p.SourceVaultId, p.Amount, p.Currency })
                .Take(2).ToListAsync(ct);
            // Do not expose which lookup keys exist outside the caller's grant.
            if (payments.Count != 1) return Forbid();
            var p = payments[0];
            if (p.Id == Guid.Empty || string.IsNullOrWhiteSpace(p.SourceVaultId)
                || p.Amount <= 0 || string.IsNullOrWhiteSpace(p.Currency)
                || !await grants.IsEntitledAsync(tenant, caller, p.SourceVaultId, p.Amount, p.Currency, ct))
                return Forbid();

            var rows = await db.SettlementTransactions.AsNoTracking()
                .Where(t => t.PaymentId == koreId || t.Uetr == koreId)
                .Select(t => new { t.Id, t.PaymentId, t.Uetr, t.Amount, t.Currency, t.VaultId })
                .Take(2).ToListAsync(ct);
            if (rows.Count != 1) return Conflict(new { error = "SETTLEMENT_LINK_UNVERIFIED" });
            var row = rows[0];
            if (row.Id == Guid.Empty || !Guid.TryParseExact(row.PaymentId, "D", out var externalId)
                || externalId == Guid.Empty || (externalId != p.KoreId && externalId != p.Id)
                || (row.Uetr != null && (!Guid.TryParseExact(row.Uetr, "D", out var uetr)
                    || uetr == Guid.Empty || uetr != p.UETR))
                || row.Amount != p.Amount || row.Currency != p.Currency || row.VaultId != p.SourceVaultId)
                return Conflict(new { error = "SETTLEMENT_LINK_UNVERIFIED" });

            // Match the status endpoint's paymentId. Child tables use the
            // payment primary key, not the settlement row ID.
            var paymentId = row.Id;
            if (history)
            {
                var transitions = await db.PaymentStateTransitions.AsNoTracking()
                    .Where(t => t.PaymentId == p.Id)
                    .OrderByDescending(t => t.At).ThenByDescending(t => t.Id).Take(100)
                    .Select(t => new { t.Id, t.FromState, t.ToState, t.At }).ToListAsync(ct);
                return Ok(new { success = true, paymentId, koreId, transitions, limit = 100 });
            }

            var bankAcks = await db.BankAcks.AsNoTracking().Where(a => a.PaymentId == p.Id)
                .OrderByDescending(a => a.AckAt).ThenByDescending(a => a.Id).Take(100)
                .Select(a => new { a.Id, a.BankRole, a.AckStatus, a.AckAt, a.MessageType }).ToListAsync(ct);
            var settlements = await db.SettlementConfirmations.AsNoTracking().Where(s => s.PaymentId == p.Id)
                .OrderByDescending(s => s.ConfirmedAt).ThenByDescending(s => s.Id).Take(100)
                .Select(s => new { s.Id, s.ClearingSystem, s.Status, s.ConfirmedAt }).ToListAsync(ct);
            var visibilities = await db.PostingVisibilities.AsNoTracking().Where(v => v.PaymentId == p.Id)
                .OrderByDescending(v => v.LastCheckedAt).ThenByDescending(v => v.Id).Take(100)
                .Select(v => new { v.Id, v.IsCustomerVisible, v.AvailableBalanceIndicated, v.LastCheckedAt })
                .ToListAsync(ct);
            return Ok(new { success = true, paymentId, koreId, bankAcks, settlements, visibilities,
                limitPerCollection = 100, bankCredit = "UNVERIFIED" });
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested) { throw; }
        catch (Exception ex)
        {
            logger.LogError("Payment evidence unavailable. Error type {Type}", ex.GetType().Name);
            return StatusCode(503, new { error = "PAYMENT_EVIDENCE_UNAVAILABLE" });
        }
    }
}

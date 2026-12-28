using System;
using System.Linq;
using System.Security.Claims;
using System.Threading;
using System.Threading.Tasks;
using Fabric.Data.Data;
using KoreNet.API.Services;
using KoreNet.API.Messaging;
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
    FabricDbContext db, IVaultEntitlementStore grants, IEventPublisher events,
    ILogger<PostSettlementEvidenceReadController> logger)
    : ControllerBase
{
    private enum View { Access, History, Evidence, Status, Uetr }

    [HttpGet("{koreId}/status")]
    public Task<IActionResult> GetPaymentStatus(string koreId, CancellationToken ct) =>
        Read(koreId, View.Status, ct);

    [HttpGet("search/uetr/{uetr}")]
    public Task<IActionResult> SearchPaymentByUetr(string uetr, CancellationToken ct) =>
        Read(uetr, View.Uetr, ct);

    private static bool TryKey(string value, out Guid key) =>
        (Guid.TryParseExact(value, "D", out key) || Guid.TryParseExact(value, "N", out key)) && key != Guid.Empty;

    [HttpGet("{koreId}/read-access")]
    public Task<IActionResult> CheckReadAccess(string koreId, CancellationToken ct) =>
        Read(koreId, View.Access, ct);

    [HttpGet("{koreId}/history")]
    public Task<IActionResult> GetPaymentHistory(string koreId, CancellationToken ct) =>
        Read(koreId, View.History, ct);

    [HttpGet("{koreId}/evidences")]
    public Task<IActionResult> GetPaymentEvidences(string koreId, CancellationToken ct) =>
        Read(koreId, View.Evidence, ct);

    private async Task<IActionResult> Read(string koreId, View view, CancellationToken ct)
    {
        if (!TryKey(koreId, out var key))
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
            if (p.Id == Guid.Empty || p.KoreId == Guid.Empty || (view == View.Uetr && p.UETR != key)
                || string.IsNullOrWhiteSpace(p.SourceVaultId)
                || p.Amount <= 0 || string.IsNullOrWhiteSpace(p.Currency)
                || !await grants.IsEntitledAsync(tenant, caller, p.SourceVaultId, p.Amount, p.Currency, ct))
                return Forbid();

            // Resolve UETR on the indexed payment table. Look up settlements only
            // by the resolved payment keys. Never pick a winner among duplicates.
            var keys = new[] { p.Id.ToString("D"), p.Id.ToString("N"),
                p.KoreId.ToString("D"), p.KoreId.ToString("N") };
            var rows = await db.SettlementTransactions.AsNoTracking()
                .Where(t => keys.Contains(t.PaymentId))
                .Select(t => new { t.Id, t.PaymentId, t.Uetr, t.Amount, t.Currency, t.VaultId,
                    t.Status, t.GlPosted, t.SettledAt, t.BankName })
                .Take(2).ToListAsync(ct);
            if (rows.Count != 1) return Conflict(new { error = "SETTLEMENT_LINK_UNVERIFIED" });
            var row = rows[0];
            if (row.Id == Guid.Empty || !TryKey(row.PaymentId, out var externalId)
                || (externalId != p.KoreId && externalId != p.Id)
                || (row.Uetr != null && (!TryKey(row.Uetr, out var uetr) || uetr != p.UETR))
                || row.Amount != p.Amount || row.Currency != p.Currency || row.VaultId != p.SourceVaultId)
                return Conflict(new { error = "SETTLEMENT_LINK_UNVERIFIED" });

            // Match the status endpoint's paymentId. Child tables use the
            // payment primary key, not the settlement row ID.
            var paymentId = row.Id;
            if (view == View.Access)
                return Ok(new { success = true, koreId, paymentId, allowed = true });
            // A settlement timestamp and a GL posting record internal activity only.
            var visibilityState = row.GlPosted ? "INTERNAL_GL_POSTED" : "INTERNAL_GL_PENDING";
            if (view == View.Status)
                return Ok(new
                {
                    success = true, found = true, paymentId, koreId, currentState = row.Status,
                    visibilityState, bankCredit = "UNVERIFIED", settled = (bool?)null,
                    internalSettledAt = row.SettledAt, glPosted = row.GlPosted,
                    isFrozen = (bool?)null, rail = (string?)null,
                    amount = row.Amount.ToString("F2", System.Globalization.CultureInfo.InvariantCulture),
                    currency = row.Currency, receiverInstitution = row.BankName, uetr = p.UETR
                });
            if (view == View.Uetr)
                return Ok(new
                {
                    success = true, found = true, paymentId, uetr = koreId,
                    paymentStatus = new
                    {
                        currentState = row.Status, visibilityState, bankCredit = "UNVERIFIED",
                        customerVisible = (bool?)null, fundsAvailable = (bool?)null,
                        settlementStatus = "UNVERIFIED", internalSettledAt = row.SettledAt
                    }
                });
            if (view == View.History)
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
            var correlationId = HttpContext.TraceIdentifier;
            const string severity = "HIGH";
            logger.LogError("Payment read failed {CorrelationId} {Severity} {Type}",
                correlationId, severity, ex.GetType().Name);
            try
            {
                using var timeout = new CancellationTokenSource(TimeSpan.FromSeconds(3));
                await events.PublishAsync("korenet-payment-errors", new
                {
                    EventType = "PaymentReadFailed", correlationId, severity,
                    timestampUtc = DateTimeOffset.UtcNow, operation = view.ToString()
                }, timeout.Token);
            }
            catch (Exception publishError)
            {
                logger.LogError("Payment read error publication failed {CorrelationId} {Type}",
                    correlationId, publishError.GetType().Name);
            }
            return StatusCode(503, new { error = "PAYMENT_EVIDENCE_UNAVAILABLE", correlationId });
        }
    }
}

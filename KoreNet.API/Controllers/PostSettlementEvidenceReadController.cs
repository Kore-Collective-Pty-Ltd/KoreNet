using System;
using System.Linq;
using System.Text.Json;
using System.Text.RegularExpressions;
using System.Security.Claims;
using System.Threading;
using System.Threading.Tasks;
using Fabric.Data.Data;
using KoreNet.API.Services;
using Microsoft.Extensions.DependencyInjection;
using KoreNet.API.Messaging;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Controllers;

[ApiController]
[Authorize(Policy = "TransfersRead")]
[Authorize(AuthenticationSchemes = "Bearer," + KoreNet.API.Authorization.PaymentObserverAuthorization.Scheme)]
[ResponseCache(NoStore = true, Location = ResponseCacheLocation.None)]
[Route("api/payments")]
public sealed class PostSettlementEvidenceReadController(
    FabricDbContext db, IVaultEntitlementStore grants, IEventPublisher events,
    ILogger<PostSettlementEvidenceReadController> logger)
    : ControllerBase
{
    private enum View { Access, History, Evidence, Status, Uetr, Execution }

    // Keep the old GET spelling for rolling upgrades. No alias exists for a write.
    [HttpGet("/api/PaymentExecution/status/{paymentId:guid}")]
    public Task<IActionResult> LegacyExecutionStatus(string paymentId, CancellationToken ct) =>
        Read(paymentId, View.Execution, ct);

    [HttpGet("/api/v1/payment/status")]
    public Task<IActionResult> ExecutionQuery([FromQuery] string paymentId, CancellationToken ct) =>
        ExecutionStatus(paymentId, ct);

    [HttpGet("/api/v1/payment/status/{paymentId}")]
    public async Task<IActionResult> ExecutionStatus(string paymentId, CancellationToken ct)
    {
        if (string.IsNullOrWhiteSpace(paymentId)) return BadRequest(new { error = "INVALID_PAYMENT_KEY" });
        if (Guid.TryParse(paymentId, out _)) return await Read(paymentId, View.Execution, ct);

        // Non-UUID transfer IDs retain their original handler and TransfersRead policy.
        // Only those lookups need the transfer handler's execution dependencies.
        var handler = HttpContext.RequestServices.GetRequiredService<KoreNet.API.Handlers.ITransferHandler>();
        var status = await handler.GetTransferStatusAsync(paymentId);
        if (!string.Equals(status.TransferId, paymentId, StringComparison.Ordinal))
            return Conflict(new { error = "TRANSFER_ID_MISMATCH" });
        return Ok(new
        {
            success = true, paymentId, status = status.Status, error = status.Error,
            createdAt = status.CreatedAt, completedAt = status.CompletedAt,
            service = "PaymentExecution", timestamp = DateTime.UtcNow
        });
    }

    [HttpGet("{koreId}/status")]
    [HttpGet("/api/v1/payment/observer/{koreId}/status")]
    public Task<IActionResult> GetPaymentStatus(string koreId, CancellationToken ct) =>
        Read(koreId, View.Status, ct);

    [HttpGet("search/uetr/{uetr}")]
    [HttpGet("/api/v1/payment/observer/search/uetr/{uetr}")]
    public Task<IActionResult> SearchPaymentByUetr(string uetr, CancellationToken ct) =>
        Read(uetr, View.Uetr, ct);

    private static bool TryKey(string value, out Guid key) =>
        (Guid.TryParseExact(value, "D", out key) || Guid.TryParseExact(value, "N", out key)) && key != Guid.Empty;

    // PaymentOpsController records the canonical atomic result's OperationId as
    // atomicSettlementId. Require the writer's KoreId binding in addition to the
    // payment, vault, amount and currency checks below. Never parse free text.
    private static string? ReadOperation(string? metadata, Guid koreId)
    {
        if (string.IsNullOrWhiteSpace(metadata) || metadata.Length > 16384) return null;
        try
        {
            using var doc = JsonDocument.Parse(metadata, new JsonDocumentOptions { MaxDepth = 16 });
            var root = doc.RootElement;
            if (root.ValueKind != JsonValueKind.Object ||
                !root.TryGetProperty("koreId", out var owner) || owner.ValueKind != JsonValueKind.String ||
                !TryKey(owner.GetString()!, out var bound) || bound != koreId ||
                !root.TryGetProperty("atomicSettlementId", out var id) || id.ValueKind != JsonValueKind.String)
                return null;
            var value = id.GetString()!;
            if (!Regex.IsMatch(value, @"\AASTL-[0-9]{17,18}-[0-9a-f]{8}\z")) return null;
            var names = new System.Collections.Generic.HashSet<string>(StringComparer.OrdinalIgnoreCase);
            foreach (var field in root.EnumerateObject())
            {
                if (!names.Add(field.Name)) return null;
                var name = field.Name.Replace("_", "").ToLowerInvariant();
                if ((name is "operationid" or "operationsid" or "canonicaloperationid") &&
                    (field.Value.ValueKind != JsonValueKind.String || field.Value.GetString() != value))
                    return null;
                if ((name is "runid" or "trackingid" or "correlationid") &&
                    field.Value.ValueKind == JsonValueKind.String && field.Value.GetString() == value)
                    return null;
            }
            return value;
        }
        catch (JsonException) { return null; }
    }

    [HttpGet("{koreId}/read-access")]
    [HttpGet("/api/v1/payment/observer/{koreId}/read-access")]
    public Task<IActionResult> CheckReadAccess(string koreId, CancellationToken ct) =>
        Read(koreId, View.Access, ct);

    [HttpGet("{koreId}/history")]
    [HttpGet("/api/v1/payment/observer/{koreId}/history")]
    public Task<IActionResult> GetPaymentHistory(string koreId, CancellationToken ct) =>
        Read(koreId, View.History, ct);

    [HttpGet("{koreId}/evidences")]
    [HttpGet("/api/v1/payment/observer/{koreId}/evidences")]
    public Task<IActionResult> GetPaymentEvidences(string koreId, CancellationToken ct) =>
        Read(koreId, View.Evidence, ct);

    private static readonly string[] RecoveryTerminalStates =
    {
        "SETTLED", "SETTLED_CONFIRMED", "FINAL_SETTLED", "FAILED", "REVERSED",
        "CANCELLED", "CANCELED", "REJECTED", "RETURNED", "REFUNDED", "COMPLETED", "SUPERSEDED"
    };

    // An observer's delegated read scope must never expose the legacy unscoped
    // recovery controller. Reuse the same registered-payment, vault entitlement
    // and unique-ledger-link checks as the status/evidence GETs.
    [HttpGet("/api/v1/payment/observer/recovery/pending")]
    public async Task<IActionResult> GetRecoveryPending(
        [FromQuery] int olderThanMinutes = 30, [FromQuery] int limit = 100,
        [FromQuery] string? status = null, CancellationToken ct = default)
    {
        if (olderThanMinutes < 1 || olderThanMinutes > 10080 ||
            limit < 1 || limit > 200 || status?.Length > 50)
            return BadRequest(new { error = "INVALID_RECOVERY_FILTER" });
        var tenant = User.FindFirst("tenant")?.Value ?? User.FindFirst("tenantId")?.Value;
        var caller = User.FindFirst(ClaimTypes.NameIdentifier)?.Value ?? User.Identity?.Name;
        if (User.Identity?.IsAuthenticated != true || string.IsNullOrWhiteSpace(tenant)
            || string.IsNullOrWhiteSpace(caller)) return Forbid();

        var now = DateTime.UtcNow;
        var cutoff = now.AddMinutes(-olderThanMinutes);
        try
        {
            var query = db.SettlementTransactions.AsNoTracking()
                .Where(t => t.CreatedAt < cutoff && !RecoveryTerminalStates.Contains(t.Status.ToUpper()));
            if (!string.IsNullOrWhiteSpace(status)) query = query.Where(t => t.Status == status);
            // Bounded discovery only; never imply that inaccessible/legacy rows
            // were included or that the result is a complete estate inventory.
            var candidates = await query.OrderByDescending(t => t.Amount)
                .ThenByDescending(t => t.CreatedAt).ThenBy(t => t.Id).Take(200)
                .Select(t => new { t.Id, t.PaymentId, t.CreatedAt }).ToListAsync(ct);
            var rows = new System.Collections.Generic.List<object>();
            var seen = new System.Collections.Generic.HashSet<Guid>();
            foreach (var candidate in candidates)
            {
                ct.ThrowIfCancellationRequested();
                if (rows.Count >= limit) break;
                if (!TryKey(candidate.PaymentId, out var key) || !seen.Add(key)) continue;
                var read = await Read(key.ToString("D"), View.Status, ct);
                // Do not hide an entitlement or database outage behind an empty list.
                if (read is ObjectResult failure && failure.StatusCode >= 500) return failure;
                if (read is not OkObjectResult ok) continue;
                var item = JsonSerializer.SerializeToElement(ok.Value, new JsonSerializerOptions(JsonSerializerDefaults.Web));
                var currentState = item.GetProperty("currentState").GetString();
                if (item.GetProperty("paymentId").GetGuid() != candidate.Id ||
                    string.IsNullOrWhiteSpace(currentState) ||
                    RecoveryTerminalStates.Contains(currentState.ToUpperInvariant()) ||
                    (!string.IsNullOrWhiteSpace(status) && !string.Equals(currentState, status, StringComparison.OrdinalIgnoreCase)))
                    continue;
                rows.Add(new {
                    id = candidate.Id, paymentId = key.ToString("D"),
                    uetr = item.GetProperty("uetr"), status = currentState,
                    amount = item.GetProperty("exactAmount"), currency = item.GetProperty("currency"),
                    glPosted = item.GetProperty("glPosted"), createdAt = candidate.CreatedAt,
                    stuckMinutes = (int)(now - candidate.CreatedAt).TotalMinutes,
                    bankCredit = "UNVERIFIED", canRetry = false
                });
            }
            return Ok(new {
                success = true, source = "FABRIC_AZURE_SQL_SCOPED",
                coverage = "BOUNDED_REGISTERED_SCOPE", stuckPayments = rows,
                returnedCount = rows.Count, limit, olderThanMinutes,
                statusFilter = status, retrievedAt = now
            });
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested) { throw; }
        catch (Exception ex)
        {
            logger.LogError("Recovery observation failed {CorrelationId} {Type}",
                HttpContext.TraceIdentifier, ex.GetType().Name);
            return StatusCode(503, new { error = "PAYMENT_RECOVERY_READ_UNAVAILABLE", correlationId = HttpContext.TraceIdentifier });
        }
    }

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
                .Select(p => new { p.Id, p.KoreId, p.UETR, p.SourceVaultId, p.Amount, p.Currency,
                    p.Rail, p.ReceiverInstitution, p.CurrentState, p.CreatedAt })
                .Take(2).ToListAsync(ct);
            // A UETR search must answer "no record" for a reference that is
            // registered nowhere (e.g. connector-originated lineage that never
            // entered the payment register) — that reveals nothing about which
            // keys exist. Other lookups keep hiding existence behind Forbid.
            if (view == View.Uetr && payments.Count == 0)
                return Ok(new
                {
                    success = true, found = false, uetr = koreId,
                    message = "No payment record found for the given UETR"
                });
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
                    t.Metadata, t.Status, t.GlPosted, t.SettledAt })
                .Take(2).ToListAsync(ct);
            if (rows.Count != 1) return Conflict(new { error = "SETTLEMENT_LINK_UNVERIFIED" });
            var row = rows[0];
            if (row.Id == Guid.Empty || !TryKey(row.PaymentId, out var externalId)
                || (externalId != p.KoreId && externalId != p.Id)
                || row.Amount != p.Amount || row.Currency != p.Currency || row.VaultId != p.SourceVaultId)
                return Conflict(new { error = "SETTLEMENT_LINK_UNVERIFIED" });

            // UETR is a distinct external reference. Do not manufacture one from a
            // payment, tracking or settlement ID, or let an invalid value mask a mismatch.
            Guid? uetr = p.UETR;
            if (!string.IsNullOrWhiteSpace(row.Uetr))
            {
                if (!TryKey(row.Uetr.Trim(), out var recorded) || (uetr.HasValue && recorded != uetr))
                    return Conflict(new { error = "UETR_CONFLICT" });
                uetr = recorded;
            }
            if (uetr is Guid reference && (reference == Guid.Empty || reference == p.Id ||
                reference == p.KoreId || reference == row.Id ||
                await db.Payments.AsNoTracking().AnyAsync(other => other.Id != p.Id && other.UETR == reference, ct)))
                return Conflict(new { error = "UETR_CONFLICT" });

            // A generic settlement bank may be the sender. Use only the explicit receiver.
            var receiver = p.ReceiverInstitution?.Trim();
            string? receiverInstitution = receiver?.ToUpperInvariant() switch
            {
                null or "" or "NONE" or "NULL" or "UNKNOWN" or "N/A" => null,
                _ => receiver
            };
            var receiverInstitutionSource = receiverInstitution == null ? "UNRECORDED" : "PAYMENT_RECEIVER";
            var uetrSource = p.UETR.HasValue ? "PAYMENT" : uetr.HasValue ? "LINKED_SETTLEMENT" : "UNRECORDED";

            // Match the status endpoint's paymentId. Child tables use the
            // payment primary key, not the settlement row ID.
            var paymentId = row.Id;
            if (view == View.Access)
                return Ok(new { success = true, koreId, paymentId, allowed = true });
            var operationId = ReadOperation(row.Metadata, p.KoreId);
            var operationIdSource = operationId == null ? "UNVERIFIED" : "LINKED_ATOMIC_SETTLEMENT";
            // The register defaults Rail to SWIFT. Only an explicit non-SWIFT rail
            // can select the internal reference in the display slot.
            var rail = p.Rail?.Trim().ToUpperInvariant() switch
            {
                "INTERNAL" or "BOOK_TRANSFER" or "DLT" or "USETTL" or "UNIVERSAL_SETTLEMENT"
                    or "UNIFIED_SETTLEMENT" or "FEDNOW" or "ACH" or "SEPA" or "SAMOS"
                    or "PAYSHAP" or "FEDWIRE" => p.Rail.Trim().ToUpperInvariant(),
                _ => null
            };
            var fallback = !uetr.HasValue && rail != null && operationId != null;
            var displayReference = new
            {
                label = fallback ? "Operations ID" : "UETR",
                value = fallback ? operationId : uetr?.ToString("D")
            };

            // A settlement timestamp and a GL posting record internal activity only.
            var visibilityState = row.GlPosted ? "INTERNAL_GL_POSTED" : "INTERNAL_GL_PENDING";
            if (view == View.Execution)
                return Ok(new
                {
                    success = true, paymentId = koreId, settlementRowId = row.Id,
                    status = p.CurrentState, statusSource = "PAYMENT_REGISTER", createdAt = p.CreatedAt,
                    ledgerStatus = row.Status, glPosted = row.GlPosted, visibilityState,
                    executionStatus = "UNVERIFIED", bankCredit = "UNVERIFIED",
                    receiverInstitution, receiverInstitutionSource, uetr, uetrSource,
                    operationId, operationIdSource, rail, displayReference,
                    service = "PaymentExecution", timestamp = DateTime.UtcNow
                });
            if (view == View.Status)
                return Ok(new
                {
                    success = true, found = true, paymentId, koreId, currentState = row.Status,
                    visibilityState, bankCredit = "UNVERIFIED", settled = (bool?)null,
                    internalSettledAt = row.SettledAt, glPosted = row.GlPosted,
                    isFrozen = (bool?)null, rail, operationId, operationIdSource, displayReference,
                    amount = row.Amount.ToString("F2", System.Globalization.CultureInfo.InvariantCulture),
                    exactAmount = row.Amount.ToString("G", System.Globalization.CultureInfo.InvariantCulture),
                    currency = row.Currency, receiverInstitution, receiverInstitutionSource, uetr, uetrSource
                });
            if (view == View.Uetr)
                return Ok(new
                {
                    success = true, found = true, paymentId, uetr = koreId, uetrSource, receiverInstitution, receiverInstitutionSource,
                    operationId, operationIdSource, rail, displayReference,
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
                return Ok(new { success = true, paymentId, koreId, operationId, operationIdSource, transitions, limit = 100 });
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
            return Ok(new { success = true, paymentId, koreId, operationId, operationIdSource, bankAcks, settlements, visibilities,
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

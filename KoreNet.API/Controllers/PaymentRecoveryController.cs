using System;
using System.Collections.Generic;
using System.Data.Common;
using System.Net.Http;
using System.Net.Http.Json;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using global::Common.Fabric.Audit;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/payment-recovery")]
    [Authorize]
    public class PaymentRecoveryController : ControllerBase
    {
        private static readonly string RailsSwiftEndpoint =
            Environment.GetEnvironmentVariable("RAILS_SWIFT_ENDPOINT")
            ?? "http://korenet-akskoreneet-rails.korenet.svc.cluster.local/api/v1/rails/swift";

        private static readonly HashSet<string> TerminalStatuses = new(StringComparer.OrdinalIgnoreCase)
        {
            "SETTLED", "Settled", "SETTLED_CONFIRMED", "FINAL_SETTLED",
            "FAILED", "Failed", "REVERSED", "Reversed",
            "CANCELLED", "Cancelled", "REJECTED", "Rejected",
            "RETURNED", "Returned", "REFUNDED", "Refunded",
            "COMPLETED", "Completed"
        };

        private readonly ILogger<PaymentRecoveryController> _logger;
        private readonly FabricDbContext _dbContext;
        private readonly IHttpClientFactory _httpClientFactory;
        private readonly IAuditTrail _auditTrail;

        public PaymentRecoveryController(
            ILogger<PaymentRecoveryController> logger,
            FabricDbContext dbContext,
            IHttpClientFactory httpClientFactory,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _dbContext = dbContext;
            _httpClientFactory = httpClientFactory;
            _auditTrail = auditTrail;
        }
        /// <summary>
        /// Returns payments stuck in a non-terminal state for longer than the specified threshold.
        /// Use this to identify candidates for SWIFT re-dispatch.
        /// </summary>
        [HttpGet("stuck-payments")]
        public async Task<IActionResult> GetStuckPayments(
            [FromQuery] int olderThanMinutes = 30,
            [FromQuery] int limit = 100,
            [FromQuery] string? status = null,
            CancellationToken ct = default)
        {
            var cutoff = DateTime.UtcNow.AddMinutes(-olderThanMinutes);

            // Non-terminal statuses: anything not in these final states
            var terminalStatuses = new[] {
                "Settled", "SETTLED", "SETTLED_CONFIRMED", "FINAL_SETTLED",
                "Failed", "FAILED", "Reversed", "REVERSED",
                "Cancelled", "CANCELLED", "Rejected", "REJECTED",
                "Returned", "RETURNED", "Refunded", "REFUNDED",
                "Completed", "COMPLETED"
            };

            var query = _dbContext.SettlementTransactions
                .Where(t => t.CreatedAt < cutoff && !terminalStatuses.Contains(t.Status));

            if (!string.IsNullOrEmpty(status))
                query = query.Where(t => t.Status == status);

            var stuck = await query
                .OrderByDescending(t => t.Amount)
                .Take(limit)
                .Select(t => new
                {
                    t.Id,
                    t.PaymentId,
                    t.Uetr,
                    t.Status,
                    t.Amount,
                    t.Currency,
                    t.BankSwift,
                    t.RetryCount,
                    t.LastError,
                    t.CreatedAt,
                    stuckMinutes = (int)(DateTime.UtcNow - t.CreatedAt).TotalMinutes
                })
                .ToListAsync(ct);

            return Ok(new
            {
                stuckPayments = stuck,
                total = stuck.Count,
                olderThanMinutes,
                statusFilter = status,
                retrievedAt = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Re-dispatches a payment via the SWIFT rail.
        /// Provide UETR (or koreId / paymentId) plus the SWIFT routing fields.
        /// The rails service at korenet-akskoreneet-rails will process the MT103.
        /// </summary>
        [HttpPost("retry-swift-dispatch")]
        public async Task<IActionResult> RetrySwiftDispatch(
            [FromBody] RetrySwiftDispatchRequest request,
            CancellationToken ct = default)
        {
            if (string.IsNullOrWhiteSpace(request.SenderBic))
                return BadRequest(new { error = "senderBic is required" });
            if (string.IsNullOrWhiteSpace(request.ReceiverBic))
                return BadRequest(new { error = "receiverBic is required" });
            if (request.Amount <= 0)
                return BadRequest(new { error = "amount must be greater than zero" });
            if (string.IsNullOrWhiteSpace(request.Currency))
                return BadRequest(new { error = "currency is required" });

            var uetr = request.Uetr ?? request.KoreId ?? request.PaymentId
                ?? throw new InvalidOperationException("One of uetr, koreId, or paymentId is required.");

            // Duplicate-dispatch guard: a second live instruction for the same
            // payment intent is how duplicate settlement legs happen (see the
            // Modhumoti USD 100M case — two SETTLED legs for one intent).
            // Refuse unless the operator explicitly forces a retry.
            if (!request.ForceRetry)
            {
                var existing = await _dbContext.SettlementTransactions
                    .Where(t => t.Uetr == uetr
                        || t.PaymentId == uetr
                        || (request.KoreId != null && t.PaymentId == request.KoreId)
                        || (request.PaymentId != null && t.PaymentId == request.PaymentId))
                    .Where(t => !TerminalStatuses.Contains(t.Status))
                    .OrderByDescending(t => t.CreatedAt)
                    .FirstOrDefaultAsync(ct);

                if (existing != null)
                {
                    _logger.LogWarning(
                        "[PAYMENT-RECOVERY] Duplicate dispatch refused for uetr={Uetr}: " +
                        "existing record {SettlementId} status={Status} created={CreatedAt}",
                        uetr, existing.Id, existing.Status, existing.CreatedAt);

                    await _auditTrail.LogAsync("PaymentRecovery.DuplicateDispatchRefused", new
                    {
                        uetr,
                        existingSettlementId = existing.Id,
                        existingStatus = existing.Status,
                        amount = request.Amount,
                        currency = request.Currency
                    });

                    return Conflict(new
                    {
                        error = "DUPLICATE_DISPATCH_RISK",
                        uetr,
                        existingSettlementId = existing.Id,
                        existingStatus = existing.Status,
                        existingCreatedAt = existing.CreatedAt,
                        message = "A non-terminal settlement record already exists for this payment intent. " +
                                  "Re-dispatch requires forceRetry=true after confirming the prior instruction is dead."
                    });
                }
            }
            else
            {
                _logger.LogWarning(
                    "[PAYMENT-RECOVERY] Force retry override used for uetr={Uetr}", uetr);
                await _auditTrail.LogAsync("PaymentRecovery.ForceRetryDispatch", new
                {
                    uetr,
                    amount = request.Amount,
                    currency = request.Currency
                });
            }

            _logger.LogInformation(
                "[PAYMENT-RECOVERY] SWIFT re-dispatch requested: uetr={Uetr} amount={Amount} {Currency} sender={Sender} receiver={Receiver}",
                uetr, request.Amount, request.Currency, request.SenderBic, request.ReceiverBic);

            // Build the SwiftPaymentRequest matching Rails.Module's record definition:
            // SwiftPaymentRequest(SourceBankBic, DestinationBankBic, SourceAccountId,
            //   DestinationAccountId, Amount, Currency, Reference, MessageType,
            //   IntermediaryBic, LickSignature)
            var railsPayload = new
            {
                SourceBankBic = request.SenderBic,
                DestinationBankBic = request.ReceiverBic,
                SourceAccountId = request.SourceAccount ?? uetr,
                DestinationAccountId = request.DestinationAccount ?? request.ReceiverBic,
                Amount = request.Amount,
                Currency = request.Currency,
                Reference = request.Reference ?? $"RECOVERY-{uetr}",
                MessageType = request.MessageType ?? "MT103",
                IntermediaryBic = request.IntermediaryBic,
                LickSignature = request.LickSignature ?? $"RECOVERY_DISPATCH_{DateTimeOffset.UtcNow.ToUnixTimeSeconds()}"
            };

            HttpResponseMessage railsResponse;
            try
            {
                var client = _httpClientFactory.CreateClient("rails");
                using var railsRequest = new HttpRequestMessage(HttpMethod.Post, RailsSwiftEndpoint)
                {
                    Content = JsonContent.Create(railsPayload)
                };
                // The rails service requires the same JWT contract as this
                // API — forward the caller's bearer so the internal hop is
                // authenticated rather than relying on an unauthenticated
                // service-to-service call.
                var authHeader = Request.Headers.Authorization.ToString();
                if (!string.IsNullOrWhiteSpace(authHeader))
                {
                    railsRequest.Headers.TryAddWithoutValidation("Authorization", authHeader);
                }
                railsResponse = await client.SendAsync(railsRequest, ct);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[PAYMENT-RECOVERY] Failed to reach rails service for uetr={Uetr}", uetr);

                await UpdatePaymentRecordAsync(uetr, "RAIL_DISPATCH_RETRY_FAILED", ex.Message, ct);
                await _auditTrail.LogAsync("PaymentRecovery.SwiftDispatchFailed", new
                {
                    uetr,
                    amount = request.Amount,
                    currency = request.Currency,
                    error = ex.Message,
                    railsEndpoint = RailsSwiftEndpoint
                });

                return StatusCode(502, new
                {
                    error = "Rails service unreachable",
                    uetr,
                    railsEndpoint = RailsSwiftEndpoint,
                    message = ex.Message
                });
            }

            var responseBody = await railsResponse.Content.ReadAsStringAsync(ct);

            if (!railsResponse.IsSuccessStatusCode)
            {
                _logger.LogWarning(
                    "[PAYMENT-RECOVERY] Rails returned {Status} for uetr={Uetr}: {Body}",
                    (int)railsResponse.StatusCode, uetr, responseBody);

                await UpdatePaymentRecordAsync(uetr, "RAIL_DISPATCH_RETRY_REJECTED", responseBody, ct);
                await _auditTrail.LogAsync("PaymentRecovery.SwiftDispatchRejected", new
                {
                    uetr,
                    httpStatus = (int)railsResponse.StatusCode,
                    responseBody,
                    amount = request.Amount,
                    currency = request.Currency
                });

                return StatusCode((int)railsResponse.StatusCode, new
                {
                    error = "Rails service rejected the dispatch",
                    uetr,
                    httpStatus = (int)railsResponse.StatusCode,
                    railsResponse = responseBody
                });
            }

            _logger.LogInformation("[PAYMENT-RECOVERY] SWIFT re-dispatch succeeded for uetr={Uetr}", uetr);

            await UpdatePaymentRecordAsync(uetr, "RAIL_DISPATCH_RETRY_ACCEPTED", null, ct);
            await _auditTrail.LogAsync("PaymentRecovery.SwiftDispatchAccepted", new
            {
                uetr,
                amount = request.Amount,
                currency = request.Currency,
                senderBic = request.SenderBic,
                receiverBic = request.ReceiverBic,
                railsHttpStatus = (int)railsResponse.StatusCode
            });

            return Ok(new
            {
                success = true,
                uetr,
                status = "RAIL_DISPATCH_RETRY_ACCEPTED",
                railsHttpStatus = (int)railsResponse.StatusCode,
                railsResponse = JsonDocument.Parse(responseBody).RootElement,
                retriedAt = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Returns a raw count breakdown of all statuses in settlement_transactions.
        /// Used to diagnose what payment states actually exist in the DB.
        /// </summary>
        [HttpGet("db-status-audit")]
        public async Task<IActionResult> DbStatusAudit(CancellationToken ct = default)
        {
            var conn = _dbContext.Database.GetDbConnection();
            await conn.OpenAsync(ct);
            try
            {
                using var cmd = conn.CreateCommand();
                cmd.CommandText = @"
SELECT status, COUNT(*) as cnt, SUM(amount) as total_amount, MAX(amount) as max_amount
FROM settlement_transactions
GROUP BY status
ORDER BY cnt DESC";
                using var reader = await cmd.ExecuteReaderAsync(ct);
                var rows = new List<object>();
                while (await reader.ReadAsync(ct))
                {
                    rows.Add(new
                    {
                        status = reader.GetString(0),
                        count = reader.GetInt64(1),
                        totalAmount = reader.GetDecimal(2),
                        maxAmount = reader.GetDecimal(3)
                    });
                }
                return Ok(new { statuses = rows, auditedAt = DateTime.UtcNow });
            }
            finally
            {
                await conn.CloseAsync();
            }
        }
        /// <summary>
        /// Returns the top payments by amount with any non-terminal status.
        /// Uses raw SQL to bypass EF Core translation issues.
        /// </summary>
        [HttpGet("top-payments-raw")]
        public async Task<IActionResult> TopPaymentsRaw(
            [FromQuery] int limit = 20,
            CancellationToken ct = default)
        {
            var conn = _dbContext.Database.GetDbConnection();
            await conn.OpenAsync(ct);
            try
            {
                var isSqlServer = _dbContext.Database.ProviderName?.Contains("SqlServer") == true;
                using var cmd = conn.CreateCommand();
                cmd.CommandText = isSqlServer
                    ? $@"
SELECT TOP {limit} id, payment_id, uetr, status, amount, currency, bank_swift, retry_count, last_error, created_at
FROM [fabric].[settlement_transactions]
WHERE status NOT IN ('Settled','SETTLED','SETTLED_CONFIRMED','FINAL_SETTLED',
    'Failed','FAILED','Reversed','REVERSED','Cancelled','CANCELLED',
    'Rejected','REJECTED','Returned','RETURNED','Refunded','REFUNDED',
    'Completed','COMPLETED')
ORDER BY amount DESC"
                    : $@"
SELECT id, payment_id, uetr, status, amount, currency, bank_swift, retry_count, last_error, created_at
FROM settlement_transactions
WHERE status NOT IN ('Settled','SETTLED','SETTLED_CONFIRMED','FINAL_SETTLED',
    'Failed','FAILED','Reversed','REVERSED','Cancelled','CANCELLED',
    'Rejected','REJECTED','Returned','RETURNED','Refunded','REFUNDED',
    'Completed','COMPLETED')
ORDER BY amount DESC
LIMIT {limit}";
                using var reader = await cmd.ExecuteReaderAsync(ct);
                var rows = new List<object>();
                while (await reader.ReadAsync(ct))
                {
                    rows.Add(new
                    {
                        id = reader.IsDBNull(0) ? null : reader.GetGuid(0).ToString(),
                        paymentId = reader.IsDBNull(1) ? null : reader.GetString(1),
                        uetr = reader.IsDBNull(2) ? null : reader.GetString(2),
                        status = reader.IsDBNull(3) ? null : reader.GetString(3),
                        amount = reader.IsDBNull(4) ? 0m : reader.GetDecimal(4),
                        currency = reader.IsDBNull(5) ? null : reader.GetString(5),
                        bankSwift = reader.IsDBNull(6) ? null : reader.GetString(6),
                        retryCount = reader.IsDBNull(7) ? 0 : reader.GetInt32(7),
                        lastError = reader.IsDBNull(8) ? null : reader.GetString(8),
                        createdAt = reader.IsDBNull(9) ? DateTime.MinValue : reader.GetDateTime(9)
                    });
                }
                return Ok(new { payments = rows, total = rows.Count, retrievedAt = DateTime.UtcNow });
            }
            finally
            {
                await conn.CloseAsync();
            }
        }

        private async Task UpdatePaymentRecordAsync(
            string uetr, string newStatus, string? lastError, CancellationToken ct)
        {
            try
            {
                var record = await _dbContext.SettlementTransactions
                    .FirstOrDefaultAsync(t => t.Uetr == uetr, ct);

                if (record != null)
                {
                    record.Status = newStatus;
                    record.RetryCount++;
                    if (lastError != null)
                        record.LastError = lastError.Length > 1000 ? lastError[..1000] : lastError;
                    await _dbContext.SaveChangesAsync(ct);
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "[PAYMENT-RECOVERY] Could not update payment record for uetr={Uetr}", uetr);
            }
        }
    }

    public class RetrySwiftDispatchRequest
    {
        public string? Uetr { get; set; }
        public string? KoreId { get; set; }
        public string? PaymentId { get; set; }
        public string SenderBic { get; set; } = string.Empty;
        public string ReceiverBic { get; set; } = string.Empty;
        public string? SourceAccount { get; set; }
        public string? DestinationAccount { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string? Reference { get; set; }
        public string? MessageType { get; set; }
        public string? IntermediaryBic { get; set; }
        public string? LickSignature { get; set; }
        /// <summary>Explicit operator override allowing re-dispatch while a
        /// non-terminal settlement record exists. Audited when used.</summary>
        public bool ForceRetry { get; set; }
    }
}

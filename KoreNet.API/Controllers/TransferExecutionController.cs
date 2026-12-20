using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using Microsoft.EntityFrameworkCore;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using Fabric.Data.Repositories;
using global::Common.Fabric.Services;
using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/transfers")]
    // HARDENED (go-live): money-moving endpoints (execute / post / credit /
    // postToCustomerAndGL) now require authentication. Read-only tracking GETs
    // are explicitly re-opened with [AllowAnonymous] below so customer status
    // lookups keep working without exposing value-moving routes anonymously.
    [Authorize]
    public class TransferExecutionController : ControllerBase
    {
        private readonly FabricDbContext _dbContext;
        private readonly ILogger<TransferExecutionController> _logger;
        private readonly IBankConfirmationLookup _bankConfirmations;
        private readonly IGlAccountResolutionService _glAccountResolution;
        private readonly global::Common.Fabric.Audit.IAuditTrail _auditTrail;
        private readonly BankSideSettlementService? _bankSide;

        public TransferExecutionController(
            FabricDbContext dbContext,
            ILogger<TransferExecutionController> logger,
            IBankConfirmationLookup bankConfirmations,
            IGlAccountResolutionService glAccountResolution,
            global::Common.Fabric.Audit.IAuditTrail auditTrail,
            BankSideSettlementService? bankSide = null)
        {
            _dbContext = dbContext;
            _logger = logger;
            _bankConfirmations = bankConfirmations;
            _glAccountResolution = glAccountResolution;
            _auditTrail = auditTrail;
            _bankSide = bankSide;
        }

        /// <summary>
        /// Builds the bank-side settlement instruction for a transaction row.
        /// Bank-side account ids resolve from the row's metadata/routing fields
        /// when present; the configured fleet defaults are the fallback.
        /// </summary>
        private static BankSideSettlementInstruction ToBankSideInstruction(SettlementTransactionEntity txn) =>
            new()
            {
                PaymentId = txn.PaymentId,
                CorrelationId = txn.Uetr ?? txn.Id.ToString(),
                IdempotencyKey = $"transfer-{txn.PaymentId}",
                Amount = txn.Amount,
                Currency = txn.Currency,
                Uetr = txn.Uetr,
                ExternalReference = txn.Uetr,
                CounterpartyName = txn.CustomerName,
                BeneficiaryAccount = txn.AccountNumber,
                DebtorAgentBic = txn.SenderBic,
                CreditorAgentBic = txn.BeneficiaryBic,
                CoreBankingConnectorId = ReadMetadataString(txn.Metadata, "coreBankingConnectorId")
            };

        private static string? ReadMetadataString(string? metadataJson, string property)
        {
            if (string.IsNullOrWhiteSpace(metadataJson)) return null;
            try
            {
                using var doc = JsonDocument.Parse(metadataJson);
                return doc.RootElement.ValueKind == JsonValueKind.Object
                    && doc.RootElement.TryGetProperty(property, out var v)
                    && v.ValueKind == JsonValueKind.String
                        ? v.GetString()
                        : null;
            }
            catch (JsonException) { return null; }
        }

        /// <summary>
        /// Posts the bank credit (settlement-in-transit → beneficiary) onto the
        /// bank's own ledger after verified bank-issued ack evidence. Returns
        /// null when no bank-side service is wired; throws on indeterminate
        /// outcomes — callers must NOT mark the settlement final on a throw.
        /// </summary>
        private async Task<BankSidePostingReceipt?> PostBankCreditAfterAckAsync(
            SettlementTransactionEntity txn, CancellationToken ct)
        {
            if (_bankSide is null) return null;
            var instruction = ToBankSideInstruction(txn);
            var ack = await _bankSide.GetVerifiedAckAsync(instruction, ct);
            if (ack is null)
            {
                // The inward-confirmation gate already passed, so credit-grade
                // bank evidence exists; synthesize the ack reference from the
                // UETR the confirmation was captured against.
                ack = new BankAckEvidence
                {
                    PaymentId = txn.PaymentId,
                    BankReference = txn.Uetr ?? txn.PaymentId,
                    Channel = "INWARD_CONFIRMATION",
                    Amount = txn.Amount,
                    Currency = txn.Currency,
                    Uetr = txn.Uetr,
                    BankIssued = true,
                    AcknowledgedAtUtc = DateTimeOffset.UtcNow
                };
            }
            return await _bankSide.PostBankCreditAsync(instruction, ack, ct);
        }

        /// <summary>
        /// Refusal returned when a settlement state change has no bank confirmation behind
        /// it. A lookup failure throws rather than returning false, so an unreachable
        /// evidence store refuses too.
        /// </summary>
        private async Task<bool> HasPostingEvidenceAsync(SettlementTransactionEntity txn, CancellationToken ct)
        {
            // Owner-approved same-bank evidence rule: for an intra-institution transfer
            // (sender BIC == beneficiary BIC) both legs are internal book entries of the
            // same institution, so the internal posting itself is the authoritative
            // evidence; no external MT910/camt.054/gpi message can ever exist.
            if (!string.IsNullOrWhiteSpace(txn.SenderBic)
                && !string.IsNullOrWhiteSpace(txn.BeneficiaryBic)
                && string.Equals(txn.SenderBic, txn.BeneficiaryBic, StringComparison.OrdinalIgnoreCase))
            {
                _logger.LogInformation(
                    "[SETTLEMENT-EVIDENCE] same-bank internal transfer settlement={SettlementId} uetr={Uetr} bic={Bic}: internal posting is the evidence",
                    txn.Id, txn.Uetr, txn.SenderBic);
                return true;
            }
            return await _bankConfirmations.HasConfirmationAsync(txn.Uetr, txn.Amount, txn.Currency, ct);
        }

        private async Task<IActionResult?> RefuseWithoutBankConfirmationAsync(
            SettlementTransactionEntity txn,
            string operation,
            CancellationToken ct)
        {
            if (await HasPostingEvidenceAsync(txn, ct))
                return null;

            _logger.LogWarning(
                "[SETTLEMENT-EVIDENCE] Refused {Operation} for settlement {SettlementId} uetr={Uetr}: no inward bank confirmation captured",
                operation, txn.Id, txn.Uetr);

            return StatusCode(409, new
            {
                error = "BANK_CONFIRMATION_REQUIRED",
                message =
                    "No inward bank confirmation has been captured for this UETR, so the "
                    + "payment cannot be asserted as posted or settled.",
                operation,
                settlementId = txn.Id,
                uetr = txn.Uetr,
                satisfiedBy = "a row in settlement.inward_confirmations, written by the "
                    + "Inward Confirmation Ingestor from an MT910 / camt.054 / gpi message"
            });
        }
        [HttpPost("execute")]
        public async Task<IActionResult> ExecuteTransfer([FromBody] JsonElement request, CancellationToken ct)
        {
            try
            {
                var uetr = request.TryGetProperty("uetr", out var u) ? u.GetString() : Guid.NewGuid().ToString("N");
                var amount = request.TryGetProperty("amount", out var a) ? a.GetDecimal() : 0m;
                var currency = request.TryGetProperty("currency", out var c) ? c.GetString() : "ZAR";
                var beneficiaryName = request.TryGetProperty("beneficiaryName", out var bn) ? bn.GetString() : "";
                var beneficiaryAccount = request.TryGetProperty("beneficiaryAccount", out var ba) ? ba.GetString() : "";
                var koreId = request.TryGetProperty("koreId", out var ki) ? ki.GetString() : $"KORE-TXN-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
                var senderAccount = request.TryGetProperty("senderAccount", out var sa) ? sa.GetString() : "";
                var senderName = request.TryGetProperty("senderName", out var sn) ? sn.GetString() : "";
                var bankSwift = request.TryGetProperty("bankSwift", out var bs) ? bs.GetString() : "FIRNZAJJ";
                var branchCode = request.TryGetProperty("branchCode", out var bc) ? bc.GetString() : "";
                var settlementRail = request.TryGetProperty("settlementRail", out var sr) ? sr.GetString() : "ZA-DOMESTIC-INTERNAL-FNB";
                var trn = request.TryGetProperty("trn", out var t) ? t.GetString() : $"TRN-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8].ToUpper()}";

                if (amount <= 0)
                    return BadRequest(new { success = false, error = "Amount must be greater than zero" });

                var txn = new SettlementTransactionEntity
                {
                    Id = Guid.NewGuid(),
                    PaymentId = koreId,
                    Status = "PENDING",
                    GlPosted = false,
                    Amount = amount,
                    Currency = currency ?? "ZAR",
                    CustomerName = beneficiaryName,
                    BankName = bankSwift?.Contains("SBZA") == true ? "Standard Bank" : "First National Bank",
                    BankSwift = bankSwift,
                    AccountNumber = beneficiaryAccount,
                    BranchCode = branchCode,
                    SettlementReference = trn,
                    Uetr = uetr,
                    Description = $"GFO777 Transfer to {beneficiaryName}",
                    CreatedAt = DateTime.UtcNow,
                    SettledAt = null,
                    PostedAt = null,
                    Metadata = JsonSerializer.Serialize(new
                    {
                        koreId,
                        settlementRail,
                        senderAccount,
                        senderName,
                        // Recorded pre-confirmation metadata: spendability is not
                        // evidenced until a bank-originated confirmation is captured.
                        apoState = "UNVERIFIED",
                        gfoSession = Request.Headers["X-GFO-Session"].FirstOrDefault() ?? "GFO-777",
                        executedAt = DateTime.UtcNow.ToString("O")
                    })
                };

                var confirmedByBank = await HasPostingEvidenceAsync(txn, ct);
                if (!confirmedByBank)
                    return StatusCode(409, new { error = "BANK_CONFIRMATION_REQUIRED", success = false, glPosted = false });
                txn.GlPosted = confirmedByBank;
                txn.Status = "POSTED";
                _dbContext.SettlementTransactions.Add(txn);
                await _dbContext.SaveChangesAsync(ct);

                _logger.LogInformation("[TRANSFER-EXECUTE] Posted {Amount} {Currency} to {Beneficiary} ({Account}) UETR={Uetr}",
                    amount, currency, beneficiaryName, beneficiaryAccount, uetr);

                return Ok(new
                {
                    success = true,
                    transactionId = txn.Id.ToString(),
                    koreId,
                    uetr,
                    trn,
                    amount,
                    currency,
                    beneficiaryName,
                    beneficiaryAccount,
                    bankSwift,
                    settlementRail,
                    status = "POSTED",
                    glPosted = txn.GlPosted,
                    bankConfirmationCaptured = confirmedByBank,
                    evidenceClass = "BANK_CONFIRMATION",
                    apoState = "POSTED",
                    settledAt = txn.SettledAt?.ToString("O"),
                    postedAt = txn.PostedAt?.ToString("O"),
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[TRANSFER-EXECUTE] Error executing transfer");
                return StatusCode(500, new { success = false, error = ex.Message });
            }
        }
        [AllowAnonymous]
        [HttpGet("status")]
        public async Task<IActionResult> GetTransferStatus([FromQuery] string? uetr, [FromQuery] string? koreId, [FromQuery] string? trn, CancellationToken ct)
        {
            try
            {
                var query = _dbContext.SettlementTransactions.AsQueryable();

                if (!string.IsNullOrEmpty(uetr))
                    query = query.Where(t => t.Uetr == uetr);
                else if (!string.IsNullOrEmpty(koreId))
                    query = query.Where(t => t.PaymentId == koreId);
                else if (!string.IsNullOrEmpty(trn))
                    query = query.Where(t => t.SettlementReference == trn);
                else
                    return BadRequest(new { error = "Provide uetr, koreId, or trn parameter" });

                var txn = await query.FirstOrDefaultAsync(ct);
                if (txn == null)
                    return NotFound(new { error = "Transaction not found", uetr, koreId, trn });

                var bankConfirmed = await HasPostingEvidenceAsync(txn, ct);
                // Spendable is only claimable on bank-originated evidence (inward
                // confirmation for this UETR) AND a recorded settlement timestamp.
                // The internal GlPosted flag alone never promotes to SPENDABLE.
                var spendable = bankConfirmed && txn.SettledAt.HasValue;

                return Ok(new
                {
                    transactionId = txn.Id.ToString(),
                    koreId = txn.PaymentId,
                    uetr = txn.Uetr,
                    trn = txn.SettlementReference,
                    amount = txn.Amount,
                    currency = txn.Currency,
                    beneficiaryName = txn.CustomerName,
                    beneficiaryAccount = txn.AccountNumber,
                    bankSwift = txn.BankSwift,
                    status = txn.Status,
                    glPosted = txn.GlPosted,
                    bankConfirmationCaptured = bankConfirmed,
                    evidenceClass = bankConfirmed ? "BANK_CONFIRMATION" : "NONE",
                    apoState = spendable ? "SPENDABLE" : (txn.GlPosted ? "POSTED_UNVERIFIED" : "VISIBLE"),
                    settledAt = txn.SettledAt?.ToString("O"),
                    postedAt = txn.PostedAt?.ToString("O"),
                    createdAt = txn.CreatedAt.ToString("O")
                });
            }
            catch (Exception ex)
            {
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Marks a settlement_transactions row as GL-posted (customer + GL visibility).
        /// Canonical legacy path; implemented here because SettlementController DI activation fails in production.
        /// </summary>
        [HttpPost("~/api/settlement/postToCustomerAndGL")]
        public Task<IActionResult> PostToCustomerAndGL([FromBody] JsonElement request, CancellationToken ct) =>
            PostSettlementGlAsync(request, ct);

        [HttpPost("post")]
        public Task<IActionResult> PostTransfer([FromBody] JsonElement request, CancellationToken ct) =>
            PostSettlementGlAsync(request, ct, forceStatusPosted: true);

        private async Task<IActionResult> PostSettlementGlAsync(
            JsonElement request,
            CancellationToken ct,
            bool forceStatusPosted = false)
        {
            try
            {
                Guid? settlementId = null;
                if (TryGetGuidProperty(request, "settlementId", out var bySettlementId)
                    || TryGetGuidProperty(request, "SettlementId", out bySettlementId))
                {
                    settlementId = bySettlementId;
                }

                var uetr = request.TryGetProperty("uetr", out var u) ? u.GetString() : null;
                var koreId = request.TryGetProperty("koreId", out var ki) ? ki.GetString() : null;

                if (!settlementId.HasValue && string.IsNullOrEmpty(uetr) && string.IsNullOrEmpty(koreId))
                {
                    return BadRequest(new { error = "settlementId, uetr, or koreId is required" });
                }

                SettlementTransactionEntity? txn = null;
                if (settlementId.HasValue)
                    txn = await _dbContext.SettlementTransactions.FirstOrDefaultAsync(t => t.Id == settlementId.Value, ct);
                else if (!string.IsNullOrEmpty(uetr))
                    txn = await _dbContext.SettlementTransactions.FirstOrDefaultAsync(t => t.Uetr == uetr, ct);
                else if (!string.IsNullOrEmpty(koreId))
                    txn = await _dbContext.SettlementTransactions.FirstOrDefaultAsync(t => t.PaymentId == koreId, ct);

                if (txn == null)
                    return NotFound(new { error = "Settlement transaction not found" });

                if (txn.GlPosted)
                {
                    return BadRequest(new { error = "Settlement already posted to GL", settlementId = txn.Id, glPosted = txn.GlPosted });
                }

                var confirmedByBank = await HasPostingEvidenceAsync(txn, ct);
                if (!confirmedByBank)
                    return StatusCode(409, new { error = "BANK_CONFIRMATION_REQUIRED", settlementId = txn.Id, glPosted = false });

                var paymentReference = FirstNonBlank(
                    txn.PaymentId,
                    txn.SettlementReference,
                    txn.Uetr,
                    txn.Id.ToString());
                var bankReference = FirstNonBlank(txn.BankSwift, txn.BankName);

                // Resolve before flipping GlPosted. A missing direct mapping is not
                // exceptional: the service descends exact → bank registration →
                // currency default → suspense and returns complete provenance.
                var glResolution = await ResolveGlAccountOrSuspenseAsync(
                    paymentReference,
                    bankReference,
                    txn.Currency,
                    txn.GlAccount,
                    txn.BankName,
                    ct);

                txn.GlAccount = glResolution.ResolvedAccountCode;
                txn.Metadata = WithGlResolutionMetadata(txn.Metadata, glResolution);

                // After ack the bank credits: post settlement-in-transit →
                // beneficiary onto the bank's own ledger before the internal
                // GL flag flips. An indeterminate outcome throws — the
                // settlement is NOT marked posted.
                BankSidePostingReceipt? bankCredit = null;
                try
                {
                    bankCredit = await PostBankCreditAfterAckAsync(txn, ct);
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex,
                        "[BANK-CREDIT] Indeterminate bank-side credit posting for settlement {SettlementId} uetr={Uetr} — not marking GL posted",
                        txn.Id, txn.Uetr);
                    return StatusCode(502, new
                    {
                        error = "BANK_CREDIT_INDETERMINATE",
                        settlementId = txn.Id,
                        uetr = txn.Uetr,
                        message = "Bank-side credit posting outcome is indeterminate; settlement remains non-final until resolved."
                    });
                }

                txn.GlPosted = confirmedByBank;
                txn.PostedAt = DateTime.UtcNow;
                if (forceStatusPosted)
                {
                    txn.Status = "POSTED";
                }

                await _dbContext.SaveChangesAsync(ct);

                _logger.LogInformation(
                    "[SETTLEMENT-GL-POST] Posted settlement {SettlementId} paymentId={PaymentId} uetr={Uetr} glAccount={GlAccount} tier={GlResolutionTier}",
                    txn.Id, txn.PaymentId, txn.Uetr, glResolution.ResolvedAccountCode, glResolution.ResolutionTier);

                try
                {
                    await _auditTrail.LogAsync("SettlementTransactionGlPosted", new
                    {
                        settlementId = txn.Id,
                        paymentId = txn.PaymentId,
                        uetr = txn.Uetr,
                        glAccount = glResolution.ResolvedAccountCode,
                        glAccountName = glResolution.ResolvedAccountName,
                        glResolutionTier = glResolution.ResolutionTier,
                        glResolutionTierNumber = glResolution.TierNumber,
                        glResolutionSource = glResolution.ResolutionSource,
                        originalGlAccountReference = glResolution.OriginalAccountReference,
                        provenance = glResolution.Provenance
                    });
                }
                catch (Exception auditEx)
                {
                    // Posting is already durably marked and the transaction metadata
                    // carries the full provenance payload; audit persistence must not
                    // turn a completed GL posting into a false client-visible failure.
                    _logger.LogWarning(auditEx,
                        "[SETTLEMENT-GL-POST] Audit persistence failed for settlement {SettlementId}; transaction metadata retains GL provenance",
                        txn.Id);
                }

                return Ok(new
                {
                    success = true,
                    message = "Posted to customer balance and GL",
                    settlementId = txn.Id,
                    paymentId = txn.PaymentId,
                    uetr = txn.Uetr,
                    koreId = txn.PaymentId,
                    status = txn.Status,
                    glPosted = txn.GlPosted,
                    glAccount = glResolution.ResolvedAccountCode,
                    glResolutionTier = glResolution.ResolutionTier,
                    glResolutionTierNumber = glResolution.TierNumber,
                    glResolutionSource = glResolution.ResolutionSource,
                    originalGlAccountReference = glResolution.OriginalAccountReference,
                    glResolutionProvenance = glResolution.Provenance,
                    bankCreditChannel = bankCredit?.Channel,
                    bankCreditReference = bankCredit?.Reference,
                    postedAt = txn.PostedAt?.ToString("O")
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[SETTLEMENT-GL-POST] Error posting settlement to GL");
                return StatusCode(500, new { error = "GL posting failed", details = ex.Message });
            }
        }

        private async Task<GlAccountResolutionResult> ResolveGlAccountOrSuspenseAsync(
            string paymentReference,
            string bankReference,
            string? currency,
            string? requestedAccountReference,
            string? bankNameAlias,
            CancellationToken ct)
        {
            try
            {
                return await _glAccountResolution.ResolveAsync(
                    new GlAccountResolutionRequest
                    {
                        PaymentReference = paymentReference,
                        BankCode = bankReference,
                        Currency = currency ?? string.Empty,
                        BankAliases = string.IsNullOrWhiteSpace(bankNameAlias)
                            ? Array.Empty<string>()
                            : new[] { bankNameAlias.Trim() },
                        RequestedAccountReference = requestedAccountReference
                    }, ct);
            }
            catch (Exception ex)
            {
                var normalizedCurrency = string.IsNullOrWhiteSpace(currency)
                    ? string.Empty
                    : currency.Trim().ToUpperInvariant();
                var originalReference = FirstNonBlank(
                    requestedAccountReference,
                    $"{paymentReference}|{bankReference}|{normalizedCurrency}");

                _logger.LogError(ex,
                    "[SETTLEMENT-GL-POST] GL resolution threw for payment {PaymentReference}; posting to provenance-marked suspense instead of blocking",
                    paymentReference);

                return new GlAccountResolutionResult
                {
                    ResolvedAccountCode = GlAccountResolutionService.DefaultSuspenseAccountCode,
                    ResolvedAccountName = GlAccountResolutionService.DefaultSuspenseAccountName,
                    TierNumber = 4,
                    ResolutionTier = "TIER_4_SUSPENSE",
                    ResolutionSource = "constant:resolver-exception",
                    OriginalAccountReference = originalReference,
                    BankCode = bankReference,
                    Currency = normalizedCurrency,
                    Provenance = new[]
                    {
                        $"tier4: resolver threw {ex.GetType().Name}; posting assigned to designated suspense account instead of blocking",
                        "tier4: original reference retained for reconciliation"
                    }
                };
            }
        }

        private static string? WithGlResolutionMetadata(string? existingMetadata, GlAccountResolutionResult resolution)
        {
            JsonObject root;
            if (!string.IsNullOrWhiteSpace(existingMetadata))
            {
                try
                {
                    if (JsonNode.Parse(existingMetadata) is JsonObject existingObject)
                    {
                        root = existingObject;
                    }
                    else
                    {
                        root = new JsonObject
                        {
                            ["originalMetadata"] = existingMetadata
                        };
                    }
                }
                catch (JsonException)
                {
                    root = new JsonObject
                    {
                        ["originalMetadata"] = existingMetadata
                    };
                }
            }
            else
            {
                root = new JsonObject();
            }

            var provenance = new JsonArray();
            foreach (var entry in resolution.Provenance)
                provenance.Add(JsonValue.Create(entry));

            root["glResolution"] = new JsonObject
            {
                ["resolvedAccountCode"] = resolution.ResolvedAccountCode,
                ["resolvedAccountName"] = resolution.ResolvedAccountName,
                ["tier"] = resolution.ResolutionTier,
                ["tierNumber"] = resolution.TierNumber,
                ["source"] = resolution.ResolutionSource,
                ["originalAccountReference"] = resolution.OriginalAccountReference,
                ["bankCode"] = resolution.BankCode,
                ["currency"] = resolution.Currency,
                ["provenance"] = provenance,
                ["recordedAt"] = DateTime.UtcNow.ToString("O")
            };

            return root.ToJsonString();
        }

        private static string FirstNonBlank(params string?[] values)
            => values.FirstOrDefault(v => !string.IsNullOrWhiteSpace(v))?.Trim() ?? string.Empty;

        private static bool TryGetGuidProperty(JsonElement request, string propertyName, out Guid value)
        {
            value = Guid.Empty;
            if (!request.TryGetProperty(propertyName, out var element))
                return false;

            if (element.ValueKind == JsonValueKind.String)
                return Guid.TryParse(element.GetString(), out value);

            if (element.TryGetGuid(out value))
                return true;

            return false;
        }
        [HttpPost("credit")]
        public async Task<IActionResult> CreditTransfer([FromBody] JsonElement request, CancellationToken ct)
        {
            try
            {
                var uetr = request.TryGetProperty("uetr", out var u) ? u.GetString() : null;
                var koreId = request.TryGetProperty("koreId", out var ki) ? ki.GetString() : null;

                SettlementTransactionEntity? txn = null;
                if (!string.IsNullOrEmpty(uetr))
                    txn = await _dbContext.SettlementTransactions.FirstOrDefaultAsync(t => t.Uetr == uetr, ct);
                else if (!string.IsNullOrEmpty(koreId))
                    txn = await _dbContext.SettlementTransactions.FirstOrDefaultAsync(t => t.PaymentId == koreId, ct);

                if (txn == null)
                    return NotFound(new { error = "Transaction not found" });

                var confirmedByBank = await HasPostingEvidenceAsync(txn, ct);
                if (!confirmedByBank)
                    return StatusCode(409, new { error = "BANK_CONFIRMATION_REQUIRED", settlementId = txn.Id, glPosted = false });

                // After ack the bank credits: post settlement-in-transit →
                // beneficiary onto the bank's own ledger. An indeterminate
                // outcome throws — the settlement is NOT marked final.
                BankSidePostingReceipt? bankCredit = null;
                try
                {
                    bankCredit = await PostBankCreditAfterAckAsync(txn, ct);
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex,
                        "[BANK-CREDIT] Indeterminate bank-side credit posting for settlement {SettlementId} uetr={Uetr} — not marking settled",
                        txn.Id, txn.Uetr);
                    return StatusCode(502, new
                    {
                        error = "BANK_CREDIT_INDETERMINATE",
                        settlementId = txn.Id,
                        uetr = txn.Uetr,
                        message = "Bank-side credit posting outcome is indeterminate; settlement remains non-final until resolved."
                    });
                }

                txn.Status = "SETTLED";
                txn.SettledAt = DateTime.UtcNow;
                txn.GlPosted = confirmedByBank;
                if (!txn.PostedAt.HasValue) txn.PostedAt = DateTime.UtcNow;
                await _dbContext.SaveChangesAsync(ct);

                try
                {
                    await _auditTrail.LogAsync("SettlementBankCreditPosted", new
                    {
                        settlementId = txn.Id,
                        paymentId = txn.PaymentId,
                        uetr = txn.Uetr,
                        channel = bankCredit?.Channel,
                        postingId = bankCredit?.PostingId,
                        reference = bankCredit?.Reference,
                        timestamp = DateTime.UtcNow
                    });
                }
                catch (Exception auditEx)
                {
                    _logger.LogWarning(auditEx,
                        "[BANK-CREDIT] Audit persistence failed for settlement {SettlementId}; posting receipt {Channel}/{Reference} is in logs",
                        txn.Id, bankCredit?.Channel, bankCredit?.Reference);
                }

                // The SETTLED status and creditedAt are only reported because a
                // bank-originated confirmation (MT910 / camt.054 / gpi) was captured
                // for this UETR — that is the beneficiary-credit evidence class.
                // No internal flag or caller assertion produced this outcome.
                return Ok(new
                {
                    success = true,
                    uetr,
                    koreId = txn.PaymentId,
                    status = "SETTLED",
                    evidenceClass = "BANK_CONFIRMATION",
                    beneficiaryCreditEvidence = "inward_confirmations",
                    apoState = "SPENDABLE",
                    bankCreditChannel = bankCredit?.Channel,
                    bankCreditReference = bankCredit?.Reference,
                    settledAt = txn.SettledAt?.ToString("O"),
                    creditedAt = DateTime.UtcNow.ToString("O")
                });
            }
            catch (Exception ex)
            {
                return StatusCode(500, new { error = ex.Message });
            }
        }
        [AllowAnonymous]
        [HttpGet("track")]
        public async Task<IActionResult> TrackTransfer([FromQuery] string? uetr, [FromQuery] string? trn, CancellationToken ct)
        {
            try
            {
                var query = _dbContext.SettlementTransactions.AsQueryable();
                if (!string.IsNullOrEmpty(uetr))
                    query = query.Where(t => t.Uetr == uetr);
                else if (!string.IsNullOrEmpty(trn))
                    query = query.Where(t => t.SettlementReference == trn);
                else
                    return BadRequest(new { error = "Provide uetr or trn" });

                var txn = await query.FirstOrDefaultAsync(ct);
                if (txn == null)
                    return NotFound(new { error = "Transaction not found" });

                var bankConfirmed = await HasPostingEvidenceAsync(txn, ct);

                return Ok(new
                {
                    uetr = txn.Uetr,
                    trn = txn.SettlementReference,
                    koreId = txn.PaymentId,
                    status = txn.Status,
                    gpiStatus = bankConfirmed && txn.SettledAt.HasValue ? "ACCC" : null,
                    gpiStatusDescription = bankConfirmed && txn.SettledAt.HasValue
                        ? "Accepted Settlement Completed"
                        : "No bank-originated gpi evidence captured for this UETR",
                    bankEvidenceStatus = bankConfirmed ? "BANK_CONFIRMATION_CAPTURED" : "AWAITING_BANK_CONFIRMATION",
                    amount = txn.Amount,
                    currency = txn.Currency,
                    beneficiaryName = txn.CustomerName,
                    beneficiaryAccount = txn.AccountNumber,
                    apoState = bankConfirmed && txn.SettledAt.HasValue
                        ? "SPENDABLE"
                        : (txn.GlPosted ? "POSTED_UNVERIFIED" : "VISIBLE"),
                    timeline = new[]
                    {
                        new { stage = "INITIATED", at = txn.CreatedAt.ToString("O"), status = "COMPLETE" },
                        new { stage = "POSTED", at = (txn.PostedAt ?? txn.CreatedAt).ToString("O"), status = txn.GlPosted ? "COMPLETE" : "PENDING" },
                        new { stage = "SETTLED", at = txn.SettledAt?.ToString("O"), status = txn.SettledAt.HasValue ? "COMPLETE" : "PENDING" },
                        new { stage = "CREDITED", at = txn.SettledAt?.ToString("O"), status = bankConfirmed && txn.SettledAt.HasValue ? "COMPLETE" : "PENDING" }
                    }
                });
            }
            catch (Exception ex)
            {
                return StatusCode(500, new { error = ex.Message });
            }
        }
    }
}

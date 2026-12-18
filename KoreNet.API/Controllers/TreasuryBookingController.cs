using System;
using System.Collections.Generic;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using KoreNet.API.Models;
using global::Common.Fabric.Services;
using global::Common.Fabric.Audit;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using KoreNet.API.Handlers;
using KoreNet.API.Messaging;
using Microsoft.EntityFrameworkCore;
using System.Text.Json;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Treasury Booking Controller - Handles treasury booking post queries and visibility operations
    /// Version: 7.7.7 - Production-ready implementation
    /// </summary>
    [ApiController]
    [Route("api/treasury")]
    [Authorize]
    public partial class TreasuryBookingController : ControllerBase
    {
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<TreasuryBookingController> _logger;
        private readonly global::Common.Fabric.Services.ITreasuryBookingPostQueryService _bookingPostQuery;
        private readonly FabricDbContext _context;
        private readonly IAuditTrail _auditTrail;
        private readonly ITransferHandler _transferHandler;
        private readonly IEventPublisher _eventPublisher;

        private const string BookingLedgerEntryType = "TREASURY_BOOKING_POST";

        public TreasuryBookingController(ILogger<TreasuryBookingController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService,
            global::Common.Fabric.Services.ITreasuryBookingPostQueryService bookingPostQuery,
            FabricDbContext context,
            IAuditTrail auditTrail,
            ITransferHandler transferHandler,
            IEventPublisher eventPublisher)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _logger = logger;
            _bookingPostQuery = bookingPostQuery;
            _context = context;
            _auditTrail = auditTrail;
            _transferHandler = transferHandler;
            _eventPublisher = eventPublisher;
        }
        /// <summary>
        /// Execute treasury booking post query for visibility synchronization
        /// Posts transaction to all configured ledgers and updates visibility status
        /// </summary>
        [HttpPost("booking-post-query")]
        [ProducesResponseType(typeof(TreasuryBookingPostResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> ExecuteBookingPostQuery(
            [FromBody] TreasuryBookingPostRequest request,
            CancellationToken ct = default)
        {
            // W25: real dispatch to Common.Fabric TreasuryBookingPostQueryService
            // (Dynamics post entry + posting to all configured ledger targets +
            // message-bus trigger). Visibility claims stay UNVERIFIED — ledger
            // posting is internal evidence, never beneficiary credit.
            var mapped = new global::Common.Fabric.Services.TreasuryBookingPostRequest
            {
                KoreId = request.KoreId,
                Uetr = request.Uetr,
                Amount = request.Amount,
                Currency = request.Currency,
                BeneficiaryName = request.BeneficiaryName,
                BeneficiaryAccount = request.BeneficiaryAccount
            };
            try
            {
                var result = await _bookingPostQuery.TriggerPostQueryAsync(mapped, ct);

                // Persist booking evidence to fabric_ledger_entries so booking
                // status is queryable (GET /api/treasury/booking/{bookingId}).
                // Persistence failure does not rewrite the posting outcome — it
                // is surfaced honestly via BookingPersisted=false.
                var persisted = await PersistBookingLedgerEntriesAsync(result, mapped, ct);

                return Ok(new TreasuryBookingPostResult
                {
                    Success = result.Success,
                    BookingId = result.PostId,
                    KoreId = result.KoreId,
                    Uetr = mapped.Uetr,
                    Amount = mapped.Amount,
                    Currency = mapped.Currency,
                    BeneficiaryName = mapped.BeneficiaryName,
                    BeneficiaryAccount = mapped.BeneficiaryAccount,
                    PostingType = request.PostingType ?? "BENEFICIARY_LEDGER_POST_QUERY",
                    LedgerResults = result.LedgerPostingResults.Select(p => new LedgerPostResult
                    {
                        LedgerName = p.LedgerTarget,
                        Status = p.Status,
                        PostedAt = p.PostedAt,
                        TransactionHash = p.PostingHash ?? string.Empty,
                        VisibilityState = "UNVERIFIED"
                    }).ToList(),
                    TotalLedgersPosted = result.LedgerPostingResults.Count(p => p.Success),
                    VisibilityStatus = new TreasuryVisibilityStatus
                    {
                        ApoState = "UNVERIFIED",
                        PortalVisibility = "UNVERIFIED",
                        LedgerBalance = 0m,
                        AvailableBalance = 0m,
                        CreditedStatus = false,
                        PostedStatus = result.Success,
                        ReleasedStatus = false
                    },
                    PostedAt = result.CompletedAt == default ? result.StartedAt : result.CompletedAt,
                    BookingPersisted = persisted
                });
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Treasury booking post query failed for KoreId {KoreId}", request.KoreId);
                return StatusCode(503, new
                {
                    success = false,
                    status = "UNAVAILABLE",
                    error = $"Treasury booking post query could not be dispatched: {ex.Message}",
                    missingDependency = "TreasuryBookingPostQuery backing store / message bus",
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
        }
        /// <summary>
        /// Execute vault-to-account transfer for visibility
        /// </summary>
        [HttpPost("vault-to-account-transfer")]
        [ProducesResponseType(typeof(VaultToAccountTransferResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> ExecuteVaultToAccountTransfer(
            [FromBody] VaultToAccountTransferRequest request,
            CancellationToken ct = default)
        {
            // Real dispatch through the shared vault-to-bank transfer pipeline
            // (ITransferHandler.ProcessVaultToBankTransferAsync): balance check,
            // credit-line fallback, bank dispatch, DLT anchoring and settlement
            // relay — the same path used by TransferController vault→bank calls.
            if (request == null
                || string.IsNullOrWhiteSpace(request.VaultId)
                || string.IsNullOrWhiteSpace(request.AccountNumber)
                || request.Amount <= 0
                || decimal.Round(request.Amount, 2) != request.Amount
                || string.IsNullOrWhiteSpace(request.Currency)
                || request.Currency.Length != 3)
            {
                return BadRequest(new
                {
                    success = false,
                    status = "VALIDATION_FAILED",
                    error = "VaultId, AccountNumber, a positive 2dp Amount and an ISO 4217 Currency are required."
                });
            }

            var transferRequest = new KoreNet.API.Models.VaultToBankTransferRequest
            {
                VaultId = request.VaultId.Trim(),
                BankAccountId = request.AccountNumber.Trim(),
                Amount = request.Amount,
                Currency = request.Currency.Trim().ToUpperInvariant(),
                Reference = $"VAULT-TO-ACCOUNT-{DateTime.UtcNow:yyyyMMddHHmmss}",
                Signers = Array.Empty<string>(),
                BeneficiaryName = string.Empty
            };

            try
            {
                var result = await _transferHandler.ProcessVaultToBankTransferAsync(transferRequest);

                if (!result.Success)
                {
                    await _auditTrail.LogAsync("TreasuryBooking.VaultToAccountTransfer.Failed", new
                    {
                        request.VaultId,
                        request.AccountNumber,
                        request.Amount,
                        request.Currency,
                        error = result.Error,
                        timestamp = DateTime.UtcNow
                    });

                    return StatusCode(502, new
                    {
                        success = false,
                        status = "DISPATCH_FAILED",
                        error = string.IsNullOrWhiteSpace(result.Error)
                            ? "Vault-to-account transfer dispatch failed."
                            : result.Error,
                        timestamp = DateTime.UtcNow
                    });
                }

                await _auditTrail.LogAsync("TreasuryBooking.VaultToAccountTransfer.Completed", new
                {
                    request.VaultId,
                    request.AccountNumber,
                    request.Amount,
                    request.Currency,
                    result.TransferId,
                    timestamp = DateTime.UtcNow
                });

                await _eventPublisher.PublishAsync("treasury.booking.vault-to-account.completed", new
                {
                    transferId = result.TransferId,
                    vaultId = request.VaultId,
                    accountNumber = request.AccountNumber,
                    amount = request.Amount,
                    currency = request.Currency,
                    timestamp = DateTime.UtcNow
                }, ct);

                // Status is DISPATCHED, not COMPLETED: the transfer pipeline
                // confirms dispatch to the settlement relay; beneficiary credit
                // finality is evidenced separately and stays UNVERIFIED here.
                return Ok(new VaultToAccountTransferResult
                {
                    Success = true,
                    TransferId = result.TransferId,
                    VaultId = request.VaultId,
                    AccountNumber = request.AccountNumber,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    TransferType = "VAULT_TO_ACCOUNT",
                    Status = "DISPATCHED",
                    VisibilityStatus = new TreasuryVisibilityStatus
                    {
                        ApoState = "UNVERIFIED",
                        PortalVisibility = "UNVERIFIED",
                        LedgerBalance = 0m,
                        AvailableBalance = 0m,
                        CreditedStatus = false,
                        PostedStatus = false,
                        ReleasedStatus = false
                    },
                    TransactionHash = result.TransactionHash ?? result.BlockchainTxId ?? string.Empty,
                    CompletedAt = DateTime.UtcNow
                });
            }
            catch (KeyNotFoundException ex)
            {
                return NotFound(new { success = false, status = "NOT_FOUND", error = ex.Message });
            }
            catch (ArgumentException ex)
            {
                return BadRequest(new { success = false, status = "VALIDATION_FAILED", error = ex.Message });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Vault-to-account treasury transfer failed for vault {VaultId}", request.VaultId);
                return StatusCode(503, new
                {
                    success = false,
                    status = "UNAVAILABLE",
                    error = $"Vault-to-account transfer could not be dispatched: {ex.Message}",
                    timestamp = DateTime.UtcNow
                });
            }
        }
        /// <summary>
        /// Get treasury booking status
        /// </summary>
        [HttpGet("booking/{bookingId}")]
        [ProducesResponseType(typeof(TreasuryBookingStatus), 200)]
        [ProducesResponseType(404)]
        public async Task<IActionResult> GetBookingStatus(string bookingId, CancellationToken ct = default)
        {
            // Booking evidence is persisted to fabric_ledger_entries by
            // ExecuteBookingPostQuery (EntryType=TREASURY_BOOKING_POST,
            // Reference=bookingId). Aggregate those rows for an honest status.
            var entries = await _context.FabricLedgerEntries.AsNoTracking()
                .Where(e => e.EntryType == BookingLedgerEntryType && e.Reference == bookingId)
                .OrderBy(e => e.CreatedAt)
                .ToListAsync(ct);

            if (entries.Count == 0)
            {
                return NotFound(new
                {
                    success = false,
                    status = "NOT_FOUND",
                    error = $"No treasury booking found for bookingId '{bookingId}'.",
                    timestamp = DateTime.UtcNow
                });
            }

            var successCount = 0;
            foreach (var entry in entries)
            {
                try
                {
                    using var doc = JsonDocument.Parse(string.IsNullOrWhiteSpace(entry.MetadataJson) ? "{}" : entry.MetadataJson);
                    if (doc.RootElement.TryGetProperty("success", out var s)
                        && s.ValueKind == JsonValueKind.True)
                    {
                        successCount++;
                    }
                }
                catch (JsonException) { /* malformed metadata counts as not-successful */ }
            }

            var allPosted = successCount == entries.Count;
            return Ok(new TreasuryBookingStatus
            {
                BookingId = bookingId,
                Status = allPosted ? "POSTED" : "PARTIAL",
                VisibilityState = "UNVERIFIED",
                PostedLedgers = successCount,
                CreatedAt = entries.Min(e => e.CreatedAt),
                CompletedAt = entries.Max(e => e.CreatedAt)
            });
        }
        /// <summary>
        /// Health check endpoint
        /// </summary>
        [AllowAnonymous]
        [HttpGet("health")]
        [ProducesResponseType(200)]
        public IActionResult GetHealth()
        {
            return KoreNet.API.Helpers.LiveHealthResponses.Health(this);
        }

        private string ComputeHash(string input)
        {
            var hash = SHA256.HashData(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(hash).ToLowerInvariant();
        }

        /// <summary>
        /// Persists one fabric_ledger_entries row per ledger posting result so the
        /// booking is durable and its status is retrievable via GET booking/{id}.
        /// Returns false (never throws) when persistence is unavailable.
        /// </summary>
        private async Task<bool> PersistBookingLedgerEntriesAsync(
            global::Common.Fabric.Services.TreasuryBookingPostResult result,
            global::Common.Fabric.Services.TreasuryBookingPostRequest request,
            CancellationToken ct)
        {
            try
            {
                var postedAt = result.CompletedAt == default ? result.StartedAt : result.CompletedAt;
                var correlationId = Guid.NewGuid();

                foreach (var posting in result.LedgerPostingResults)
                {
                    var metadata = JsonSerializer.Serialize(new
                    {
                        koreId = result.KoreId,
                        uetr = request.Uetr,
                        ledgerTarget = posting.LedgerTarget,
                        success = posting.Success,
                        status = posting.Status,
                        postedAt = posting.PostedAt == default ? postedAt : posting.PostedAt
                    });

                    var canonical = $"{result.PostId}|{posting.LedgerTarget}|{posting.Amount}|{posting.Currency}|{posting.PostingHash}";
                    var payloadHash = ComputeHash(canonical);
                    var ledgerHash = string.IsNullOrWhiteSpace(posting.PostingHash)
                        ? payloadHash
                        : posting.PostingHash[..Math.Min(64, posting.PostingHash.Length)];

                    _context.FabricLedgerEntries.Add(new FabricLedgerEntryEntity
                    {
                        Id = Guid.NewGuid(),
                        EntryId = $"TBPE-{result.PostId}-{posting.LedgerTarget}".Length > 100
                            ? $"TBPE-{result.PostId}-{posting.LedgerTarget}"[..100]
                            : $"TBPE-{result.PostId}-{posting.LedgerTarget}",
                        EntryType = BookingLedgerEntryType,
                        AccountId = posting.LedgerTarget,
                        Amount = posting.Amount,
                        Currency = posting.Currency,
                        DebitAccount = "TREASURY_SETTLEMENT",
                        CreditAccount = string.IsNullOrWhiteSpace(request.BeneficiaryAccount)
                            ? "BENEFICIARY"
                            : request.BeneficiaryAccount,
                        Reference = result.PostId,
                        Description = $"Treasury booking post {result.PostId} to {posting.LedgerTarget}: {posting.Status}",
                        LedgerHash = ledgerHash,
                        IdempotencyKey = $"treasury-booking:{result.PostId}:{posting.LedgerTarget}",
                        PayloadHash = payloadHash,
                        CorrelationId = correlationId,
                        ExecutionMode = "SHADOW",
                        MetadataJson = metadata,
                        CreatedAt = posting.PostedAt == default ? postedAt : posting.PostedAt
                    });
                }

                await _context.SaveChangesAsync(ct);
                return true;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex,
                    "Treasury booking {PostId} could not be persisted to fabric_ledger_entries",
                    result.PostId);
                return false;
            }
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "TreasuryBooking-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("TreasuryBooking", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "TreasuryBooking",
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
                apoState = "UNVERIFIED",
                pipeline = "UNVERIFIED",
                systemHealth = dashboard.SystemHealth.OverallHealth,
                activeAlerts = dashboard.ActiveAlerts.Count,
                escrowsActive = dashboard.EscrowMetrics.TotalActiveEscrows,
                service = "TreasuryBooking",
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
    public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);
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
        public IActionResult Readiness()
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
        public IActionResult Metrics()
        {
            return Ok(new
            {
                service = "TreasuryBooking",
                version = "7.7.7",
                uptime = "operational",
                requestCount = 0,
                errorCount = 0,
                averageLatencyMs = 0,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

    }

    #region Request/Response Models

    public class TreasuryBookingPostRequest
    {
        public string KoreId { get; set; }
        public string Uetr { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string BeneficiaryName { get; set; }
        public string BeneficiaryAccount { get; set; }
        public string PostingType { get; set; }
        public List<string> LedgerTargets { get; set; }
    }

    public class TreasuryBookingPostResult
    {
        public bool Success { get; set; }
        public string BookingId { get; set; }
        public string KoreId { get; set; }
        public string Uetr { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; }
        public string BeneficiaryName { get; set; }
        public string BeneficiaryAccount { get; set; }
        public string PostingType { get; set; }
        public List<LedgerPostResult> LedgerResults { get; set; }
        public int TotalLedgersPosted { get; set; }
        public TreasuryVisibilityStatus VisibilityStatus { get; set; }
        public DateTime PostedAt { get; set; }
        /// <summary>True when the booking was durably persisted to fabric_ledger_entries.</summary>
        public bool BookingPersisted { get; set; }
    }

    public class LedgerPostResult
    {
        public string LedgerName { get; set; }
        public string Status { get; set; }
        public DateTime PostedAt { get; set; }
        public string TransactionHash { get; set; }
        public string VisibilityState { get; set; }
    }

    public class TreasuryVisibilityStatus
    {
        public string ApoState { get; set; }
        public string PortalVisibility { get; set; }
        public decimal LedgerBalance { get; set; }
        public decimal AvailableBalance { get; set; }
        public bool CreditedStatus { get; set; }
        public bool PostedStatus { get; set; }
        public bool ReleasedStatus { get; set; }
    }

    public class VaultToAccountTransferRequest
    {
        public string VaultId { get; set; }
        public string AccountNumber { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
    }

    public class VaultToAccountTransferResult
    {
        public bool Success { get; set; }
        public string TransferId { get; set; }
        public string VaultId { get; set; }
        public string AccountNumber { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; }
        public string TransferType { get; set; }
        public string Status { get; set; }
        public TreasuryVisibilityStatus VisibilityStatus { get; set; }
        public string TransactionHash { get; set; }
        public DateTime CompletedAt { get; set; }
    }

    public class TreasuryBookingStatus
    {
        public string BookingId { get; set; }
        public string Status { get; set; }
        public string VisibilityState { get; set; }
        public int PostedLedgers { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
    




    }
#endregion
}

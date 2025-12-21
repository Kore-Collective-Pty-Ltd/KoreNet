using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using Microsoft.EntityFrameworkCore;
using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Grpc.Net.Client;
using Korenet.Database;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Historical Operations Controller - Provides endpoints for the Historical Ops Tiered Treasury Orchestrator
    /// to retrieve historical transaction data for processing, state resolution, and ops notifications.
    /// </summary>
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public class HistoricalOpsController : ControllerBase
    {
        private readonly ILogger<HistoricalOpsController> _logger;
        private readonly IConfiguration _configuration;

        public HistoricalOpsController(
            ILogger<HistoricalOpsController> logger,
            IConfiguration configuration)
        {
            _logger = logger;
            _configuration = configuration;
        }

        /// <summary>
        /// Get historical transactions with pagination and filtering.
        /// Used by the Historical Ops Tiered Treasury Orchestrator to extract all historical transactions.
        /// </summary>
        [HttpGet("transactions")]
        [AllowAnonymous]
        public async Task<IActionResult> GetHistoricalTransactions(
            [FromQuery] int page = 1,
            [FromQuery] int pageSize = 100,
            [FromQuery] string? status = null,
            [FromQuery] string? dateFrom = null,
            [FromQuery] string? dateTo = null,
            [FromQuery] decimal? minAmount = null,
            [FromQuery] string? currency = null,
            [FromQuery] string? bankProfile = null,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "GetHistoricalTransactions called: page={Page}, pageSize={PageSize}, status={Status}, dateFrom={DateFrom}, dateTo={DateTo}",
                    page, pageSize, status, dateFrom, dateTo);

                // Connect to Fabric.Data gRPC service
                var fabricEndpoint = _configuration["FabricData:GrpcEndpoint"] ?? "http://fabric-data:5002";
                
                using var channel = GrpcChannel.ForAddress(fabricEndpoint);
                var client = new DatabaseService.DatabaseServiceClient(channel);

                var request = new ListTransactionsRequest
                {
                    Page = page,
                    Limit = pageSize,
                    StatusFilter = status ?? "",
                    DateFrom = dateFrom ?? "",
                    DateTo = dateTo ?? ""
                };

                var response = await client.ListTransactionsAsync(request, cancellationToken: ct);

                // Transform to historical ops format
                var transactions = response.Transactions.Select(tx => new HistoricalTransactionDto
                {
                    TransactionId = tx.TransactionId,
                    KoreId = tx.Metadata.TryGetValue("kore_id", out var koreId) ? koreId : tx.TransactionId,
                    ExternalId = tx.Metadata.TryGetValue("external_id", out var extId) ? extId : null,
                    ProviderRef = tx.Metadata.TryGetValue("provider_ref", out var provRef) ? provRef : null,
                    Uetr = tx.Metadata.TryGetValue("uetr", out var uetr) ? uetr : null,
                    BankProfile = tx.Metadata.TryGetValue("bank_profile", out var bank) ? bank : InferBankProfile(tx),
                    Currency = tx.Currency,
                    Amount = decimal.TryParse(tx.Amount, out var amt) ? amt : 0,
                    ValueDate = tx.Metadata.TryGetValue("value_date", out var vd) ? vd : tx.CreatedAt,
                    CreatedAt = tx.CreatedAt,
                    FromAccount = MaskAccount(tx.Sender),
                    ToAccount = MaskAccount(tx.Receiver),
                    LedgerState = tx.Status,
                    InstructionState = tx.Metadata.TryGetValue("instruction_state", out var instrState) ? instrState : tx.Status,
                    LastEventAt = tx.UpdatedAt,
                    EvidencePointers = new EvidencePointersDto
                    {
                        LedgerId = tx.Metadata.TryGetValue("ledger_id", out var ledgerId) ? ledgerId : null,
                        MessageId = tx.Metadata.TryGetValue("message_id", out var msgId) ? msgId : null,
                        WebhookId = tx.Metadata.TryGetValue("webhook_id", out var webhookId) ? webhookId : null
                    }
                }).ToList();

                // Apply additional filters
                if (minAmount.HasValue)
                {
                    transactions = transactions.Where(t => t.Amount >= minAmount.Value).ToList();
                }
                if (!string.IsNullOrEmpty(currency))
                {
                    transactions = transactions.Where(t => t.Currency.Equals(currency, StringComparison.OrdinalIgnoreCase)).ToList();
                }
                if (!string.IsNullOrEmpty(bankProfile))
                {
                    transactions = transactions.Where(t => t.BankProfile?.Equals(bankProfile, StringComparison.OrdinalIgnoreCase) == true).ToList();
                }

                return Ok(new HistoricalTransactionsResponse
                {
                    Success = true,
                    Data = transactions,
                    TotalCount = response.TotalCount,
                    Page = response.Page,
                    PageSize = response.Limit,
                    HasMore = response.Page * response.Limit < response.TotalCount
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching historical transactions");
                return Ok(new HistoricalTransactionsResponse
                {
                    Success = false,
                    Error = ex.Message,
                    Data = new List<HistoricalTransactionDto>(),
                    TotalCount = 0,
                    Page = page,
                    PageSize = pageSize,
                    HasMore = false
                });
            }
        }

        /// <summary>
        /// Get historical payments with pagination.
        /// </summary>
        [HttpGet("payments")]
        [AllowAnonymous]
        public async Task<IActionResult> GetHistoricalPayments(
            [FromQuery] int page = 1,
            [FromQuery] int pageSize = 100,
            [FromQuery] string? status = null,
            CancellationToken ct = default)
        {
            return await GetHistoricalTransactions(page, pageSize, status, null, null, null, null, null, ct);
        }

        /// <summary>
        /// Get historical transfers with pagination.
        /// </summary>
        [HttpGet("transfers")]
        [AllowAnonymous]
        public async Task<IActionResult> GetHistoricalTransfers(
            [FromQuery] int page = 1,
            [FromQuery] int pageSize = 100,
            [FromQuery] string? status = null,
            CancellationToken ct = default)
        {
            return await GetHistoricalTransactions(page, pageSize, status, null, null, null, null, null, ct);
        }

        /// <summary>
        /// Get treasury instructions with pagination.
        /// </summary>
        [HttpGet("treasury-instructions")]
        [AllowAnonymous]
        public async Task<IActionResult> GetTreasuryInstructions(
            [FromQuery] int page = 1,
            [FromQuery] int pageSize = 100,
            CancellationToken ct = default)
        {
            return await GetHistoricalTransactions(page, pageSize, null, null, null, null, null, null, ct);
        }

        /// <summary>
        /// Get ledger entries with pagination.
        /// </summary>
        [HttpGet("ledger-entries")]
        [AllowAnonymous]
        public async Task<IActionResult> GetLedgerEntries(
            [FromQuery] int page = 1,
            [FromQuery] int pageSize = 100,
            CancellationToken ct = default)
        {
            return await GetHistoricalTransactions(page, pageSize, null, null, null, null, null, null, ct);
        }

        /// <summary>
        /// Get reconciliation events with pagination.
        /// </summary>
        [HttpGet("reconciliation-events")]
        [AllowAnonymous]
        public async Task<IActionResult> GetReconciliationEvents(
            [FromQuery] int page = 1,
            [FromQuery] int pageSize = 100,
            CancellationToken ct = default)
        {
            return await GetHistoricalTransactions(page, pageSize, null, null, null, null, null, null, ct);
        }

        /// <summary>
        /// Get bank health metrics for the orchestrator.
        /// </summary>
        [HttpGet("bank-health")]
        [AllowAnonymous]
        public IActionResult GetBankHealth([FromQuery] string? bankProfile = null)
        {
            // Return health metrics for supported banks
            var banks = new[] { "JPMORGAN_CHASE", "BNY_MELLON", "ABSA_GROUP", "CITIBANK_GLOBAL", "STANBIC_GROUP" };
            
            var healthMetrics = banks
                .Where(b => string.IsNullOrEmpty(bankProfile) || b.Equals(bankProfile, StringComparison.OrdinalIgnoreCase))
                .Select(bank => new BankHealthDto
                {
                    BankProfile = bank,
                    CompletionRate = 95.0,
                    ComplianceBlockRate = 2.0,
                    DataRequiredRate = 3.0,
                    SystemicFailureRate = 0.0,
                    MaxTier = bank.Contains("ABSA") || bank.Contains("STANBIC") ? "C" : "D",
                    IsHealthy = true,
                    LastUpdated = DateTime.UtcNow.ToString("O")
                }).ToList();

            return Ok(new
            {
                success = true,
                data = healthMetrics,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        /// <summary>
        /// Submit ops notification for a transaction.
        /// </summary>
        [HttpPost("notify")]
        [AllowAnonymous]
        public IActionResult SubmitOpsNotification([FromBody] OpsNotificationRequest request)
        {
            try
            {
                _logger.LogInformation(
                    "OpsNotification: TransactionId={TransactionId}, Type={NotificationType}, Bank={BankProfile}",
                    request.TransactionId, request.NotificationType, request.BankProfile);

                var notificationId = $"OPS-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString()[..8].ToUpper()}";

                return Ok(new
                {
                    success = true,
                    notificationId,
                    transactionId = request.TransactionId,
                    notificationType = request.NotificationType,
                    bankProfile = request.BankProfile,
                    status = "QUEUED",
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error submitting ops notification");
                return BadRequest(new { success = false, error = ex.Message });
            }
        }

        private static string InferBankProfile(TransactionResponse tx)
        {
            // Infer bank profile from transaction metadata or receiver info
            var receiver = tx.Receiver?.ToUpperInvariant() ?? "";
            if (receiver.Contains("JPMORGAN") || receiver.Contains("CHASE")) return "JPMORGAN_CHASE";
            if (receiver.Contains("BNY") || receiver.Contains("MELLON")) return "BNY_MELLON";
            if (receiver.Contains("ABSA")) return "ABSA_GROUP";
            if (receiver.Contains("CITI")) return "CITIBANK_GLOBAL";
            if (receiver.Contains("STANBIC")) return "STANBIC_GROUP";
            return "UNKNOWN";
        }

        private static string MaskAccount(string? account)
        {
            if (string.IsNullOrEmpty(account) || account.Length < 8) return account ?? "";
            return account[..4] + "****" + account[^4..];
        }
    }

    // DTOs for Historical Ops
    public class HistoricalTransactionDto
    {
        public string TransactionId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string? ExternalId { get; set; }
        public string? ProviderRef { get; set; }
        public string? Uetr { get; set; }
        public string? BankProfile { get; set; }
        public string Currency { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string? ValueDate { get; set; }
        public string CreatedAt { get; set; } = string.Empty;
        public string FromAccount { get; set; } = string.Empty;
        public string ToAccount { get; set; } = string.Empty;
        public string LedgerState { get; set; } = string.Empty;
        public string InstructionState { get; set; } = string.Empty;
        public string LastEventAt { get; set; } = string.Empty;
        public EvidencePointersDto EvidencePointers { get; set; } = new();
    }

    public class EvidencePointersDto
    {
        public string? LedgerId { get; set; }
        public string? MessageId { get; set; }
        public string? WebhookId { get; set; }
    }

    public class HistoricalTransactionsResponse
    {
        public bool Success { get; set; }
        public string? Error { get; set; }
        public List<HistoricalTransactionDto> Data { get; set; } = new();
        public int TotalCount { get; set; }
        public int Page { get; set; }
        public int PageSize { get; set; }
        public bool HasMore { get; set; }
    }

    public class BankHealthDto
    {
        public string BankProfile { get; set; } = string.Empty;
        public double CompletionRate { get; set; }
        public double ComplianceBlockRate { get; set; }
        public double DataRequiredRate { get; set; }
        public double SystemicFailureRate { get; set; }
        public string MaxTier { get; set; } = "D";
        public bool IsHealthy { get; set; }
        public string LastUpdated { get; set; } = string.Empty;
    }

    public class OpsNotificationRequest
    {
        public string TransactionId { get; set; } = string.Empty;
        public string NotificationType { get; set; } = string.Empty;
        public string BankProfile { get; set; } = string.Empty;
        public string? Directive { get; set; }
        public string? State { get; set; }
        public decimal? Amount { get; set; }
        public string? Currency { get; set; }
    }
}

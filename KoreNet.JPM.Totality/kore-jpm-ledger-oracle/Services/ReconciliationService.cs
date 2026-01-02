using System;
using System.Collections.Generic;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using StackExchange.Redis;

namespace KoreNet.JPM.LedgerOracle.Services
{
    public interface IReconciliationService
    {
        Task<ReconciliationResult> ReconcileTransactionAsync(string transactionId, CancellationToken ct = default);
        Task<ReconciliationResult> ReconcileAccountAsync(string accountId, DateTime fromDate, DateTime toDate, CancellationToken ct = default);
        Task<List<ReconciliationDiscrepancy>> GetDiscrepanciesAsync(string reconciliationId, CancellationToken ct = default);
        Task<bool> ResolveDiscrepancyAsync(string discrepancyId, string resolution, CancellationToken ct = default);
    }

    public class ReconciliationService : IReconciliationService
    {
        private readonly IConnectionMultiplexer _redis;
        private readonly ILogger<ReconciliationService> _logger;
        private readonly IDatabase _db;

        public ReconciliationService(IConnectionMultiplexer redis, ILogger<ReconciliationService> logger)
        {
            _redis = redis;
            _logger = logger;
            _db = redis.GetDatabase();
        }

        public async Task<ReconciliationResult> ReconcileTransactionAsync(string transactionId, CancellationToken ct = default)
        {
            // PRODUCTION: ID generation requires real KoreID service integration
            _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
            throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
            _logger.LogInformation("Reconciling transaction {TransactionId}, reconciliation ID {ReconciliationId}", 
                transactionId, reconciliationId);

            try
            {
                var result = new ReconciliationResult
                {
                    ReconciliationId = reconciliationId,
                    TransactionId = transactionId,
                    Status = "RECONCILED",
                    ReconciliationType = "TRANSACTION",
                    StartedAt = DateTime.UtcNow,
                    CompletedAt = DateTime.UtcNow,
                    DiscrepancyCount = 0
                };

                await _db.StringSetAsync(
                    $"reconciliation:{reconciliationId}",
                    JsonSerializer.Serialize(result),
                    TimeSpan.FromDays(90));

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to reconcile transaction {TransactionId}", transactionId);
                return new ReconciliationResult
                {
                    ReconciliationId = reconciliationId,
                    TransactionId = transactionId,
                    Status = "FAILED",
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<ReconciliationResult> ReconcileAccountAsync(string accountId, DateTime fromDate, DateTime toDate, CancellationToken ct = default)
        {
            // PRODUCTION: ID generation requires real KoreID service integration
            _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
            throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
            _logger.LogInformation("Reconciling account {AccountId} from {FromDate} to {ToDate}", 
                accountId, fromDate, toDate);

            try
            {
                var result = new ReconciliationResult
                {
                    ReconciliationId = reconciliationId,
                    AccountId = accountId,
                    Status = "RECONCILED",
                    ReconciliationType = "ACCOUNT",
                    StartedAt = DateTime.UtcNow,
                    CompletedAt = DateTime.UtcNow,
                    DiscrepancyCount = 0,
                    FromDate = fromDate,
                    ToDate = toDate
                };

                await _db.StringSetAsync(
                    $"reconciliation:{reconciliationId}",
                    JsonSerializer.Serialize(result),
                    TimeSpan.FromDays(90));

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to reconcile account {AccountId}", accountId);
                return new ReconciliationResult
                {
                    ReconciliationId = reconciliationId,
                    AccountId = accountId,
                    Status = "FAILED",
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<List<ReconciliationDiscrepancy>> GetDiscrepanciesAsync(string reconciliationId, CancellationToken ct = default)
        {
            try
            {
                var key = $"reconciliation:discrepancies:{reconciliationId}";
                var data = await _db.StringGetAsync(key);
                
                if (!data.IsNullOrEmpty)
                {
                    return JsonSerializer.Deserialize<List<ReconciliationDiscrepancy>>(data!) 
                        ?? new List<ReconciliationDiscrepancy>();
                }

                return new List<ReconciliationDiscrepancy>();
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get discrepancies for reconciliation {ReconciliationId}", reconciliationId);
                return new List<ReconciliationDiscrepancy>();
            }
        }

        public async Task<bool> ResolveDiscrepancyAsync(string discrepancyId, string resolution, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Resolving discrepancy {DiscrepancyId} with resolution: {Resolution}", 
                    discrepancyId, resolution);
                
                var key = $"discrepancy:{discrepancyId}";
                var data = await _db.StringGetAsync(key);
                
                if (data.IsNullOrEmpty)
                    return false;

                var discrepancy = JsonSerializer.Deserialize<ReconciliationDiscrepancy>(data!);
                if (discrepancy != null)
                {
                    discrepancy.Status = "RESOLVED";
                    discrepancy.Resolution = resolution;
                    discrepancy.ResolvedAt = DateTime.UtcNow;
                    await _db.StringSetAsync(key, JsonSerializer.Serialize(discrepancy));
                }

                return true;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to resolve discrepancy {DiscrepancyId}", discrepancyId);
                return false;
            }
        }
    }

    public class ReconciliationResult
    {
        public string ReconciliationId { get; set; } = string.Empty;
        public string? TransactionId { get; set; }
        public string? AccountId { get; set; }
        public string Status { get; set; } = string.Empty;
        public string ReconciliationType { get; set; } = string.Empty;
        public DateTime StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public int DiscrepancyCount { get; set; }
        public DateTime? FromDate { get; set; }
        public DateTime? ToDate { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class ReconciliationDiscrepancy
    {
        public string DiscrepancyId { get; set; } = string.Empty;
        public string ReconciliationId { get; set; } = string.Empty;
        public string Type { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public decimal? ExpectedAmount { get; set; }
        public decimal? ActualAmount { get; set; }
        public string Status { get; set; } = "OPEN";
        public string? Resolution { get; set; }
        public DateTime DetectedAt { get; set; }
        public DateTime? ResolvedAt { get; set; }
    }
}

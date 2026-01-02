using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.RetroOps.Models;

namespace Common.Fabric.RetroOps.Watchdog
{
    public interface IOpsVisibilityWatchdog
    {
        Task StartAsync(CancellationToken cancellationToken = default);
        Task StopAsync(CancellationToken cancellationToken = default);
        Task<WatchdogRunResult> RunOnceAsync(CancellationToken cancellationToken = default);
        WatchdogStatus GetStatus();
    }

    public class WatchdogRunResult
    {
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
        public DateTime StartedAt { get; set; } = DateTime.UtcNow;
        public DateTime? CompletedAt { get; set; }
        public int TransactionsChecked { get; set; }
        public int TransactionsReconciled { get; set; }
        public int TransactionsFailed { get; set; }
        public int TransactionsSentToDlq { get; set; }
        public List<WatchdogTransactionResult> Results { get; set; } = new();
    }

    public class WatchdogTransactionResult
    {
        public string TxId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string VisibilityStatus { get; set; } = string.Empty;
        public int AttemptNumber { get; set; }
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
        public DateTime ProcessedAt { get; set; } = DateTime.UtcNow;
    }

    public class WatchdogStatus
    {
        public bool IsRunning { get; set; }
        public DateTime? LastRunAt { get; set; }
        public DateTime? NextRunAt { get; set; }
        public int TotalRunsCompleted { get; set; }
        public int TotalTransactionsProcessed { get; set; }
        public int TotalTransactionsReconciled { get; set; }
        public int TotalTransactionsFailed { get; set; }
    }
}

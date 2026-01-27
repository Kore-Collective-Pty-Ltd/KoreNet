using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using OmniView.Core.Models;

namespace OmniView.Core.Interfaces
{
        public interface ILedgerMergeEngine
        {
            Task<MergeResult> MergeTransactionsAsync(
                List<TransactionUnified> transactions,
                CancellationToken ct = default);
        
            Task<TransactionUnified> ReconcileTransactionAsync(
                TransactionUnified primary,
                List<TransactionUnified> secondaries,
                CancellationToken ct = default);
        
            Task<List<TransactionConflict>> DetectConflictsAsync(
                List<TransactionUnified> transactions,
                CancellationToken ct = default);
        
            Task<List<ConflictResolution>> ResolveConflictsAsync(
                List<TransactionConflict> conflicts,
                CancellationToken ct = default);
        }
    
        public class TransactionConflict
        {
            public string Field { get; set; } = string.Empty;
            public string Description { get; set; } = string.Empty;
            public List<string> Values { get; set; } = new();
            public List<string> Sources { get; set; } = new();
            public ConflictSeverity Severity { get; set; }
        }

        public class ConflictResolution
        {
            public TransactionConflict Conflict { get; set; } = new();
            public ResolutionStrategy Strategy { get; set; }
            public string? ResolvedValue { get; set; }
            public bool Resolved { get; set; }
            public bool RequiresManualReview { get; set; }
            public string? Reason { get; set; }
        }

        public enum ConflictSeverity
        {
            Low,
            Medium,
            High,
            Critical
        }

        public enum ResolutionStrategy
        {
            UseHighestPriority,
            UseMostRecent,
            UseHighestValue,
            UseHighestVisibility,
            UseHighestStatus,
            ManualReview
        }

        public class MergeResult
        {
            // PRODUCTION: ID generation requires real KoreID service integration
            // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
            public bool Success { get; set; }
            public string? ErrorMessage { get; set; }
        
            public List<TransactionUnified> MergedTransactions { get; set; } = new();
            public int TotalSourceRecords { get; set; }
            public int UniqueTransactions { get; set; }
            public int DuplicatesFound { get; set; }
            public int ConflictsDetected { get; set; }
            public int ConflictsResolved { get; set; }
        
            public List<ConflictResolution> UnresolvedConflicts { get; set; } = new();
            public List<string> AuditTrail { get; set; } = new();
        
            public TimeSpan Duration { get; set; }
            public DateTime MergedAt { get; set; } = DateTime.UtcNow;
        }
}

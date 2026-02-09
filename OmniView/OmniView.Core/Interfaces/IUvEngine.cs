using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using OmniView.Core.Models;

namespace OmniView.Core.Interfaces
{
        public interface IUvEngine
        {
            Task<UvBroadcastResult> BroadcastTransactionAsync(
                TransactionUnified transaction,
                List<string>? targetSystems = null,
                CancellationToken ct = default);
        
            Task<List<UvBroadcastResult>> BroadcastBatchAsync(
                List<TransactionUnified> transactions,
                List<string>? targetSystems = null,
                CancellationToken ct = default);
        
            Task<UvEvent> EmitEventAsync(
                string eventType,
                string transactionId,
                Dictionary<string, object>? eventData = null,
                CancellationToken ct = default);
        
            Task<UvSubscriptionResult> SubscribeAsync(
                string subscriptionId,
                List<string> eventTypes,
                string callbackUrl,
                CancellationToken ct = default);
        
            Task<UvQueryResult> QueryEventsAsync(
                UvEventQuery query,
                CancellationToken ct = default);
        
            Task<UvSystemStatus> GetSystemStatusAsync(
                CancellationToken ct = default);
        }

        public class UvBroadcastResult
        {
            // PRODUCTION: ID generation requires real KoreID service integration
            // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
            public string TransactionId { get; set; } = string.Empty;
            public bool Success { get; set; }
            public string? ErrorMessage { get; set; }
        
            public int TotalTargets { get; set; }
            public int SuccessfulBroadcasts { get; set; }
            public int FailedBroadcasts { get; set; }
        
            public List<string> TargetSystems { get; set; } = new();
            public Dictionary<string, UvTargetBroadcastStatus> TargetStatus { get; set; } = new();
            public Dictionary<string, bool> TargetResults { get; set; } = new();
            public List<string> SuccessfulTargets { get; set; } = new();
            public List<string> FailedTargets { get; set; } = new();
        
            public TimeSpan Duration { get; set; }
            public DateTime BroadcastedAt { get; set; } = DateTime.UtcNow;
        }

    
        public class UvEvent
        {
            // PRODUCTION: ID generation requires real KoreID service integration
            // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
            public string EventType { get; set; } = string.Empty;
            public string? TransactionId { get; set; }
            public string? AccountId { get; set; }
            public string? VaultId { get; set; }
        
            public string Source { get; set; } = "OmniView";
            public DateTime Timestamp { get; set; } = DateTime.UtcNow;
            public Dictionary<string, object> Data { get; set; } = new();
        
            public bool Acknowledged { get; set; }
            // PRODUCTION: ID generation requires real KoreID service integration
            // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
        }

        public class UvSubscriptionResult
        {
            public bool Success { get; set; }
            public string? ErrorMessage { get; set; }
        
            // PRODUCTION: ID generation requires real KoreID service integration
            // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
            public List<string> EventTypes { get; set; } = new();
            public string CallbackUrl { get; set; } = string.Empty;
        
            public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        }

        public class UvEventQuery
        {
            public DateTime? FromDate { get; set; }
            public DateTime? ToDate { get; set; }
            public List<string>? EventTypes { get; set; }
            public string? TransactionId { get; set; }
            public string? AccountId { get; set; }
            public string? VaultId { get; set; }
            public string? Source { get; set; }
            public int? Limit { get; set; }
            public int Offset { get; set; } = 0;
        }

        public class UvQueryResult
        {
            public bool Success { get; set; }
            public string? ErrorMessage { get; set; }
        
            public UvEventQuery Query { get; set; } = new();
            public List<UvEvent> Events { get; set; } = new();
            public int TotalCount { get; set; }
            public int ReturnedCount { get; set; }
            public bool HasMore { get; set; }
            public DateTime ExecutedAt { get; set; } = DateTime.UtcNow;
        }

        public class UvSystemStatus
        {
            public bool IsHealthy { get; set; }
            public string? ErrorMessage { get; set; }
            public DateTime CheckedAt { get; set; } = DateTime.UtcNow;
        
            public string? Version { get; set; }
            public TimeSpan? Uptime { get; set; }
        
            public Dictionary<string, UvTargetSystemStatus> TargetSystemStatus { get; set; } = new();
        }

        public class UvTargetSystemStatus
        {
            public string SystemName { get; set; } = string.Empty;
            public bool IsConnected { get; set; }
            public DateTime LastHeartbeat { get; set; } = DateTime.UtcNow;
        }
    
        public class UvTargetBroadcastStatus
        {
            public string TargetSystem { get; set; } = string.Empty;
            public bool Success { get; set; }
            public string? ErrorMessage { get; set; }
            public DateTime AttemptedAt { get; set; } = DateTime.UtcNow;
            public DateTime? AcknowledgedAt { get; set; }
        }
}

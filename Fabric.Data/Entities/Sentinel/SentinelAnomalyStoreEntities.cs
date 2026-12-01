using System;

namespace Fabric.Data.Entities.Sentinel
{
    /// <summary>
    /// Sentinel anomaly document store. Maps the existing
    /// <c>fabric.sentinel_*</c> tables created by db/azure-sql/002_fabric_api_parity.sql.
    /// </summary>
    public class SentinelAnomalyEntity
    {
        public int Id { get; set; }
        public string AnomalyId { get; set; } = string.Empty;
        public string? EpochId { get; set; }
        public string? VaultId { get; set; }
        public string AnomalyType { get; set; } = string.Empty;
        public string Severity { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string? Description { get; set; }
        public DateTime DetectedAt { get; set; }
        public string? EvidenceJson { get; set; }
    }

    public class SentinelPendingTransactionEntity
    {
        public int Id { get; set; }
        public string VaultId { get; set; } = string.Empty;
        public string EpochId { get; set; } = string.Empty;
        public string EvidenceJson { get; set; } = string.Empty;
    }

    public class SentinelTransactionStateEntity
    {
        public string TransactionId { get; set; } = string.Empty;
        public string StateJson { get; set; } = string.Empty;
    }

    public class SentinelLockStateEntity
    {
        public string TransactionId { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public string StateJson { get; set; } = string.Empty;
    }

    public class SentinelBalanceStateEntity
    {
        public int Id { get; set; }
        public string VaultId { get; set; } = string.Empty;
        public DateTime RecordedAt { get; set; }
        public string StateJson { get; set; } = string.Empty;
    }
}

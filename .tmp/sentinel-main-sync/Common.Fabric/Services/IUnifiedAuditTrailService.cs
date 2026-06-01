using System;
using System.Collections.Generic;
using System.Threading.Tasks;

namespace Common.Fabric.Services
{
    public interface IUnifiedAuditTrailService
    {
        Task<UnifiedAuditEntry> CreateAuditEntryAsync(UnifiedAuditRequest request);
        Task<UnifiedAuditEntry> GetAuditEntryAsync(string auditId);
        Task<UnifiedAuditEntry> GetAuditEntryByTxidAsync(string txid);
        Task<UnifiedAuditEntry> GetAuditEntryByUetrAsync(string uetr);
        Task<bool> VerifyAuditEntryAsync(string auditId);
        Task<List<UnifiedAuditEntry>> GetAuditTrailAsync(DateTime startDate, DateTime endDate);
        Task<AuditVerificationResult> VerifyAuditChainAsync();
        string GenerateUnifiedHash(string txid, string uetr, DateTime timestamp, double amount);
    }

    public class UnifiedAuditRequest
    {
        public string BitcoinTxId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public double Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string BitcoinBlockHash { get; set; } = string.Empty;
        public int BitcoinConfirmations { get; set; }
        public string SwiftReference { get; set; } = string.Empty;
        public string SwiftStatus { get; set; } = string.Empty;
        public string SenderAccount { get; set; } = string.Empty;
        public string ReceiverAccount { get; set; } = string.Empty;
        public string BridgeDirection { get; set; } = "BTC_TO_FIAT";
    }

    public class UnifiedAuditEntry
    {
        public string AuditId { get; set; } = string.Empty;
        public string BitcoinTxId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public double Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public DateTime Timestamp { get; set; }
        public string UnifiedHash { get; set; } = string.Empty;
        public string PreviousHash { get; set; } = string.Empty;
        public string ChainHash { get; set; } = string.Empty;
        public string BitcoinBlockHash { get; set; } = string.Empty;
        public int BitcoinConfirmations { get; set; }
        public string SwiftReference { get; set; } = string.Empty;
        public string SwiftStatus { get; set; } = string.Empty;
        public string SenderAccount { get; set; } = string.Empty;
        public string ReceiverAccount { get; set; } = string.Empty;
        public string BridgeDirection { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class AuditVerificationResult
    {
        public bool IsValid { get; set; }
        public int TotalEntries { get; set; }
        public int ValidEntries { get; set; }
        public List<string> InvalidEntries { get; set; } = new();
        public double ProcessingTimeMs { get; set; }
    }
}

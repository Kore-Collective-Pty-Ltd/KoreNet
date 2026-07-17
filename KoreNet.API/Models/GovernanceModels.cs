using System;
using System.Collections.Generic;

namespace KoreNet.API.Models
{
    public class ULLAuditRecord
    {
        public string RecordId { get; set; } = string.Empty;
        public string EntityId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string Action { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public DateTime Timestamp { get; set; } = DateTime.UtcNow;
        public string ImmutableHash { get; set; } = string.Empty;
        public bool IsImmutable { get; set; }
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class GovernanceResult
    {
        public bool Success { get; set; }
        public string RecordId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
        public string ImmutableHash { get; set; } = string.Empty;
    }

    public class FinalSettlementGovernanceRequest
    {
        public string SettlementId { get; set; } = string.Empty;
        public decimal TotalAmount { get; set; }
        public string ComplianceStatus { get; set; } = string.Empty;
        public List<string> ParticipantIds { get; set; } = new();
    }
}

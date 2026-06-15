using System.Collections.Generic;

namespace Common.Fabric.Models
{
    public class ComplianceRequest
    {
        public string EntityId { get; set; } = string.Empty;
        public string EntityName { get; set; } = string.Empty;
        public string ComplianceType { get; set; } = string.Empty;
        public string RequestedBy { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Jurisdiction { get; set; } = string.Empty;
        public string OperationType { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string Region { get; set; } = string.Empty;
        public string CounterpartyType { get; set; } = string.Empty;
        public Dictionary<string, string> KycData { get; set; } = new();
    }
}

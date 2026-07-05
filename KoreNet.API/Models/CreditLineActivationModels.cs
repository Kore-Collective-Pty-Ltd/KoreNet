using System;
using System.Collections.Generic;

namespace KoreNet.API.Models
{
    public class CreditLineActivationRequest
    {
        public string Bank { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string AccountHolder { get; set; } = string.Empty;
        public decimal CreditLineAmount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public string PairingId { get; set; } = string.Empty;
        public bool ForceActivation { get; set; } = false;
    }

    public class CreditLineActivationResult
    {
        public bool Success { get; set; }
        public string Bank { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public decimal CreditLineAmount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string ActivationId { get; set; } = string.Empty;
        public string BankSideStatus { get; set; } = string.Empty; // "ACTIVE", "PENDING_BANK_ACTIVATION"
        public string KoreNetSideStatus { get; set; } = string.Empty; // "ENABLED", "DISABLED"
        public string UniversalLickSignature { get; set; } = string.Empty;
        public string SovereignLickSignature { get; set; } = string.Empty;
        public string Timestamp { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class BulkCreditLineActivationRequest
    {
        public List<string> Banks { get; set; } = new();
        public bool ForceActivation { get; set; } = false;
    }

    public class BulkCreditLineActivationResult
    {
        public bool Success { get; set; }
        public List<CreditLineActivationResult> Results { get; set; } = new();
        public string ConsolidatedActivationId { get; set; } = string.Empty;
        public string Timestamp { get; set; } = string.Empty;
        public Dictionary<string, object> Summary { get; set; } = new();
    }

    public class CreditLineStatusRequest
    {
        public string Bank { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
    }

    public class CreditLineStatusResult
    {
        public bool Success { get; set; }
        public string Bank { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public decimal CreditLineAmount { get; set; }
        public decimal AvailableCredit { get; set; }
        public decimal UtilizedCredit { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string BankSideStatus { get; set; } = string.Empty;
        public string KoreNetSideStatus { get; set; } = string.Empty;
        public DateTime LastActivationDate { get; set; }
        public string RelationshipManager { get; set; } = string.Empty;
        public Dictionary<string, object> Metadata { get; set; } = new();
    }
}

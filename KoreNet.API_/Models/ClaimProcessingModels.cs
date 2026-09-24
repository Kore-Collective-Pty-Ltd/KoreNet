using System;
using System.Collections.Generic;

namespace KoreNet.API.Models
{
    public class ClaimProcessingRequest
    {
        public string ClaimId { get; set; } = string.Empty;
        public string ObligeeId { get; set; } = string.Empty;
        public string ObligeeKoreId { get; set; } = string.Empty;
        public string LenderId { get; set; } = string.Empty;
        public string LenderKoreId { get; set; } = string.Empty;
        public string BiometricHash { get; set; } = string.Empty;
        public decimal ObligeeAmount { get; set; }
        public decimal LenderAmount { get; set; }
        public decimal TotalAmount => ObligeeAmount + LenderAmount;
        public string Currency { get; set; } = "USD";
        public string ClaimType { get; set; } = string.Empty;
        public string PolicyNumber { get; set; } = string.Empty;
        public string Jurisdiction { get; set; } = "GLOBAL";
        public DateTime InitiatedAt { get; set; } = DateTime.UtcNow;
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class ClaimProcessingResult
    {
        public bool Success { get; set; }
        public string ClaimId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string BiometricValidationId { get; set; } = string.Empty;
        public string ComplianceStatus { get; set; } = string.Empty;
        public string SettlementId { get; set; } = string.Empty;
        public string SubrogationId { get; set; } = string.Empty;
        public string GovernanceRecordId { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
        public decimal ObligeeAmount { get; set; }
        public decimal LenderAmount { get; set; }
        public decimal TotalAmount { get; set; }
        public DateTime ProcessedAt { get; set; } = DateTime.UtcNow;
        public List<string> ProcessingSteps { get; set; } = new();
    }

    public class BiometricValidationRequest
    {
        public string EntityId { get; set; } = string.Empty;
        public string BiometricData { get; set; } = string.Empty;
        public string ValidationType { get; set; } = string.Empty;
        public string ClaimId { get; set; } = string.Empty;
    }

    public class BiometricValidationResult
    {
        public bool Success { get; set; }
        public string ValidationId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public double ConfidenceScore { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class DualBiometricClaimRequest
    {
        public string ObligeeId { get; set; } = string.Empty;
        public string LenderId { get; set; } = string.Empty;
        public string ObligeeBiometricData { get; set; } = string.Empty;
        public string LenderBiometricData { get; set; } = string.Empty;
        public decimal ObligeeAmount { get; set; }
        public decimal LenderAmount { get; set; }
        public string Currency { get; set; } = "USD";
    }
}

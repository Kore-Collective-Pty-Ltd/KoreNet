using System;
using System.Collections.Generic;

namespace KoreNet.API.Models
{
    // ACH Direct Debit Request
    public class WellsFargoAchDirectDebitRequest
    {
        public string SourceAccountNumber { get; set; } = string.Empty;
        public string SourceRoutingNumber { get; set; } = "121000248";
        public string BeneficiaryName { get; set; } = string.Empty;
        public string BeneficiaryAccountNumber { get; set; } = string.Empty;
        public string BeneficiaryRoutingNumber { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string? RemittanceInfo { get; set; }
        public string? Reference { get; set; }
        public string? VaultId { get; set; }
        public string SettlementSpeed { get; set; } = "SAME_DAY";
        public List<string>? AuthorizedSigners { get; set; }
    }

    public class WellsFargoAchDirectDebitResult
    {
        public bool Success { get; set; }
        public string OperationKoreId { get; set; } = string.Empty;
        public string PaymentId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string TraceNumber { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string SourceAccount { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public string SettlementSpeed { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string? AchBatchId { get; set; }
        public string? LickSignature { get; set; }
        public string? UllBroadcastId { get; set; }
        public DateTime ExecutedAt { get; set; }
        public string? Error { get; set; }
    }

    // ACH Payment Status
    public class WellsFargoAchPaymentStatusRequest
    {
        public string PaymentId { get; set; } = string.Empty;
        public string? TraceNumber { get; set; }
    }

    public class WellsFargoAchPaymentStatusResult
    {
        public bool Success { get; set; }
        public string PaymentId { get; set; } = string.Empty;
        public string TraceNumber { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string SettlementStatus { get; set; } = string.Empty;
        public DateTime? SettledAt { get; set; }
        public string? ReturnCode { get; set; }
        public string? ReturnReason { get; set; }
        public DateTime QueriedAt { get; set; }
        public string? Error { get; set; }
    }

    // ACH Batch Submission
    public class WellsFargoAchBatchRequest
    {
        public string BatchDescription { get; set; } = string.Empty;
        public string SourceAccountNumber { get; set; } = string.Empty;
        public string SourceRoutingNumber { get; set; } = "121000248";
        public string SettlementSpeed { get; set; } = "SAME_DAY";
        public List<WellsFargoAchBatchItem> Items { get; set; } = new();
    }

    public class WellsFargoAchBatchItem
    {
        public string BeneficiaryName { get; set; } = string.Empty;
        public string BeneficiaryAccountNumber { get; set; } = string.Empty;
        public string BeneficiaryRoutingNumber { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string? Reference { get; set; }
    }

    public class WellsFargoAchBatchResult
    {
        public bool Success { get; set; }
        public string OperationKoreId { get; set; } = string.Empty;
        public string BatchId { get; set; } = string.Empty;
        public int TotalItems { get; set; }
        public decimal TotalAmount { get; set; }
        public string Currency { get; set; } = "USD";
        public string Status { get; set; } = string.Empty;
        public List<WellsFargoAchDirectDebitResult> ItemResults { get; set; } = new();
        public string? LickSignature { get; set; }
        public string? UllBroadcastId { get; set; }
        public DateTime SubmittedAt { get; set; }
        public string? Error { get; set; }
    }

    // Vault-to-Account ACH Transfer
    public class WellsFargoVaultToAccountRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public string BeneficiaryAccountNumber { get; set; } = string.Empty;
        public string BeneficiaryRoutingNumber { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string? RemittanceInfo { get; set; }
        public string SettlementSpeed { get; set; } = "SAME_DAY";
    }

    public class WellsFargoVaultToAccountResult
    {
        public bool Success { get; set; }
        public string OperationKoreId { get; set; } = string.Empty;
        public string PaymentId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string TraceNumber { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public string EscrowId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string? LickSignature { get; set; }
        public string? UllBroadcastId { get; set; }
        public DateTime ExecutedAt { get; set; }
        public string? Error { get; set; }
    }

    // Webhook callback from Wells Fargo
    public class WellsFargoAchWebhookPayload
    {
        public string PaymentId { get; set; } = string.Empty;
        public string TraceNumber { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string? ReturnCode { get; set; }
        public string? ReturnReason { get; set; }
        public DateTime EventTimestamp { get; set; }
        public string? BatchId { get; set; }
    }
}

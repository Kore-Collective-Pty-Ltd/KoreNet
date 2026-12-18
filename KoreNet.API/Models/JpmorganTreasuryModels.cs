using System;

namespace KoreNet.API.Models
{
    /// <summary>
    /// Payment order submitted by the runbook executor for a GlobalPI
    /// ledger-sync instruction. The sender account is resolved server-side
    /// from the Key Vault reference in SenderAccountSecretRef — the raw
    /// account number never traverses the executor.
    /// </summary>
    public class JpmorganTreasuryPaymentOrderRequest
    {
        public string RunbookId { get; set; } = string.Empty;
        public string InstructionId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string SenderTreasuryId { get; set; } = string.Empty;
        public string SenderAccountSecretRef { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public string BeneficiaryBank { get; set; } = string.Empty;
        public string BeneficiaryBic { get; set; } = string.Empty;
        public string BeneficiaryAccountNumber { get; set; } = string.Empty;
        public string Amount { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public string Rail { get; set; } = string.Empty;
        public string Corridor { get; set; } = string.Empty;
        public string RemittanceInfo { get; set; } = string.Empty;
    }

    /// <summary>
    /// Result returned to the runbook executor. PaymentId and BankReference
    /// are bank-issued only — this service mints neither, and reports
    /// Success=false with an UNKNOWN outcome whenever the bank response is
    /// absent, incomplete or ambiguous.
    /// </summary>
    public class JpmorganTreasuryPaymentOrderResult
    {
        public bool Success { get; set; }
        public string OperationKoreId { get; set; } = string.Empty;
        public string? PaymentId { get; set; }
        public string? BankReference { get; set; }
        public string Status { get; set; } = string.Empty;
        public string? Uetr { get; set; }
        public string? Amount { get; set; }
        public string? Currency { get; set; }
        public string? BeneficiaryAccount { get; set; }
        public string? Rail { get; set; }
        public string? Error { get; set; }
        public string? LickSignature { get; set; }
        public string? UllBroadcastId { get; set; }
        public DateTime SubmittedAt { get; set; }
    }
}

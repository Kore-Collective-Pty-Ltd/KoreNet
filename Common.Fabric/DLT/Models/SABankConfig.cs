using System;
using System.Collections.Generic;

namespace Common.Fabric.DLT.Models
{
    public class SABankConfig
    {
        public string BankId { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public string BranchCode { get; set; } = string.Empty;
        public string BranchName { get; set; } = string.Empty;
        public string BranchAddress { get; set; } = string.Empty;
        public string AccountType { get; set; } = string.Empty;
        public string RegistrationNumber { get; set; } = string.Empty;
        public string SASWITCHParticipantId { get; set; } = string.Empty;
        public bool SupportsRTGS { get; set; } = true;
        public bool SupportsSAMOS { get; set; } = true;
        public bool SupportsSASWITCH { get; set; } = true;
        public bool SupportsEFT { get; set; } = true;
        public decimal DailyTransferLimit { get; set; } = 500000000.00m;
        public decimal SingleTransactionLimit { get; set; } = 150000000.00m;
        public string RegulatoryStatus { get; set; } = "SARB_APPROVED";
        public string FICComplianceStatus { get; set; } = "COMPLIANT";
        public List<string> SupportedCurrencies { get; set; } = new() { "ZAR", "USD", "EUR", "GBP" };
        public string PrimaryColorHex { get; set; } = string.Empty;
        public string SecondaryColorHex { get; set; } = string.Empty;
        public DateTimeOffset LastComplianceCheck { get; set; } = DateTimeOffset.UtcNow;
        public bool IsActive { get; set; } = true;
    }

    public class DLTAnchorResult
    {
        public string AnchorId { get; set; } = string.Empty;
        public string AnchorHash { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string Pid { get; set; } = string.Empty;
        public string Network { get; set; } = string.Empty;
        public DateTimeOffset Timestamp { get; set; }
        public string BankId { get; set; } = string.Empty;
        public string BankSwiftCode { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string SettlementRail { get; set; } = string.Empty;
        public string ComplianceCertificate { get; set; } = string.Empty;
        public List<DLTArtifact> Artifacts { get; set; } = new();
        public bool Success { get; set; }
        public string? Error { get; set; }
        public string? CertificateJson { get; set; }
    }

    public class DLTArtifact
    {
        public string Type { get; set; } = string.Empty;
        public string Uri { get; set; } = string.Empty;
        public string Hash { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public DateTimeOffset CreatedAt { get; set; } = DateTimeOffset.UtcNow;
    }

    public class SASWITCHTransactionRequest
    {
        public string TransactionId { get; set; } = string.Empty;
        public string SourceBankId { get; set; } = string.Empty;
        public string DestinationBankId { get; set; } = string.Empty;
        public string SourceAccountNumber { get; set; } = string.Empty;
        public string DestinationAccountNumber { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string Reference { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string TransactionType { get; set; } = "EFT";
        public DateTimeOffset RequestedSettlementDate { get; set; } = DateTimeOffset.UtcNow;
        public Dictionary<string, string> AdditionalData { get; set; } = new();
    }

    public class SASWITCHTransactionResult
    {
        public string TransactionId { get; set; } = string.Empty;
        public string SwitchReference { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string StatusCode { get; set; } = string.Empty;
        public DateTimeOffset ProcessedAt { get; set; }
        public DateTimeOffset? SettledAt { get; set; }
        public string SettlementRail { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string? Error { get; set; }
        public string? AcknowledgmentCode { get; set; }
        public Dictionary<string, string> ResponseData { get; set; } = new();
    }

    public class BankRailEvidence
    {
        public string EvidenceId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string BankReference { get; set; } = string.Empty;
        public string MT103Payload { get; set; } = string.Empty;
        public string PACS008Payload { get; set; } = string.Empty;
        public string ConfirmationDocument { get; set; } = string.Empty;
        public string WebhookCorrelationId { get; set; } = string.Empty;
        public string SettlementStatus { get; set; } = string.Empty;
        public DateTimeOffset CapturedAt { get; set; } = DateTimeOffset.UtcNow;
        public List<string> AuditTrail { get; set; } = new();
    }

    public enum SASettlementRail
    {
        RTGS,
        SAMOS,
        SASWITCH,
        EFT,
        SWIFT,
        PACS
    }

    public enum SABankTransactionStatus
    {
        Initiated,
        Pending,
        Processing,
        SentToSwitch,
        Acknowledged,
        Settled,
        Completed,
        Failed,
        Rejected,
        Cancelled
    }
}

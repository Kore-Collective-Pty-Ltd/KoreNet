using System;
using System.Collections.Generic;

namespace KoreNet.API.Models
{
    // Vault Creation
    public class BofAVaultCreationRequest
    {
        public string AccountType { get; set; } = string.Empty; // "PROLOGIS" or "DSTAR"
        public decimal InitialBalance { get; set; }
        public string? Currency { get; set; } = "USD";
        public decimal? WeeklyLimit { get; set; }
        public decimal? CreditLineAmount { get; set; }
        public List<string>? AuthorizedSigners { get; set; }
    }

    public class BofAVaultCreationResult
    {
        public bool Success { get; set; }
        public string OperationKoreId { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public string KrptId { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string RoutingNumber { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public string AccountName { get; set; } = string.Empty;
        public string BankPairingId { get; set; } = string.Empty;
        public string? WalletPairingId { get; set; }
        public string? WalletAddress { get; set; }
        public CreditLineDetails? CreditLine { get; set; }
        public string UllBroadcastId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public string? Error { get; set; }
    }

    // Liquidity Pull
    public class BofALiquidityPullRequest
    {
        public string AccountType { get; set; } = string.Empty; // "PROLOGIS" or "DSTAR"
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string TargetVaultId { get; set; } = string.Empty;
    }

    public class BofALiquidityPullResult
    {
        public bool Success { get; set; }
        public string OperationKoreId { get; set; } = string.Empty;
        public string TransferId { get; set; } = string.Empty;
        public string TransferKoreId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string SourceAccount { get; set; } = string.Empty;
        public string SourceSwiftCode { get; set; } = string.Empty;
        public string TargetVaultId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime ExecutedAt { get; set; }
        public string? Error { get; set; }
    }

    // PACS.008 Generation
    public class BofAPacs008Request
    {
        public string AccountType { get; set; } = string.Empty; // "PROLOGIS" or "DSTAR"
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string BeneficiaryName { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string BeneficiarySwift { get; set; } = string.Empty;
        public string? RemittanceInfo { get; set; }
        public string? Uetr { get; set; }
    }

    public class BofAPacs008Result
    {
        public bool Success { get; set; }
        public string OperationKoreId { get; set; } = string.Empty;
        public string MessageId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string Pacs008Xml { get; set; } = string.Empty;
        public string Pacs008Path { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public string? Error { get; set; }
    }

    // Wallet Broadcasting
    public class BofABroadcastRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public string WalletAddress { get; set; } = string.Empty;
        public string? TransactionHash { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string? Blockchain { get; set; } = "ethereum";
    }

    public class BofABroadcastResult
    {
        public bool Success { get; set; }
        public string OperationKoreId { get; set; } = string.Empty;
        public string BroadcastId { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public string WalletAddress { get; set; } = string.Empty;
        public DateTime BroadcastedAt { get; set; }
        public string? Error { get; set; }
    }

    // Payment Submission
    public class BofAPaymentRequest
    {
        public string AccountType { get; set; } = string.Empty; // "PROLOGIS" or "DSTAR"
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string SourceVaultId { get; set; } = string.Empty;
        public string? RemittanceInfo { get; set; }
    }

    public class BofAPaymentResult
    {
        public bool Success { get; set; }
        public string OperationKoreId { get; set; } = string.Empty;
        public string PaymentId { get; set; } = string.Empty;
        public string MessageId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string BeneficiarySwift { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public string Pacs008Path { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime SubmittedAt { get; set; }
        public string? Error { get; set; }
    }
}

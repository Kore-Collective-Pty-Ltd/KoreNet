using System;
using System.Collections.Generic;

namespace KoreNet.API.Models
{
    // Generic Bank Vault Creation
    public class BankVaultCreationRequest
    {
        public decimal InitialBalance { get; set; }
        public string? Currency { get; set; } = "USD";
        public decimal? WeeklyLimit { get; set; }
        public List<string>? AuthorizedSigners { get; set; }
    }

    public class BankVaultCreationResult
    {
        public bool Success { get; set; }
        public string OperationKoreId { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string RoutingNumber { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public string AccountName { get; set; } = string.Empty;
        public string BankPairingId { get; set; } = string.Empty;
        public CreditLineDetails? CreditLine { get; set; }
        public string UllBroadcastId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public string? Error { get; set; }
    }

    // Generic Bank Liquidity Pull
    public class BankLiquidityPullRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
    }

    public class BankLiquidityPullResult
    {
        public bool Success { get; set; }
        public string OperationKoreId { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime CompletedAt { get; set; }
        public string? Error { get; set; }
    }

    // Generic Bank PACS.008 Generation
    public class BankPacs008Request
    {
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string BeneficiaryName { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string BeneficiaryBank { get; set; } = string.Empty;
        public string? Reference { get; set; }
    }

    public class BankPacs008Result
    {
        public bool Success { get; set; }
        public string MessageId { get; set; } = string.Empty;
        public string Pacs008Xml { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public string? Error { get; set; }
    }

    // Generic Bank Wallet Broadcasting
    public class BankBroadcastRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public string WalletAddress { get; set; } = string.Empty;
        public string? Blockchain { get; set; } = "ethereum";
    }

    public class BankBroadcastResult
    {
        public bool Success { get; set; }
        public string OperationKoreId { get; set; } = string.Empty;
        public string BroadcastId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime BroadcastedAt { get; set; }
        public string? Error { get; set; }
    }

    // Generic Bank Payment Submission
    public class BankPaymentSubmissionRequest
    {
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string BeneficiaryName { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string BeneficiaryBank { get; set; } = string.Empty;
        public string? Reference { get; set; }
    }

    public class BankPaymentResult
    {
        public bool Success { get; set; }
        public string OperationKoreId { get; set; } = string.Empty;
        public string PaymentId { get; set; } = string.Empty;
        public string Pacs008MessageId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime SubmittedAt { get; set; }
        public string? Error { get; set; }
    }

    /// <summary>
    /// Shared request model for global account validation across all bank controllers.
    /// Used by the validate-global endpoint.
    /// </summary>
    public class GlobalAccountValidationRequest
    {
        public string AccountNumber { get; set; } = string.Empty;
        public string BankCode { get; set; } = string.Empty;
        public string? AccountType { get; set; }
        public string? Currency { get; set; }
    }
}

using System;
using System.Collections.Generic;

namespace OmniView.Core.Models
{
    public class TransactionUnified
    {
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
        public string? Uetr { get; set; }
        public string? Trn { get; set; }
        public string? KoreId { get; set; }
        public string? VaultId { get; set; }
        public string? EscrowAddress { get; set; }
        public string? UllRid { get; set; }
        public string? Pid { get; set; }
        public string? Ssi { get; set; }
        
        public TransactionType Type { get; set; }
        public TransactionDirection Direction { get; set; }
        public TransactionStatus Status { get; set; }
        public VisibilityState VisibilityState { get; set; }
        public HoldState? HoldState { get; set; }
        
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public decimal? OriginalAmount { get; set; }
        public string? OriginalCurrency { get; set; }
        public decimal? ExchangeRate { get; set; }
        
                public string? SenderAccountId { get; set; }
                public string? SenderAccountName { get; set; }
                public string? SenderBankSwift { get; set; }
                public string? SenderIban { get; set; }
                public string? SenderBic { get; set; }
                public string? SenderName { get; set; }
                public string? SenderBankName { get; set; }
                public string? SenderBankBic { get; set; }
                public string? SenderKoreId { get; set; }
                public string? SenderVaultId { get; set; }
                public string? SenderWalletAddress { get; set; }
        
                public string? ReceiverAccountId { get; set; }
                public string? ReceiverAccountName { get; set; }
                public string? ReceiverBankSwift { get; set; }
                public string? ReceiverIban { get; set; }
                public string? ReceiverBic { get; set; }
                public string? ReceiverName { get; set; }
                public string? ReceiverBankName { get; set; }
                public string? ReceiverBankBic { get; set; }
                public string? ReceiverKoreId { get; set; }
                public string? ReceiverVaultId { get; set; }
                public string? ReceiverWalletAddress { get; set; }
                public string? ReceiverEmail { get; set; }
        
                public string? IntermediaryBankSwift { get; set; }
                public string? IntermediaryBankName { get; set; }
        
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public DateTime? InitiatedAt { get; set; }
        public DateTime? ProcessedAt { get; set; }
        public DateTime? SettledAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public DateTime? VisibleAt { get; set; }
        public DateTime? DependableAt { get; set; }
        public DateTime? AvailableAt { get; set; }
        public DateTime? SpendableAt { get; set; }
        
                public List<string> SourceSystems { get; set; } = new();
                public List<string> SourceConflicts { get; set; } = new();
                public Dictionary<string, object> SourceMetadata { get; set; } = new();
        
        public string? Mt103Reference { get; set; }
        public string? Pacs008Reference { get; set; }
        public string? Mt910Reference { get; set; }
        public string? Mt202Reference { get; set; }
        
        public string? BlockchainNetwork { get; set; }
        public string? BlockchainTxHash { get; set; }
        public long? BlockNumber { get; set; }
        public int? Confirmations { get; set; }
        
        public string? PaymentGateway { get; set; }
        public string? GatewayTransactionId { get; set; }
        public string? GatewayStatus { get; set; }
        
        public bool ComplianceValidated { get; set; }
        public string? ComplianceStatus { get; set; }
        public List<string> ComplianceFlags { get; set; } = new();
        public string? AmlStatus { get; set; }
        public string? KycStatus { get; set; }
        public string? SanctionsStatus { get; set; }
        
                public bool LickSigned { get; set; }
                public string? LickSignature { get; set; }
                public string? LickSignerId { get; set; }
                public DateTime? LickSignedAt { get; set; }
                public Interfaces.LickLevel LickLevel { get; set; }
        
        public bool UllBroadcasted { get; set; }
        public DateTime? UllBroadcastedAt { get; set; }
        public List<string> UllBroadcastTargets { get; set; } = new();
        
        public string? AnchorHash { get; set; }
        public string? AnchorBlockchain { get; set; }
        public string? AnchorTxHash { get; set; }
        public DateTime? AnchoredAt { get; set; }
        
        public string? Narrative { get; set; }
        public string? Reference { get; set; }
        public string? RemittanceInfo { get; set; }
        
        public List<TransactionAuditEntry> AuditTrail { get; set; } = new();
        public Dictionary<string, object> ExtendedProperties { get; set; } = new();
    }

    public class SourceConflict
    {
        public string Field { get; set; } = string.Empty;
        public string SourceA { get; set; } = string.Empty;
        public object? ValueA { get; set; }
        public string SourceB { get; set; } = string.Empty;
        public object? ValueB { get; set; }
        public string? Resolution { get; set; }
        public string? ResolvedValue { get; set; }
        public DateTime DetectedAt { get; set; } = DateTime.UtcNow;
    }

    public class TransactionAuditEntry
    {
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
        public DateTime Timestamp { get; set; } = DateTime.UtcNow;
        public string Operation { get; set; } = string.Empty;
        public string Actor { get; set; } = string.Empty;
        public string Component { get; set; } = string.Empty;
        public string? PreviousState { get; set; }
        public string? NewState { get; set; }
        public Dictionary<string, object> Details { get; set; } = new();
    }

        public enum TransactionType
        {
            Unknown,
            BankTransfer,
            SwiftTransfer,
            SepaTransfer,
            RtgsTransfer,
            AchTransfer,
            WireTransfer,
            InternalTransfer,
            VaultTransfer,
            CryptoTransfer,
            CardPayment,
            CardRefund,
            CardTransaction,
            GatewayPayment,
            GatewayPayout,
            PaymentGateway,
            Payout,
            EscrowDeposit,
            EscrowRelease,
            FlashLoan,
            LiquidityBridge,
            AtomicSwap,
            StablecoinMint,
            StablecoinBurn
        }

    public enum TransactionDirection
    {
        Unknown,
        Inbound,
        Outbound,
        Internal
    }

    public enum TransactionStatus
    {
        Unknown,
        Pending,
        Initiated,
        Processing,
        AwaitingApproval,
        Approved,
        Rejected,
        Settled,
        Completed,
        Failed,
        Cancelled,
        Reversed,
        OnHold,
        Disputed
    }

    public enum VisibilityState
    {
        Unknown,
        NotVisible,
        Visible,
        Dependable,
        Available,
        Spendable
    }

    public enum HoldState
    {
        None,
        FraudPending,
        AmlHold,
        InternalReview,
        SettlementOnly,
        LedgerPremerge,
        TreasuryRestriction,
        ComplianceHold,
        DisputeHold,
        RegulatoryHold
    }
}

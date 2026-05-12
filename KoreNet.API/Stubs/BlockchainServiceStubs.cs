// Shared model types for blockchain services.
// Interfaces are defined in the respective service files (ProductionBlockchainService.cs,
// BitcoinTransferReleaseService.cs, BlockchainMigrationService.cs, BlockchainOrchestrationService.cs,
// BlockchainEscrowAdapter.cs). All production implementations are registered directly in Program.cs.

using System;
using System.Collections.Generic;

namespace KoreNet.API.Services
{
    public class BlockchainTransactionResult
    {
        public bool Success { get; set; }
        public string TransactionId { get; set; } = string.Empty;
        public string Network { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
        public string WithdrawalId { get; set; } = string.Empty;
        public double Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string ToAddress { get; set; } = string.Empty;
    }

    public class PairingDissolutionResult
    {
        public bool Success { get; set; }
        public string DissolutionId { get; set; } = string.Empty;
        public string PairingId { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public double ReleasedAmount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string[] AuthorizedSigners { get; set; } = Array.Empty<string>();
        public string ComplianceCheck { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
    }

    public class MasterSyncResult
    {
        public bool Success { get; set; }
        public string SyncId { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public string MasterVaultId { get; set; } = string.Empty;
        public string[] SynchronizedDissolutions { get; set; } = Array.Empty<string>();
        public string SyncType { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string[] AuthorizedSigners { get; set; } = Array.Empty<string>();
        public string ComplianceCheck { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
    }

    public class TransactionStatusResult
    {
        public bool Success { get; set; }
        public string Status { get; set; } = string.Empty;
        public string Network { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
    }

    public class BitcoinTransferReleaseResult
    {
        public string TransferId { get; set; }
        public string ToAddress { get; set; }
        public double AmountBTC { get; set; }
        public string FromVaultId { get; set; }
        public DateTime StartTime { get; set; }
        public DateTime CompletedTime { get; set; }
        public bool Success { get; set; }
        public string Error { get; set; }
        public string Message { get; set; }
        public string TransactionHash { get; set; }
        public string TransferMode { get; set; }
        public int FeeRate { get; set; }
        public string IdempotencyKey { get; set; }
        public PreReleaseChecks PreReleaseChecks { get; set; } = new();
        public ReleaseWorkflow ReleaseWorkflow { get; set; } = new();
        public DocumentationPack DocumentationPack { get; set; }
    }

    public class PreReleaseChecks
    {
        public string VaultStatus { get; set; }
        public bool AddressValidation { get; set; }
        public string ComplianceStatus { get; set; }
        public bool SufficientBalance { get; set; }
        public bool AllChecksPassed =>
            VaultStatus == "ACTIVE" && AddressValidation && ComplianceStatus == "PASSED" && SufficientBalance;
        public string GetFailureReasons()
        {
            var reasons = new List<string>();
            if (VaultStatus != "ACTIVE") reasons.Add($"Vault status: {VaultStatus}");
            if (!AddressValidation) reasons.Add("Address validation failed");
            if (ComplianceStatus != "PASSED") reasons.Add($"Compliance: {ComplianceStatus}");
            if (!SufficientBalance) reasons.Add("Insufficient balance");
            return string.Join(", ", reasons);
        }
    }

    public class ReleaseWorkflow
    {
        public bool LedgerSyncCompleted { get; set; }
        public DateTime LedgerSyncTime { get; set; }
        public bool ULLBroadcastCompleted { get; set; }
        public DateTime ULLBroadcastTime { get; set; }
        public bool BALKCBroadcastCompleted { get; set; }
        public DateTime BALKCBroadcastTime { get; set; }
        public bool VaultSyncCompleted { get; set; }
        public DateTime VaultSyncTime { get; set; }
    }

    public class DocumentationPack
    {
        public string TransferId { get; set; }
        public DateTime GeneratedTime { get; set; }
        public string ConsolidatedPDFPath { get; set; }
        public string SWIFTMT103Path { get; set; }
        public string ProofSlipPath { get; set; }
        public string TraceLedgerPath { get; set; }
        public string OTTDocumentPath { get; set; }
        public string ComplianceChecklistPath { get; set; }
        public string ISO20022Path { get; set; }
    }

    public enum MigrationEventType
    {
        MIGRATION_STARTED,
        KYC_AML_VALIDATED,
        BIOMETRIC_VERIFIED,
        PRODUCTION_USER_CREATED,
        TOKENS_GENERATED,
        ROLES_ASSIGNED,
        VAULT_CREATED,
        BANK_ACCOUNTS_LINKED,
        MIGRATION_COMPLETED,
        MIGRATION_FAILED,
        MIGRATION_ROLLED_BACK,
        COMPLIANCE_DOCUMENT_GENERATED
    }

    public class BlockchainAnchorResult
    {
        public bool Success { get; set; }
        public string AnchorId { get; set; } = string.Empty;
        public string TransactionHash { get; set; } = string.Empty;
        public string BlockchainNetwork { get; set; } = string.Empty;
        public MigrationEventType EventType { get; set; }
        public DateTime AnchoredAt { get; set; }
        public int Confirmations { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class BlockchainVerificationResult
    {
        public bool Success { get; set; }
        public bool Verified { get; set; }
        public string TransactionHash { get; set; } = string.Empty;
        public long BlockNumber { get; set; }
        public int Confirmations { get; set; }
        public DateTime VerifiedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }
}

namespace KoreNet.API.Orchestration.Adapters
{
    // Request/response types for BlockchainEscrowAdapter (interface defined in BlockchainEscrowAdapter.cs)
    public class CreateEscrowRequest
    {
        public string Sender { get; set; }
        public string Receiver { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; }
        public string Chain { get; set; }
        public string TokenAddress { get; set; }
        public string Purpose { get; set; }
    }

    public class ReleaseEscrowRequest
    {
        public string EscrowId { get; set; }
        public string Receiver { get; set; }
    }

    public class SmartContractRequest
    {
        public string FromAddress { get; set; }
        public string ToAddress { get; set; }
        public decimal Amount { get; set; }
        public string ContractData { get; set; }
    }

    public class UniversalBlockchainRequest
    {
        public string Chain { get; set; }
        public string FromAddress { get; set; }
        public string ToAddress { get; set; }
        public decimal Amount { get; set; }
        public string Data { get; set; }
    }
}

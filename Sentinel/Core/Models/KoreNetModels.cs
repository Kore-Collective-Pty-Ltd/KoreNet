using System;
using System.Collections.Generic;

namespace Sentinel.Core.Models;

public class QuestTransactionRequest
{
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string SourceAccount { get; set; } = string.Empty;
    public string DestinationAccount { get; set; } = string.Empty;
    public string DestinationCountry { get; set; } = string.Empty;
    public string Purpose { get; set; } = string.Empty;
}

public class QuestIntegrationResult
{
    public bool Success { get; set; }
    public string? QuestTransactionId { get; set; }
    public string? SettlementRail { get; set; }
    public long EstimatedSettlementTime { get; set; }
    public bool QuantumEncrypted { get; set; }
    public QuestComplianceCheck? ComplianceDetails { get; set; }
    public DateTime ProcessedTimestamp { get; set; }
    public string? Reason { get; set; }
}

public class QuestComplianceCheck
{
    public bool Passed { get; set; }
    public bool KoreIDVerified { get; set; }
    public bool SanctionsScreenPassed { get; set; }
    public bool TravelRuleCompliant { get; set; }
    public string Details { get; set; } = string.Empty;
}

public class CrossChainTransferRequest
{
    public string SourceChain { get; set; } = string.Empty;
    public string DestinationChain { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Asset { get; set; } = string.Empty;
    public string SourceAddress { get; set; } = string.Empty;
    public string DestinationAddress { get; set; } = string.Empty;
}

public class KoreBridgeResult
{
    public bool Success { get; set; }
    public string? BridgeTransactionId { get; set; }
    public string SourceChain { get; set; } = string.Empty;
    public string DestinationChain { get; set; } = string.Empty;
    public string? SourceTxHash { get; set; }
    public string? DestinationTxHash { get; set; }
    public long SettlementTimeMs { get; set; }
    public string? BridgeProtocol { get; set; }
    public DateTime ProcessedTimestamp { get; set; }
    public string? Reason { get; set; }
}

public class MASSAIResult
{
    public string TransactionId { get; set; } = string.Empty;
    public double FraudScore { get; set; }
    public string Prediction { get; set; } = string.Empty;
    public List<string> Anomalies { get; set; } = new();
    public List<string> RiskFactors { get; set; } = new();
    public string MLModelVersion { get; set; } = string.Empty;
    public DateTime ProcessedTimestamp { get; set; }
    public string RecommendedAction { get; set; } = string.Empty;
}

public class VaultCreationRequest
{
    public string UserId { get; set; } = string.Empty;
    public string VaultType { get; set; } = "standard";
    public int RequiredBiometricSignatures { get; set; } = 2;
    public List<string> InitialCurrencies { get; set; } = new();
}

public class VaultCreationResult
{
    public bool Success { get; set; }
    public string? VaultId { get; set; }
    public string? MasterKeyFingerprint { get; set; }
    public bool BiometricMultiSigConfigured { get; set; }
    public int RequiredSignatures { get; set; }
    public DateTime CreatedTimestamp { get; set; }
    public string VaultType { get; set; } = string.Empty;
    public List<string> SupportedCurrencies { get; set; } = new();
    public string? Reason { get; set; }
}

public class TreasuryOperationRequest
{
    public string OperationType { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string SourceAccount { get; set; } = string.Empty;
    public string DestinationAccount { get; set; } = string.Empty;
}

public class TreasuryOperationResult
{
    public bool Success { get; set; }
    public string OperationId { get; set; } = string.Empty;
    public string OperationType { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string SettlementStatus { get; set; } = string.Empty;
    public DateTime ProcessedTimestamp { get; set; }
    public DateTime EstimatedSettlement { get; set; }
}

public class KoreIDVerificationResult
{
    public string KoreId { get; set; } = string.Empty;
    public bool IsValid { get; set; }
    public string VerificationLevel { get; set; } = string.Empty;
    public string KYCStatus { get; set; } = string.Empty;
    public bool BiometricEnrolled { get; set; }
    public DateTime VerifiedTimestamp { get; set; }
}

public class AssetLockResult
{
    public bool Success { get; set; }
    public string TransactionHash { get; set; } = string.Empty;
}

public class AssetMintResult
{
    public bool Success { get; set; }
    public string TransactionHash { get; set; } = string.Empty;
}

public class BiometricMultiSigConfig
{
    public bool Configured { get; set; }
    public int RequiredSignatures { get; set; }
    public List<string> BiometricTypes { get; set; } = new();
}

public class TreasurySettlementResult
{
    public bool Success { get; set; }
    public string Status { get; set; } = string.Empty;
}

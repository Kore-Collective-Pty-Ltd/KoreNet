using System;
using System.Collections.Generic;

namespace KoreVault.Master.Models
{
    public class VaultSystemStatus
    {
        public string Version { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime LastAudit { get; set; }
        public MasterVaultInfo MasterVault { get; set; } = new();
        public PaymentRailsStatus PaymentRails { get; set; } = new();
        public QuantumSecurityStatus QuantumSecurity { get; set; } = new();
        public ArbitrageEngineStatus ArbitrageEngine { get; set; } = new();
        public ComplianceControlsStatus ComplianceControls { get; set; } = new();
        public OperationalParametersStatus OperationalParameters { get; set; } = new();
    }

    public class MasterVaultInfo
    {
        public string VaultId { get; set; } = string.Empty;
        public string CurrentBalance { get; set; } = string.Empty;
        public Dictionary<string, string> SubVaults { get; set; } = new();
    }

    public class PaymentRailsStatus
    {
        public bool SwiftEnabled { get; set; }
        public bool QuantumCryptoEnabled { get; set; }
        public bool FedNowEnabled { get; set; }
        public bool SepaEnabled { get; set; }
    }

    public class QuantumSecurityStatus
    {
        public string CurrentAlgorithm { get; set; } = string.Empty;
        public DateTime NextRotation { get; set; }
        public Dictionary<string, string> KeyRotationSchedule { get; set; } = new();
    }

    public class ArbitrageEngineStatus
    {
        public string Algorithm { get; set; } = string.Empty;
        public string MaxExposure { get; set; } = string.Empty;
        public string SlippageControl { get; set; } = string.Empty;
        public string[] LiquidityGates { get; set; } = Array.Empty<string>();
    }

    public class ComplianceControlsStatus
    {
        public string[] RealTimeMonitoring { get; set; } = Array.Empty<string>();
        public string RefreshRate { get; set; } = string.Empty;
        public Dictionary<string, object> ApprovalWorkflows { get; set; } = new();
    }

    public class OperationalParametersStatus
    {
        public Dictionary<string, string> SettlementFinality { get; set; } = new();
        public DisasterRecoveryStatus DisasterRecovery { get; set; } = new();
    }

    public class DisasterRecoveryStatus
    {
        public string[] GeoRedundancy { get; set; } = Array.Empty<string>();
        public string RTO { get; set; } = string.Empty;
        public string RPO { get; set; } = string.Empty;
    }

    public class MasterVaultRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public string SeedLiquidity { get; set; } = string.Empty;
        public string AuthMethod { get; set; } = string.Empty;
        public string[] Modules { get; set; } = Array.Empty<string>();
        public string ConfirmationCode { get; set; } = string.Empty;
    }

    public class VaultInitializationResult
    {
        public string InitializationId { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string SeedLiquidity { get; set; } = string.Empty;
        public List<string> EnabledModules { get; set; } = new();
        public string ComplianceLevel { get; set; } = string.Empty;
        public bool QuantumSecurityEnabled { get; set; }
        public Dictionary<string, string> VerificationEndpoints { get; set; } = new();
    }

    public class ArbitrageRequest
    {
        public string[] LiquiditySources { get; set; } = Array.Empty<string>();
        public Dictionary<string, object> TriggerConditions { get; set; } = new();
        public string MaxExposure { get; set; } = string.Empty;
        public string SlippageControl { get; set; } = string.Empty;
    }

    public class CrossVaultArbitrageResult
    {
        public string ArbitrageId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public double ProfitRealized { get; set; }
        public int SwapsExecuted { get; set; }
        public TimeSpan ExecutionTime { get; set; }
        public double RiskExposure { get; set; }
        public bool SettlementVerified { get; set; }
    }

    public class ComplianceRequest
    {
        public string TransactionId { get; set; } = string.Empty;
        public double Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Jurisdiction { get; set; } = string.Empty;
        public string SourceAccount { get; set; } = string.Empty;
        public string DestinationAccount { get; set; } = string.Empty;
    }

    public class ComplianceValidationResult
    {
        public string ValidationId { get; set; } = string.Empty;
        public bool IsCompliant { get; set; }
        public double ComplianceScore { get; set; }
        public List<ComplianceCheckResult> ValidationResults { get; set; } = new();
        public TimeSpan ProcessingTime { get; set; }
        public string[] RegulatoryFrameworks { get; set; } = Array.Empty<string>();
    }

    public class ComplianceCheckResult
    {
        public string CheckType { get; set; } = string.Empty;
        public bool IsCompliant { get; set; }
        public double Score { get; set; }
        public string[] Systems { get; set; } = Array.Empty<string>();
        public string Result { get; set; } = string.Empty;
    }

    public class VaultCreationResult
    {
        public string VaultId { get; set; } = string.Empty;
        public string Balance { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
    }

    public class ModuleActivationResult
    {
        public List<string> EnabledModules { get; set; } = new();
        public DateTime ActivationTime { get; set; }
    }

    public class ComplianceSetupResult
    {
        public string ComplianceLevel { get; set; } = string.Empty;
        public string[] MonitoringSystems { get; set; } = Array.Empty<string>();
    }

    public class QuantumInitResult
    {
        public bool IsEnabled { get; set; }
        public string Algorithm { get; set; } = string.Empty;
        public bool KeyRotationScheduled { get; set; }
    }

    public class OpportunityDetectionResult
    {
        public bool OpportunityExists { get; set; }
        public double ExpectedProfit { get; set; }
        public string RiskLevel { get; set; } = string.Empty;
    }

    public class PreApprovalResult
    {
        public bool Success { get; set; }
        public bool IsApproved { get; set; }
        public string ApprovalLevel { get; set; } = string.Empty;
        public string DenialReason { get; set; } = string.Empty;
    }

    public class AtomicSwapResult
    {
        public string SwapId { get; set; } = string.Empty;
        public string SourceVault { get; set; } = string.Empty;
        public string TargetVault { get; set; } = string.Empty;
        public double Amount { get; set; }
        public double ProfitRealized { get; set; }
        public TimeSpan ExecutionTime { get; set; }
        public string Status { get; set; } = string.Empty;
        public int SwapCount { get; set; }
        public double TotalVolume { get; set; }
    }

    public class SettlementVerificationResult
    {
        public bool Success { get; set; }
        public bool IsVerified { get; set; }
        public long BlockHeight { get; set; }
        public TimeSpan ConfirmationTime { get; set; }
    }

    public class SwiftMT103Transaction
    {
        public string TransactionReference { get; set; } = string.Empty;
        public string ValueDate { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public double Amount { get; set; }
        public string OrderingCustomer { get; set; } = string.Empty;
        public string BeneficiaryCustomer { get; set; } = string.Empty;
        public string SwiftMessage { get; set; } = string.Empty;
    }

    public class QuantumKeyRotationSchedule
    {
        public DateTime CurrentCycleStart { get; set; }
        public DateTime CurrentCycleEnd { get; set; }
        public string CurrentAuthAlgorithm { get; set; } = string.Empty;
        public string CurrentEncryptionAlgorithm { get; set; } = string.Empty;
        public DateTime NextRotation { get; set; }
        public string NextAuthAlgorithm { get; set; } = string.Empty;
        public string NextEncryptionAlgorithm { get; set; } = string.Empty;
        public QuantumMigrationPlan MigrationPlan { get; set; } = new();
    }

    public class QuantumMigrationPlan
    {
        public DateTime Phase1NewKeyGeneration { get; set; }
        public DateTime Phase2DualSigningStart { get; set; }
        public DateTime Phase2DualSigningEnd { get; set; }
        public DateTime Phase3LegacyKeyRetirement { get; set; }
    }

    public class ArbitrageDetectionRequest
    {
        public List<string> LiquiditySources { get; set; } = new();
        public Dictionary<string, object> TriggerConditions { get; set; } = new();
    }

    public class ArbitrageExecutionRequest
    {
        public string SourceVault { get; set; } = string.Empty;
        public string TargetVault { get; set; } = string.Empty;
        public double Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public double ExpectedProfit { get; set; }
    }

    public class ArbitrageRiskRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public double Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
    }

    public class RegulatoryTestResult
    {
        public string TestId { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public string Throughput { get; set; } = string.Empty;
        public string ComplianceRate { get; set; } = string.Empty;
        public string Certificate { get; set; } = string.Empty;
    }

    public class SystemValidationReport
    {
        public string ValidationId { get; set; } = string.Empty;
        public DateTime ValidationTime { get; set; }
        public string[] ModulesValidated { get; set; } = Array.Empty<string>();
        public string ComplianceLevel { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public bool AllSystemsOperational { get; set; }
        public Dictionary<string, object> ValidationResults { get; set; } = new();
    }

    public class SystemValidationResult
    {
        public string ValidationId { get; set; } = string.Empty;
        public bool IsValid { get; set; }
        public List<string> ModulesValidated { get; set; } = new();
        public List<string> ValidationErrors { get; set; } = new();
        public List<string> ComplianceChecks { get; set; } = new();
        public DateTime ValidationTimestamp { get; set; }
        public string SystemStatus { get; set; } = string.Empty;
    }

    public class SwiftMT103Request
    {
        public double Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string OrderingCustomer { get; set; } = string.Empty;
        public string OrderingAddress { get; set; } = string.Empty;
        public string OrderingInstitution { get; set; } = string.Empty;
        public string IntermediaryInstitution { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string BeneficiaryCustomer { get; set; } = string.Empty;
        public string BeneficiaryAddress { get; set; } = string.Empty;
        public string BeneficiarySwiftCode { get; set; } = string.Empty;
        public string RemittanceInformation { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string Authorization { get; set; } = string.Empty;
    }

    public class SwiftMT103Result
    {
        public string MessageId { get; set; } = string.Empty;
        public string MT103Message { get; set; } = string.Empty;
        public List<SwiftRoutingHop> RoutingHops { get; set; } = new();
        public string ComplianceStatus { get; set; } = string.Empty;
        public string SettlementTime { get; set; } = string.Empty;
        public TimeSpan ProcessingTime { get; set; }
        public string Status { get; set; } = string.Empty;
    }

    public class SwiftMXRequest
    {
        public string MessageType { get; set; } = string.Empty;
        public double Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string EndToEndId { get; set; } = string.Empty;
        public string DebtorName { get; set; } = string.Empty;
        public string CreditorName { get; set; } = string.Empty;
    }

    public class SwiftMXResult
    {
        public string MessageId { get; set; } = string.Empty;
        public string MXMessage { get; set; } = string.Empty;
        public bool QuantumEncrypted { get; set; }
        public string QuantumSignature { get; set; } = string.Empty;
        public string Schema { get; set; } = string.Empty;
        public string XSD { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
    }

    public class SwiftRoutingRequest
    {
        public string SourceSwiftCode { get; set; } = string.Empty;
        public string DestinationSwiftCode { get; set; } = string.Empty;
        public double Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
    }

    public class SwiftRoutingResult
    {
        public string RoutingId { get; set; } = string.Empty;
        public List<SwiftRoutingHop> RoutingHops { get; set; } = new();
        public TimeSpan EstimatedSettlementTime { get; set; }
        public double TotalFees { get; set; }
        public Dictionary<string, double> FeeBreakdown { get; set; } = new();
        public string NetworkPath { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
    }

    public class SwiftRoutingHop
    {
        public int HopNumber { get; set; }
        public string BankName { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public string Location { get; set; } = string.Empty;
        public string Action { get; set; } = string.Empty;
        public TimeSpan ProcessingTime { get; set; }
        public string Status { get; set; } = string.Empty;
    }

    public class ComplianceScreeningResult
    {
        public string Status { get; set; } = string.Empty;
        public string AMLScreening { get; set; } = string.Empty;
        public string SanctionsCheck { get; set; } = string.Empty;
        public string FincenReporting { get; set; } = string.Empty;
        public double ComplianceScore { get; set; }
    }

    public class KeyRotationRequest
    {
        public string KeyType { get; set; } = string.Empty;
        public string Algorithm { get; set; } = string.Empty;
        public string RotationReason { get; set; } = string.Empty;
    }

    public class QuantumKeyRotationResult
    {
        public string RotationId { get; set; } = string.Empty;
        public List<string> NewKeyIds { get; set; } = new();
        public string Algorithm { get; set; } = string.Empty;
        public DateTime RotationTimestamp { get; set; }
        public TimeSpan DualSigningPeriod { get; set; }
        public string DistributionStatus { get; set; } = string.Empty;
        public string ValidationStatus { get; set; } = string.Empty;
        public DateTime NextRotationScheduled { get; set; }
        public string Status { get; set; } = string.Empty;
    }

    public class KeyMigrationRequest
    {
        public string FromAlgorithm { get; set; } = string.Empty;
        public string ToAlgorithm { get; set; } = string.Empty;
        public string MigrationPhase { get; set; } = string.Empty;
    }

    public class KeyMigrationResult
    {
        public string MigrationId { get; set; } = string.Empty;
        public string MigrationPhase { get; set; } = string.Empty;
        public List<string> MigrationSteps { get; set; } = new();
        public string Status { get; set; } = string.Empty;
        public DateTime CompletedAt { get; set; }
        public DateTime? NextPhaseScheduled { get; set; }
    }

    public class QuantumKeyGenerationResult
    {
        public bool Success { get; set; }
        public List<string> KeyIds { get; set; } = new();
        public string Algorithm { get; set; } = string.Empty;
        public string KeyStrength { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
    }

    public class DualSigningSetupResult
    {
        public bool Success { get; set; }
        public TimeSpan Period { get; set; }
        public DateTime StartTime { get; set; }
        public DateTime EndTime { get; set; }
        public string Status { get; set; } = string.Empty;
    }

    public class QuantumKeySchedule
    {
        public QuantumKeyCycle CurrentCycle { get; set; } = new();
        public QuantumKeyCycle NextCycle { get; set; } = new();
        public QuantumMigrationPlan MigrationPlan { get; set; } = new();
        public Dictionary<string, string> RotationIntervals { get; set; } = new();
        public string ComplianceLevel { get; set; } = string.Empty;
    }

    public class KeyDistributionResult
    {
        public bool Success { get; set; }
        public string Status { get; set; } = string.Empty;
        public int NodesUpdated { get; set; }
        public Dictionary<string, bool> DistributionResults { get; set; } = new();
        public DateTime DistributedAt { get; set; }
    }

    public class KeyValidationResult
    {
        public bool Success { get; set; }
        public string Status { get; set; } = string.Empty;
        public List<string> ValidationTests { get; set; } = new();
        public bool AllTestsPassed { get; set; }
        public DateTime ValidatedAt { get; set; }
    }

    public class QuantumEncryptionResult
    {
        public bool IsEncrypted { get; set; }
        public string Signature { get; set; } = string.Empty;
        public string EncryptedHash { get; set; } = string.Empty;
    }

    public class QuantumKeyCycle
    {
        public string CycleId { get; set; } = string.Empty;
        public DateTime StartDate { get; set; }
        public DateTime EndDate { get; set; }
        public Dictionary<string, string> CurrentAlgorithms { get; set; } = new();
    }

    public class ForceCreditRequest
    {
        public string Reference { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string BeneficiaryBank { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string OrderingBank { get; set; } = string.Empty;
        public string Purpose { get; set; } = string.Empty;
        public string Priority { get; set; } = string.Empty;
    }

    public class ForceCreditResponse
    {
        public string TransactionId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Reference { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public string Message { get; set; } = string.Empty;
    }
}

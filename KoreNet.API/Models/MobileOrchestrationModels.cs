using System;
using System.Collections.Generic;

namespace KoreNet.API.Models;

public class MobileE2EPaymentRequest
{
    public string CorrelationId { get; set; }
    public string KoreId { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; }
    public string OriginatorName { get; set; }
    public string OriginatorAccount { get; set; }
    public string OriginatorCountry { get; set; }
    public string BeneficiaryName { get; set; }
    public string BeneficiaryAccount { get; set; }
    public string BeneficiaryBankBic { get; set; }
    public string BeneficiaryCountry { get; set; }
    public string Jurisdiction { get; set; }
    public string Priority { get; set; }
    public string VaultId { get; set; }
    public bool UseEscrow { get; set; }
    public string EscrowBlockchain { get; set; }
}

public class MobileEscrowRequest
{
    public string CorrelationId { get; set; }
    public string KoreId { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; }
    public string BeneficiaryId { get; set; }
    public string Blockchain { get; set; }
    public int? TimeoutMinutes { get; set; }
    public string[] Signers { get; set; }
    public string ContractAddress { get; set; }
    public Dictionary<string, string> Signatures { get; set; }
}

public class MobileKIPResyncRequest
{
    public string CorrelationId { get; set; }
    public string KoreId { get; set; }
}

public class MobileBlockchainTransferRequest
{
    public string CorrelationId { get; set; }
    public string Blockchain { get; set; }
    public string FromAddress { get; set; }
    public string ToAddress { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; }
    public string GasPrice { get; set; }
    public string GasLimit { get; set; }
    public string Priority { get; set; }
}

public class MobileOrchestrationResponse
{
    public string OrchestrationId { get; set; }
    public string CorrelationId { get; set; }
    public string Status { get; set; }
    public string CurrentStage { get; set; }
    public string ErrorMessage { get; set; }
    public List<string> Errors { get; set; } = new List<string>();
    public DateTime Timestamp { get; set; }
    public DateTime? CompletedAt { get; set; }
    
    public string PaymentReference { get; set; }
    public string UETR { get; set; }
    public string TRN { get; set; }
    public MobileRoutingResult RoutingResult { get; set; }
    public MobileOracleResult OracleResult { get; set; }
    
    public string TreasuryReservationId { get; set; }
    
    public string EscrowContractAddress { get; set; }
    public string EscrowTransactionHash { get; set; }
    public string EscrowBlockchain { get; set; }
    
    public string BlockchainTransactionHash { get; set; }
    public long? BlockNumber { get; set; }
    public int? Confirmations { get; set; }
    
    public string ReportPackUrl { get; set; }
    public string ReportPackPath { get; set; }
}

public class MobileRoutingResult
{
    public string SelectedRail { get; set; }
    public int EstimatedDuration { get; set; }
    public decimal EstimatedCost { get; set; }
    public List<string> RouteHops { get; set; } = new List<string>();
}

public class MobileOracleResult
{
    public decimal RiskScore { get; set; }
    public string RiskLevel { get; set; }
    public List<string> SanctionsHits { get; set; } = new List<string>();
    public Dictionary<string, object> EnrichedData { get; set; } = new Dictionary<string, object>();
}

public class MobileOrchestrationStatusResponse
{
    public string OrchestrationId { get; set; }
    public string Status { get; set; }
    public string CurrentStage { get; set; }
    public DateTime LastUpdated { get; set; }
    public Dictionary<string, object> Metadata { get; set; } = new Dictionary<string, object>();
}

public class MobileHealthResponse
{
    public string Status { get; set; }
    public string Version { get; set; }
    public DateTime Timestamp { get; set; }
    public Dictionary<string, string> Integrations { get; set; } = new Dictionary<string, string>();
    public string ErrorMessage { get; set; }
}

public class GlobalPassportValidationRequest
{
    public string CorrelationId { get; set; }
    public string KoreId { get; set; }
    public string IdentityType { get; set; }
    public string SecurityLevel { get; set; }
    public string Jurisdiction { get; set; }
    public bool BiometricRequired { get; set; }
    public bool SovereignVerificationRequired { get; set; }
}

public class GlobalPassportValidationResponse
{
    public bool IsValid { get; set; }
    public string PassportId { get; set; }
    public string ErrorMessage { get; set; }
    public Dictionary<string, string> Metadata { get; set; }
}

public class KoreNationValidationRequest
{
    public string CorrelationId { get; set; }
    public string KoreId { get; set; }
    public string CitizenType { get; set; }
    public string OperationType { get; set; }
}

public class AMLValidationRequest
{
    public string CorrelationId { get; set; }
    public string KoreId { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; }
    public string Beneficiary { get; set; }
}

public class SanctionsValidationRequest
{
    public string CorrelationId { get; set; }
    public string KoreId { get; set; }
    public string Beneficiary { get; set; }
    public string BeneficiaryCountry { get; set; }
}

public class RouterDecisionRequest
{
    public string CorrelationId { get; set; }
    public string KoreId { get; set; }
    public decimal Amount { get; set; }
    public string SourceCurrency { get; set; }
    public string TargetCurrency { get; set; }
    public string SourceCountry { get; set; }
    public string TargetCountry { get; set; }
    public string Priority { get; set; }
    public string SecurityLevel { get; set; }
}

public class RouterDecisionResponse
{
    public string SelectedRail { get; set; }
    public int EstimatedDurationSeconds { get; set; }
    public decimal EstimatedCost { get; set; }
    public List<string> RouteHops { get; set; }
}

public class OracleEnrichmentRequest
{
    public string CorrelationId { get; set; }
    public string KoreId { get; set; }
    public string OriginatorName { get; set; }
    public string OriginatorCountry { get; set; }
    public string BeneficiaryName { get; set; }
    public string BeneficiaryCountry { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; }
    public bool IncludeRiskScoring { get; set; }
    public bool IncludeSanctionsCheck { get; set; }
}

public class OracleEnrichmentResponse
{
    public decimal RiskScore { get; set; }
    public string RiskLevel { get; set; }
    public List<string> SanctionsHits { get; set; }
    public Dictionary<string, object> EnrichedData { get; set; }
}

public class SymbolicUniversalRequest
{
    public string CorrelationId { get; set; }
    public string KoreId { get; set; }
    public string TransactionType { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; }
    public string SymbolicLevel { get; set; }
    public bool UniversalLedgerSync { get; set; }
}

public class TreasuryReservationRequest
{
    public string CorrelationId { get; set; }
    public string KoreId { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; }
    public string VaultId { get; set; }
    public int ReservationDurationMinutes { get; set; }
}

public class TreasuryReservationResponse
{
    public string Status { get; set; }
    public string ReservationId { get; set; }
    public string ErrorMessage { get; set; }
}

public class EscrowLockRequest
{
    public string CorrelationId { get; set; }
    public string KoreId { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; }
    public string BeneficiaryId { get; set; }
    public string Blockchain { get; set; }
    public int TimeoutMinutes { get; set; }
    public bool RequireMultisig { get; set; }
    public string[] Signers { get; set; }
}

public class EscrowLockResponse
{
    public string Status { get; set; }
    public bool Success => Status == "LOCKED" || Status == "COMPLETED";
    public string ContractAddress { get; set; }
    public string TransactionHash { get; set; }
    public string Blockchain { get; set; }
    public string ErrorMessage { get; set; }
    public string EscrowId { get; set; }
    public DateTime? LockTimestamp { get; set; }
}

public class EscrowReleaseRequest
{
    public string CorrelationId { get; set; }
    public string KoreId { get; set; }
    public string ContractAddress { get; set; }
    public string Blockchain { get; set; }
    public Dictionary<string, string> Signatures { get; set; }
}

public class EscrowReleaseResponse
{
    public string Status { get; set; }
    public bool Success => Status == "RELEASED" || Status == "COMPLETED";
    public string TransactionHash { get; set; }
    public string ErrorMessage { get; set; }
    public DateTime? ReleaseTimestamp { get; set; }
}

public class KoreNowPaymentRequest
{
    public string CorrelationId { get; set; }
    public string KoreId { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; }
    public string OriginatorAccount { get; set; }
    public string BeneficiaryAccount { get; set; }
    public string BeneficiaryName { get; set; }
    public string BeneficiaryBankBic { get; set; }
    public string SettlementRail { get; set; }
    public string Priority { get; set; }
}

public class KoreNowPaymentResponse
{
    public string PaymentReference { get; set; }
    public string UETR { get; set; }
    public string TRN { get; set; }
    public string Status { get; set; }
}

public class KorePulseMonitorRequest
{
    public string CorrelationId { get; set; }
    public string TransactionId { get; set; }
    public int MonitoringDurationMinutes { get; set; }
}

public class KIPReportPackRequest
{
    public string CorrelationId { get; set; }
    public string KoreId { get; set; }
    public bool IncludePaymentTraces { get; set; }
    public bool IncludeComplianceReports { get; set; }
    public bool IncludeBlockchainConfirmations { get; set; }
    public bool IncludeUETRTracking { get; set; }
    public bool IncludeMT103Messages { get; set; }
    public bool IncludeMT199Messages { get; set; }
    public string Format { get; set; }
}

public class KIPReportPackResponse
{
    public string DownloadUrl { get; set; }
    public string FilePath { get; set; }
}

public class BlockchainTransferRequest
{
    public string CorrelationId { get; set; }
    public string Blockchain { get; set; }
    public string FromAddress { get; set; }
    public string ToAddress { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; }
    public string GasPrice { get; set; }
    public string GasLimit { get; set; }
    public string Priority { get; set; }
}

public class BlockchainTransferResponse
{
    public string Status { get; set; }
    public string TransactionHash { get; set; }
    public long BlockNumber { get; set; }
    public int Confirmations { get; set; }
    public string ErrorMessage { get; set; }
}

public class KoreIdValidationResult
{
    public bool IsValid { get; set; }
    public string ErrorMessage { get; set; }
}

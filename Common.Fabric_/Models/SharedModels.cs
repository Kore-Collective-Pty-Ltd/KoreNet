using System;
using System.Collections.Generic;

namespace Common.Fabric.Models
{
    public class EscrowReleaseResult
    {
        public bool Success { get; set; }
        public string EscrowId { get; set; } = string.Empty;
        public string ReleaseCode { get; set; } = string.Empty;
        public string SettlementId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string TransactionHash { get; set; } = string.Empty;
        public decimal ReleasedAmount { get; set; }
        public string ReleasedCurrency { get; set; } = string.Empty;
        public string ReleaseType { get; set; } = string.Empty;
        public DateTime ReleasedAt { get; set; }
        public List<string> Signatures { get; set; } = new();
        public List<string> Errors { get; set; } = new();
        public string ErrorMessage { get; set; } = string.Empty;
        public string NewState { get; set; } = string.Empty;
    }

    public class EscrowReleaseRequest
    {
        public string EscrowId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public List<string> SignerIds { get; set; } = new();
        public List<LickSignature> Signatures { get; set; } = new();
        public int RequiredSignatures { get; set; } = 2;
        public string ReleaseType { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
        public List<string> AuthorizedSigners { get; set; } = new();
    }

    public class EscrowCreationResult
    {
        public string EscrowId { get; set; } = string.Empty;
        public string SmartContractAddress { get; set; } = string.Empty;
        public decimal LockedAmount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public bool Success { get; set; }
        public List<string> Errors { get; set; } = new();
        public string Status { get; set; } = string.Empty;
        public List<string> ConditionIds { get; set; } = new();
        public string ErrorMessage { get; set; } = string.Empty;
        public string Chain { get; set; } = string.Empty;
        public string ContractAddress { get; set; } = string.Empty;
        public string TransactionHash { get; set; } = string.Empty;
        public List<string> ConditionHashes { get; set; } = new();
    }

    public class EscrowConditionResult
    {
        public string EscrowId { get; set; } = string.Empty;
        public bool AllConditionsMet { get; set; }
        public List<ConditionEvaluation> ConditionResults { get; set; } = new();
        public DateTime EvaluatedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
        public string RecommendedAction { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string ConditionHash { get; set; } = string.Empty;
        public string TransactionHash { get; set; } = string.Empty;
        public DateTime VerifiedAt { get; set; }
        public string NewState { get; set; } = string.Empty;
    }

    public class EscrowCondition
    {
        public string ConditionId { get; set; } = string.Empty;
        public string ConditionType { get; set; } = string.Empty;
        public string ConditionData { get; set; } = string.Empty;
        public bool IsMet { get; set; }
        public string Type { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public bool IsRequired { get; set; } = true;
        public DateTime? Deadline { get; set; }
        public Dictionary<string, object> Parameters { get; set; } = new();
        public string OracleDataSource { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
    }

    public class ConditionEvaluation
    {
        public string ConditionId { get; set; } = string.Empty;
        public bool IsMet { get; set; }
        public string Reason { get; set; } = string.Empty;
        public string Result { get; set; } = string.Empty;
        public DateTime EvaluatedAt { get; set; }
        public Dictionary<string, object> EvaluationData { get; set; } = new();
        public string OracleResponse { get; set; } = string.Empty;
    }

    public class ReconciliationResult
    {
        public bool Success { get; set; }
        public string ReconciliationId { get; set; } = string.Empty;
        public int TotalTransactions { get; set; }
        public int MatchedTransactions { get; set; }
        public int UnmatchedTransactions { get; set; }
        public List<Services.ReconciliationDiscrepancy> Discrepancies { get; set; } = new();
        public DateTime ReconciledAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
        public string PaymentId { get; set; } = string.Empty;
        public string SettlementId { get; set; } = string.Empty;
        public decimal ReconciledAmount { get; set; }
        public decimal DiscrepancyAmount { get; set; }
        public string Status { get; set; } = string.Empty;
        public DateTime ProcessedAt { get; set; }
        public decimal TotalAmount { get; set; }
        public int ReconciledTransactions { get; set; }
        public int UnreconciledTransactions { get; set; }
        public bool IsReconciled { get; set; }
        public string ReleaseId { get; set; } = string.Empty;
        public decimal SettlementAmount { get; set; }
        public decimal CreditAmount { get; set; }
        public decimal Difference { get; set; }
    }

    public class SettlementReconciliationResult
    {
        public bool Success { get; set; }
        public string SettlementId { get; set; } = string.Empty;
        public string ULLStatus { get; set; } = string.Empty;
        public string BlockchainStatus { get; set; } = string.Empty;
        public string ComplianceStatus { get; set; } = string.Empty;
        public DateTime ReconciledAt { get; set; }
        public List<Services.SettlementDiscrepancy> Discrepancies { get; set; } = new();
        public string ErrorMessage { get; set; } = string.Empty;
        public string Region { get; set; } = string.Empty;
        public DateTime FromDate { get; set; }
        public DateTime ToDate { get; set; }
        public int PendingSettlements { get; set; }
        public int CompletedSettlements { get; set; }
        public int FailedSettlements { get; set; }
    }

    public class LickSignature
    {
        public string Payload { get; set; } = string.Empty;
        public string Signature { get; set; } = string.Empty;
        public string SignerId { get; set; } = string.Empty;
        public string Timestamp { get; set; } = string.Empty;
    }

    public class AIOrchestrationRequest
    {
        public List<string> TargetModules { get; set; } = new();
        public string OrchestrationMode { get; set; } = "parallel";
        public Dictionary<string, object> Parameters { get; set; } = new();
        public bool EnableAI { get; set; } = true;
        public bool EnableML { get; set; } = true;
        public string SecurityLevel { get; set; } = "MILITARY";
    }

    public class AIOrchestrationResult
    {
        public string OrchestrationId { get; set; } = string.Empty;
        public DateTime RequestedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public string Status { get; set; } = string.Empty;
        public bool Success { get; set; }
        public int TotalModules { get; set; }
        public int SuccessfulModules { get; set; }
        public int FailedModules { get; set; }
        public Dictionary<string, ModuleOrchestrationResult> ModuleResults { get; set; } = new();
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class ModuleOrchestrationResult
    {
        public string ModuleName { get; set; } = string.Empty;
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public bool Success { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
        public Dictionary<string, object> AIInsights { get; set; } = new();
        public List<string> IntegrationPoints { get; set; } = new();
    }

    public class CrossModuleIntegrationRequest
    {
        public string SourceModule { get; set; } = string.Empty;
        public string TargetModule { get; set; } = string.Empty;
        public string IntegrationType { get; set; } = "bidirectional";
        public Dictionary<string, object> Configuration { get; set; } = new();
        public bool EnableMonitoring { get; set; } = true;
        public bool EnableAI { get; set; } = true;
    }

    public class CrossModuleIntegrationResult
    {
        public string IntegrationId { get; set; } = string.Empty;
        public string SourceModule { get; set; } = string.Empty;
        public string TargetModule { get; set; } = string.Empty;
        public string IntegrationType { get; set; } = string.Empty;
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public bool Success { get; set; }
        public string Status { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
        public List<string> IntegrationPoints { get; set; } = new();
        public List<string> DataFlows { get; set; } = new();
        public List<string> SecurityControls { get; set; } = new();
        public bool MonitoringEnabled { get; set; }
        public bool AIEnhanced { get; set; }
    }

    public class MilitaryGradeValidationRequest
    {
        public string TargetModule { get; set; } = string.Empty;
        public List<string> ValidationTypes { get; set; } = new();
        public string SecurityLevel { get; set; } = "MILITARY";
        public bool EnforceCompliance { get; set; } = true;
    }

    public class MilitaryGradeValidationResult
    {
        public string ValidationId { get; set; } = string.Empty;
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public bool Success { get; set; }
        public string Status { get; set; } = string.Empty;
        public string SecurityLevel { get; set; } = string.Empty;
        public Dictionary<string, bool> Validations { get; set; } = new();
        public int TotalValidations { get; set; }
        public int PassedValidations { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }
}

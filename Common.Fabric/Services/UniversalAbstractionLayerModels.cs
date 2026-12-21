using System;
using System.Collections.Generic;

namespace Common.Fabric.Services
{
    #region Core Operation Models

    public enum UALOperationType
    {
        Payment,
        Settlement,
        Escrow,
        Compliance,
        Reconciliation,
        Visibility,
        ULLBroadcast,
        Authentication,
        Orchestration
    }

    public enum UALEntityType
    {
        Payment,
        Settlement,
        Escrow,
        Vault,
        Transaction,
        Compliance
    }

    public class UALOperationRequest
    {
        public string OperationId { get; set; } = string.Empty;
        public UALOperationType OperationType { get; set; }
        public Dictionary<string, object> Parameters { get; set; } = new();
        public string SignerId { get; set; } = string.Empty;
        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class UALOperationResult
    {
        public bool Success { get; set; }
        public string OperationId { get; set; } = string.Empty;
        public Dictionary<string, object> Data { get; set; } = new();
        public DateTime CompletedAt { get; set; } = DateTime.UtcNow;
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class UALBatchResult
    {
        public bool Success { get; set; }
        public string BatchId { get; set; } = string.Empty;
        public int TotalOperations { get; set; }
        public int SuccessfulOperations { get; set; }
        public int FailedOperations { get; set; }
        public List<UALOperationResult> Results { get; set; } = new();
        public DateTime CompletedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    #endregion

    #region Payment Models

    public class UALPaymentRequest
    {
        public string PaymentId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string SourceAccount { get; set; } = string.Empty;
        public string DestinationAccount { get; set; } = string.Empty;
        public string Channel { get; set; } = "SWIFT";
        public string InitiatorId { get; set; } = string.Empty;
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class UALPaymentResult
    {
        public bool Success { get; set; }
        public string PaymentId { get; set; } = string.Empty;
        public string SettlementId { get; set; } = string.Empty;
        public string TransactionHash { get; set; } = string.Empty;
        public string Channel { get; set; } = string.Empty;
        public string RoutingPath { get; set; } = string.Empty;
        public DateTime ProcessedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class UALPaymentStatus
    {
        public string PaymentId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime LastUpdated { get; set; }
    }

    #endregion

    #region Settlement Models

    public class UALSettlementRequest
    {
        public string SettlementId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string SourceAccount { get; set; } = string.Empty;
        public string DestinationAccount { get; set; } = string.Empty;
        public List<UALSignature> Signatures { get; set; } = new();
        public int RequiredSignatures { get; set; } = 1;
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class UALSettlementResult
    {
        public bool Success { get; set; }
        public string SettlementId { get; set; } = string.Empty;
        public string TransactionHash { get; set; } = string.Empty;
        public decimal SettledAmount { get; set; }
        public string SettledCurrency { get; set; } = string.Empty;
        public DateTime SettledAt { get; set; }
        public string ComplianceProof { get; set; } = string.Empty;
        public string ULLBroadcastId { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class UALSettlementStatus
    {
        public string SettlementId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Phase { get; set; } = string.Empty;
        public int CompletionPercentage { get; set; }
        public DateTime LastUpdated { get; set; }
    }

    #endregion

    #region Escrow Models

    public class UALEscrowRequest
    {
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Depositor { get; set; } = string.Empty;
        public string Beneficiary { get; set; } = string.Empty;
        public string Agent { get; set; } = string.Empty;
        public List<string> ReleaseConditions { get; set; } = new();
        public DateTime? ExpirationDate { get; set; }
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class UALEscrowResult
    {
        public bool Success { get; set; }
        public string EscrowId { get; set; } = string.Empty;
        public string ContractAddress { get; set; } = string.Empty;
        public string BlockchainAnchor { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class UALEscrowReleaseResult
    {
        public bool Success { get; set; }
        public string EscrowId { get; set; } = string.Empty;
        public string ReleaseTransactionHash { get; set; } = string.Empty;
        public decimal ReleasedAmount { get; set; }
        public string ReleasedCurrency { get; set; } = string.Empty;
        public DateTime ReleasedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    #endregion

    #region Authentication Models

    public class UALAuthRequest
    {
        public string Payload { get; set; } = string.Empty;
        public string SignerId { get; set; } = string.Empty;
        public string AuthType { get; set; } = "LICK";
    }

    public class UALAuthResult
    {
        public bool Success { get; set; }
        public string SignerId { get; set; } = string.Empty;
        public string Signature { get; set; } = string.Empty;
        public string Timestamp { get; set; } = string.Empty;
        public string Nonce { get; set; } = string.Empty;
        public string SignatureAlgorithm { get; set; } = string.Empty;
        public DateTime AuthenticatedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class UALSignature
    {
        public string Payload { get; set; } = string.Empty;
        public string Signature { get; set; } = string.Empty;
        public string SignerId { get; set; } = string.Empty;
        public string Timestamp { get; set; } = string.Empty;
    }

    public class UALMultiSigRequest
    {
        public List<UALSignature> Signatures { get; set; } = new();
        public int Threshold { get; set; } = 2;
    }

    public class UALMultiSigResult
    {
        public bool IsValid { get; set; }
        public int RequiredSignatures { get; set; }
        public int ReceivedSignatures { get; set; }
        public int ValidSignatures { get; set; }
        public List<string> SignerIds { get; set; } = new();
        public DateTime ValidatedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    #endregion

    #region Visibility Models

    public class UALDashboardData
    {
        public UALEscrowMetrics EscrowMetrics { get; set; } = new();
        public UALSettlementMetrics SettlementMetrics { get; set; } = new();
        public UALPaymentMetrics PaymentMetrics { get; set; } = new();
        public DateTime RefreshedAt { get; set; }
    }

    public class UALEscrowMetrics
    {
        public int TotalActiveEscrows { get; set; }
        public decimal TotalEscrowValue { get; set; }
        public int EscrowsAwaitingRelease { get; set; }
        public int EscrowsInDispute { get; set; }
    }

    public class UALSettlementMetrics
    {
        public int TotalSettlementsToday { get; set; }
        public decimal TotalSettlementValueToday { get; set; }
        public double SuccessRate { get; set; }
        public int PendingSettlements { get; set; }
    }

    public class UALPaymentMetrics
    {
        public int TotalPaymentsToday { get; set; }
        public decimal TotalPaymentValueToday { get; set; }
        public double SuccessRate { get; set; }
        public int PendingPayments { get; set; }
    }

    public class UALHealthData
    {
        public string OverallHealth { get; set; } = string.Empty;
        public Dictionary<string, UALComponentHealth> ComponentHealth { get; set; } = new();
        public int ActiveConnections { get; set; }
        public int ThroughputPerSecond { get; set; }
        public double AverageLatencyMs { get; set; }
        public DateTime LastUpdated { get; set; }
    }

    public class UALComponentHealth
    {
        public string Status { get; set; } = string.Empty;
        public double Uptime { get; set; }
        public DateTime LastChecked { get; set; }
    }

    public class UALTransactionTrace
    {
        public string TransactionId { get; set; } = string.Empty;
        public List<UALFlowStep> FlowSteps { get; set; } = new();
        public TimeSpan TotalDuration { get; set; }
        public string CurrentStatus { get; set; } = string.Empty;
    }

    public class UALFlowStep
    {
        public string Step { get; set; } = string.Empty;
        public string Component { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public string Status { get; set; } = string.Empty;
    }

    #endregion

    #region Compliance Models

    public class UALComplianceRequest
    {
        public string EntityId { get; set; } = string.Empty;
        public string EntityType { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Jurisdiction { get; set; } = string.Empty;
        public Dictionary<string, object> AdditionalData { get; set; } = new();
    }

    public class UALComplianceResult
    {
        public bool IsCompliant { get; set; }
        public string EntityId { get; set; } = string.Empty;
        public List<UALComplianceCheck> ComplianceChecks { get; set; } = new();
        public double OverallScore { get; set; }
        public DateTime ValidatedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class UALComplianceCheck
    {
        public string CheckType { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public double Score { get; set; }
        public string Details { get; set; } = string.Empty;
    }

    public class UALComplianceReport
    {
        public string ReportId { get; set; } = string.Empty;
        public DateTime StartDate { get; set; }
        public DateTime EndDate { get; set; }
        public double OverallComplianceScore { get; set; }
        public List<UALComplianceCheck> ComplianceChecks { get; set; } = new();
        public List<string> Violations { get; set; } = new();
        public List<string> Jurisdictions { get; set; } = new();
        public DateTime GeneratedAt { get; set; }
    }

    #endregion

    #region Reconciliation Models

    public class UALReconciliationResult
    {
        public bool Success { get; set; }
        public string EntityId { get; set; } = string.Empty;
        public UALEntityType EntityType { get; set; }
        public string Status { get; set; } = string.Empty;
        public decimal ReconciledAmount { get; set; }
        public decimal DiscrepancyAmount { get; set; }
        public DateTime ReconciledAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class UALBatchReconciliationResult
    {
        public bool Success { get; set; }
        public int TotalEntities { get; set; }
        public int ReconciledEntities { get; set; }
        public int DiscrepancyEntities { get; set; }
        public List<UALReconciliationResult> Results { get; set; } = new();
        public DateTime ReconciledAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    #endregion

    #region Broadcast Models

    public class UALBroadcastResult
    {
        public bool Success { get; set; }
        public string BroadcastId { get; set; } = string.Empty;
        public string EntityId { get; set; } = string.Empty;
        public UALEntityType EntityType { get; set; }
        public Dictionary<string, bool> Targets { get; set; } = new();
        public DateTime BroadcastedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    #endregion

    #region Orchestration Models

    public class UALWorkflowRequest
    {
        public string WorkflowType { get; set; } = string.Empty;
        public List<UALWorkflowStep> Steps { get; set; } = new();
        public Dictionary<string, object> GlobalParameters { get; set; } = new();
        public int MaxConcurrency { get; set; } = 1;
        public TimeSpan Timeout { get; set; } = TimeSpan.FromMinutes(30);
    }

    public class UALWorkflowStep
    {
        public string StepName { get; set; } = string.Empty;
        public UALOperationType OperationType { get; set; }
        public Dictionary<string, object> Parameters { get; set; } = new();
        public string SignerId { get; set; } = string.Empty;
        public bool ContinueOnFailure { get; set; } = false;
        public List<string> DependsOn { get; set; } = new();
    }

    public class UALWorkflowStepResult
    {
        public bool Success { get; set; }
        public string StepName { get; set; } = string.Empty;
        public UALOperationType OperationType { get; set; }
        public Dictionary<string, object> Data { get; set; } = new();
        public DateTime CompletedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class UALOrchestrationResult
    {
        public bool Success { get; set; }
        public string WorkflowId { get; set; } = string.Empty;
        public string WorkflowType { get; set; } = string.Empty;
        public List<UALWorkflowStepResult> StepResults { get; set; } = new();
        public int TotalSteps { get; set; }
        public int CompletedSteps { get; set; }
        public DateTime CompletedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    #endregion
}

using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace OmegaOmega.KoreNet.Infrastructure.Services.Integration
{
    public interface IKoreOrchestratorClient
    {
        Task<OrchestrationResult> ExecuteWorkflowAsync(WorkflowRequest request, CancellationToken ct = default);
        Task<OrchestrationResult> GetWorkflowStatusAsync(string workflowId, CancellationToken ct = default);
        Task<List<WorkflowDefinition>> ListWorkflowsAsync(CancellationToken ct = default);
        Task<OrchestrationResult> CancelWorkflowAsync(string workflowId, CancellationToken ct = default);
        Task<OrchestrationResult> RetryWorkflowAsync(string workflowId, CancellationToken ct = default);
        Task<SettlementOrchestrationResult> ExecuteSettlementAsync(SettlementOrchestrationRequest request, CancellationToken ct = default);
        Task<KIPPackResult> GenerateKIPPackAsync(string settlementId, CancellationToken ct = default);
        Task<ULLBroadcastResult> BroadcastToULLAsync(ULLBroadcastRequest request, CancellationToken ct = default);
        Task<ReleaseWorkflowResult> ExecuteReleaseWorkflowAsync(ReleaseWorkflowRequest request, CancellationToken ct = default);
        Task<OrchestrationMetrics> GetOrchestrationMetricsAsync(CancellationToken ct = default);
    }

    public class WorkflowRequest
    {
        public string WorkflowType { get; set; } = string.Empty;
        public string Name { get; set; } = string.Empty;
        public Dictionary<string, object> Parameters { get; set; } = new();
        public string InitiatorId { get; set; } = string.Empty;
        public int Priority { get; set; } = 5;
        public TimeSpan? Timeout { get; set; }
        public List<string> RequiredApprovers { get; set; } = new();
    }

    public class OrchestrationResult
    {
        public bool Success { get; set; }
        public string WorkflowId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string CurrentStep { get; set; } = string.Empty;
        public List<WorkflowStep> Steps { get; set; } = new();
        public DateTime StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public Dictionary<string, object> Output { get; set; } = new();
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class WorkflowStep
    {
        public string StepId { get; set; } = string.Empty;
        public string Name { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime? StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public string Details { get; set; } = string.Empty;
    }

    public class WorkflowDefinition
    {
        public string WorkflowType { get; set; } = string.Empty;
        public string Name { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public List<string> RequiredParameters { get; set; } = new();
        public List<string> Steps { get; set; } = new();
        public bool RequiresApproval { get; set; }
        public int DefaultPriority { get; set; }
    }

    public class SettlementOrchestrationRequest
    {
        public string SourceAccount { get; set; } = string.Empty;
        public string DestinationAccount { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string SettlementType { get; set; } = "STANDARD";
        public bool UseEscrow { get; set; } = true;
        public List<string> Signers { get; set; } = new();
        public int RequiredSignatures { get; set; } = 2;
        public bool GenerateKIPPack { get; set; } = true;
        public bool BroadcastToULL { get; set; } = true;
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class SettlementOrchestrationResult
    {
        public bool Success { get; set; }
        public string SettlementId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string CurrentPhase { get; set; } = string.Empty;
        public List<OrchestratorSettlementPhase> Phases { get; set; } = new();
        public string EscrowId { get; set; } = string.Empty;
        public string KIPPackId { get; set; } = string.Empty;
        public string ULLBroadcastId { get; set; } = string.Empty;
        public string TransactionHash { get; set; } = string.Empty;
        public DateTime InitiatedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class OrchestratorSettlementPhase
    {
        public string Phase { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime? StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public string Details { get; set; } = string.Empty;
    }

    public class KIPPackResult
    {
        public bool Success { get; set; }
        public string KIPPackId { get; set; } = string.Empty;
        public string SettlementId { get; set; } = string.Empty;
        public List<KIPSection> Sections { get; set; } = new();
        public string PdfUrl { get; set; } = string.Empty;
        public string ProofHash { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class KIPSection
    {
        public string SectionName { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public List<string> Documents { get; set; } = new();
    }

    public class ULLBroadcastRequest
    {
        public string SettlementId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public List<string> TargetSystems { get; set; } = new();
        public Dictionary<string, object> Payload { get; set; } = new();
    }

    public class ULLBroadcastResult
    {
        public bool Success { get; set; }
        public string BroadcastId { get; set; } = string.Empty;
        public Dictionary<string, string> TargetStatuses { get; set; } = new();
        public DateTime BroadcastedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class ReleaseWorkflowRequest
    {
        public string EscrowId { get; set; } = string.Empty;
        public string SettlementId { get; set; } = string.Empty;
        public string AuthorizerId { get; set; } = string.Empty;
        public List<string> Signatures { get; set; } = new();
        public string ReleaseCode { get; set; } = string.Empty;
        public bool BypassAutoClear { get; set; } = false;
    }

    public class ReleaseWorkflowResult
    {
        public bool Success { get; set; }
        public string ReleaseId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public List<ReleaseStep> Steps { get; set; } = new();
        public string TransactionHash { get; set; } = string.Empty;
        public DateTime InitiatedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class ReleaseStep
    {
        public string Step { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime? CompletedAt { get; set; }
    }

    public class OrchestrationMetrics
    {
        public int TotalWorkflowsToday { get; set; }
        public int ActiveWorkflows { get; set; }
        public int CompletedWorkflows { get; set; }
        public int FailedWorkflows { get; set; }
        public TimeSpan AverageCompletionTime { get; set; }
        public double SuccessRate { get; set; }
        public Dictionary<string, int> WorkflowsByType { get; set; } = new();
        public DateTime LastUpdated { get; set; }
    }
}

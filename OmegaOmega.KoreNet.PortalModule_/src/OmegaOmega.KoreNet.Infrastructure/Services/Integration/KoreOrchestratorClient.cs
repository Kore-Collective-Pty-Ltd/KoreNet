using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using KoreNet.Config.Options;

namespace OmegaOmega.KoreNet.Infrastructure.Services.Integration
{
    public class KoreOrchestratorClient : BaseKoreNetClient, IKoreOrchestratorClient
    {
        public KoreOrchestratorClient(
            HttpClient httpClient,
            ILogger<KoreOrchestratorClient> logger,
            IOptions<KoreNetOptions> options) : base(httpClient, logger, options)
        {
        }

        public async Task<OrchestrationResult> ExecuteWorkflowAsync(WorkflowRequest request, CancellationToken ct = default)
        {
            Logger.LogInformation("Executing workflow {WorkflowType}", request.WorkflowType);
            var result = await PostAsync<WorkflowRequest, OrchestrationResult>("/orchestrator/workflows", request, ct);
            return result ?? new OrchestrationResult { Success = false, ErrorMessage = "Failed to execute workflow" };
        }

        public async Task<OrchestrationResult> GetWorkflowStatusAsync(string workflowId, CancellationToken ct = default)
        {
            Logger.LogInformation("Getting workflow status for {WorkflowId}", workflowId);
            var result = await GetAsync<OrchestrationResult>($"/orchestrator/workflows/{workflowId}", ct);
            return result ?? new OrchestrationResult { Success = false, WorkflowId = workflowId, ErrorMessage = "Workflow not found" };
        }

        public async Task<List<WorkflowDefinition>> ListWorkflowsAsync(CancellationToken ct = default)
        {
            Logger.LogInformation("Listing available workflows");
            var result = await GetAsync<List<WorkflowDefinition>>("/orchestrator/workflows/definitions", ct);
            return result ?? new List<WorkflowDefinition>();
        }

        public async Task<OrchestrationResult> CancelWorkflowAsync(string workflowId, CancellationToken ct = default)
        {
            Logger.LogInformation("Cancelling workflow {WorkflowId}", workflowId);
            var result = await PostAsync<object, OrchestrationResult>($"/orchestrator/workflows/{workflowId}/cancel", new { }, ct);
            return result ?? new OrchestrationResult { Success = false, WorkflowId = workflowId, ErrorMessage = "Failed to cancel workflow" };
        }

        public async Task<OrchestrationResult> RetryWorkflowAsync(string workflowId, CancellationToken ct = default)
        {
            Logger.LogInformation("Retrying workflow {WorkflowId}", workflowId);
            var result = await PostAsync<object, OrchestrationResult>($"/orchestrator/workflows/{workflowId}/retry", new { }, ct);
            return result ?? new OrchestrationResult { Success = false, WorkflowId = workflowId, ErrorMessage = "Failed to retry workflow" };
        }

        public async Task<SettlementOrchestrationResult> ExecuteSettlementAsync(SettlementOrchestrationRequest request, CancellationToken ct = default)
        {
            Logger.LogInformation("Executing settlement for {Amount} {Currency}", request.Amount, request.Currency);
            var result = await PostAsync<SettlementOrchestrationRequest, SettlementOrchestrationResult>("/orchestrator/settlements", request, ct);
            return result ?? new SettlementOrchestrationResult { Success = false, ErrorMessage = "Failed to execute settlement" };
        }

        public async Task<KIPPackResult> GenerateKIPPackAsync(string settlementId, CancellationToken ct = default)
        {
            Logger.LogInformation("Generating KIP pack for settlement {SettlementId}", settlementId);
            var result = await PostAsync<object, KIPPackResult>($"/orchestrator/settlements/{settlementId}/kip-pack", new { }, ct);
            return result ?? new KIPPackResult { Success = false, SettlementId = settlementId, ErrorMessage = "Failed to generate KIP pack" };
        }

        public async Task<ULLBroadcastResult> BroadcastToULLAsync(ULLBroadcastRequest request, CancellationToken ct = default)
        {
            Logger.LogInformation("Broadcasting to ULL for settlement {SettlementId}", request.SettlementId);
            var result = await PostAsync<ULLBroadcastRequest, ULLBroadcastResult>("/orchestrator/ull/broadcast", request, ct);
            return result ?? new ULLBroadcastResult { Success = false, ErrorMessage = "Failed to broadcast to ULL" };
        }

        public async Task<ReleaseWorkflowResult> ExecuteReleaseWorkflowAsync(ReleaseWorkflowRequest request, CancellationToken ct = default)
        {
            Logger.LogInformation("Executing release workflow for escrow {EscrowId}", request.EscrowId);
            var result = await PostAsync<ReleaseWorkflowRequest, ReleaseWorkflowResult>("/orchestrator/release-workflow", request, ct);
            return result ?? new ReleaseWorkflowResult { Success = false, ErrorMessage = "Failed to execute release workflow" };
        }

        public async Task<OrchestrationMetrics> GetOrchestrationMetricsAsync(CancellationToken ct = default)
        {
            Logger.LogInformation("Getting orchestration metrics");
            var result = await GetAsync<OrchestrationMetrics>("/orchestrator/metrics", ct);
            return result ?? new OrchestrationMetrics { LastUpdated = DateTime.UtcNow };
        }
    }
}

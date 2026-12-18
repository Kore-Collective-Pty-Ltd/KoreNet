using System;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Models;

namespace KoreNet.API.Services
{
    public interface IMasterOrchestrationService
    {
        Task<MasterOrchestrationResult> ExecuteMasterWorkflowAsync(MasterWorkflowDefinition workflow);
        Task<GlobalCoordinationStatus> CoordinateGlobalOperationsAsync(List<string> modules);
        Task<CrossModuleTransaction> ExecuteCrossModuleTransactionAsync(TransactionDefinition transaction);
        Task<MasterReconciliationResult> ReconcileGlobalStateAsync();
        Task<MasterReconciliationResult> GetLatestReconciliationResultAsync();
    }

    public class MasterOrchestrationService : IMasterOrchestrationService
    {
        private readonly ILogger<MasterOrchestrationService> _logger;
        private readonly IAdvancedOrchestrationService _orchestrationService;
        private readonly ICrossModuleIntegrationService _crossModuleService;
        private readonly IWorldExpertFeaturesService _expertService;
        private readonly IHttpClientFactory _httpClientFactory;
        private static readonly string FabricDataBaseUrl = Environment.GetEnvironmentVariable("FABRIC_DATA_URL") ?? "http://fabric-data.korenet.svc.cluster.local:5000";

        public MasterOrchestrationService(
            ILogger<MasterOrchestrationService> logger,
            IAdvancedOrchestrationService orchestrationService,
            ICrossModuleIntegrationService crossModuleService,
            IWorldExpertFeaturesService expertService,
            IHttpClientFactory httpClientFactory)
        {
            _logger = logger;
            _orchestrationService = orchestrationService;
            _crossModuleService = crossModuleService;
            _expertService = expertService;
            _httpClientFactory = httpClientFactory;
        }

        public async Task<MasterOrchestrationResult> ExecuteMasterWorkflowAsync(MasterWorkflowDefinition workflow)
        {
            var result = new MasterOrchestrationResult
            {
                WorkflowId = $"WF-{DateTime.UtcNow:yyyyMMddHHmmss}",
                WorkflowName = workflow.WorkflowName,
                StartTime = DateTime.UtcNow,
                Status = "Running",
                Phases = new List<WorkflowPhase>()
            };
            _logger.LogInformation("Executing master workflow: {WorkflowName}", workflow.WorkflowName);

            try
            {
                foreach (var phase in workflow.Phases)
                {
                    var phaseResult = await ExecuteWorkflowPhaseAsync(phase);
                    result.Phases.Add(phaseResult);

                    if (!phaseResult.Success && !phase.ContinueOnFailure)
                    {
                        result.Status = "Failed";
                        result.FailureReason = $"Phase {phase.PhaseName} failed";
                        break;
                    }
                }

                if (result.Status != "Failed")
                {
                    result.Status = "Completed";
                }

                result.EndTime = DateTime.UtcNow;
                result.Duration = (result.EndTime.Value - result.StartTime).TotalSeconds;

                _logger.LogInformation("Master workflow completed: {WorkflowId}, Status: {Status}", 
                    result.WorkflowId, result.Status);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Master workflow execution failed: {WorkflowName}", workflow.WorkflowName);
                result.Status = "Failed";
                result.FailureReason = ex.Message;
            }

            return result;
        }

        private async Task<WorkflowPhase> ExecuteWorkflowPhaseAsync(PhaseDefinition phase)
        {
            var phaseResult = new WorkflowPhase
            {
                PhaseName = phase.PhaseName,
                StartTime = DateTime.UtcNow,
                Operations = new List<PhaseOperation>()
            };

            try
            {
                foreach (var operation in phase.Operations)
                {
                    var opResult = await ExecutePhaseOperationAsync(operation);
                    phaseResult.Operations.Add(opResult);

                    if (!opResult.Success && !operation.Optional)
                    {
                        phaseResult.Success = false;
                        break;
                    }
                }

                if (phaseResult.Success)
                {
                    phaseResult.Success = phaseResult.Operations.All(op => op.Success || op.Optional);
                }

                phaseResult.EndTime = DateTime.UtcNow;
                phaseResult.Duration = (phaseResult.EndTime.Value - phaseResult.StartTime).TotalSeconds;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Phase execution failed: {PhaseName}", phase.PhaseName);
                phaseResult.Success = false;
                phaseResult.Error = ex.Message;
            }

            return phaseResult;
        }

        private async Task<PhaseOperation> ExecutePhaseOperationAsync(OperationDefinition operation)
        {
            var opResult = new PhaseOperation
            {
                OperationName = operation.OperationName,
                StartTime = DateTime.UtcNow,
                Optional = operation.Optional
            };

            try
            {
                _logger.LogDebug("Executing operation: {OperationName}", operation.OperationName);

                switch (operation.OperationType.ToLower())
                {
                    case "vault":
                        await ExecuteVaultOperationAsync(operation);
                        break;
                    case "settlement":
                        await ExecuteSettlementOperationAsync(operation);
                        break;
                    case "blockchain":
                        await ExecuteBlockchainOperationAsync(operation);
                        break;
                    case "compliance":
                        await ExecuteComplianceOperationAsync(operation);
                        break;
                    case "integration":
                        await _crossModuleService.ExecuteIntegrationAsync(operation.OperationName, operation.Parameters);
                        break;
                    default:
                        _logger.LogWarning("Unknown operation type: {OperationType}", operation.OperationType);
                        break;
                }

                opResult.Success = true;
                opResult.EndTime = DateTime.UtcNow;
                opResult.Duration = (opResult.EndTime.Value - opResult.StartTime).TotalSeconds;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation execution failed: {OperationName}", operation.OperationName);
                opResult.Success = false;
                opResult.Error = ex.Message;
            }

            return opResult;
        }

        private async Task PostToFabricDataAsync(string endpoint, object payload, string operationName)
        {
            var client = _httpClientFactory.CreateClient("MasterOrchestration");
            var jsonPayload = JsonSerializer.Serialize(payload);
            var httpContent = new StringContent(jsonPayload, Encoding.UTF8, "application/json");
            var response = await client.PostAsync($"{FabricDataBaseUrl}{endpoint}", httpContent);
            if (!response.IsSuccessStatusCode)
            {
                var body = await response.Content.ReadAsStringAsync();
                throw new InvalidOperationException($"{operationName} failed: HTTP {(int)response.StatusCode} - {body}");
            }
            _logger.LogInformation("{Operation} completed via Fabric.Data", operationName);
        }

        private async Task ExecuteVaultOperationAsync(OperationDefinition operation)
        {
            _logger.LogInformation("Executing vault operation: {OperationName}", operation.OperationName);
            await PostToFabricDataAsync(
                "/api/orchestration/vault/execute",
                new { operationName = operation.OperationName, parameters = (object?)operation.Parameters ?? new {} },
                "VaultOperation");
        }

        private async Task ExecuteSettlementOperationAsync(OperationDefinition operation)
        {
            _logger.LogInformation("Executing settlement operation: {OperationName}", operation.OperationName);
            await PostToFabricDataAsync(
                "/api/orchestration/settlement/execute",
                new { operationName = operation.OperationName, parameters = (object?)operation.Parameters ?? new {} },
                "SettlementOperation");
        }

        private async Task ExecuteBlockchainOperationAsync(OperationDefinition operation)
        {
            _logger.LogInformation("Executing blockchain operation: {OperationName}", operation.OperationName);
            await PostToFabricDataAsync(
                "/api/orchestration/blockchain/execute",
                new { operationName = operation.OperationName, parameters = (object?)operation.Parameters ?? new {} },
                "BlockchainOperation");
        }

        private async Task ExecuteComplianceOperationAsync(OperationDefinition operation)
        {
            _logger.LogInformation("Executing compliance operation: {OperationName}", operation.OperationName);
            await PostToFabricDataAsync(
                "/api/orchestration/compliance/execute",
                new { operationName = operation.OperationName, parameters = (object?)operation.Parameters ?? new {} },
                "ComplianceOperation");
        }

        public async Task<CrossModuleTransaction> ExecuteCrossModuleTransactionAsync(TransactionDefinition transaction)
        {
            _logger.LogInformation("Executing cross-module transaction: {TransactionType}", transaction.TransactionType);

            var client = _httpClientFactory.CreateClient("MasterOrchestration");
            var payload = JsonSerializer.Serialize(new { transactionType = transaction.TransactionType, parameters = transaction.Parameters });
            var httpContent = new StringContent(payload, Encoding.UTF8, "application/json");
            var response = await client.PostAsync($"{FabricDataBaseUrl}/api/orchestration/cross-module/execute", httpContent);
            response.EnsureSuccessStatusCode();
            var json = await response.Content.ReadAsStringAsync();
            var data = JsonSerializer.Deserialize<JsonElement>(json);

            var result = new CrossModuleTransaction
            {
                TransactionId = data.TryGetProperty("transactionId", out var tid) ? (tid.ValueKind == JsonValueKind.String ? tid.GetString() ?? $"CMT-{DateTime.UtcNow:yyyyMMddHHmmss}" : tid.ToString()) : $"CMT-{DateTime.UtcNow:yyyyMMddHHmmss}",
                TransactionType = transaction.TransactionType,
                StartTime = DateTime.UtcNow,
                Status = data.TryGetProperty("status", out var st) ? (st.ValueKind == JsonValueKind.String ? st.GetString() ?? "Completed" : st.ToString()) : "Completed",
                Steps = new List<TransactionStep>()
            };

            if (data.TryGetProperty("steps", out var stepsArr) && stepsArr.ValueKind == JsonValueKind.Array)
            {
                foreach (var step in stepsArr.EnumerateArray())
                {
                    result.Steps.Add(new TransactionStep
                    {
                        StepName = step.TryGetProperty("stepName", out var sn) ? (sn.ValueKind == JsonValueKind.String ? sn.GetString() ?? "" : sn.ToString()) : "",
                        Status = step.TryGetProperty("status", out var ss) ? (ss.ValueKind == JsonValueKind.String ? ss.GetString() ?? "" : ss.ToString()) : "",
                        Timestamp = DateTime.UtcNow
                    });
                }
            }

            result.EndTime = DateTime.UtcNow;
            return result;
        }

        public async Task<GlobalCoordinationStatus> CoordinateGlobalOperationsAsync(List<string> modules)
        {
            _logger.LogInformation("Coordinating global operations for {ModuleCount} modules", modules.Count);

            var client = _httpClientFactory.CreateClient("MasterOrchestration");
            var payload = JsonSerializer.Serialize(new { modules });
            var httpContent = new StringContent(payload, Encoding.UTF8, "application/json");
            var response = await client.PostAsync($"{FabricDataBaseUrl}/api/orchestration/coordinate/global", httpContent);
            response.EnsureSuccessStatusCode();
            var json = await response.Content.ReadAsStringAsync();
            var data = JsonSerializer.Deserialize<JsonElement>(json);

            var status = new GlobalCoordinationStatus
            {
                CoordinationId = data.TryGetProperty("coordinationId", out var cid) ? (cid.ValueKind == JsonValueKind.String ? cid.GetString() ?? $"COORD-{DateTime.UtcNow:yyyyMMddHHmmss}" : cid.ToString()) : $"COORD-{DateTime.UtcNow:yyyyMMddHHmmss}",
                Timestamp = DateTime.UtcNow,
                OverallStatus = data.TryGetProperty("overallStatus", out var os) ? (os.ValueKind == JsonValueKind.String ? os.GetString() ?? "Unknown" : os.ToString()) : "Unknown",
                ModuleStatuses = new List<ModuleCoordinationStatus>()
            };

            if (data.TryGetProperty("moduleStatuses", out var msArr) && msArr.ValueKind == JsonValueKind.Array)
            {
                foreach (var ms in msArr.EnumerateArray())
                {
                    status.ModuleStatuses.Add(new ModuleCoordinationStatus
                    {
                        ModuleName = ms.TryGetProperty("moduleName", out var mn) ? (mn.ValueKind == JsonValueKind.String ? mn.GetString() ?? "" : mn.ToString()) : "",
                        Status = ms.TryGetProperty("status", out var mss) ? (mss.ValueKind == JsonValueKind.String ? mss.GetString() ?? "" : mss.ToString()) : "",
                        LastSync = DateTime.UtcNow,
                        Health = ms.TryGetProperty("health", out var mh) ? (mh.ValueKind == JsonValueKind.String ? mh.GetString() ?? "" : mh.ToString()) : "",
                        Latency = ms.TryGetProperty("latency", out var ml) && ml.ValueKind == JsonValueKind.Number && ml.TryGetInt32(out var mli) ? mli : 0
                    });
                }
            }

            return status;
        }

        private static MasterReconciliationResult DeserializeReconciliationResult(JsonElement data)
        {
            var result = new MasterReconciliationResult
            {
                ReconciliationId = data.TryGetProperty("reconciliationId", out var rid) && rid.ValueKind == JsonValueKind.String ? rid.GetString() ?? $"RECON-{DateTime.UtcNow:yyyyMMddHHmmss}" : $"RECON-{DateTime.UtcNow:yyyyMMddHHmmss}",
                Timestamp = DateTime.UtcNow,
                TotalRecords = data.TryGetProperty("totalRecords", out var tr) && tr.ValueKind == JsonValueKind.Number && tr.TryGetInt32(out var tri) ? tri : 0,
                ReconciledRecords = data.TryGetProperty("reconciledRecords", out var rr) && rr.ValueKind == JsonValueKind.Number && rr.TryGetInt32(out var rri) ? rri : 0,
                DiscrepancyCount = data.TryGetProperty("discrepancyCount", out var dc) && dc.ValueKind == JsonValueKind.Number && dc.TryGetInt32(out var dci) ? dci : 0,
                ReconciliationScore = data.TryGetProperty("reconciliationScore", out var rs) && rs.ValueKind == JsonValueKind.Number && rs.TryGetDouble(out var rsDbl) ? rsDbl : 0,
                Discrepancies = new List<StateDiscrepancy>()
            };

            if (data.TryGetProperty("discrepancies", out var discArr) && discArr.ValueKind == JsonValueKind.Array)
            {
                foreach (var d in discArr.EnumerateArray())
                {
                    result.Discrepancies.Add(new StateDiscrepancy
                    {
                        RecordId = d.TryGetProperty("recordId", out var drid) ? (drid.ValueKind == JsonValueKind.String ? drid.GetString() ?? "" : drid.ToString()) : "",
                        Module1 = d.TryGetProperty("module1", out var m1) ? (m1.ValueKind == JsonValueKind.String ? m1.GetString() ?? "" : m1.ToString()) : "",
                        Module2 = d.TryGetProperty("module2", out var m2) ? (m2.ValueKind == JsonValueKind.String ? m2.GetString() ?? "" : m2.ToString()) : "",
                        Difference = d.TryGetProperty("difference", out var diff) ? (diff.ValueKind == JsonValueKind.String ? diff.GetString() ?? "" : diff.ToString()) : "",
                        Severity = d.TryGetProperty("severity", out var sev) ? (sev.ValueKind == JsonValueKind.String ? sev.GetString() ?? "" : sev.ToString()) : ""
                    });
                }
            }

            return result;
        }

        private static async Task EnsureSuccessWithBodyAsync(HttpResponseMessage response, string operationName)
        {
            if (response.IsSuccessStatusCode)
                return;

            var body = await response.Content.ReadAsStringAsync();
            throw new InvalidOperationException($"{operationName} failed: HTTP {(int)response.StatusCode} - {body}");
        }

        public async Task<MasterReconciliationResult> ReconcileGlobalStateAsync()
        {
            _logger.LogInformation("Reconciling global state across all modules");

            var client = _httpClientFactory.CreateClient("MasterOrchestration");
            var response = await client.PostAsync(
                $"{FabricDataBaseUrl}/api/orchestration/reconcile/global",
                new StringContent("{}", Encoding.UTF8, "application/json"));
            await EnsureSuccessWithBodyAsync(response, "ReconcileGlobalState");

            var json = await response.Content.ReadAsStringAsync();
            var data = JsonSerializer.Deserialize<JsonElement>(json);
            return DeserializeReconciliationResult(data);
        }

        public async Task<MasterReconciliationResult> GetLatestReconciliationResultAsync()
        {
            _logger.LogInformation("Fetching latest reconciliation result");

            var client = _httpClientFactory.CreateClient("MasterOrchestration");
            var response = await client.GetAsync($"{FabricDataBaseUrl}/api/orchestration/reconcile/latest");
            await EnsureSuccessWithBodyAsync(response, "GetLatestReconciliationResult");

            var json = await response.Content.ReadAsStringAsync();
            var data = JsonSerializer.Deserialize<JsonElement>(json);
            return DeserializeReconciliationResult(data);
        }
    }

    public class MasterWorkflowDefinition
    {
        public string WorkflowName { get; set; }
        public List<PhaseDefinition> Phases { get; set; }
    }

    public class PhaseDefinition
    {
        public string PhaseName { get; set; }
        public List<OperationDefinition> Operations { get; set; }
        public bool ContinueOnFailure { get; set; }
    }

    public class OperationDefinition
    {
        public string OperationName { get; set; }
        public string OperationType { get; set; }
        public bool Optional { get; set; }
        public dynamic Parameters { get; set; }
    }

    public class MasterOrchestrationResult
    {
        public string WorkflowId { get; set; }
        public string WorkflowName { get; set; }
        public DateTime StartTime { get; set; }
        public DateTime? EndTime { get; set; }
        public double Duration { get; set; }
        public string Status { get; set; }
        public string FailureReason { get; set; }
        public List<WorkflowPhase> Phases { get; set; }
    }

    public class WorkflowPhase
    {
        public string PhaseName { get; set; }
        public DateTime StartTime { get; set; }
        public DateTime? EndTime { get; set; }
        public double Duration { get; set; }
        public bool Success { get; set; } = true;
        public string Error { get; set; }
        public List<PhaseOperation> Operations { get; set; }
    }

    public class PhaseOperation
    {
        public string OperationName { get; set; }
        public DateTime StartTime { get; set; }
        public DateTime? EndTime { get; set; }
        public double Duration { get; set; }
        public bool Success { get; set; }
        public bool Optional { get; set; }
        public string Error { get; set; }
    }

    public class GlobalCoordinationStatus
    {
        public string CoordinationId { get; set; }
        public DateTime Timestamp { get; set; }
        public string OverallStatus { get; set; }
        public List<ModuleCoordinationStatus> ModuleStatuses { get; set; }
    }

    public class ModuleCoordinationStatus
    {
        public string ModuleName { get; set; }
        public string Status { get; set; }
        public DateTime LastSync { get; set; }
        public string Health { get; set; }
        public int Latency { get; set; }
    }

    public class TransactionDefinition
    {
        public string TransactionType { get; set; }
        public Dictionary<string, object> Parameters { get; set; }
    }

    public class CrossModuleTransaction
    {
        public string TransactionId { get; set; }
        public string TransactionType { get; set; }
        public DateTime StartTime { get; set; }
        public DateTime? EndTime { get; set; }
        public string Status { get; set; }
        public List<TransactionStep> Steps { get; set; }
    }

    public class TransactionStep
    {
        public string StepName { get; set; }
        public string Status { get; set; }
        public DateTime Timestamp { get; set; }
    }

    public class MasterReconciliationResult
    {
        public string ReconciliationId { get; set; }
        public DateTime Timestamp { get; set; }
        public int TotalRecords { get; set; }
        public int ReconciledRecords { get; set; }
        public int DiscrepancyCount { get; set; }
        public double ReconciliationScore { get; set; }
        public List<StateDiscrepancy> Discrepancies { get; set; }
    }

    public class StateDiscrepancy
    {
        public string RecordId { get; set; }
        public string Module1 { get; set; }
        public string Module2 { get; set; }
        public string Difference { get; set; }
        public string Severity { get; set; }
    }
}

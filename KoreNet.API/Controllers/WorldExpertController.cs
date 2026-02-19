using Microsoft.AspNetCore.Mvc;
using System.Threading.Tasks;
using System.Collections.Generic;
using System.Text.Json;
using KoreNet.API.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/world-expert")]
    public class WorldExpertController : ControllerBase
    {
        private readonly WorldExpertService _worldExpertService;
        private readonly IWorldExpertFeaturesService _featuresService;
        private readonly ILickOrchestrationService _lickOrchestrationService;
        private readonly IMasterOrchestrationService _masterOrchestrationService;
        private readonly ILogger<WorldExpertController> _logger;

        public WorldExpertController(
            WorldExpertService worldExpertService,
            IWorldExpertFeaturesService featuresService,
            ILickOrchestrationService lickOrchestrationService,
            IMasterOrchestrationService masterOrchestrationService,
            ILogger<WorldExpertController> logger)
        {
            _worldExpertService = worldExpertService;
            _featuresService = featuresService;
            _lickOrchestrationService = lickOrchestrationService;
            _masterOrchestrationService = masterOrchestrationService;
            _logger = logger;
        }

        [HttpPost("workflow/execute")]
        public async Task<IActionResult> ExecuteWorldExpertWorkflow([FromBody] WorldExpertRequest request)
        {
            var result = await _worldExpertService.ExecuteWorldExpertWorkflow(request);
            return Ok(new
            {
                success = result.Success,
                expertLevel = result.ExpertLevel,
                workflowId = result.WorkflowId,
                workflowName = result.WorkflowName,
                duration = (result.EndTime - result.StartTime).TotalSeconds,
                message = result.Message,
                data = result
            });
        }

        [HttpGet("metrics")]
        public async Task<IActionResult> GetWorldExpertMetrics()
        {
            var metrics = await _worldExpertService.GetWorldExpertMetrics();
            return Ok(new
            {
                success = true,
                expertiseLevel = metrics.OverallExpertiseLevel,
                modulesIntegrated = metrics.ModulesIntegrated,
                totalCapabilities = metrics.TotalCapabilities,
                performanceScore = metrics.PerformanceScore,
                innovationIndex = metrics.InnovationIndex,
                quantumReadiness = metrics.QuantumReadiness,
                metrics = metrics
            });
        }

        [HttpPost("analysis/execute")]
        public async Task<IActionResult> ExecuteAnalysis([FromBody] Dictionary<string, object> request)
        {
            var analysisType = request.ContainsKey("analysisType") ? request["analysisType"]?.ToString() ?? "General" : "General";
            var result = await _featuresService.ExecuteWorldExpertAnalysisAsync(analysisType, request);
            return Ok(new { success = result.Success, message = result.Message, data = result });
        }

        [HttpPost("infrastructure/optimize")]
        public async Task<IActionResult> OptimizeInfrastructure([FromBody] Dictionary<string, object> request)
        {
            var region = request.ContainsKey("region") ? request["region"]?.ToString() ?? "global" : "global";
            var result = await _featuresService.OptimizeGlobalInfrastructureAsync(region);
            return Ok(new { success = result.Success, message = result.Message, data = result });
        }

        [HttpPost("quantum/analyze")]
        public async Task<IActionResult> PerformQuantumAnalysis([FromBody] Dictionary<string, object> request)
        {
            var result = await _featuresService.PerformQuantumAnalysisAsync(request);
            return Ok(new { success = result.Success, message = result.Message, data = result });
        }

        [HttpPost("ai/optimize")]
        public async Task<IActionResult> ExecuteAIOptimization([FromBody] Dictionary<string, object> request)
        {
            var modelType = request.ContainsKey("modelType") ? request["modelType"]?.ToString() ?? "General" : "General";
            var result = await _featuresService.ExecuteAIModelOptimizationAsync(modelType);
            return Ok(new { success = result.Success, message = result.Message, data = result });
        }

        [HttpGet("quantum/readiness")]
        public async Task<IActionResult> GetQuantumReadiness()
        {
            var status = await _lickOrchestrationService.GetQuantumReadinessAsync();
            return Ok(new
            {
                success = true,
                readinessScore = status.ReadinessScore,
                quantumResistantAlgorithms = status.QuantumResistantAlgorithms,
                postQuantumCryptography = status.PostQuantumCryptography,
                quantumKeyDistribution = status.QuantumKeyDistribution,
                quantumRandomNumberGeneration = status.QuantumRandomNumberGeneration,
                recommendations = status.Recommendations,
                assessedAt = status.AssessedAt
            });
        }

        [HttpGet("mesh/status")]
        public async Task<IActionResult> GetGlobalMeshStatus()
        {
            var status = await _lickOrchestrationService.GetGlobalMeshCoordinationAsync();
            return Ok(new
            {
                success = true,
                totalRegions = status.TotalRegions,
                activeRegions = status.ActiveRegions,
                totalModules = status.TotalModules,
                healthyModules = status.HealthyModules,
                crossRegionSync = status.CrossRegionSync,
                consensusAchieved = status.ConsensusAchieved,
                meshLatency = status.MeshLatency.TotalMilliseconds,
                regions = status.Regions,
                timestamp = status.Timestamp
            });
        }

        [HttpPost("reconciliation/global")]
        public async Task<IActionResult> ReconcileGlobalState()
        {
            var result = await _masterOrchestrationService.ReconcileGlobalStateAsync();
            return Ok(new
            {
                success = true,
                reconciliationId = result.ReconciliationId,
                totalRecords = result.TotalRecords,
                reconciledRecords = result.ReconciledRecords,
                discrepancyCount = result.DiscrepancyCount,
                reconciliationScore = result.ReconciliationScore,
                discrepancies = result.Discrepancies,
                timestamp = result.Timestamp
            });
        }

        [HttpPost("coordination/global")]
        public async Task<IActionResult> CoordinateGlobal([FromBody] Dictionary<string, object> request)
        {
            var modules = new List<string> { "Fabric.Data", "KoreID", "KoreValues", "Treasury", "Blockchain", "Compliance", "Settlement" };
            if (request.ContainsKey("modules") && request["modules"] is JsonElement moduleElement && moduleElement.ValueKind == JsonValueKind.Array)
            {
                var parsed = moduleElement.EnumerateArray().Select(m => m.ValueKind == JsonValueKind.String ? m.GetString() ?? "" : "").Where(s => !string.IsNullOrEmpty(s)).ToList();
                if (parsed.Count > 0)
                    modules = parsed;
            }
            var status = await _masterOrchestrationService.CoordinateGlobalOperationsAsync(modules);
            return Ok(new
            {
                success = true,
                coordinationId = status.CoordinationId,
                overallStatus = status.OverallStatus,
                moduleStatuses = status.ModuleStatuses,
                timestamp = status.Timestamp
            });
        }
    }
}

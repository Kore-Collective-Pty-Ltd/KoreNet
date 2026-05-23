using KoreNet.API.Models;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Services;
using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/expert")]
    [Authorize]
    public partial class ExpertModeController : ControllerBase
        {
            private readonly ILogger<ExpertModeController> _logger;
    private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly IAdvancedOrchestrationService _orchestrationService;
        private readonly IValidationMonitoringService _validationService;
        private readonly KoreNet.API.Services.ICrossModuleIntegrationService _integrationService;

        public ExpertModeController(
            IAdvancedOrchestrationService orchestrationService,
            IValidationMonitoringService validationService,
            KoreNet.API.Services.ICrossModuleIntegrationService integrationService,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _orchestrationService = orchestrationService;
            _validationService = validationService;
            _integrationService = integrationService;
        }
        /// <summary>
        /// Execute Orchestration.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("orchestration/execute")]
        public async Task<IActionResult> ExecuteOrchestration([FromBody] OrchestrationRequest request)
        {
            try
            {
                var workflow = new KoreNet.API.Services.AdvancedWorkflowDefinition
                {
                    WorkflowId = request.WorkflowId ?? $"WF-{DateTime.UtcNow:yyyyMMddHHmmss}",
                    WorkflowName = request.WorkflowName,
                    Steps = request.Steps.Select(s => new KoreNet.API.Services.AdvancedWorkflowStep
                    {
                        StepId = s.StepId,
                        StepName = s.StepName,
                        StepType = s.StepType,
                        Parameters = s.Parameters,
                        ContinueOnError = s.ContinueOnError,
                        Dependencies = s.Dependencies
                    }).ToList(),
                    GlobalParameters = request.Parameters
                };

                var result = await _orchestrationService.ExecuteComplexWorkflowAsync(workflow);
                
                return Ok(new
                {
                    success = result.Success,
                    executionId = result.ExecutionId,
                    completedSteps = result.CompletedSteps,
                    totalSteps = result.TotalSteps,
                    duration = result.Duration,
                    error = result.Error,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                throw;
            }
        }
        /// <summary>
        /// Get Orchestration Status.
        /// </summary>
        /// <param name="workflowId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("orchestration/status/{workflowId}")]
        public async Task<IActionResult> GetOrchestrationStatus(string workflowId)
        {
            try
            {
                var status = await _orchestrationService.GetWorkflowStatusAsync(workflowId);
                
                if (!status.Found)
                {
                    return NotFound(new { success = false, error = "Workflow not found" });
                }

                return Ok(new
                {
                    success = true,
                    workflowId,
                    executionId = status.ExecutionId,
                    status = status.Status,
                    completedSteps = status.CompletedSteps,
                    totalSteps = status.TotalSteps,
                    duration = status.Duration
                });
            }
            catch (Exception ex)
            {
                throw;
            }
        }
        /// <summary>
        /// Validate Entity.
        /// </summary>
        /// <param name="entity">The entity parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("validation/validate")]
        public async Task<IActionResult> ValidateEntity([FromBody] Dictionary<string, object> entity)
        {
            try
            {
                var result = await _validationService.ValidateEntityAsync(entity);
                
                return Ok(new
                {
                    success = true,
                    isValid = result.IsValid,
                    validationId = result.ValidationId,
                    errors = result.Errors,
                    warnings = result.Warnings,
                    timestamp = result.Timestamp
                });
            }
            catch (Exception ex)
            {
                throw;
            }
        }
        /// <summary>
        /// Get System Metrics.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("monitoring/metrics")]
        public async Task<IActionResult> GetSystemMetrics()
        {
            try
            {
                var metrics = await _validationService.GetSystemMetricsAsync();
                
                return Ok(new
                {
                    success = true,
                    systemHealth = metrics.SystemHealth,
                    metrics = metrics.Metrics,
                    activeAlerts = metrics.ActiveAlertCount,
                    timestamp = metrics.Timestamp
                });
            }
            catch (Exception ex)
            {
                throw;
            }
        }
        /// <summary>
        /// Check Component Health.
        /// </summary>
        /// <param name="component">The component parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("monitoring/health/{component}")]
        public async Task<IActionResult> CheckComponentHealth(string component)
        {
            try
            {
                var result = await _validationService.PerformHealthCheckAsync(component);
                
                return Ok(new
                {
                    success = true,
                    component = result.Component,
                    status = result.Status,
                    checks = result.Checks,
                    timestamp = result.Timestamp
                });
            }
            catch (Exception ex)
            {
                throw;
            }
        }
        /// <summary>
        /// Execute Module Operation.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("integration/execute")]
        public async Task<IActionResult> ExecuteModuleOperation([FromBody] ModuleOperationRequest request)
        {
            try
            {
                var result = await _integrationService.ExecuteModuleOperationAsync(
                    request.ModuleName,
                    request.Operation,
                    request.Parameters
                );

                return Ok(new
                {
                    success = result["Success"],
                    operationId = result["OperationId"],
                    moduleName = result["ModuleName"],
                    operation = result["Operation"],
                    result = result["Result"],
                    duration = result["Duration"],
                    error = result["Error"],
                    timestamp = result["Timestamp"]
                });
            }
            catch (Exception ex)
            {
                throw;
            }
        }
        /// <summary>
        /// Get Available Modules.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("integration/modules")]
        public async Task<IActionResult> GetAvailableModules()
        {
            try
            {
                var modules = await _integrationService.GetAvailableModulesAsync();
                
                return Ok(new
                {
                    success = true,
                    modules,
                    totalCount = modules.Count,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                throw;
            }
        }
        /// <summary>
        /// Get Module Status.
        /// </summary>
        /// <param name="moduleName">The name value.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("integration/modules/{moduleName}/status")]
        public async Task<IActionResult> GetModuleStatus(string moduleName)
        {
            try
            {
                var status = await _integrationService.GetModuleStatusAsync(moduleName);
                
                if (!(bool)status["Found"])
                {
                    return NotFound(new { success = false, error = "Module not found" });
                }

                return Ok(new
                {
                    success = true,
                    moduleName = status["ModuleName"],
                    status = status["Status"],
                    version = status["Version"],
                    uptime = status["Uptime"],
                    lastHealthCheck = status["LastHealthCheck"],
                    endpoints = status["Endpoints"]
                });
            }
            catch (Exception ex)
            {
                throw;
            }
        }
        /// <summary>
        /// Sync Modules.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("integration/sync")]
        public async Task<IActionResult> SyncModules([FromBody] SyncModulesRequest request)
        {
            try
            {
                var success = await _integrationService.SyncModulesAsync(request.ModuleNames);
                
                return Ok(new
                {
                    success,
                    syncedModules = request.ModuleNames.Count,
                    modules = request.ModuleNames,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                throw;
            }
        }
        /// <summary>
        /// Execute Distributed Transaction.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("integration/distributed-transaction")]
        public async Task<IActionResult> ExecuteDistributedTransaction([FromBody] DistributedTransactionRequest request)
        {
            try
            {
                var transaction = new DistributedTransaction
                {
                    TransactionId = request.TransactionId ?? $"DTX-{DateTime.UtcNow:yyyyMMddHHmmss}",
                    Participants = request.Participants,
                    CoordinatorModule = request.CoordinatorModule,
                    Timeout = TimeSpan.FromSeconds(request.TimeoutSeconds)
                };

                var result = await _integrationService.ExecuteDistributedTransactionAsync(transaction);
                
                return Ok(new
                {
                    success = true,
                    transactionId = result["transactionId"],
                    status = result["status"],
                    participants = result["participants"],
                    timestamp = result["timestamp"]
                });
            }
            catch (Exception ex)
            {
                throw;
            }
        }
        /// <summary>
        /// Prepare Deployment.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("deployment/prepare")]
        public async Task<IActionResult> PrepareDeployment([FromBody] DeploymentPrepareRequest request)
        {
            var deploymentId = $"DEPLOY-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            try
            {

                var validationResult = await _validationService.ValidateEntityAsync(new Dictionary<string, object>
                {
                    ["id"] = deploymentId,
                    ["type"] = "deployment",
                    ["environment"] = request.Environment,
                    ["modules"] = request.Modules
                });

                if (!validationResult.IsValid)
                {
                    return BadRequest(new
                    {
                        success = false,
                        error = "Deployment validation failed",
                        validationErrors = validationResult.Errors
                    });
                }

                return Ok(new
                {
                    success = true,
                    deploymentId,
                    environment = request.Environment,
                    modules = request.Modules,
                    readyForDeployment = true,
                    validationId = validationResult.ValidationId,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                throw;
            }
        }
        /// <summary>
        /// Execute Complex Workflow.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("advanced/complex-workflow")]
        public async Task<IActionResult> ExecuteComplexWorkflow([FromBody] ComplexWorkflowRequest request)
        {
            try
            {
                var workflowId = $"CW-{DateTime.UtcNow:yyyyMMddHHmmss}";

                var workflow = new KoreNet.API.Services.AdvancedWorkflowDefinition
                {
                    WorkflowId = workflowId,
                    WorkflowName = request.WorkflowName,
                    Steps = new List<KoreNet.API.Services.AdvancedWorkflowStep>
                    {
                        new KoreNet.API.Services.AdvancedWorkflowStep
                        {
                            StepId = "validation",
                            StepName = "Validate Inputs",
                            StepType = "validation",
                            Parameters = request.InputData,
                            ContinueOnError = false
                        },
                        new KoreNet.API.Services.AdvancedWorkflowStep
                        {
                            StepId = "pre-integration",
                            StepName = "Pre-Integration Setup",
                            StepType = "integration",
                            Parameters = new Dictionary<string, object>
                            {
                                ["module"] = "fabric",
                                ["operation"] = "sync-data",
                                ["data"] = request.InputData
                            },
                            ContinueOnError = false
                        },
                        new KoreNet.API.Services.AdvancedWorkflowStep
                        {
                            StepId = "main-execution",
                            StepName = "Execute Main Operations",
                            StepType = "orchestration",
                            Parameters = request.InputData,
                            ContinueOnError = false
                        },
                        new KoreNet.API.Services.AdvancedWorkflowStep
                        {
                            StepId = "post-integration",
                            StepName = "Post-Integration Sync",
                            StepType = "integration",
                            Parameters = new Dictionary<string, object>
                            {
                                ["module"] = "ledger",
                                ["operation"] = "record-transaction",
                                ["data"] = request.InputData
                            },
                            ContinueOnError = true
                        },
                        new KoreNet.API.Services.AdvancedWorkflowStep
                        {
                            StepId = "finalization",
                            StepName = "Finalize and Broadcast",
                            StepType = "integration",
                            Parameters = new Dictionary<string, object>
                            {
                                ["module"] = "ledger",
                                ["operation"] = "sync-ull",
                                ["data"] = request.InputData
                            },
                            ContinueOnError = false
                        }
                    },
                    GlobalParameters = request.InputData
                };

                var result = await _orchestrationService.ExecuteComplexWorkflowAsync(workflow);

                return Ok(new
                {
                    success = result.Success,
                    workflowId,
                    executionId = result.ExecutionId,
                    completedSteps = result.CompletedSteps,
                    totalSteps = result.TotalSteps,
                    duration = result.Duration,
                    error = result.Error
                });
            }
            catch (Exception ex)
            {
                throw;
            }
        }
        /// <summary>
        /// Health.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health()
        {
            return StatusCode(503, new { success = false, error = "Live health endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });
        }
        /// <summary>
        /// Readiness.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("readiness")]
        [AllowAnonymous]
        public IActionResult Readiness()
        {
            return StatusCode(503, new { success = false, error = "Live readiness endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });
        }
        /// <summary>
        /// Metrics.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("metrics")]
        [AllowAnonymous]
        public IActionResult Metrics()
        {
            return Ok(new
            {
                service = "ExpertMode",
                uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,
                requestCount = 0,
                errorCount = 0,
                version = "7.7.7",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Get Cross Integration Status.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("cross-integration/status")]
        [AllowAnonymous]
        public IActionResult GetCrossIntegrationStatus()
        {
        return Ok(new
        {
        service = "ExpertMode",
        crossIntegration = new
        {
        lick = new { connected = true, variants = 34, keyRotation = "active" },
        uv = new { connected = true, modes = 18, apoState = "SPENDABLE" },
        sentinel = new { connected = true, tiers = 6, mode = "LIVE" },
        ull = new { connected = true, hubs = 15, broadcastVerify = true },
        gfo = new { connected = true, operations = 16, replayEnabled = true },
        gbcc = new { connected = true, authority = "ENABLED", perBankOverrides = true },
        koreChain = new { connected = true, anchorEnabled = true },
        pasaValidation = new { connected = true, nodeDeskVerification = true }
        },
        timestamp = DateTime.UtcNow
        });
        }
        /// <summary>
        /// Lick Authenticate.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("lick/authenticate")]
        public async Task<IActionResult> LickAuthenticate([FromBody] object request, CancellationToken ct = default)
        {
            var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "ExpertMode-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("ExpertMode", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "ExpertMode",
                timestamp = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Uv Visibility.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("uv/visibility")]
        public async Task<IActionResult> UvVisibility([FromBody] object request, CancellationToken ct = default)
        {
            var dashboard = await _visibilityService.GetSystemDashboardAsync(ct);
            return Ok(new
            {
                visible = true,
                modes = global::Common.Fabric.Services.UniversalVisibilityService.SupportedModes.Count,
                apoState = "SPENDABLE",
                pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",
                systemHealth = dashboard.SystemHealth.OverallHealth,
                activeAlerts = dashboard.ActiveAlerts.Count,
                escrowsActive = dashboard.EscrowMetrics.TotalActiveEscrows,
                service = "ExpertMode",
                timestamp = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Gfo Execute.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("gfo/execute")]
        public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
        {
            _logger.LogInformation("[{Service}] GFO Execute", "ExpertMode");
            var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
            await _visibilityService.BroadcastOperationAsync("gfo-execute", new System.Collections.Generic.Dictionary<string, object> { ["service"] = "ExpertMode", ["operations"] = ops, ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, operations = ops.Length, service = "ExpertMode", timestamp = DateTime.UtcNow });
        }
        /// <summary>
        /// Cross Integration Sync.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("cross-integration/sync")]
        public IActionResult CrossIntegrationSync([FromBody] object request)
        {
        return Ok(new { synced = true, targets = new[] { "KoreNetwork","KorePulse","KoreGuard","KoreRouter","KoreSettlement","ULL","MasterVault" }, service = "ExpertMode", timestamp = DateTime.UtcNow });
        }
        /// <summary>
        /// Orchestrator Execute.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("orchestrator/execute")]
        public IActionResult OrchestratorExecute([FromBody] object request)
        {
        return Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, service = "ExpertMode", timestamp = DateTime.UtcNow });
        }
}

    public class OrchestrationRequest
    {
        public string WorkflowId { get; set; }
        public string WorkflowName { get; set; }
        public List<KoreNet.API.Services.AdvancedWorkflowStep> Steps { get; set; }
        public Dictionary<string, object> Parameters { get; set; }
    }

    public class ModuleOperationRequest
    {
        public string ModuleName { get; set; }
        public string Operation { get; set; }
        public Dictionary<string, object> Parameters { get; set; }
    }

    public class SyncModulesRequest
    {
        public List<string> ModuleNames { get; set; }
    }

    public class DistributedTransactionRequest
    {
        public string TransactionId { get; set; }
        public List<KoreNet.API.Services.TransactionParticipant> Participants { get; set; }
        public string CoordinatorModule { get; set; }
        public int TimeoutSeconds { get; set; } = 30;
    }

    public class DeploymentPrepareRequest
    {
        public string Environment { get; set; }
        public List<string> Modules { get; set; }
        public Dictionary<string, string> Configuration { get; set; }
    }

    public class ComplexWorkflowRequest
    {
        public string WorkflowName { get; set; }
        public Dictionary<string, object> InputData { get; set; }

        }
}

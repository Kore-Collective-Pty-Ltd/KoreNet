using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Services;
using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using global::Common.Fabric.Audit;
using KoreNet.API.Models;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// LICK Universal Orchestrator Controller - Uses LICK signature authentication (x-lick-sig, x-lick-ts headers)
    /// </summary>
    [ApiController]
    [Route("api/lick/universal")]
    public partial class LickUniversalOrchestratorController : ControllerBase
    {
        private readonly ILickUniversalOrchestrator _orchestrator;
        private readonly IAuditTrail _auditTrail;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<LickUniversalOrchestratorController> _logger;

        public LickUniversalOrchestratorController(
            ILickUniversalOrchestrator orchestrator,
            IAuditTrail auditTrail,
            ILogger<LickUniversalOrchestratorController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _orchestrator = orchestrator;
            _auditTrail = auditTrail;
            _logger = logger;
        }
        /// <summary>
        /// Orchestrate Universal Operation.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("orchestrate")]
        [Authorize(Policy = "TransfersWrite")]
        public async Task<IActionResult> OrchestrateUniversalOperation([FromBody] UniversalOperationRequest request)
        {
            try
            {
                _logger.LogInformation("[UNIVERSAL-API] Received universal orchestration request: {OperationId}", request.OperationId);
                
                var result = await _orchestrator.OrchestrateUniversalOperationAsync(request);
                
                await _auditTrail.LogAsync("UniversalOrchestrationAPI", new
                {
                    operationId = request.OperationId,
                    operationType = request.OperationType,
                    success = result.OverallSuccess,
                    phases = result.CompletedPhases,
                    user = User.Identity?.Name ?? "anonymous"
                });
                
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[UNIVERSAL-API] Universal orchestration failed");
                return BadRequest(new { error = ex.Message });
            }
        }
        /// <summary>
        /// Execute AI Powered Orchestration.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("ai-orchestration")]
        [Authorize(Policy = "TransfersRead")]
        public async Task<IActionResult> ExecuteAIPoweredOrchestration(
            [FromBody] AIOrchestrationRequest request)
        {
            try
            {
                var result = await _orchestrator.ExecuteAIPoweredOrchestrationAsync(
                    request.OperationContext,
                    request.Parameters);
                
                return Ok(result);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }
        /// <summary>
        /// Invoke Nvidia AI Foundry.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("nvidia-ai")]
        [Authorize(Policy = "TransfersRead")]
        public async Task<IActionResult> InvokeNvidiaAIFoundry([FromBody] NvidiaAIRequest request)
        {
            try
            {
                var result = await _orchestrator.InvokeNvidiaAIFoundryAsync(
                    request.ModelName,
                    request.Inputs);
                
                return Ok(result);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }
        /// <summary>
        /// Integrate All Modules.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("integrate-modules")]
        [Authorize(Policy = "TransfersWrite")]
        public async Task<IActionResult> IntegrateAllModules([FromBody] ModuleIntegrationRequest request)
        {
            try
            {
                var result = await _orchestrator.IntegrateAllModulesAsync(
                    request.ModuleNames,
                    request.OperationType);
                
                return Ok(result);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }
        /// <summary>
        /// Get Kore Pulse Metrics.
        /// </summary>
        /// <param name="operationId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("korepulse/{operationId}")]
        [Authorize(Policy = "TransfersRead")]
        public async Task<IActionResult> GetKorePulseMetrics(string operationId)
        {
            try
            {
                var result = await _orchestrator.GetKorePulseMetricsAsync(operationId);
                return Ok(result);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }
        /// <summary>
        /// Validate With Kore ID.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("koreid/validate")]
        [Authorize(Policy = "TransfersRead")]
        public async Task<IActionResult> ValidateWithKoreID([FromBody] KoreIDValidationRequest request)
        {
            try
            {
                var result = await _orchestrator.ValidateWithKoreIDAsync(
                    request.IdentityToken,
                    request.RequiredClaims);
                
                return Ok(result);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }
        /// <summary>
        /// Execute Escrow Contract.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("escrow/execute")]
        [Authorize(Policy = "TransfersWrite")]
        public async Task<IActionResult> ExecuteEscrowContract([FromBody] EscrowContractRequest request)
        {
            try
            {
                var result = await _orchestrator.ExecuteEscrowContractAsync(
                    request.ContractAddress,
                    request.Operation,
                    request.Parameters);
                
                return Ok(result);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }
        /// <summary>
        /// Execute Symbolic Reasoning.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("symbolic-ai")]
        [Authorize(Policy = "TransfersRead")]
        public async Task<IActionResult> ExecuteSymbolicReasoning([FromBody] SymbolicAIRequest request)
        {
            try
            {
                var result = await _orchestrator.ExecuteSymbolicReasoningAsync(
                    request.Problem,
                    request.Constraints);
                
                return Ok(result);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }
        /// <summary>
        /// Validate Passport Credentials.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("passport/validate")]
        [Authorize(Policy = "TransfersRead")]
        public async Task<IActionResult> ValidatePassportCredentials([FromBody] PassportValidationRequest request)
        {
            try
            {
                var result = await _orchestrator.ValidatePassportCredentialsAsync(
                    request.PassportToken,
                    request.Jurisdiction);
                
                return Ok(result);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }
        /// <summary>
        /// Execute Kore Now Operation.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("korenow/execute")]
        [Authorize(Policy = "TransfersWrite")]
        public async Task<IActionResult> ExecuteKoreNowOperation([FromBody] KoreNowRequest request)
        {
            try
            {
                var result = await _orchestrator.ExecuteKoreNowOperationAsync(
                    request.Operation,
                    request.Parameters);
                
                return Ok(result);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }
        /// <summary>
        /// Route With Kore Router.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("korerouter/route")]
        [Authorize(Policy = "TransfersWrite")]
        public async Task<IActionResult> RouteWithKoreRouter([FromBody] KoreRouterRequest request)
        {
            try
            {
                var result = await _orchestrator.RouteWithKoreRouterAsync(
                    request.Source,
                    request.Destination,
                    request.Payload,
                    request.Options);
                
                return Ok(result);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }
        /// <summary>
        /// Apply Military Grade Security.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("security/military-grade")]
        [Authorize(Policy = "TransfersWrite")]
        public async Task<IActionResult> ApplyMilitaryGradeSecurity([FromBody] MilitarySecurityRequest request)
        {
            try
            {
                var result = await _orchestrator.ApplyMilitaryGradeSecurityAsync(
                    request.OperationId,
                    request.SecurityLevel);
                
                return Ok(result);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }
        /// <summary>
        /// Execute Cross Level Integration.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("cross-level")]
        [Authorize(Policy = "TransfersWrite")]
        public async Task<IActionResult> ExecuteCrossLevelIntegration([FromBody] CrossLevelRequest request)
        {
            try
            {
                var result = await _orchestrator.ExecuteCrossLevelIntegrationAsync(
                    request.Levels,
                    request.OperationType);
                
                return Ok(result);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }
        /// <summary>
        /// Integrate All Personas.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("personas/integrate")]
        [Authorize(Policy = "TransfersRead")]
        public async Task<IActionResult> IntegrateAllPersonas([FromBody] PersonaIntegrationRequest request)
        {
            try
            {
                var result = await _orchestrator.IntegrateAllPersonasAsync(request.OperationContext);
                return Ok(result);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }
        /// <summary>
        /// Coordinate Global Mesh.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("global-mesh")]
        [Authorize(Policy = "TransfersWrite")]
        public async Task<IActionResult> CoordinateGlobalMesh([FromBody] GlobalMeshRequest request)
        {
            try
            {
                var result = await _orchestrator.CoordinateGlobalMeshAsync(
                    request.Regions,
                    request.OperationType);
                
                return Ok(result);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }
        /// <summary>
        /// Execute Quantum Ready Operation.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("quantum")]
        [Authorize(Policy = "TransfersWrite")]
        public async Task<IActionResult> ExecuteQuantumReadyOperation([FromBody] QuantumOperationRequest request)
        {
            try
            {
                var result = await _orchestrator.ExecuteQuantumReadyOperationAsync(
                    request.Operation,
                    request.Parameters);
                
                return Ok(result);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }
        /// <summary>
        /// Execute Autonomous Operation.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("autonomous")]
        [Authorize(Policy = "TransfersWrite")]
        public async Task<IActionResult> ExecuteAutonomousOperation([FromBody] AutonomousOperationRequest request)
        {
            try
            {
                var result = await _orchestrator.ExecuteAutonomousOperationAsync(
                    request.Context,
                    request.EnableSelfHealing);
                
                return Ok(result);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }
        /// <summary>
        /// Get Universal Health Status.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("health")]
        [AllowAnonymous]
        public async Task<IActionResult> GetUniversalHealthStatus()
        {
            try
            {
                var result = await _orchestrator.GetUniversalHealthStatusAsync();
                return Ok(result);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "LickUniversalOrchestrator-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("LickUniversalOrchestrator", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "LickUniversalOrchestrator",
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
                service = "LickUniversalOrchestrator",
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
<<<<<<< HEAD
        public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
=======
        [HttpPost("gfo/execute")]
    public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
>>>>>>> origin/main
            => await ProductionEndpointHelper.ResolveAsync(this, "gfo/execute", request, ct);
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
<<<<<<< HEAD
        public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
=======
        [HttpPost("cross-integration/sync")]
    public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
>>>>>>> origin/main
            => await ProductionEndpointHelper.ResolveAsync(this, "cross-integration/sync", request, ct);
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
<<<<<<< HEAD
        public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
=======
        [HttpPost("orchestrator/execute")]
    public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
>>>>>>> origin/main
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);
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
            return KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);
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
                service = "LickUniversalOrchestrator",
                version = "7.7.7",
                uptime = "operational",
                requestCount = 0,
                errorCount = 0,
                averageLatencyMs = 0,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

}

    public class AIOrchestrationRequest
    {
        public string OperationContext { get; set; } = string.Empty;
        public Dictionary<string, object> Parameters { get; set; } = new();
    }

    public class NvidiaAIRequest
    {
        public string ModelName { get; set; } = string.Empty;
        public Dictionary<string, object> Inputs { get; set; } = new();
    }

    public class ModuleIntegrationRequest
    {
        public List<string> ModuleNames { get; set; } = new();
        public string OperationType { get; set; } = string.Empty;
    }

    public class KoreIDValidationRequest
    {
        public string IdentityToken { get; set; } = string.Empty;
        public List<string> RequiredClaims { get; set; } = new();
    }

    public class EscrowContractRequest
    {
        public string ContractAddress { get; set; } = string.Empty;
        public string Operation { get; set; } = string.Empty;
        public Dictionary<string, object> Parameters { get; set; } = new();
    }

    public class SymbolicAIRequest
    {
        public string Problem { get; set; } = string.Empty;
        public Dictionary<string, object> Constraints { get; set; } = new();
    }

    public class PassportValidationRequest
    {
        public string PassportToken { get; set; } = string.Empty;
        public string Jurisdiction { get; set; } = string.Empty;
    }

    public class KoreNowRequest
    {
        public string Operation { get; set; } = string.Empty;
        public Dictionary<string, object> Parameters { get; set; } = new();
    }

    public class KoreRouterRequest
    {
        public string Source { get; set; } = string.Empty;
        public string Destination { get; set; } = string.Empty;
        public object Payload { get; set; } = new();
        public RoutingOptions Options { get; set; } = new();
    }

    public class MilitarySecurityRequest
    {
        public string OperationId { get; set; } = string.Empty;
        public SecurityLevel SecurityLevel { get; set; } = SecurityLevel.MilitaryGrade;
    }

    public class CrossLevelRequest
    {
        public List<IntegrationLevel> Levels { get; set; } = new();
        public string OperationType { get; set; } = string.Empty;
    }

    public class PersonaIntegrationRequest
    {
        public string OperationContext { get; set; } = string.Empty;
    }

    public class GlobalMeshRequest
    {
        public List<string> Regions { get; set; } = new();
        public string OperationType { get; set; } = string.Empty;
    }

    public class QuantumOperationRequest
    {
        public string Operation { get; set; } = string.Empty;
        public Dictionary<string, object> Parameters { get; set; } = new();
    }

    public class AutonomousOperationRequest
    {
        public string Context { get; set; } = string.Empty;
        public bool EnableSelfHealing { get; set; } = true;




    }
}

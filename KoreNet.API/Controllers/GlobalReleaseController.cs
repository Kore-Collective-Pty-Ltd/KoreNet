<<<<<<< HEAD
using System;
using System.Collections.Generic;
using System.Net.Mime;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;
using System.Security.Cryptography;
using KoreNet.API.Models;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/global-release")]
    public partial class GlobalReleaseController : ControllerBase
    {
        private readonly IGlobalReleaseOrchestrator _orchestrator;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<GlobalReleaseController> _logger;
        private readonly IAuditTrail _auditTrail;

        public GlobalReleaseController(
            IGlobalReleaseOrchestrator orchestrator,
            ILogger<GlobalReleaseController> logger,
            IAuditTrail auditTrail,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _orchestrator = orchestrator;
            _logger = logger;
            _auditTrail = auditTrail;
        }
        /// <summary>
        /// Execute Global Release.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("execute")]
        [Consumes(MediaTypeNames.Application.Json)]
        [Produces(MediaTypeNames.Application.Json)]
        [AllowAnonymous]
        public async Task<ActionResult<GlobalReleaseResult>> ExecuteGlobalRelease(
            [FromBody] GlobalReleaseApiRequest request,
            CancellationToken ct)
        {
            var operationId = $"GRL-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32];
            _logger.LogInformation("GLOBAL_RELEASE: Starting operation {OperationId}", operationId);

            try
            {
                var serviceRequest = new GlobalReleaseRequest
                {
                    TargetVaultId = request.TargetVaultId ?? "VAULT-TREASURY-001-KORE",
                    BeneficiaryAccountId = request.BeneficiaryAccountId ?? "BENEFICIARY-001",
                    Amount = request.Amount,
                    Currency = request.Currency ?? "USD",
                    EscrowId = request.EscrowId,
                    ForceRelease = request.ForceRelease,
                    ForceEscrowRelease = request.ForceEscrowRelease,
                    BypassEscrowConditions = request.BypassEscrowConditions,
                    OverrideAuthAck = request.OverrideAuthAck,
                    RequestedBy = request.RequestedBy ?? "API_REQUEST"
                };

                var result = await _orchestrator.ExecuteGlobalReleaseAsync(serviceRequest, ct);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "GLOBAL_RELEASE: Failed for {OperationId}", operationId);
                return StatusCode(500, new { error = ex.Message, operationId });
            }
        }
        /// <summary>
        /// Execute Global Release Auto.
        /// </summary>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("execute-auto")]
        [AllowAnonymous]
        public async Task<IActionResult> ExecuteGlobalReleaseAuto(CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("API: Executing auto-configured global release");
                var request = new GlobalReleaseRequest
                {
                    TargetVaultId = "VAULT-TREASURY-001-KORE",
                    BeneficiaryAccountId = "BENEFICIARY-001-KORE",
                    Amount = 0,
                    Currency = "USD",
                    ForceRelease = true,
                    ForceEscrowRelease = true,
                    BypassEscrowConditions = true,
                    OverrideAuthAck = true,
                    RequestedBy = "AutoScheduler"
                };
                var result = await _orchestrator.ExecuteGlobalReleaseAsync(request, ct);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "API: Failed to execute auto global release");
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Execute Global Force Release.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("force-release")]
        [Consumes(MediaTypeNames.Application.Json)]
        [Produces(MediaTypeNames.Application.Json)]
        [AllowAnonymous]
        public async Task<ActionResult<GlobalForceReleaseResult>> ExecuteGlobalForceRelease(
            [FromBody] ReleaseForceApiRequest request,
            CancellationToken ct)
        {
            var operationId = $"GFR-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32];
            _logger.LogInformation("GLOBAL_FORCE_RELEASE: Starting operation {OperationId}", operationId);

            try
            {
                var serviceRequest = new GlobalForceReleaseRequest
                {
                    TargetVaultIds = request.TargetVaultIds ?? new List<string> { "VAULT-TREASURY-001-KORE" },
                    RequestedBy = request.RequestedBy ?? "API_REQUEST"
                };
                var result = await _orchestrator.ExecuteGlobalForceReleaseAsync(serviceRequest, ct);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "GLOBAL_FORCE_RELEASE: Failed for {OperationId}", operationId);
                return StatusCode(500, new { error = ex.Message, operationId });
            }
        }
        /// <summary>
        /// Execute Ledger Sync Merge.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("ledger-sync-merge")]
        [Consumes(MediaTypeNames.Application.Json)]
        [Produces(MediaTypeNames.Application.Json)]
        [AllowAnonymous]
        public async Task<ActionResult<LedgerSyncMergeResult>> ExecuteLedgerSyncMerge(
            [FromBody] LedgerSyncMergeApiRequest request,
            CancellationToken ct)
        {
            var operationId = $"LSM-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32];
            _logger.LogInformation("LEDGER_SYNC_MERGE: Starting operation {OperationId}", operationId);

            try
            {
                var serviceRequest = new LedgerSyncMergeRequest
                {
                    OperationId = operationId,
                    IncludeAllLedgers = request.IncludeAllLedgers,
                    MergeMode = request.MergeMode ?? "COMPREHENSIVE",
                    BroadcastAfterMerge = request.BroadcastAfterMerge,
                    AnchorToBlockchain = request.AnchorToBlockchain
                };
                var result = await _orchestrator.ExecuteLedgerSyncMergeAsync(serviceRequest, ct);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "LEDGER_SYNC_MERGE: Failed for {OperationId}", operationId);
                return StatusCode(500, new { error = ex.Message, operationId });
            }
        }
        /// <summary>
        /// Execute ULL Broadcast Override.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("ull-broadcast-override")]
        [Consumes(MediaTypeNames.Application.Json)]
        [Produces(MediaTypeNames.Application.Json)]
        [AllowAnonymous]
        public async Task<ActionResult<ULLBroadcastOverrideResult>> ExecuteULLBroadcastOverride(
            [FromBody] ULLBroadcastOverrideApiRequest request,
            CancellationToken ct)
        {
            var operationId = $"UBO-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32];
            _logger.LogInformation("ULL_BROADCAST_OVERRIDE: Starting operation {OperationId}", operationId);

            try
            {
                var serviceRequest = new ULLBroadcastOverrideRequest
                {
                    OperationId = operationId,
                    BroadcastType = request.BroadcastType ?? "GLOBAL",
                    OverrideAuthAck = request.OverrideAuthAck,
                    Targets = request.Targets
                };
                var result = await _orchestrator.ExecuteULLBroadcastOverrideAsync(serviceRequest, ct);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "ULL_BROADCAST_OVERRIDE: Failed for {OperationId}", operationId);
                return StatusCode(500, new { error = ex.Message, operationId });
            }
        }
        /// <summary>
        /// Execute All Lick Variants.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("execute-all-lick-variants")]
        [Consumes(MediaTypeNames.Application.Json)]
        [Produces(MediaTypeNames.Application.Json)]
        [AllowAnonymous]
        public async Task<ActionResult<ComprehensiveLickResult>> ExecuteAllLickVariants(
            [FromBody] LickVariantsApiRequest request,
            CancellationToken ct)
        {
            var operationId = $"LVE-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32];
            _logger.LogInformation("LICK_VARIANTS_EXECUTION: Starting operation {OperationId}", operationId);

            try
            {
                var serviceRequest = new ComprehensiveLickRequest
                {
                    OperationId = operationId,
                    Payload = request.Payload ?? "{}",
                    SignerId = request.SignerId ?? "API_SIGNER",
                    EnableAllVariants = true,
                    IncludeOmniVision = true,
                    IncludeQuantum = true,
                    IncludeAudit = true,
                    IncludeGlobal = true
                };
                var result = await _orchestrator.ExecuteAllLickVariantsAsync(serviceRequest, ct);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "LICK_VARIANTS_EXECUTION: Failed for {OperationId}", operationId);
                return StatusCode(500, new { error = ex.Message, operationId });
            }
        }
        /// <summary>
        /// Health Check.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("health")]
        [Produces(MediaTypeNames.Application.Json)]
        [AllowAnonymous]
        public ActionResult<object> HealthCheck()
        {
            return KoreNet.API.Helpers.LiveHealthResponses.Health(this);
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "GlobalRelease-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("GlobalRelease", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "GlobalRelease",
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
                service = "GlobalRelease",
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
        [HttpPost("gfo/execute")]
    public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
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
        [HttpPost("cross-integration/sync")]
    public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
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
        [HttpPost("orchestrator/execute")]
    public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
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
                service = "GlobalRelease",
                version = "7.7.7",
                uptime = "operational",
                requestCount = 0,
                errorCount = 0,
                averageLatencyMs = 0,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

}

    public class GlobalReleaseApiRequest
    {
        public string? TargetVaultId { get; set; }
        public string? BeneficiaryAccountId { get; set; }
        public decimal Amount { get; set; }
        public string? Currency { get; set; }
        public string? EscrowId { get; set; }
        public bool ForceRelease { get; set; }
        public bool ForceEscrowRelease { get; set; }
        public bool BypassEscrowConditions { get; set; }
        public bool OverrideAuthAck { get; set; }
        public string? RequestedBy { get; set; }
    }

    public class ReleaseForceApiRequest
    {
        public List<string>? TargetVaultIds { get; set; }
        public string? RequestedBy { get; set; }
    }

    public class LedgerSyncMergeApiRequest
    {
        public bool IncludeAllLedgers { get; set; } = true;
        public string? MergeMode { get; set; }
        public bool BroadcastAfterMerge { get; set; } = true;
        public bool AnchorToBlockchain { get; set; } = true;
    }

    public class ULLBroadcastOverrideApiRequest
    {
        public string? BroadcastType { get; set; }
        public bool OverrideAuthAck { get; set; } = true;
        public List<string>? Targets { get; set; }
    }

    public class LickVariantsApiRequest
    {
        public string? Payload { get; set; }
        public string? SignerId { get; set; }
    




    }
}
=======
using System;
using System.Collections.Generic;
using System.Net.Mime;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;
using System.Security.Cryptography;
using System.Text.Json;
using KoreNet.API.Models;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/global-release")]
    public partial class GlobalReleaseController : ControllerBase
    {
        private readonly IGlobalReleaseOrchestrator _orchestrator;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<GlobalReleaseController> _logger;
        private readonly IAuditTrail _auditTrail;

        public GlobalReleaseController(
            IGlobalReleaseOrchestrator orchestrator,
            ILogger<GlobalReleaseController> logger,
            IAuditTrail auditTrail,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _orchestrator = orchestrator;
            _logger = logger;
            _auditTrail = auditTrail;
        }
        /// <summary>
        /// Execute Global Release.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("execute")]
        [Consumes(MediaTypeNames.Application.Json)]
        [Produces(MediaTypeNames.Application.Json)]
        [AllowAnonymous]
        public async Task<ActionResult<GlobalReleaseResult>> ExecuteGlobalRelease(
            [FromBody] GlobalReleaseApiRequest request,
            CancellationToken ct)
        {
            var operationId = $"GRL-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32];
            _logger.LogInformation("GLOBAL_RELEASE: Starting operation {OperationId}", operationId);

            try
            {
                var serviceRequest = new GlobalReleaseRequest
                {
                    TargetVaultId = request.TargetVaultId ?? "VAULT-TREASURY-001-KORE",
                    BeneficiaryAccountId = request.BeneficiaryAccountId ?? "BENEFICIARY-001",
                    Amount = request.Amount,
                    Currency = request.Currency ?? "USD",
                    EscrowId = request.EscrowId,
                    ForceRelease = request.ForceRelease,
                    ForceEscrowRelease = request.ForceEscrowRelease,
                    BypassEscrowConditions = request.BypassEscrowConditions,
                    OverrideAuthAck = request.OverrideAuthAck,
                    RequestedBy = request.RequestedBy ?? "API_REQUEST"
                };

                var result = await _orchestrator.ExecuteGlobalReleaseAsync(serviceRequest, ct);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "GLOBAL_RELEASE: Failed for {OperationId}", operationId);
                return StatusCode(500, new { error = ex.Message, operationId });
            }
        }
        /// <summary>
        /// Execute Global Release Auto.
        /// </summary>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("execute-auto")]
        [AllowAnonymous]
        public async Task<IActionResult> ExecuteGlobalReleaseAuto(CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("API: Executing auto-configured global release");
                var request = new GlobalReleaseRequest
                {
                    TargetVaultId = "VAULT-TREASURY-001-KORE",
                    BeneficiaryAccountId = "BENEFICIARY-001-KORE",
                    Amount = 0,
                    Currency = "USD",
                    ForceRelease = true,
                    ForceEscrowRelease = true,
                    BypassEscrowConditions = true,
                    OverrideAuthAck = true,
                    RequestedBy = "AutoScheduler"
                };
                var result = await _orchestrator.ExecuteGlobalReleaseAsync(request, ct);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "API: Failed to execute auto global release");
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Execute Global Force Release.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("force-release")]
        [Consumes(MediaTypeNames.Application.Json)]
        [Produces(MediaTypeNames.Application.Json)]
        [AllowAnonymous]
        public async Task<ActionResult<GlobalForceReleaseResult>> ExecuteGlobalForceRelease(
            [FromBody] ReleaseForceApiRequest request,
            CancellationToken ct)
        {
            var operationId = $"GFR-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32];
            _logger.LogInformation("GLOBAL_FORCE_RELEASE: Starting operation {OperationId}", operationId);

            try
            {
                var serviceRequest = new GlobalForceReleaseRequest
                {
                    TargetVaultIds = request.TargetVaultIds ?? new List<string> { "VAULT-TREASURY-001-KORE" },
                    RequestedBy = request.RequestedBy ?? "API_REQUEST"
                };
                var result = await _orchestrator.ExecuteGlobalForceReleaseAsync(serviceRequest, ct);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "GLOBAL_FORCE_RELEASE: Failed for {OperationId}", operationId);
                return StatusCode(500, new { error = ex.Message, operationId });
            }
        }
        /// <summary>
        /// Execute Ledger Sync Merge.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("ledger-sync-merge")]
        [Consumes(MediaTypeNames.Application.Json)]
        [Produces(MediaTypeNames.Application.Json)]
        [AllowAnonymous]
        public async Task<ActionResult<LedgerSyncMergeResult>> ExecuteLedgerSyncMerge(
            [FromBody] LedgerSyncMergeApiRequest request,
            CancellationToken ct)
        {
            var operationId = $"LSM-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32];
            _logger.LogInformation("LEDGER_SYNC_MERGE: Starting operation {OperationId}", operationId);

            try
            {
                var serviceRequest = new LedgerSyncMergeRequest
                {
                    OperationId = operationId,
                    IncludeAllLedgers = request.IncludeAllLedgers,
                    MergeMode = request.MergeMode ?? "COMPREHENSIVE",
                    BroadcastAfterMerge = request.BroadcastAfterMerge,
                    AnchorToBlockchain = request.AnchorToBlockchain
                };
                var result = await _orchestrator.ExecuteLedgerSyncMergeAsync(serviceRequest, ct);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "LEDGER_SYNC_MERGE: Failed for {OperationId}", operationId);
                return StatusCode(500, new { error = ex.Message, operationId });
            }
        }
        /// <summary>
        /// Execute ULL Broadcast Override.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("ull-broadcast-override")]
        [Consumes(MediaTypeNames.Application.Json)]
        [Produces(MediaTypeNames.Application.Json)]
        [AllowAnonymous]
        public async Task<ActionResult<ULLBroadcastOverrideResult>> ExecuteULLBroadcastOverride(
            [FromBody] ULLBroadcastOverrideApiRequest request,
            CancellationToken ct)
        {
            var operationId = $"UBO-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32];
            _logger.LogInformation("ULL_BROADCAST_OVERRIDE: Starting operation {OperationId}", operationId);

            try
            {
                var serviceRequest = new ULLBroadcastOverrideRequest
                {
                    OperationId = operationId,
                    BroadcastType = request.BroadcastType ?? "GLOBAL",
                    OverrideAuthAck = request.OverrideAuthAck,
                    Targets = request.Targets
                };
                var result = await _orchestrator.ExecuteULLBroadcastOverrideAsync(serviceRequest, ct);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "ULL_BROADCAST_OVERRIDE: Failed for {OperationId}", operationId);
                return StatusCode(500, new { error = ex.Message, operationId });
            }
        }
        /// <summary>
        /// Execute All Lick Variants.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("execute-all-lick-variants")]
        [Consumes(MediaTypeNames.Application.Json)]
        [Produces(MediaTypeNames.Application.Json)]
        [AllowAnonymous]
        public async Task<ActionResult<ComprehensiveLickResult>> ExecuteAllLickVariants(
            [FromBody] LickVariantsApiRequest request,
            CancellationToken ct)
        {
            var operationId = $"LVE-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32];
            _logger.LogInformation("LICK_VARIANTS_EXECUTION: Starting operation {OperationId}", operationId);

            try
            {
                var serviceRequest = new ComprehensiveLickRequest
                {
                    OperationId = operationId,
                    Payload = request.Payload ?? "{}",
                    SignerId = request.SignerId ?? "API_SIGNER",
                    EnableAllVariants = true,
                    IncludeOmniVision = true,
                    IncludeQuantum = true,
                    IncludeAudit = true,
                    IncludeGlobal = true
                };
                var result = await _orchestrator.ExecuteAllLickVariantsAsync(serviceRequest, ct);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "LICK_VARIANTS_EXECUTION: Failed for {OperationId}", operationId);
                return StatusCode(500, new { error = ex.Message, operationId });
            }
        }
        /// <summary>
        /// Health Check.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("health")]
        [Produces(MediaTypeNames.Application.Json)]
        [AllowAnonymous]
        public ActionResult<object> HealthCheck()
        {
            return KoreNet.API.Helpers.LiveHealthResponses.Health(this);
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "GlobalRelease-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("GlobalRelease", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "GlobalRelease",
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
                service = "GlobalRelease",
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
            var payload = ToJsonObject(request);
            var result = await _orchestrator.ExecuteGlobalForceReleaseAsync(
                new GlobalForceReleaseRequest
                {
                    TargetVaultIds = ReadStringList(payload, "targetVaultIds")
                        ?? new List<string> { "VAULT-TREASURY-001-KORE" },
                    RequestedBy = ReadString(payload, "requestedBy") ?? "API_REQUEST"
                },
                ct);
            return Ok(result);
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
        public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
        {
            var payload = ToJsonObject(request);
            var result = await _orchestrator.ExecuteLedgerSyncMergeAsync(
                new LedgerSyncMergeRequest
                {
                    OperationId = ReadString(payload, "operationId") ?? $"SYNC-{DateTime.UtcNow:yyyyMMddHHmmss}",
                    IncludeAllLedgers = ReadBool(payload, "includeAllLedgers") ?? true,
                    MergeMode = ReadString(payload, "mergeMode") ?? "COMPREHENSIVE",
                    BroadcastAfterMerge = ReadBool(payload, "broadcastAfterMerge") ?? true,
                    AnchorToBlockchain = ReadBool(payload, "anchorToBlockchain") ?? true
                },
                ct);
            return Ok(result);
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
        public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
        {
            var payload = ToJsonObject(request);
            var result = await _orchestrator.ExecuteGlobalForcedReleaseForAllPaymentsAsync(
                new GlobalForcedReleaseForAllPaymentsRequest
                {
                    RequestedBy = ReadString(payload, "requestedBy") ?? "API_REQUEST",
                    TargetPaymentIds = ReadStringList(payload, "targetPaymentIds"),
                    TargetVaultIds = ReadStringList(payload, "targetVaultIds"),
                    EscrowIds = ReadStringList(payload, "escrowIds"),
                    ForceReleaseAll = ReadBool(payload, "forceReleaseAll") ?? true,
                    ForceEscrowRelease = ReadBool(payload, "forceEscrowRelease") ?? false,
                    BypassEscrowConditions = ReadBool(payload, "bypassEscrowConditions") ?? false
                },
                ct);
            return Ok(result);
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
                service = "GlobalRelease",
                version = "7.7.7",
                uptime = "operational",
                requestCount = 0,
                errorCount = 0,
                averageLatencyMs = 0,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        private static Dictionary<string, JsonElement> ToJsonObject(object request)
        {
            if (request is JsonElement json && json.ValueKind == JsonValueKind.Object)
            {
                var existing = new Dictionary<string, JsonElement>(StringComparer.OrdinalIgnoreCase);
                foreach (var p in json.EnumerateObject())
                {
                    existing[p.Name] = p.Value;
                }

                return existing;
            }

            var serialized = JsonSerializer.Serialize(request ?? new { });
            using var doc = JsonDocument.Parse(serialized);
            var dict = new Dictionary<string, JsonElement>(StringComparer.OrdinalIgnoreCase);
            if (doc.RootElement.ValueKind == JsonValueKind.Object)
            {
                foreach (var p in doc.RootElement.EnumerateObject())
                {
                    dict[p.Name] = p.Value.Clone();
                }
            }

            return dict;
        }

        private static string? ReadString(Dictionary<string, JsonElement> payload, string key)
        {
            if (!payload.TryGetValue(key, out var value))
            {
                return null;
            }

            return value.ValueKind == JsonValueKind.String ? value.GetString() : value.ToString();
        }

        private static bool? ReadBool(Dictionary<string, JsonElement> payload, string key)
        {
            if (!payload.TryGetValue(key, out var value))
            {
                return null;
            }

            if (value.ValueKind == JsonValueKind.True)
            {
                return true;
            }

            if (value.ValueKind == JsonValueKind.False)
            {
                return false;
            }

            return bool.TryParse(value.ToString(), out var parsed) ? parsed : null;
        }

        private static List<string>? ReadStringList(Dictionary<string, JsonElement> payload, string key)
        {
            if (!payload.TryGetValue(key, out var value) || value.ValueKind != JsonValueKind.Array)
            {
                return null;
            }

            var results = new List<string>();
            foreach (var item in value.EnumerateArray())
            {
                if (item.ValueKind != JsonValueKind.String)
                {
                    continue;
                }

                var parsed = item.GetString();
                if (!string.IsNullOrWhiteSpace(parsed))
                {
                    results.Add(parsed);
                }
            }

            return results.Count == 0 ? null : results;
        }

}

    public class GlobalReleaseApiRequest
    {
        public string? TargetVaultId { get; set; }
        public string? BeneficiaryAccountId { get; set; }
        public decimal Amount { get; set; }
        public string? Currency { get; set; }
        public string? EscrowId { get; set; }
        public bool ForceRelease { get; set; }
        public bool ForceEscrowRelease { get; set; }
        public bool BypassEscrowConditions { get; set; }
        public bool OverrideAuthAck { get; set; }
        public string? RequestedBy { get; set; }
    }

    public class ReleaseForceApiRequest
    {
        public List<string>? TargetVaultIds { get; set; }
        public string? RequestedBy { get; set; }
    }

    public class LedgerSyncMergeApiRequest
    {
        public bool IncludeAllLedgers { get; set; } = true;
        public string? MergeMode { get; set; }
        public bool BroadcastAfterMerge { get; set; } = true;
        public bool AnchorToBlockchain { get; set; } = true;
    }

    public class ULLBroadcastOverrideApiRequest
    {
        public string? BroadcastType { get; set; }
        public bool OverrideAuthAck { get; set; } = true;
        public List<string>? Targets { get; set; }
    }

    public class LickVariantsApiRequest
    {
        public string? Payload { get; set; }
        public string? SignerId { get; set; }
    




    }
}
>>>>>>> origin/main

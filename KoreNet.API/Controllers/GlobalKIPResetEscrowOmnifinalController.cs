using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Global KIP Reset and Escrow Settlement Omnifinal-MX Controller
    /// 
    /// Provides API endpoints for:
    /// - Global KIP Reset: Reset all KIP states across the system
    /// - Escrow Settlement Omnifinal-MX: Execute omnifinal escrow settlement with 8-step workflow
    /// - Complete Post-Transfer Workflow T+0: Same-day settlement completion
    /// - Combined Workflow: Execute all three workflows in sequence
    /// 
    /// Authentication: All 21 LICK variants, All 16 UV variants
    /// Auto-approval enabled for internal operations
    /// Signatories: BW Maiden Governor, Kore Society Sovereign DAO Cooperative, General Benjii, Notary Public
    /// </summary>
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public class GlobalKIPResetEscrowOmnifinalController : ControllerBase
    {
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<GlobalKIPResetEscrowOmnifinalController> _logger;
        private readonly IGlobalKIPResetEscrowOmnifinalOrchestrator _orchestrator;

        public GlobalKIPResetEscrowOmnifinalController(
            ILogger<GlobalKIPResetEscrowOmnifinalController> logger,
            IGlobalKIPResetEscrowOmnifinalOrchestrator orchestrator,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _logger = logger;
            _orchestrator = orchestrator;
        }
        /// <summary>
        /// Execute Global KIP Reset
        /// Resets all KIP states across the system with all 21 LICK variants and 16 UV variants
        /// </summary>
        /// <param name="request">KIP reset request</param>
        /// <param name="ct">Cancellation token</param>
        /// <returns>KIP reset result</returns>
        [HttpPost("kip-reset")]
        [ProducesResponseType(typeof(GlobalKIPResetResult), 200)]
        [ProducesResponseType(typeof(ProblemDetails), 400)]
        [ProducesResponseType(typeof(ProblemDetails), 500)]
        public async Task<IActionResult> ExecuteGlobalKIPReset(
            [FromBody] GlobalKIPResetRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "Executing Global KIP Reset requested by {RequestedBy}",
                    request.RequestedBy);

                var result = await _orchestrator.ExecuteGlobalKIPResetAsync(request, ct);

                if (!result.Success)
                {
                    _logger.LogWarning(
                        "Global KIP Reset failed: {Error}",
                        result.ErrorMessage);
                }

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error executing Global KIP Reset");
                return StatusCode(500, new ProblemDetails
                {
                    Title = "Internal Server Error",
                    Detail = ex.Message
                });
            }
        }
        /// <summary>
        /// Execute Escrow Settlement Omnifinal-MX
        /// 8-step escrow settlement workflow with on-chain anchoring and T+0 settlement
        /// </summary>
        /// <param name="request">Escrow settlement request</param>
        /// <param name="ct">Cancellation token</param>
        /// <returns>Escrow settlement result</returns>
        [HttpPost("escrow-settlement-omnifinal")]
        [ProducesResponseType(typeof(EscrowSettlementOmnifinalResult), 200)]
        [ProducesResponseType(typeof(ProblemDetails), 400)]
        [ProducesResponseType(typeof(ProblemDetails), 500)]
        public async Task<IActionResult> ExecuteEscrowSettlementOmnifinal(
            [FromBody] EscrowSettlementOmnifinalRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "Executing Escrow Settlement Omnifinal-MX for {Amount} {Currency}",
                    request.Amount, request.Currency);

                if (request.Amount <= 0)
                {
                    return BadRequest(new ProblemDetails
                    {
                        Title = "Invalid Request",
                        Detail = "Amount must be greater than zero"
                    });
                }

                if (string.IsNullOrEmpty(request.SourceAccount) || string.IsNullOrEmpty(request.DestinationAccount))
                {
                    return BadRequest(new ProblemDetails
                    {
                        Title = "Invalid Request",
                        Detail = "SourceAccount and DestinationAccount are required"
                    });
                }

                var result = await _orchestrator.ExecuteEscrowSettlementOmnifinalMXAsync(request, ct);

                if (!result.Success)
                {
                    _logger.LogWarning(
                        "Escrow Settlement Omnifinal-MX failed: {Error}",
                        result.ErrorMessage);
                }

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error executing Escrow Settlement Omnifinal-MX");
                return StatusCode(500, new ProblemDetails
                {
                    Title = "Internal Server Error",
                    Detail = ex.Message
                });
            }
        }
        /// <summary>
        /// Execute Complete Post-Transfer Workflow T+0
        /// Same-day settlement with credit line broadcasting, invisibility blanket lifting, and comprehensive documentation
        /// </summary>
        /// <param name="request">Post-transfer T+0 request</param>
        /// <param name="ct">Cancellation token</param>
        /// <returns>Post-transfer T+0 result</returns>
        [HttpPost("post-transfer-t0")]
        [ProducesResponseType(typeof(CompletePostTransferT0Result), 200)]
        [ProducesResponseType(typeof(ProblemDetails), 400)]
        [ProducesResponseType(typeof(ProblemDetails), 500)]
        public async Task<IActionResult> ExecuteCompletePostTransferT0(
            [FromBody] CompletePostTransferT0Request request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "Executing Complete Post-Transfer Workflow T+0 for deal {DealId}",
                    request.DealId);

                if (string.IsNullOrEmpty(request.DealId))
                {
                    return BadRequest(new ProblemDetails
                    {
                        Title = "Invalid Request",
                        Detail = "DealId is required"
                    });
                }

                var result = await _orchestrator.ExecuteCompletePostTransferWorkflowT0Async(request, ct);

                if (!result.Success)
                {
                    _logger.LogWarning(
                        "Complete Post-Transfer Workflow T+0 failed for deal {DealId}: {Error}",
                        request.DealId, result.ErrorMessage);
                }

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error executing Complete Post-Transfer Workflow T+0 for deal {DealId}", request.DealId);
                return StatusCode(500, new ProblemDetails
                {
                    Title = "Internal Server Error",
                    Detail = ex.Message
                });
            }
        }
        /// <summary>
        /// Execute Combined Workflow
        /// Executes KIP Reset + Escrow Settlement Omnifinal-MX + Post-Transfer T+0 in sequence
        /// </summary>
        /// <param name="request">Combined workflow request</param>
        /// <param name="ct">Cancellation token</param>
        /// <returns>Combined workflow result</returns>
        [HttpPost("combined-workflow")]
        [ProducesResponseType(typeof(CombinedWorkflowResult), 200)]
        [ProducesResponseType(typeof(ProblemDetails), 400)]
        [ProducesResponseType(typeof(ProblemDetails), 500)]
        public async Task<IActionResult> ExecuteCombinedWorkflow(
            [FromBody] CombinedWorkflowRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "Executing Combined Workflow: KIPReset={KIPReset}, EscrowSettlement={EscrowSettlement}, PostTransferT0={PostTransferT0}",
                    request.IncludeKIPReset, request.IncludeEscrowSettlement, request.IncludePostTransferT0);

                var result = await _orchestrator.ExecuteCombinedWorkflowAsync(request, ct);

                if (!result.Success)
                {
                    _logger.LogWarning(
                        "Combined Workflow failed: {Error}",
                        result.ErrorMessage);
                }

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error executing Combined Workflow");
                return StatusCode(500, new ProblemDetails
                {
                    Title = "Internal Server Error",
                    Detail = ex.Message
                });
            }
        }
        /// <summary>
        /// Get workflow information and available endpoints
        /// </summary>
        /// <returns>Workflow information</returns>
        [HttpGet("info")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(object), 200)]
        public IActionResult GetWorkflowInfo()
        {
            return Ok(new
            {
                Name = "Global KIP Reset and Escrow Settlement Omnifinal-MX",
                Version = "1.0.0",
                Endpoints = new[]
                {
                    new { Path = "/api/GlobalKIPResetEscrowOmnifinal/kip-reset", Method = "POST", Description = "Execute Global KIP Reset" },
                    new { Path = "/api/GlobalKIPResetEscrowOmnifinal/escrow-settlement-omnifinal", Method = "POST", Description = "Execute Escrow Settlement Omnifinal-MX" },
                    new { Path = "/api/GlobalKIPResetEscrowOmnifinal/post-transfer-t0", Method = "POST", Description = "Execute Complete Post-Transfer Workflow T+0" },
                    new { Path = "/api/GlobalKIPResetEscrowOmnifinal/combined-workflow", Method = "POST", Description = "Execute Combined Workflow" }
                },
                KIPResetPhases = new[]
                {
                    "Phase 1: LICK Authentication (21 variants)",
                    "Phase 2: UV Activation (16 variants)",
                    "Phase 3: KIP State Reset across all systems",
                    "Phase 4: Clear Pending Artifacts",
                    "Phase 5: Reconciliation State Reset",
                    "Phase 6: ULL Broadcast",
                    "Phase 7: Reinitialize KIP System"
                },
                EscrowOmnifinalSteps = new[]
                {
                    "Step 1: Pre-execution validation (KYC/AML, sanctions, source of funds)",
                    "Step 2: Generate escrow contract with on-chain anchor",
                    "Step 3: Reserve funds in treasury ledger",
                    "Step 4: Compose bank payment instruction (RTGS/Wire with UETR)",
                    "Step 5: Treasury operator dual sign-off (auto-approval)",
                    "Step 6: Attach UETR to escrow contract",
                    "Step 7: Monitor bank credit confirmation",
                    "Step 8: Execute multisig release flow",
                    "Step 9: Mark funds visible/spendable in client portal"
                },
                PostTransferT0Phases = new[]
                {
                    "Phase 1: Broadcast credit line to beneficiary",
                    "Phase 2: Execute local book transfer with escrow",
                    "Phase 3: Lift invisibility blanket (LICK sovereign/universal)",
                    "Phase 4: Execute settlement workflow with ULL broadcasting",
                    "Phase 5: Release funds from vault",
                    "Phase 6: Dissolve vault pairings (preserve critical accounts)",
                    "Phase 7: Sync with master vault",
                    "Phase 8: Broadcast to ULL (all systems)",
                    "Phase 9: Reinstate vault pairings",
                    "Phase 10: Conclude escrow smart contract",
                    "Phase 11: Generate comprehensive KIP Report Pack PDF",
                    "Phase 12: Generate individual vault PDFs and release notes"
                },
                Signatories = new[]
                {
                    "BW Maiden Governor",
                    "Kore Society Sovereign DAO Cooperative",
                    "General Benjii",
                    "Notary Public"
                },
                LickVariants = 21,
                UvVariants = 16,
                BroadcastTargets = new[]
                {
                    "KoreNetwork", "KorePulse", "KoreGuard", "KoreRouter",
                    "KoreSettlement", "BALKC", "KoreLedger", "KoreOracle",
                    "KoreOrchestrator", "ULL", "MasterVault", "KoreChain.Validators"
                },
                PreservedAccounts = new[]
                {
                    "Vault_BOC_CBDC_Reserve",
                    "INVESTEC-NOSTRO-50023258486",
                    "BOC_VALE_LIQUIDITY_BRIDGE",
                    "Vault_BOC_Institutional"
                }
            });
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
    public IActionResult Health() => KoreNet.API.Helpers.LiveHealthResponses.Health(this);
    /// <summary>
    /// Readiness.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("readiness")]
    public IActionResult Readiness() => KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);
    /// <summary>
    /// Metrics.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("metrics")]
    public IActionResult Metrics() => Ok(new { service = "GlobalKIPResetEscrowOmnifinal", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0 });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "GlobalKIPResetEscrowOmnifinal-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("GlobalKIPResetEscrowOmnifinal", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "GlobalKIPResetEscrowOmnifinal",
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
                service = "GlobalKIPResetEscrowOmnifinal",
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
=======
    [HttpPost("cross-integration/sync")]
>>>>>>> origin/main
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
<<<<<<< HEAD
=======
    [HttpPost("orchestrator/execute")]
>>>>>>> origin/main
    public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);

}
}

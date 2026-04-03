using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using JPMPrimevalSource.Module.Models;
using JPMPrimevalSource.Module.Services;

namespace JPMPrimevalSource.Module.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    public class PrimevalSourceController : ControllerBase
    {
        private readonly ILogger<PrimevalSourceController> _logger;
        private readonly IPrimevalFlowEngine _flowEngine;
        private readonly IPrimevalBinderService _binderService;
        private readonly IPrimevalRegulatorPackService _regulatorPackService;
        private readonly IOmniViewPrimevalService _omniViewService;
        private readonly IUVLickPrimevalAuthority _lickAuthority;
        private readonly IKRPTPrimevalEvents _krptEvents;
        private readonly ISentinelPrimevalGovernance _sentinelGovernance;
        private readonly IPrimevalFieldEngine _fieldEngine;
        private readonly IDistinctionRenderer _distinctionRenderer;
        private readonly IImpulseOrganizer _impulseOrganizer;
        private readonly IContinuityHarmonic _continuityHarmonic;
        private readonly IDirectionLattice _directionLattice;
        private readonly IValuePrecursorEngine _valuePrecursorEngine;

        public PrimevalSourceController(
            ILogger<PrimevalSourceController> logger,
            IPrimevalFlowEngine flowEngine,
            IPrimevalBinderService binderService,
            IPrimevalRegulatorPackService regulatorPackService,
            IOmniViewPrimevalService omniViewService,
            IUVLickPrimevalAuthority lickAuthority,
            IKRPTPrimevalEvents krptEvents,
            ISentinelPrimevalGovernance sentinelGovernance,
            IPrimevalFieldEngine fieldEngine,
            IDistinctionRenderer distinctionRenderer,
            IImpulseOrganizer impulseOrganizer,
            IContinuityHarmonic continuityHarmonic,
            IDirectionLattice directionLattice,
            IValuePrecursorEngine valuePrecursorEngine)
        {
            _logger = logger;
            _flowEngine = flowEngine;
            _binderService = binderService;
            _regulatorPackService = regulatorPackService;
            _omniViewService = omniViewService;
            _lickAuthority = lickAuthority;
            _krptEvents = krptEvents;
            _sentinelGovernance = sentinelGovernance;
            _fieldEngine = fieldEngine;
            _distinctionRenderer = distinctionRenderer;
            _impulseOrganizer = impulseOrganizer;
            _continuityHarmonic = continuityHarmonic;
            _directionLattice = directionLattice;
            _valuePrecursorEngine = valuePrecursorEngine;
        }

        /// <summary>
        /// Get Status.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("status")]
        public IActionResult GetStatus()
        {
            return Ok(new
            {
                module = "JPMPrimevalSource",
                version = "77.7.7",
                status = "OPERATIONAL",
                totalPhases = _flowEngine.TotalPhases,
                totalSteps = _flowEngine.TotalSteps,
                totalVolumes = _binderService.TotalVolumes,
                totalBooks = _binderService.TotalBooks,
                engines = new[]
                {
                    "kore-primeval-field-engine",
                    "kore-distinction-renderer",
                    "kore-impulse-organizer",
                    "kore-continuity-harmonic",
                    "kore-direction-lattice",
                    "kore-value-precursor-engine"
                },
                regulatorPacks = new[] { "SARB", "BOA", "AFRA", "ACB", "BIS" },
                integrations = new[] { "OmniView", "UV-LICK", "KRPT", "Sentinel" },
                timestamp = DateTime.UtcNow
            });
        }

        /// <summary>
        /// Initialize Flow.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("flow/initialize")]
        public async Task<IActionResult> InitializeFlow([FromBody] InitializeFlowRequest request, CancellationToken ct)
        {
            var instance = await _flowEngine.InitializeFlowAsync(request.FlowName, request.InitiatedBy, ct);
            return Ok(instance);
        }

        /// <summary>
        /// Execute Flow.
        /// </summary>
        /// <param name="flowInstanceId">The unique identifier.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("flow/{flowInstanceId}/execute")]
        public async Task<IActionResult> ExecuteFlow(string flowInstanceId, CancellationToken ct)
        {
            var result = await _flowEngine.ExecuteFlowAsync(flowInstanceId, ct);
            return Ok(result);
        }

        /// <summary>
        /// Get Flow Instance.
        /// </summary>
        /// <param name="flowInstanceId">The unique identifier.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("flow/{flowInstanceId}")]
        public async Task<IActionResult> GetFlowInstance(string flowInstanceId, CancellationToken ct)
        {
            var instance = await _flowEngine.GetFlowInstanceAsync(flowInstanceId, ct);
            return Ok(instance);
        }

        /// <summary>
        /// Pause Flow.
        /// </summary>
        /// <param name="flowInstanceId">The unique identifier.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("flow/{flowInstanceId}/pause")]
        public async Task<IActionResult> PauseFlow(string flowInstanceId, CancellationToken ct)
        {
            var result = await _flowEngine.PauseFlowAsync(flowInstanceId, ct);
            return Ok(new { success = result });
        }

        /// <summary>
        /// Resume Flow.
        /// </summary>
        /// <param name="flowInstanceId">The unique identifier.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("flow/{flowInstanceId}/resume")]
        public async Task<IActionResult> ResumeFlow(string flowInstanceId, CancellationToken ct)
        {
            var result = await _flowEngine.ResumeFlowAsync(flowInstanceId, ct);
            return Ok(new { success = result });
        }

        /// <summary>
        /// Get Phases.
        /// </summary>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("phases")]
        public async Task<IActionResult> GetPhases(CancellationToken ct)
        {
            var phases = await _flowEngine.GetPhasesAsync(ct);
            return Ok(phases);
        }

        /// <summary>
        /// Get Steps For Phase.
        /// </summary>
        /// <param name="phaseNumber">The phaseNumber parameter.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("phases/{phaseNumber}/steps")]
        public async Task<IActionResult> GetStepsForPhase(int phaseNumber, CancellationToken ct)
        {
            var steps = await _flowEngine.GetStepsForPhaseAsync(phaseNumber, ct);
            return Ok(steps);
        }

        /// <summary>
        /// Generate All Volumes.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("binder/generate")]
        public async Task<IActionResult> GenerateAllVolumes([FromBody] GenerateBinderRequest request, CancellationToken ct)
        {
            var result = await _binderService.GenerateAllVolumesAsync(request.OutputDirectory, ct);
            return Ok(result);
        }

        /// <summary>
        /// Generate Volume.
        /// </summary>
        /// <param name="volumeNumber">The volumeNumber parameter.</param>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("binder/volume/{volumeNumber}")]
        public async Task<IActionResult> GenerateVolume(int volumeNumber, [FromBody] GenerateBinderRequest request, CancellationToken ct)
        {
            var path = await _binderService.GenerateVolumeAsync(volumeNumber, request.OutputDirectory, ct);
            return Ok(new { volumeNumber, path });
        }

        /// <summary>
        /// Get Volume Definitions.
        /// </summary>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("binder/volumes")]
        public async Task<IActionResult> GetVolumeDefinitions(CancellationToken ct)
        {
            var volumes = await _binderService.GetVolumeDefinitionsAsync(ct);
            return Ok(volumes);
        }

        /// <summary>
        /// Get Book Definitions.
        /// </summary>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("binder/books")]
        public async Task<IActionResult> GetBookDefinitions(CancellationToken ct)
        {
            var books = await _binderService.GetBookDefinitionsAsync(ct);
            return Ok(books);
        }

        /// <summary>
        /// Generate Regulator Pack.
        /// </summary>
        /// <param name="regulatorCode">The regulatorCode parameter.</param>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("regulator/{regulatorCode}/pack")]
        public async Task<IActionResult> GenerateRegulatorPack(string regulatorCode, [FromBody] GenerateRegulatorPackRequest request, CancellationToken ct)
        {
            var pack = await _regulatorPackService.GeneratePackAsync(regulatorCode, request.FlowInstanceId, ct);
            return Ok(pack);
        }

        /// <summary>
        /// Generate All Regulator Packs.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("regulator/all/packs")]
        public async Task<IActionResult> GenerateAllRegulatorPacks([FromBody] GenerateRegulatorPackRequest request, CancellationToken ct)
        {
            var packs = await _regulatorPackService.GenerateAllPacksAsync(request.FlowInstanceId, ct);
            return Ok(packs);
        }

        /// <summary>
        /// Generate Regulator Pack PDF.
        /// </summary>
        /// <param name="packId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("regulator/pack/{packId}/pdf")]
        public async Task<IActionResult> GenerateRegulatorPackPDF(string packId, [FromBody] GenerateBinderRequest request, CancellationToken ct)
        {
            var pack = await _regulatorPackService.GetPackAsync(packId, ct);
            var path = await _regulatorPackService.GeneratePackPDFAsync(pack, request.OutputDirectory, ct);
            return Ok(new { packId, path });
        }

        /// <summary>
        /// Get Supported Regulators.
        /// </summary>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("regulator/supported")]
        public async Task<IActionResult> GetSupportedRegulators(CancellationToken ct)
        {
            var regulators = await _regulatorPackService.GetSupportedRegulatorsAsync(ct);
            return Ok(regulators);
        }

        /// <summary>
        /// Get Omni View Report.
        /// </summary>
        /// <param name="flowInstanceId">The unique identifier.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("omniview/{flowInstanceId}")]
        public async Task<IActionResult> GetOmniViewReport(string flowInstanceId, CancellationToken ct)
        {
            var report = await _omniViewService.GetPrimevalReportAsync(flowInstanceId, ct);
            return Ok(report);
        }

        /// <summary>
        /// Get Authenticated Omni View Report.
        /// </summary>
        /// <param name="flowInstanceId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("omniview/{flowInstanceId}/authenticated")]
        public async Task<IActionResult> GetAuthenticatedOmniViewReport(string flowInstanceId, [FromBody] LickAuthRequest request, CancellationToken ct)
        {
            var report = await _omniViewService.GetLickAuthenticatedReportAsync(flowInstanceId, request.Signature, ct);
            return Ok(report);
        }

        /// <summary>
        /// Get Primeval Dashboard.
        /// </summary>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("omniview/dashboard")]
        public async Task<IActionResult> GetPrimevalDashboard(CancellationToken ct)
        {
            var dashboard = await _omniViewService.GetPrimevalDashboardAsync(ct);
            return Ok(dashboard);
        }

        /// <summary>
        /// Broadcast Visibility.
        /// </summary>
        /// <param name="flowInstanceId">The unique identifier.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("omniview/{flowInstanceId}/broadcast")]
        public async Task<IActionResult> BroadcastVisibility(string flowInstanceId, CancellationToken ct)
        {
            var result = await _omniViewService.BroadcastPrimevalVisibilityAsync(flowInstanceId, ct);
            return Ok(new { success = result });
        }

        /// <summary>
        /// Authenticate.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("lick/authenticate")]
        public async Task<IActionResult> Authenticate([FromBody] LickAuthenticateRequest request, CancellationToken ct)
        {
            var result = await _lickAuthority.AuthenticateAsync(request.SignerId, request.Payload, request.Signature, ct);
            return Ok(result);
        }

        /// <summary>
        /// Generate Signature.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("lick/sign")]
        public async Task<IActionResult> GenerateSignature([FromBody] LickSignRequest request, CancellationToken ct)
        {
            var signature = await _lickAuthority.GeneratePrimevalSignatureAsync(request.SignerId, request.Payload, ct);
            return Ok(new { signature });
        }

        /// <summary>
        /// Validate Multi Signature.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("lick/multisig/validate")]
        public async Task<IActionResult> ValidateMultiSignature([FromBody] MultiSigValidateRequest request, CancellationToken ct)
        {
            var result = await _lickAuthority.ValidateMultiSignatureAsync(request.FlowInstanceId, request.SignerIds, request.Threshold, ct);
            return Ok(new { valid = result });
        }

        /// <summary>
        /// Get Authorized Signers.
        /// </summary>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("lick/signers")]
        public async Task<IActionResult> GetAuthorizedSigners(CancellationToken ct)
        {
            var signers = await _lickAuthority.GetAuthorizedSignersAsync(ct);
            return Ok(signers);
        }

        /// <summary>
        /// Get Primeval Key Domains.
        /// </summary>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("lick/domains")]
        public async Task<IActionResult> GetPrimevalKeyDomains(CancellationToken ct)
        {
            var domains = await _lickAuthority.GetPrimevalKeyDomainsAsync(ct);
            return Ok(domains);
        }

        /// <summary>
        /// Emit Event.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("krpt/emit")]
        public async Task<IActionResult> EmitEvent([FromBody] EmitEventRequest request, CancellationToken ct)
        {
            var krptEvent = await _krptEvents.EmitEventAsync(request.EventType, request.FlowInstanceId, request.StepIndex, request.Payload, ct);
            return Ok(krptEvent);
        }

        /// <summary>
        /// Get Flow Events.
        /// </summary>
        /// <param name="flowInstanceId">The unique identifier.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("krpt/flow/{flowInstanceId}/events")]
        public async Task<IActionResult> GetFlowEvents(string flowInstanceId, CancellationToken ct)
        {
            var events = await _krptEvents.GetEventsForFlowAsync(flowInstanceId, ct);
            return Ok(events);
        }

        /// <summary>
        /// Get Events By Type.
        /// </summary>
        /// <param name="eventType">The type classification.</param>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("krpt/events/{eventType}")]
        public async Task<IActionResult> GetEventsByType(string eventType, [FromQuery] int limit = 100, CancellationToken ct = default)
        {
            var events = await _krptEvents.GetEventsByTypeAsync(eventType, limit, ct);
            return Ok(events);
        }

        /// <summary>
        /// Get Event Statistics.
        /// </summary>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("krpt/statistics")]
        public async Task<IActionResult> GetEventStatistics(CancellationToken ct)
        {
            var stats = await _krptEvents.GetEventStatisticsAsync(ct);
            return Ok(stats);
        }

        /// <summary>
        /// Request Governance Approval.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("sentinel/request")]
        public async Task<IActionResult> RequestGovernanceApproval([FromBody] GovernanceRequest request, CancellationToken ct)
        {
            var decision = await _sentinelGovernance.RequestApprovalAsync(request.FlowInstanceId, request.StepIndex, request.DecisionType, ct);
            return Ok(decision);
        }

        /// <summary>
        /// Approve Decision.
        /// </summary>
        /// <param name="decisionId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("sentinel/decision/{decisionId}/approve")]
        public async Task<IActionResult> ApproveDecision(string decisionId, [FromBody] ApprovalRequest request, CancellationToken ct)
        {
            var result = await _sentinelGovernance.ApproveDecisionAsync(decisionId, request.ApproverId, request.Reason, ct);
            return Ok(new { success = result });
        }

        /// <summary>
        /// Deny Decision.
        /// </summary>
        /// <param name="decisionId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("sentinel/decision/{decisionId}/deny")]
        public async Task<IActionResult> DenyDecision(string decisionId, [FromBody] ApprovalRequest request, CancellationToken ct)
        {
            var result = await _sentinelGovernance.DenyDecisionAsync(decisionId, request.ApproverId, request.Reason, ct);
            return Ok(new { success = result });
        }

        /// <summary>
        /// Get Decision.
        /// </summary>
        /// <param name="decisionId">The unique identifier.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("sentinel/decision/{decisionId}")]
        public async Task<IActionResult> GetDecision(string decisionId, CancellationToken ct)
        {
            var decision = await _sentinelGovernance.GetDecisionAsync(decisionId, ct);
            return Ok(decision);
        }

        /// <summary>
        /// Get Pending Decisions.
        /// </summary>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("sentinel/pending")]
        public async Task<IActionResult> GetPendingDecisions(CancellationToken ct)
        {
            var decisions = await _sentinelGovernance.GetPendingDecisionsAsync(ct);
            return Ok(decisions);
        }

        /// <summary>
        /// Execute Governance Action.
        /// </summary>
        /// <param name="decisionId">The unique identifier.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("sentinel/decision/{decisionId}/execute")]
        public async Task<IActionResult> ExecuteGovernanceAction(string decisionId, CancellationToken ct)
        {
            var result = await _sentinelGovernance.ExecuteGovernanceActionAsync(decisionId, ct);
            return Ok(new { success = result });
        }

        /// <summary>
        /// Get Governance Metrics.
        /// </summary>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("sentinel/metrics")]
        public async Task<IActionResult> GetGovernanceMetrics(CancellationToken ct)
        {
            var metrics = await _sentinelGovernance.GetGovernanceMetricsAsync(ct);
            return Ok(metrics);
        }

        /// <summary>
        /// Initialize Field.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("field/initialize")]
        public async Task<IActionResult> InitializeField([FromBody] InitializeFieldRequest request, CancellationToken ct)
        {
            var field = await _fieldEngine.InitializeFieldAsync(request.TransactionId, ct);
            return Ok(field);
        }

        /// <summary>
        /// Get Active Fields.
        /// </summary>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("field/active")]
        public async Task<IActionResult> GetActiveFields(CancellationToken ct)
        {
            var fields = await _fieldEngine.GetActiveFieldsAsync(ct);
            return Ok(fields);
        }

        /// <summary>
        /// Create Harmonic.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("harmonic/create")]
        public async Task<IActionResult> CreateHarmonic([FromBody] CreateHarmonicRequest request, CancellationToken ct)
        {
            var harmonic = await _continuityHarmonic.CreateHarmonicAsync(request.Frequency, request.Amplitude, ct);
            return Ok(harmonic);
        }

        /// <summary>
        /// Get Active Harmonics.
        /// </summary>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("harmonic/active")]
        public async Task<IActionResult> GetActiveHarmonics(CancellationToken ct)
        {
            var harmonics = await _continuityHarmonic.GetActiveHarmonicsAsync(ct);
            return Ok(harmonics);
        }

        /// <summary>
        /// Create Lattice Node.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("lattice/node")]
        public async Task<IActionResult> CreateLatticeNode([FromBody] CreateLatticeNodeRequest request, CancellationToken ct)
        {
            var node = await _directionLattice.CreateNodeAsync(request.X, request.Y, request.Z, request.NodeType, ct);
            return Ok(node);
        }

        /// <summary>
        /// Get Lattice Nodes.
        /// </summary>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("lattice/nodes")]
        public async Task<IActionResult> GetLatticeNodes(CancellationToken ct)
        {
            var nodes = await _directionLattice.GetLatticeNodesAsync(ct);
            return Ok(nodes);
        }

        /// <summary>
        /// Create Value Precursor.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("value/precursor")]
        public async Task<IActionResult> CreateValuePrecursor([FromBody] CreateValuePrecursorRequest request, CancellationToken ct)
        {
            var precursor = await _valuePrecursorEngine.CreatePrecursorAsync(request.ValueType, request.BaseValue, ct);
            return Ok(precursor);
        }

        /// <summary>
        /// Get Active Precursors.
        /// </summary>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("value/precursors")]
        public async Task<IActionResult> GetActivePrecursors(CancellationToken ct)
        {
            var precursors = await _valuePrecursorEngine.GetActivePrecursorsAsync(ct);
            return Ok(precursors);
        }

        /// <summary>
        /// Get Value Distribution.
        /// </summary>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("value/distribution")]
        public async Task<IActionResult> GetValueDistribution(CancellationToken ct)
        {
            var distribution = await _valuePrecursorEngine.GetValueDistributionAsync(ct);
            return Ok(distribution);
        }
    }

    public class InitializeFlowRequest
    {
        public string FlowName { get; set; } = string.Empty;
        public string InitiatedBy { get; set; } = string.Empty;
    }

    public class GenerateBinderRequest
    {
        public string OutputDirectory { get; set; } = string.Empty;
    }

    public class GenerateRegulatorPackRequest
    {
        public string FlowInstanceId { get; set; } = string.Empty;
    }

    public class LickAuthRequest
    {
        public string Signature { get; set; } = string.Empty;
    }

    public class LickAuthenticateRequest
    {
        public string SignerId { get; set; } = string.Empty;
        public string Payload { get; set; } = string.Empty;
        public string Signature { get; set; } = string.Empty;
    }

    public class LickSignRequest
    {
        public string SignerId { get; set; } = string.Empty;
        public string Payload { get; set; } = string.Empty;
    }

    public class MultiSigValidateRequest
    {
        public string FlowInstanceId { get; set; } = string.Empty;
        public List<string> SignerIds { get; set; } = new();
        public int Threshold { get; set; }
    }

    public class EmitEventRequest
    {
        public string EventType { get; set; } = string.Empty;
        public string FlowInstanceId { get; set; } = string.Empty;
        public int StepIndex { get; set; }
        public object Payload { get; set; } = new { };
    }

    public class GovernanceRequest
    {
        public string FlowInstanceId { get; set; } = string.Empty;
        public int StepIndex { get; set; }
        public string DecisionType { get; set; } = string.Empty;
    }

    public class ApprovalRequest
    {
        public string ApproverId { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
    }

    public class InitializeFieldRequest
    {
        public string TransactionId { get; set; } = string.Empty;
    }

    public class CreateHarmonicRequest
    {
        public string Frequency { get; set; } = string.Empty;
        public decimal Amplitude { get; set; }
    }

    public class CreateLatticeNodeRequest
    {
        public int X { get; set; }
        public int Y { get; set; }
        public int Z { get; set; }
        public string NodeType { get; set; } = string.Empty;
    }

    public class CreateValuePrecursorRequest
    {
        public string ValueType { get; set; } = string.Empty;
        public decimal BaseValue { get; set; }
    }
}

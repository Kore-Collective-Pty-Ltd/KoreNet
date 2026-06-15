using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using KoreNet.API.Services.AssetLifecycle;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using KoreNet.API.Models;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public class AssetLifecycleController : ControllerBase
    {
        private readonly IAssetOnboardingService _onboarding;
        private readonly ICapabilityNegotiationService _capability;
        private readonly ILiquidityLifecycleService _liquidity;
        private readonly IDissolutionEngineService _dissolution;
        private readonly ITokenisationEngineService _tokenisation;
        private readonly IMonetisationEngineService _monetisation;
        private readonly IMonitoringLayerService _monitoring;
        private readonly IUniversalAssetRiskEngineService _riskEngine;
        private readonly IAssetIntegrationService _integrations;
        private readonly IAssetReportingEngineService _reporting;
        private readonly IGoLiveGateService _goLiveGate;
        private readonly IAssetLifecycleStateMachineService _stateMachine;
        private readonly INetworkTokenService _networkToken;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<AssetLifecycleController> _logger;

        public AssetLifecycleController(
            IAssetOnboardingService onboarding,
            ICapabilityNegotiationService capability,
            ILiquidityLifecycleService liquidity,
            IDissolutionEngineService dissolution,
            ITokenisationEngineService tokenisation,
            IMonetisationEngineService monetisation,
            IMonitoringLayerService monitoring,
            IUniversalAssetRiskEngineService riskEngine,
            IAssetIntegrationService integrations,
            IAssetReportingEngineService reporting,
            IGoLiveGateService goLiveGate,
            IAssetLifecycleStateMachineService stateMachine,
            INetworkTokenService networkToken,
            ILogger<AssetLifecycleController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _onboarding = onboarding;
            _capability = capability;
            _liquidity = liquidity;
            _dissolution = dissolution;
            _tokenisation = tokenisation;
            _monetisation = monetisation;
            _monitoring = monitoring;
            _riskEngine = riskEngine;
            _integrations = integrations;
            _reporting = reporting;
            _goLiveGate = goLiveGate;
            _stateMachine = stateMachine;
            _networkToken = networkToken;
            _logger = logger;
        }
        /// <summary>
        /// Submit Application.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("onboard")]
        public async Task<IActionResult> SubmitApplication([FromBody] AssetOnboardingRequest request)
        {
            var actor = User.Identity?.Name ?? "unknown";
            var ipAddress = HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown";
            var correlationId = HttpContext.Request.Headers["X-Correlation-Id"].ToString();
            if (string.IsNullOrEmpty(correlationId)) correlationId = Guid.NewGuid().ToString();

            var application = await _onboarding.SubmitApplicationAsync(request, actor, ipAddress, correlationId);
            return Ok(new { success = true, applicationId = application.ApplicationId, assetId = application.AssetId });
        }
        /// <summary>
        /// Validate Application.
        /// </summary>
        /// <param name="applicationId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("onboard/{applicationId}/validate")]
        public async Task<IActionResult> ValidateApplication(string applicationId)
        {
            var result = await _onboarding.ValidateApplicationAsync(applicationId);
            return Ok(new { success = result.IsValid, validationResult = result });
        }
        /// <summary>
        /// Review Application.
        /// </summary>
        /// <param name="applicationId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("onboard/{applicationId}/review")]
        public async Task<IActionResult> ReviewApplication(string applicationId, [FromBody] ReviewRequest request)
        {
            var reviewer = User.Identity?.Name ?? "unknown";
            var application = await _onboarding.ReviewApplicationAsync(applicationId, reviewer, request.Approved, request.Notes);
            return Ok(new { success = true, applicationId = application.ApplicationId, state = application.ApplicationState });
        }
        /// <summary>
        /// Negotiate Capabilities.
        /// </summary>
        /// <param name="assetId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{assetId}/negotiate-capabilities")]
        public async Task<IActionResult> NegotiateCapabilities(string assetId)
        {
            var actor = User.Identity?.Name ?? "unknown";
            var ipAddress = HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown";
            var correlationId = HttpContext.Request.Headers["X-Correlation-Id"].ToString();
            if (string.IsNullOrEmpty(correlationId)) correlationId = Guid.NewGuid().ToString();

            var output = await _capability.NegotiateCapabilitiesAsync(assetId, actor, ipAddress, correlationId);
            return Ok(new { success = true, contractId = output.ContractId, signatureHash = output.SignatureHash });
        }
        /// <summary>
        /// Sign Contract.
        /// </summary>
        /// <param name="contractId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("capability-contracts/{contractId}/sign")]
        public async Task<IActionResult> SignContract(string contractId, [FromBody] SignContractRequest request)
        {
            var signer = User.Identity?.Name ?? "unknown";
            var ipAddress = HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown";
            var correlationId = HttpContext.Request.Headers["X-Correlation-Id"].ToString();
            if (string.IsNullOrEmpty(correlationId)) correlationId = Guid.NewGuid().ToString();

            var contract = await _capability.SignContractAsync(contractId, signer, request.SignatureHash, ipAddress, correlationId);
            return Ok(new { success = true, contractId = contract.ContractId, state = contract.ContractState });
        }
        /// <summary>
        /// Initialize Liquidity.
        /// </summary>
        /// <param name="assetId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{assetId}/liquidity/initialize")]
        public async Task<IActionResult> InitializeLiquidity(string assetId)
        {
            var actor = User.Identity?.Name ?? "unknown";
            var ipAddress = HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown";
            var correlationId = HttpContext.Request.Headers["X-Correlation-Id"].ToString();
            if (string.IsNullOrEmpty(correlationId)) correlationId = Guid.NewGuid().ToString();

            var profile = await _liquidity.InitializeLiquidityProfileAsync(assetId, actor, ipAddress, correlationId);
            return Ok(new { success = true, profileId = profile.ProfileId, state = profile.LiquidityState });
        }
        /// <summary>
        /// Execute Liquidity Operation.
        /// </summary>
        /// <param name="assetId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{assetId}/liquidity/operate")]
        public async Task<IActionResult> ExecuteLiquidityOperation(string assetId, [FromBody] LiquidityOperationRequest request)
        {
            request.AssetId = assetId;
            if (string.IsNullOrEmpty(request.Actor)) request.Actor = User.Identity?.Name ?? "unknown";
            if (string.IsNullOrEmpty(request.IpAddress)) request.IpAddress = HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown";
            if (string.IsNullOrEmpty(request.CorrelationId))
            {
                request.CorrelationId = HttpContext.Request.Headers["X-Correlation-Id"].ToString();
                if (string.IsNullOrEmpty(request.CorrelationId)) request.CorrelationId = Guid.NewGuid().ToString();
            }

            var eventResult = await _liquidity.ExecuteOperationAsync(request);
            return Ok(new { success = true, eventId = eventResult.EventId, operation = eventResult.Operation, amount = eventResult.Amount, newBalance = eventResult.NewBalance });
        }
        /// <summary>
        /// Transition Liquidity State.
        /// </summary>
        /// <param name="assetId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{assetId}/liquidity/transition")]
        public async Task<IActionResult> TransitionLiquidityState(string assetId, [FromBody] StateTransitionRequest request)
        {
            var actor = User.Identity?.Name ?? "unknown";
            var ipAddress = HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown";
            var correlationId = HttpContext.Request.Headers["X-Correlation-Id"].ToString();
            if (string.IsNullOrEmpty(correlationId)) correlationId = Guid.NewGuid().ToString();

            var profile = await _liquidity.TransitionLiquidityStateAsync(assetId, request.TargetState, actor, ipAddress, correlationId);
            return Ok(new { success = true, profileId = profile.ProfileId, state = profile.LiquidityState });
        }
        /// <summary>
        /// Initiate Dissolution.
        /// </summary>
        /// <param name="assetId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{assetId}/dissolve")]
        public async Task<IActionResult> InitiateDissolution(string assetId, [FromBody] DissolutionRequest request)
        {
            request.AssetId = assetId;
            if (string.IsNullOrEmpty(request.InitiatedBy)) request.InitiatedBy = User.Identity?.Name ?? "unknown";
            if (string.IsNullOrEmpty(request.IpAddress)) request.IpAddress = HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown";
            if (string.IsNullOrEmpty(request.CorrelationId))
            {
                request.CorrelationId = HttpContext.Request.Headers["X-Correlation-Id"].ToString();
                if (string.IsNullOrEmpty(request.CorrelationId)) request.CorrelationId = Guid.NewGuid().ToString();
            }

            var record = await _dissolution.InitiateDissolutionAsync(request);
            return Ok(new { success = true, dissolutionId = record.DissolutionId, mode = record.DissolutionMode, state = record.DissolutionState });
        }
        /// <summary>
        /// Execute Dissolution.
        /// </summary>
        /// <param name="dissolutionId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("dissolutions/{dissolutionId}/execute")]
        public async Task<IActionResult> ExecuteDissolution(string dissolutionId)
        {
            var actor = User.Identity?.Name ?? "unknown";
            var ipAddress = HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown";
            var correlationId = HttpContext.Request.Headers["X-Correlation-Id"].ToString();
            if (string.IsNullOrEmpty(correlationId)) correlationId = Guid.NewGuid().ToString();

            var record = await _dissolution.ExecuteDissolutionAsync(dissolutionId, actor, ipAddress, correlationId);
            return Ok(new { success = true, dissolutionId = record.DissolutionId, state = record.DissolutionState, lickOps = record.LickOperationsCompleted });
        }
        /// <summary>
        /// Get Dissolution Record.
        /// </summary>
        /// <param name="dissolutionId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("dissolutions/{dissolutionId}")]
        public async Task<IActionResult> GetDissolutionRecord(string dissolutionId)
        {
            var record = await _dissolution.GetDissolutionRecordAsync(dissolutionId);
            return Ok(record);
        }
        /// <summary>
        /// Tokenise.
        /// </summary>
        /// <param name="assetId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{assetId}/tokenise")]
        public async Task<IActionResult> Tokenise(string assetId, [FromBody] TokenisationRequest request)
        {
            request.AssetId = assetId;
            if (string.IsNullOrEmpty(request.Actor)) request.Actor = User.Identity?.Name ?? "unknown";
            if (string.IsNullOrEmpty(request.IpAddress)) request.IpAddress = HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown";
            if (string.IsNullOrEmpty(request.CorrelationId))
            {
                request.CorrelationId = HttpContext.Request.Headers["X-Correlation-Id"].ToString();
                if (string.IsNullOrEmpty(request.CorrelationId)) request.CorrelationId = Guid.NewGuid().ToString();
            }

            var record = await _tokenisation.TokeniseAsync(request);
            return Ok(new { success = true, tokenisationId = record.TokenisationId, amount = record.Amount, state = record.TokenisationState });
        }
        /// <summary>
        /// Get Tokenisations.
        /// </summary>
        /// <param name="assetId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{assetId}/tokenisations")]
        public async Task<IActionResult> GetTokenisations(string assetId)
        {
            var records = await _tokenisation.GetTokenisationsByAssetAsync(assetId);
            return Ok(records);
        }
        /// <summary>
        /// Create Monetisation.
        /// </summary>
        /// <param name="assetId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{assetId}/monetise")]
        public async Task<IActionResult> CreateMonetisation(string assetId, [FromBody] MonetisationRequest request)
        {
            request.AssetId = assetId;
            if (string.IsNullOrEmpty(request.Actor)) request.Actor = User.Identity?.Name ?? "unknown";
            if (string.IsNullOrEmpty(request.IpAddress)) request.IpAddress = HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown";
            if (string.IsNullOrEmpty(request.CorrelationId))
            {
                request.CorrelationId = HttpContext.Request.Headers["X-Correlation-Id"].ToString();
                if (string.IsNullOrEmpty(request.CorrelationId)) request.CorrelationId = Guid.NewGuid().ToString();
            }

            var record = await _monetisation.CreateMonetisationAsync(request);
            return Ok(new { success = true, monetisationId = record.MonetisationId, type = record.MonetisationType, state = record.MonetisationState });
        }
        /// <summary>
        /// Revoke Monetisation.
        /// </summary>
        /// <param name="monetisationId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("monetisations/{monetisationId}/revoke")]
        public async Task<IActionResult> RevokeMonetisation(string monetisationId, [FromBody] RevokeRequest request)
        {
            var actor = User.Identity?.Name ?? "unknown";
            var ipAddress = HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown";
            var correlationId = HttpContext.Request.Headers["X-Correlation-Id"].ToString();
            if (string.IsNullOrEmpty(correlationId)) correlationId = Guid.NewGuid().ToString();

            var record = await _monetisation.RevokeMonetisationAsync(monetisationId, actor, request.Reason, ipAddress, correlationId);
            return Ok(new { success = true, monetisationId = record.MonetisationId, state = record.MonetisationState });
        }
        /// <summary>
        /// Get Active Monetisations.
        /// </summary>
        /// <param name="assetId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{assetId}/monetisations")]
        public async Task<IActionResult> GetActiveMonetisations(string assetId)
        {
            var records = await _monetisation.GetActiveMonetisationsByAssetAsync(assetId);
            return Ok(records);
        }
        /// <summary>
        /// Evaluate Asset Health.
        /// </summary>
        /// <param name="assetId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{assetId}/monitor/evaluate")]
        public async Task<IActionResult> EvaluateAssetHealth(string assetId)
        {
            var alerts = await _monitoring.EvaluateAssetHealthAsync(assetId);
            if (alerts.Count > 0)
                await _monitoring.ExecuteAutoActionsAsync(assetId, alerts);

            return Ok(new { success = true, assetId, alertCount = alerts.Count, alerts });
        }
        /// <summary>
        /// Get Monitoring Events.
        /// </summary>
        /// <param name="assetId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{assetId}/monitor/events")]
        public async Task<IActionResult> GetMonitoringEvents(string assetId, [FromQuery] int count = 50)
        {
            var events = await _monitoring.GetRecentEventsAsync(assetId, count);
            return Ok(events);
        }
        /// <summary>
        /// Evaluate Risk.
        /// </summary>
        /// <param name="assetId">The unique identifier.</param>
        /// <param name="input">The input parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{assetId}/risk/evaluate")]
        public async Task<IActionResult> EvaluateRisk(string assetId, [FromBody] RiskEvaluationInput input)
        {
            var correlationId = HttpContext.Request.Headers["X-Correlation-Id"].ToString();
            if (string.IsNullOrEmpty(correlationId)) correlationId = Guid.NewGuid().ToString();

            var score = await _riskEngine.EvaluateRiskAsync(assetId, input, "RiskEngine", correlationId);
            return Ok(new { success = true, scoreId = score.ScoreId, score = score.OverallScore, tier = score.RiskTier, action = score.TriggeredAction });
        }
        /// <summary>
        /// Get Latest Risk Score.
        /// </summary>
        /// <param name="assetId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{assetId}/risk/latest")]
        public async Task<IActionResult> GetLatestRiskScore(string assetId)
        {
            var score = await _riskEngine.GetLatestRiskScoreAsync(assetId);
            return Ok(score);
        }
        /// <summary>
        /// Provision Integrations.
        /// </summary>
        /// <param name="assetId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{assetId}/integrations/provision")]
        public async Task<IActionResult> ProvisionIntegrations(string assetId)
        {
            var actor = User.Identity?.Name ?? "unknown";
            var ipAddress = HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown";
            var correlationId = HttpContext.Request.Headers["X-Correlation-Id"].ToString();
            if (string.IsNullOrEmpty(correlationId)) correlationId = Guid.NewGuid().ToString();

            var integrations = await _integrations.ProvisionIntegrationsAsync(assetId, actor, ipAddress, correlationId);
            return Ok(new { success = true, count = integrations.Count, integrations = integrations.Select(i => new { i.IntegrationId, i.IntegrationType, i.IntegrationState }) });
        }
        /// <summary>
        /// Verify Integration.
        /// </summary>
        /// <param name="integrationId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("integrations/{integrationId}/verify")]
        public async Task<IActionResult> VerifyIntegration(string integrationId)
        {
            var integration = await _integrations.VerifyIntegrationAsync(integrationId);
            return Ok(new { success = true, integrationId = integration.IntegrationId, state = integration.IntegrationState });
        }
        /// <summary>
        /// Generate Report.
        /// </summary>
        /// <param name="assetId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{assetId}/reports/generate")]
        public async Task<IActionResult> GenerateReport(string assetId, [FromBody] GenerateReportRequest request)
        {
            var report = await _reporting.GenerateReportAsync(assetId, request.ReportType, request.PeriodStart, request.PeriodEnd);
            return Ok(report);
        }
        /// <summary>
        /// Create Subscription.
        /// </summary>
        /// <param name="assetId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{assetId}/reports/subscribe")]
        public async Task<IActionResult> CreateSubscription(string assetId, [FromBody] CreateSubscriptionRequest request)
        {
            var subscribedBy = User.Identity?.Name ?? "unknown";
            var subscription = await _reporting.CreateSubscriptionAsync(assetId, request.ReportType, request.SubscriptionType, request.Schedule, request.WebhookUrl, subscribedBy);
            return Ok(new { success = true, subscriptionId = subscription.SubscriptionId });
        }
        /// <summary>
        /// Get Subscriptions.
        /// </summary>
        /// <param name="assetId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{assetId}/reports/subscriptions")]
        public async Task<IActionResult> GetSubscriptions(string assetId)
        {
            var subs = await _reporting.GetSubscriptionsAsync(assetId);
            return Ok(subs);
        }
        /// <summary>
        /// Cancel Subscription.
        /// </summary>
        /// <param name="subscriptionId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpDelete("reports/subscriptions/{subscriptionId}")]
        public async Task<IActionResult> CancelSubscription(string subscriptionId)
        {
            await _reporting.CancelSubscriptionAsync(subscriptionId);
            return Ok(new { success = true });
        }
        /// <summary>
        /// Evaluate Go Live Gate.
        /// </summary>
        /// <param name="assetId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{assetId}/go-live/evaluate")]
        public async Task<IActionResult> EvaluateGoLiveGate(string assetId)
        {
            var result = await _goLiveGate.EvaluateGoLiveReadinessAsync(assetId);
            return Ok(result);
        }
        /// <summary>
        /// Activate Asset.
        /// </summary>
        /// <param name="assetId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{assetId}/go-live/activate")]
        public async Task<IActionResult> ActivateAsset(string assetId)
        {
            var actor = User.Identity?.Name ?? "unknown";
            var ipAddress = HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown";
            var correlationId = HttpContext.Request.Headers["X-Correlation-Id"].ToString();
            if (string.IsNullOrEmpty(correlationId)) correlationId = Guid.NewGuid().ToString();

            var asset = await _goLiveGate.ActivateAssetAsync(assetId, actor, ipAddress, correlationId);
            return Ok(new { success = true, assetId = asset.AssetId, state = asset.LifecycleState, activatedAt = asset.ActivatedAt });
        }
        /// <summary>
        /// Transition State.
        /// </summary>
        /// <param name="assetId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{assetId}/state/transition")]
        public async Task<IActionResult> TransitionState(string assetId, [FromBody] StateTransitionRequest request)
        {
            var actor = User.Identity?.Name ?? "unknown";
            var ipAddress = HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown";
            var correlationId = HttpContext.Request.Headers["X-Correlation-Id"].ToString();
            if (string.IsNullOrEmpty(correlationId)) correlationId = Guid.NewGuid().ToString();

            var asset = await _stateMachine.TransitionStateAsync(assetId, request.TargetState, actor, request.ActorRole, ipAddress, correlationId);
            return Ok(new { success = true, assetId = asset.AssetId, state = asset.LifecycleState });
        }
        /// <summary>
        /// Provision Network Token.
        /// </summary>
        /// <param name="assetId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{assetId}/nts/provision")]
        public async Task<IActionResult> ProvisionNetworkToken(string assetId, [FromBody] ProvisionNetworkTokenRequest request)
        {
            request.AssetId = assetId;
            if (string.IsNullOrEmpty(request.Actor)) request.Actor = User.Identity?.Name ?? "unknown";
            if (string.IsNullOrEmpty(request.IpAddress)) request.IpAddress = HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown";
            if (string.IsNullOrEmpty(request.CorrelationId))
            {
                request.CorrelationId = HttpContext.Request.Headers["X-Correlation-Id"].ToString();
                if (string.IsNullOrEmpty(request.CorrelationId)) request.CorrelationId = Guid.NewGuid().ToString();
            }

            var token = await _networkToken.ProvisionTokenAsync(request);
            return Ok(new { success = true, networkTokenId = token.NetworkTokenId, tokenState = token.TokenState, tokenSuffix = token.NetworkTokenSuffix, expiresAt = token.ExpiresAt });
        }
        /// <summary>
        /// Activate Network Token.
        /// </summary>
        /// <param name="networkTokenId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("nts/{networkTokenId}/activate")]
        public async Task<IActionResult> ActivateNetworkToken(string networkTokenId)
        {
            var actor = User.Identity?.Name ?? "unknown";
            var actorRole = User.Claims.FirstOrDefault(c => c.Type == "role")?.Value ?? "unknown";
            var ipAddress = HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown";
            var correlationId = HttpContext.Request.Headers["X-Correlation-Id"].ToString();
            if (string.IsNullOrEmpty(correlationId)) correlationId = Guid.NewGuid().ToString();

            var token = await _networkToken.ActivateTokenAsync(networkTokenId, actor, actorRole, ipAddress, correlationId);
            return Ok(new { success = true, networkTokenId = token.NetworkTokenId, tokenState = token.TokenState });
        }
        /// <summary>
        /// Suspend Network Token.
        /// </summary>
        /// <param name="networkTokenId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("nts/{networkTokenId}/suspend")]
        public async Task<IActionResult> SuspendNetworkToken(string networkTokenId, [FromBody] SuspendNetworkTokenRequest request)
        {
            var actor = User.Identity?.Name ?? "unknown";
            var actorRole = User.Claims.FirstOrDefault(c => c.Type == "role")?.Value ?? "unknown";
            var ipAddress = HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown";
            var correlationId = HttpContext.Request.Headers["X-Correlation-Id"].ToString();
            if (string.IsNullOrEmpty(correlationId)) correlationId = Guid.NewGuid().ToString();

            var token = await _networkToken.SuspendTokenAsync(networkTokenId, request.Reason, actor, actorRole, ipAddress, correlationId);
            return Ok(new { success = true, networkTokenId = token.NetworkTokenId, tokenState = token.TokenState, suspendedAt = token.SuspendedAt });
        }
        /// <summary>
        /// Resume Network Token.
        /// </summary>
        /// <param name="networkTokenId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("nts/{networkTokenId}/resume")]
        public async Task<IActionResult> ResumeNetworkToken(string networkTokenId)
        {
            var actor = User.Identity?.Name ?? "unknown";
            var actorRole = User.Claims.FirstOrDefault(c => c.Type == "role")?.Value ?? "unknown";
            var ipAddress = HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown";
            var correlationId = HttpContext.Request.Headers["X-Correlation-Id"].ToString();
            if (string.IsNullOrEmpty(correlationId)) correlationId = Guid.NewGuid().ToString();

            var token = await _networkToken.ResumeTokenAsync(networkTokenId, actor, actorRole, ipAddress, correlationId);
            return Ok(new { success = true, networkTokenId = token.NetworkTokenId, tokenState = token.TokenState, resumedAt = token.ResumedAt });
        }
        /// <summary>
        /// Delete Network Token.
        /// </summary>
        /// <param name="networkTokenId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("nts/{networkTokenId}/delete")]
        public async Task<IActionResult> DeleteNetworkToken(string networkTokenId, [FromBody] RevokeRequest request)
        {
            var actor = User.Identity?.Name ?? "unknown";
            var actorRole = User.Claims.FirstOrDefault(c => c.Type == "role")?.Value ?? "unknown";
            var ipAddress = HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown";
            var correlationId = HttpContext.Request.Headers["X-Correlation-Id"].ToString();
            if (string.IsNullOrEmpty(correlationId)) correlationId = Guid.NewGuid().ToString();

            var token = await _networkToken.DeleteTokenAsync(networkTokenId, request.Reason, actor, actorRole, ipAddress, correlationId);
            return Ok(new { success = true, networkTokenId = token.NetworkTokenId, tokenState = token.TokenState, deletedAt = token.DeletedAt });
        }
        /// <summary>
        /// Update Network Token Domains.
        /// </summary>
        /// <param name="networkTokenId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPut("nts/{networkTokenId}/domains")]
        public async Task<IActionResult> UpdateNetworkTokenDomains(string networkTokenId, [FromBody] UpdateDomainRestrictionsRequest request)
        {
            var actor = User.Identity?.Name ?? "unknown";
            var actorRole = User.Claims.FirstOrDefault(c => c.Type == "role")?.Value ?? "unknown";
            var ipAddress = HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown";
            var correlationId = HttpContext.Request.Headers["X-Correlation-Id"].ToString();
            if (string.IsNullOrEmpty(correlationId)) correlationId = Guid.NewGuid().ToString();

            var token = await _networkToken.UpdateDomainRestrictionsAsync(networkTokenId, request.DomainRestrictions, actor, actorRole, ipAddress, correlationId);
            return Ok(new { success = true, networkTokenId = token.NetworkTokenId, domainRestrictions = token.DomainRestrictions });
        }
        /// <summary>
        /// Generate Cryptogram.
        /// </summary>
        /// <param name="networkTokenId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("nts/{networkTokenId}/cryptogram")]
        public async Task<IActionResult> GenerateCryptogram(string networkTokenId, [FromBody] CryptogramRequest request)
        {
            var result = await _networkToken.GenerateCryptogramAsync(networkTokenId, request.TransactionId, request.Amount, request.Currency);
            return Ok(new { success = true, result.NetworkTokenId, result.Cryptogram, result.CryptogramType, result.GeneratedAt, result.ExpiresAt, result.EvidenceHash });
        }
        /// <summary>
        /// Get Network Token.
        /// </summary>
        /// <param name="networkTokenId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("nts/{networkTokenId}")]
        public async Task<IActionResult> GetNetworkToken(string networkTokenId)
        {
            var token = await _networkToken.GetTokenAsync(networkTokenId);
            return Ok(token);
        }
        /// <summary>
        /// Get Network Tokens By Asset.
        /// </summary>
        /// <param name="assetId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{assetId}/nts")]
        public async Task<IActionResult> GetNetworkTokensByAsset(string assetId)
        {
            var tokens = await _networkToken.GetTokensByAssetAsync(assetId);
            return Ok(new { success = true, assetId, count = tokens.Count, tokens });
        }
        /// <summary>
        /// Renew Network Token.
        /// </summary>
        /// <param name="networkTokenId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("nts/{networkTokenId}/renew")]
        public async Task<IActionResult> RenewNetworkToken(string networkTokenId, [FromBody] TokenRenewalRequest request)
        {
            var actor = User.Identity?.Name ?? "unknown";
            var actorRole = User.Claims.FirstOrDefault(c => c.Type == "role")?.Value ?? "unknown";
            var ipAddress = HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown";
            var correlationId = HttpContext.Request.Headers["X-Correlation-Id"].ToString();
            if (string.IsNullOrEmpty(correlationId)) correlationId = Guid.NewGuid().ToString();

            var token = await _networkToken.RenewTokenAsync(networkTokenId, request.AdditionalDays, actor, actorRole, ipAddress, correlationId);
            return Ok(new { success = true, networkTokenId = token.NetworkTokenId, tokenState = token.TokenState, expiresAt = token.ExpiresAt, renewalCount = token.RenewalCount });
        }
        /// <summary>
        /// Clone Network Token.
        /// </summary>
        /// <param name="networkTokenId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("nts/{networkTokenId}/clone")]
        public async Task<IActionResult> CloneNetworkToken(string networkTokenId, [FromBody] TokenCloneRequest request)
        {
            var actor = User.Identity?.Name ?? "unknown";
            var actorRole = User.Claims.FirstOrDefault(c => c.Type == "role")?.Value ?? "unknown";
            var ipAddress = HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown";
            var correlationId = HttpContext.Request.Headers["X-Correlation-Id"].ToString();
            if (string.IsNullOrEmpty(correlationId)) correlationId = Guid.NewGuid().ToString();

            var clone = await _networkToken.CloneTokenAsync(networkTokenId, request.TargetNetwork, request.TargetTier, actor, actorRole, ipAddress, correlationId);
            return Ok(new { success = true, networkTokenId = clone.NetworkTokenId, parentTokenId = networkTokenId, tokenState = clone.TokenState, network = clone.Network });
        }
        /// <summary>
        /// Generate Batch Cryptograms.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("nts/cryptogram/batch")]
        public async Task<IActionResult> GenerateBatchCryptograms([FromBody] BatchCryptogramRequest request)
        {
            var results = await _networkToken.GenerateBatchCryptogramsAsync(request.Transactions);
            return Ok(new { success = true, count = results.Count, results });
        }
        /// <summary>
        /// Emergency Freeze By Asset.
        /// </summary>
        /// <param name="assetId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{assetId}/nts/emergency-freeze")]
        public async Task<IActionResult> EmergencyFreezeByAsset(string assetId, [FromBody] EmergencyFreezeRequest request)
        {
            var actor = User.Identity?.Name ?? "unknown";
            var actorRole = User.Claims.FirstOrDefault(c => c.Type == "role")?.Value ?? "unknown";
            var ipAddress = HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown";
            var correlationId = HttpContext.Request.Headers["X-Correlation-Id"].ToString();
            if (string.IsNullOrEmpty(correlationId)) correlationId = Guid.NewGuid().ToString();

            var count = await _networkToken.EmergencyFreezeByAssetAsync(assetId, request.Reason, actor, actorRole, ipAddress, correlationId);
            return Ok(new { success = true, assetId, frozenCount = count });
        }
        /// <summary>
        /// Emergency Unfreeze By Asset.
        /// </summary>
        /// <param name="assetId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{assetId}/nts/emergency-unfreeze")]
        public async Task<IActionResult> EmergencyUnfreezeByAsset(string assetId)
        {
            var actor = User.Identity?.Name ?? "unknown";
            var actorRole = User.Claims.FirstOrDefault(c => c.Type == "role")?.Value ?? "unknown";
            var ipAddress = HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown";
            var correlationId = HttpContext.Request.Headers["X-Correlation-Id"].ToString();
            if (string.IsNullOrEmpty(correlationId)) correlationId = Guid.NewGuid().ToString();

            var count = await _networkToken.EmergencyUnfreezeByAssetAsync(assetId, actor, actorRole, ipAddress, correlationId);
            return Ok(new { success = true, assetId, unfrozenCount = count });
        }
        /// <summary>
        /// Migrate Network Token.
        /// </summary>
        /// <param name="networkTokenId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("nts/{networkTokenId}/migrate")]
        public async Task<IActionResult> MigrateNetworkToken(string networkTokenId, [FromBody] TokenMigrationRequest request)
        {
            var actor = User.Identity?.Name ?? "unknown";
            var actorRole = User.Claims.FirstOrDefault(c => c.Type == "role")?.Value ?? "unknown";
            var ipAddress = HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown";
            var correlationId = HttpContext.Request.Headers["X-Correlation-Id"].ToString();
            if (string.IsNullOrEmpty(correlationId)) correlationId = Guid.NewGuid().ToString();

            var token = await _networkToken.MigrateTokenAsync(networkTokenId, request.TargetNetwork, request.PreserveState, actor, actorRole, ipAddress, correlationId);
            return Ok(new { success = true, networkTokenId = token.NetworkTokenId, network = token.Network, tokenState = token.TokenState });
        }
        /// <summary>
        /// Delegate Network Token.
        /// </summary>
        /// <param name="networkTokenId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("nts/{networkTokenId}/delegate")]
        public async Task<IActionResult> DelegateNetworkToken(string networkTokenId, [FromBody] TokenDelegationRequest request)
        {
            var actor = User.Identity?.Name ?? "unknown";
            var actorRole = User.Claims.FirstOrDefault(c => c.Type == "role")?.Value ?? "unknown";
            var ipAddress = HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown";
            var correlationId = HttpContext.Request.Headers["X-Correlation-Id"].ToString();
            if (string.IsNullOrEmpty(correlationId)) correlationId = Guid.NewGuid().ToString();

            var token = await _networkToken.DelegateTokenAsync(networkTokenId, request, actor, actorRole, ipAddress, correlationId);
            return Ok(new { success = true, networkTokenId = token.NetworkTokenId, delegationConfig = token.DelegationConfig });
        }
        /// <summary>
        /// Revoke Delegation.
        /// </summary>
        /// <param name="networkTokenId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("nts/{networkTokenId}/revoke-delegation")]
        public async Task<IActionResult> RevokeDelegation(string networkTokenId, [FromBody] RevokeDelegationRequest request)
        {
            var actor = User.Identity?.Name ?? "unknown";
            var actorRole = User.Claims.FirstOrDefault(c => c.Type == "role")?.Value ?? "unknown";
            var ipAddress = HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown";
            var correlationId = HttpContext.Request.Headers["X-Correlation-Id"].ToString();
            if (string.IsNullOrEmpty(correlationId)) correlationId = Guid.NewGuid().ToString();

            var token = await _networkToken.RevokeDelegationAsync(networkTokenId, request.DelegateEntityId, actor, actorRole, ipAddress, correlationId);
            return Ok(new { success = true, networkTokenId = token.NetworkTokenId, delegationConfig = token.DelegationConfig });
        }
        /// <summary>
        /// Verify Cryptogram.
        /// </summary>
        /// <param name="networkTokenId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("nts/{networkTokenId}/verify-cryptogram")]
        public async Task<IActionResult> VerifyCryptogram(string networkTokenId, [FromBody] CryptogramVerificationRequest request)
        {
            var result = await _networkToken.VerifyCryptogramAsync(networkTokenId, request);
            return Ok(new { success = true, result.IsValid, result.VerificationStatus, result.EvidenceHash });
        }
        /// <summary>
        /// Search Network Tokens.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("nts/search")]
        public async Task<IActionResult> SearchNetworkTokens([FromBody] TokenSearchRequest request)
        {
            var (items, totalCount) = await _networkToken.SearchTokensAsync(request);
            return Ok(new { success = true, totalCount, page = request.Page, pageSize = request.PageSize, items });
        }
        /// <summary>
        /// Get Token Statistics.
        /// </summary>
        /// <param name="assetId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{assetId}/nts/statistics")]
        public async Task<IActionResult> GetTokenStatistics(string assetId)
        {
            var stats = await _networkToken.GetTokenStatisticsAsync(assetId);
            return Ok(new { success = true, assetId, statistics = stats });
        }
        /// <summary>
        /// Generate Nts Compliance Report.
        /// </summary>
        /// <param name="assetId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{assetId}/nts/compliance-report")]
        public async Task<IActionResult> GenerateNtsComplianceReport(string assetId)
        {
            var actor = User.Identity?.Name ?? "unknown";
            var actorRole = User.Claims.FirstOrDefault(c => c.Type == "role")?.Value ?? "unknown";

            var report = await _networkToken.GenerateComplianceReportAsync(assetId, actor, actorRole);
            return Ok(new { success = true, report });
        }
        /// <summary>
        /// Export Token Audit Trail.
        /// </summary>
        /// <param name="networkTokenId">The unique identifier.</param>
        /// <param name="from">The from parameter.</param>
        /// <param name="to">The to parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("nts/{networkTokenId}/audit-trail")]
        public async Task<IActionResult> ExportTokenAuditTrail(string networkTokenId, [FromQuery] DateTime? from, [FromQuery] DateTime? to)
        {
            var trail = await _networkToken.ExportTokenAuditTrailAsync(networkTokenId, from, to);
            return Ok(new { success = true, networkTokenId, count = trail.Count, trail });
        }
        /// <summary>
        /// Evaluate Token Risk.
        /// </summary>
        /// <param name="networkTokenId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("nts/{networkTokenId}/evaluate-risk")]
        public async Task<IActionResult> EvaluateTokenRisk(string networkTokenId)
        {
            var actor = User.Identity?.Name ?? "unknown";
            var actorRole = User.Claims.FirstOrDefault(c => c.Type == "role")?.Value ?? "unknown";
            var ipAddress = HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown";
            var correlationId = HttpContext.Request.Headers["X-Correlation-Id"].ToString();
            if (string.IsNullOrEmpty(correlationId)) correlationId = Guid.NewGuid().ToString();

            var token = await _networkToken.EvaluateTokenRiskAsync(networkTokenId, actor, actorRole, ipAddress, correlationId);
            return Ok(new { success = true, networkTokenId = token.NetworkTokenId, riskScore = token.RiskScore, riskTier = token.RiskTier });
        }
        /// <summary>
        /// Evaluate Token Health.
        /// </summary>
        /// <param name="networkTokenId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("nts/{networkTokenId}/evaluate-health")]
        public async Task<IActionResult> EvaluateTokenHealth(string networkTokenId)
        {
            var token = await _networkToken.EvaluateTokenHealthAsync(networkTokenId);
            return Ok(new { success = true, networkTokenId = token.NetworkTokenId, healthScore = token.HealthScore });
        }
        /// <summary>
        /// Update Geographic Restrictions.
        /// </summary>
        /// <param name="networkTokenId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPut("nts/{networkTokenId}/geographic-restrictions")]
        public async Task<IActionResult> UpdateGeographicRestrictions(string networkTokenId, [FromBody] UpdateGeographicRestrictionsRequest request)
        {
            var actor = User.Identity?.Name ?? "unknown";
            var actorRole = User.Claims.FirstOrDefault(c => c.Type == "role")?.Value ?? "unknown";
            var ipAddress = HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown";
            var correlationId = HttpContext.Request.Headers["X-Correlation-Id"].ToString();
            if (string.IsNullOrEmpty(correlationId)) correlationId = Guid.NewGuid().ToString();

            var token = await _networkToken.UpdateGeographicRestrictionsAsync(networkTokenId, request.GeographicRestrictions, actor, actorRole, ipAddress, correlationId);
            return Ok(new { success = true, networkTokenId = token.NetworkTokenId, geographicRestrictions = token.GeographicRestrictions });
        }
        /// <summary>
        /// Update Token Metadata.
        /// </summary>
        /// <param name="networkTokenId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPut("nts/{networkTokenId}/metadata")]
        public async Task<IActionResult> UpdateTokenMetadata(string networkTokenId, [FromBody] UpdateMetadataRequest request)
        {
            var actor = User.Identity?.Name ?? "unknown";
            var actorRole = User.Claims.FirstOrDefault(c => c.Type == "role")?.Value ?? "unknown";
            var ipAddress = HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown";
            var correlationId = HttpContext.Request.Headers["X-Correlation-Id"].ToString();
            if (string.IsNullOrEmpty(correlationId)) correlationId = Guid.NewGuid().ToString();

            var token = await _networkToken.UpdateMetadataAsync(networkTokenId, request.Metadata, actor, actorRole, ipAddress, correlationId);
            return Ok(new { success = true, networkTokenId = token.NetworkTokenId, metadata = token.Metadata });
        }
        /// <summary>
        /// Batch Provision Tokens.
        /// </summary>
        /// <param name="assetId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{assetId}/nts/batch-provision")]
        public async Task<IActionResult> BatchProvisionTokens(string assetId, [FromBody] BatchProvisionRequest request)
        {
            foreach (var req in request.Tokens)
            {
                req.AssetId = assetId;
                if (string.IsNullOrEmpty(req.Actor)) req.Actor = User.Identity?.Name ?? "unknown";
                if (string.IsNullOrEmpty(req.IpAddress)) req.IpAddress = HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown";
                if (string.IsNullOrEmpty(req.CorrelationId)) req.CorrelationId = Guid.NewGuid().ToString();
            }

            var result = await _networkToken.BatchProvisionAsync(request.Tokens);
            return Ok(new { success = true, result.Succeeded, result.Failed, result.Results });
        }
        /// <summary>
        /// Batch Suspend Tokens.
        /// </summary>
        /// <param name="assetId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{assetId}/nts/batch-suspend")]
        public async Task<IActionResult> BatchSuspendTokens(string assetId, [FromBody] BatchSuspendRequest request)
        {
            var actor = User.Identity?.Name ?? "unknown";
            var actorRole = User.Claims.FirstOrDefault(c => c.Type == "role")?.Value ?? "unknown";
            var ipAddress = HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown";
            var correlationId = HttpContext.Request.Headers["X-Correlation-Id"].ToString();
            if (string.IsNullOrEmpty(correlationId)) correlationId = Guid.NewGuid().ToString();

            var result = await _networkToken.BatchSuspendAsync(request.TokenIds, request.Reason, actor, actorRole, ipAddress, correlationId);
            return Ok(new { success = true, result.Succeeded, result.Failed, result.Results });
        }
        /// <summary>
        /// Get Token Lineage.
        /// </summary>
        /// <param name="networkTokenId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("nts/{networkTokenId}/lineage")]
        public async Task<IActionResult> GetTokenLineage(string networkTokenId)
        {
            var lineage = await _networkToken.GetTokenLineageAsync(networkTokenId);
            return Ok(new { success = true, networkTokenId, count = lineage.Count, lineage });
        }
        /// <summary>
        /// Get Token Lifecycle Events.
        /// </summary>
        /// <param name="networkTokenId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("nts/{networkTokenId}/lifecycle-events")]
        public async Task<IActionResult> GetTokenLifecycleEvents(string networkTokenId)
        {
            var events = await _networkToken.GetLifecycleEventsAsync(networkTokenId);
            return Ok(new { success = true, networkTokenId, count = events.Count, events });
        }
        /// <summary>
        /// Sovereign Bridge Token.
        /// </summary>
        /// <param name="networkTokenId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("nts/{networkTokenId}/sovereign-bridge")]
        public async Task<IActionResult> SovereignBridgeToken(string networkTokenId, [FromBody] SovereignBridgeRequest request)
        {
            var actor = User.Identity?.Name ?? "unknown";
            var actorRole = User.Claims.FirstOrDefault(c => c.Type == "role")?.Value ?? "unknown";
            var ipAddress = HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown";
            var correlationId = HttpContext.Request.Headers["X-Correlation-Id"].ToString();
            if (string.IsNullOrEmpty(correlationId)) correlationId = Guid.NewGuid().ToString();

            var token = await _networkToken.BridgeTokenAsync(networkTokenId, request.TargetSovereignEntityId, request.TargetJurisdiction, actor, actorRole, ipAddress, correlationId);
            return Ok(new { success = true, networkTokenId = token.NetworkTokenId, sovereignEntityId = token.SovereignEntityId, sovereignJurisdiction = token.SovereignJurisdiction });
        }
        /// <summary>
        /// Get Expiring Tokens.
        /// </summary>
        /// <param name="assetId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{assetId}/nts/expiring")]
        public async Task<IActionResult> GetExpiringTokens(string assetId, [FromQuery] int withinDays = 30)
        {
            var tokens = await _networkToken.GetExpiringTokensAsync(assetId, withinDays);
            return Ok(new { success = true, assetId, withinDays, count = tokens.Count, tokens });
        }
        /// <summary>
        /// Auto Suspend Expired Tokens.
        /// </summary>
        /// <param name="assetId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{assetId}/nts/auto-expire")]
        public async Task<IActionResult> AutoSuspendExpiredTokens(string assetId)
        {
            var actor = User.Identity?.Name ?? "unknown";
            var actorRole = User.Claims.FirstOrDefault(c => c.Type == "role")?.Value ?? "unknown";
            var ipAddress = HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown";
            var correlationId = HttpContext.Request.Headers["X-Correlation-Id"].ToString();
            if (string.IsNullOrEmpty(correlationId)) correlationId = Guid.NewGuid().ToString();

            var count = await _networkToken.AutoSuspendExpiredTokensAsync(assetId, actor, actorRole, ipAddress, correlationId);
            return Ok(new { success = true, assetId, expiredCount = count });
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
            return KoreNet.API.Helpers.LiveHealthResponses.Health(this);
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
        public IActionResult Metrics() => Ok(new { service = "AssetLifecycle", version = "7.7.7", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0, timestamp = DateTime.UtcNow.ToString("O") });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "AssetLifecycle-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("AssetLifecycle", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "AssetLifecycle",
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
                service = "AssetLifecycle",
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

    }

    public class ReviewRequest
    {
        public bool Approved { get; set; }
        public string Notes { get; set; } = string.Empty;
    }

    public class SignContractRequest
    {
        public string SignatureHash { get; set; } = string.Empty;
    }

    public class StateTransitionRequest
    {
        public string TargetState { get; set; } = string.Empty;
        public string ActorRole { get; set; } = string.Empty;
    }

    public class RevokeRequest
    {
        public string Reason { get; set; } = string.Empty;
    }

    public class GenerateReportRequest
    {
        public string ReportType { get; set; } = string.Empty;
        public DateTime PeriodStart { get; set; }
        public DateTime PeriodEnd { get; set; }
    }

    public class CreateSubscriptionRequest
    {
        public string ReportType { get; set; } = string.Empty;
        public string SubscriptionType { get; set; } = string.Empty;
        public string Schedule { get; set; } = string.Empty;
        public string WebhookUrl { get; set; } = string.Empty;
    }

    public class CryptogramRequest
    {
        public string TransactionId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;

    }
}

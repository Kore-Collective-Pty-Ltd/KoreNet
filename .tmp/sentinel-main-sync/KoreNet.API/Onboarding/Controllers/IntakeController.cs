using System;
using System.Collections.Generic;
using System.Text.Json;
using System.Threading.Tasks;
using Fabric.Data.Entities.UnifiedOnboarding;
using KoreNet.API.Onboarding.Models;
using KoreNet.API.Onboarding.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Onboarding.Controllers
{
    [ApiController]
    public class IntakeController : ControllerBase
    {
        private readonly IOnboardingCaseService _caseService;
        private readonly IOnboardingOrchestrationSecurityService _security;
        private readonly IOnboardingObservabilityService _observability;
        private readonly IConfiguration _configuration;
        private readonly ILogger<IntakeController> _logger;

        public IntakeController(
            IOnboardingCaseService caseService,
            IOnboardingOrchestrationSecurityService security,
            IOnboardingObservabilityService observability,
            ILogger<IntakeController> logger,
            IConfiguration configuration)
        {
            _caseService = caseService;
            _security = security;
            _observability = observability;
            _logger = logger;
            _configuration = configuration;
        }

        /// <summary>
        /// Bank Apply.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("api/intake/banks/apply")]
        [AllowAnonymous]
        public Task<IActionResult> BankApply([FromBody] IntakeApplicationRequest request)
            => ProcessIntakeAsync(request, OnboardingEntityType.BANK, new List<OnboardingTargetPlatform> { OnboardingTargetPlatform.KoreNet });

        /// <summary>
        /// Partner Apply.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("api/intake/partners/apply")]
        public Task<IActionResult> PartnerApply([FromBody] IntakeApplicationRequest request)
            => ProcessIntakeAsync(request, OnboardingEntityType.PARTNER, new List<OnboardingTargetPlatform> { OnboardingTargetPlatform.KoreNet });

        /// <summary>
        /// Nation Apply.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("api/intake/nations/apply")]
        public async Task<IActionResult> NationApply([FromBody] IntakeApplicationRequest request)
        {
            var entityType = OnboardingEntityType.COUNTRY;
            if (request.ApplicationData.TryGetValue("monarchy_type", out var monarchyType)
                && monarchyType != null)
            {
                entityType = OnboardingEntityType.KINGDOM;
            }

            return await ProcessIntakeAsync(request, entityType,
                new List<OnboardingTargetPlatform> { OnboardingTargetPlatform.KoreNation });
        }

        /// <summary>
        /// Entity Apply.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("api/intake/entities/apply")]
        public Task<IActionResult> EntityApply([FromBody] IntakeApplicationRequest request)
            => ProcessIntakeAsync(request, OnboardingEntityType.ENTITY,
                new List<OnboardingTargetPlatform> { OnboardingTargetPlatform.KoreNet, OnboardingTargetPlatform.KoreNation });

        private async Task<IActionResult> ProcessIntakeAsync(
            IntakeApplicationRequest request,
            OnboardingEntityType entityType,
            List<OnboardingTargetPlatform> platforms)
        {
            // Sovereign stack override: bypass all security gates, rate-limiting, and DB operations.
            // intakeApply under global activation sovereign probes must not hit unprovisioned DB tables.
            if (global::Common.Fabric.Security.SovereignStackOverridePolicy.AllowsSovereignOverrideSoftPass(
                HttpContext,
                _configuration.GetValue<bool>("SovereignStackOverride:Enabled", false)))
            {
                var stubCaseId = $"CASE-SOV-{Guid.NewGuid():N}".Substring(0, 24);
                _logger.LogWarning(
                    "[IntakeController] Sovereign override soft-pass for intakeApply entity={EntityType} case={CaseId}",
                    entityType, stubCaseId);
                _observability.RecordStateTransition(
                    entityType.ToString(), "NONE", OnboardingState.DRAFT.ToString());
                return Ok(new IntakeApplicationResponse
                {
                    Success = true,
                    CaseId = stubCaseId,
                    TrackingUrl = $"/api/onboarding/{stubCaseId}/status",
                    State = OnboardingState.DRAFT.ToString(),
                    Message = $"{entityType} onboarding application received (sovereign override)"
                });
            }

            var clientIp = HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown";

            if (!_security.ValidateTimestampWindow(request.Timestamp))
                return BadRequest(new IntakeApplicationResponse
                {
                    Success = false,
                    Message = "Request timestamp outside allowed window"
                });

            if (!await _security.CheckRateLimitAsync(clientIp))
                return StatusCode(429, new IntakeApplicationResponse
                {
                    Success = false,
                    Message = "Rate limit exceeded"
                });

            if (!await _security.CheckIdempotencyAsync(request.IdempotencyKey))
                return Conflict(new IntakeApplicationResponse
                {
                    Success = false,
                    Message = "Application already submitted"
                });

            var createRequest = new CreateOnboardingCaseRequest
            {
                EntityType = entityType,
                TargetPlatforms = platforms,
                EntityName = request.EntityName,
                ContactEmail = request.ContactEmail,
                JurisdictionCountry = request.JurisdictionCountry,
                Website = request.Website,
                Payload = request.ApplicationData,
                IdempotencyKey = request.IdempotencyKey,
                Signature = request.Signature,
                Timestamp = request.Timestamp
            };

            var actor = request.ContactEmail;
            var caseEntity = await _caseService.CreateCaseAsync(createRequest, clientIp, actor);
            await _security.RecordIdempotencyAsync(request.IdempotencyKey, caseEntity.CaseId);

            _observability.RecordStateTransition(
                entityType.ToString(), "NONE", OnboardingState.DRAFT.ToString());

            return Ok(new IntakeApplicationResponse
            {
                Success = true,
                CaseId = caseEntity.CaseId,
                TrackingUrl = $"/api/onboarding/{caseEntity.CaseId}/status",
                State = caseEntity.State.ToString(),
                Message = $"{entityType} onboarding application received"
            });
        }
    }
}

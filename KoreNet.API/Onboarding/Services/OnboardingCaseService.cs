using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities.UnifiedOnboarding;
using KoreNet.API.Onboarding.Models;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;

namespace KoreNet.API.Onboarding.Services
{
    public interface IOnboardingCaseService
    {
        Task<OnboardingCaseEntity> CreateCaseAsync(CreateOnboardingCaseRequest request, string sourceIp, string actor);
        Task<OnboardingCaseEntity?> GetCaseAsync(string caseId);
        Task<OnboardingCaseEntity> TransitionStateAsync(string caseId, OnboardingState newState, string reason, string actor, string signature = "");
        Task<OnboardingApprovalEntity> RecordApprovalAsync(string caseId, ApproveCaseRequest request, string actor);
        Task<List<OnboardingStateEventEntity>> GetStateHistoryAsync(string caseId);
        Task<List<OnboardingTaskEntity>> GetTasksAsync(string caseId);
        Task<List<OnboardingApprovalEntity>> GetApprovalsAsync(string caseId);
        Task<List<OnboardingArtifactEntity>> GetArtifactsAsync(string caseId);
    }

    public sealed class OnboardingCaseService : IOnboardingCaseService
    {
        private readonly FabricDbContext _db;
        private readonly IOnboardingStateMachine _stateMachine;
        private readonly IOnboardingOrchestrationSecurityService _security;
        private readonly IKoreIdService _koreIdService;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<OnboardingCaseService> _logger;

        public OnboardingCaseService(
            FabricDbContext db,
            IOnboardingStateMachine stateMachine,
            IOnboardingOrchestrationSecurityService security,
            IKoreIdService koreIdService,
            IAuditTrail auditTrail,
            ILogger<OnboardingCaseService> logger)
        {
            _db = db;
            _stateMachine = stateMachine;
            _security = security;
            _koreIdService = koreIdService;
            _auditTrail = auditTrail;
            _logger = logger;
        }

        public async Task<OnboardingCaseEntity> CreateCaseAsync(CreateOnboardingCaseRequest request, string sourceIp, string actor)
        {
            var caseId = _koreIdService.GenerateEntityKoreId();
            var payloadJson = JsonSerializer.Serialize(request.Payload);

            var caseEntity = new OnboardingCaseEntity
            {
                CaseId = caseId,
                EntityType = request.EntityType,
                TargetPlatforms = JsonSerializer.Serialize(request.TargetPlatforms),
                State = OnboardingState.DRAFT,
                RiskScore = 0,
                RiskTier = OnboardingRiskTier.LOW,
                SubmittedPayloadRef = _security.ComputeAuditHash(payloadJson),
                EntityName = request.EntityName,
                EntityClass = request.EntityClass,
                JurisdictionCountry = request.JurisdictionCountry,
                RegistrationNumber = request.RegistrationNumber,
                DomainName = request.DomainName,
                Website = request.Website,
                ContactEmail = request.ContactEmail,
                PayloadJson = payloadJson,
                Owner = actor,
                IdempotencyKey = request.IdempotencyKey,
                PayloadSignature = request.Signature,
                SourceIp = sourceIp,
                AuditHash = _security.ComputeAuditHash($"{caseId}:{request.EntityName}:{DateTime.UtcNow:O}"),
                CreatedAt = DateTime.UtcNow,
                UpdatedAt = DateTime.UtcNow
            };

            _db.OnboardingCases.Add(caseEntity);

            _db.OnboardingStateEvents.Add(new OnboardingStateEventEntity
            {
                CaseId = caseId,
                FromState = OnboardingState.DRAFT,
                ToState = OnboardingState.DRAFT,
                Reason = "Case created",
                Actor = actor,
                AuditHash = _security.ComputeAuditHash($"{caseId}:created:{DateTime.UtcNow:O}"),
                IpAddress = sourceIp,
                TransitionedAt = DateTime.UtcNow
            });

            await _db.SaveChangesAsync();

            await _auditTrail.LogAsync("onboarding_case_created", new
            {
                caseId,
                entityType = request.EntityType.ToString(),
                entityName = request.EntityName,
                actor,
                sourceIp
            });

            _logger.LogInformation("Onboarding case created: {CaseId} for {EntityName} (type={EntityType})",
                caseId, request.EntityName, request.EntityType);

            return caseEntity;
        }

        public async Task<OnboardingCaseEntity?> GetCaseAsync(string caseId)
        {
            return await _db.OnboardingCases.FirstOrDefaultAsync(c => c.CaseId == caseId);
        }

        public async Task<OnboardingCaseEntity> TransitionStateAsync(
            string caseId, OnboardingState newState, string reason, string actor, string signature = "")
        {
            var caseEntity = await _db.OnboardingCases.FirstOrDefaultAsync(c => c.CaseId == caseId);
            if (caseEntity == null)
                throw new InvalidOperationException($"Case {caseId} not found");

            if (!_stateMachine.CanTransition(caseEntity.State, newState))
                throw new InvalidOperationException(
                    $"Cannot transition from {caseEntity.State} to {newState} for case {caseId}");

            var previousState = caseEntity.State;
            caseEntity.State = newState;
            caseEntity.UpdatedAt = DateTime.UtcNow;

            switch (newState)
            {
                case OnboardingState.SUBMITTED:
                    caseEntity.SubmittedAt = DateTime.UtcNow;
                    break;
                case OnboardingState.APPROVED:
                    caseEntity.ApprovedAt = DateTime.UtcNow;
                    break;
                case OnboardingState.PROVISIONING:
                    caseEntity.ProvisionedAt = DateTime.UtcNow;
                    break;
                case OnboardingState.ACTIVATED:
                    caseEntity.ActivatedAt = DateTime.UtcNow;
                    break;
                case OnboardingState.ROLLED_BACK:
                    caseEntity.RolledBackAt = DateTime.UtcNow;
                    break;
            }

            _db.OnboardingStateEvents.Add(new OnboardingStateEventEntity
            {
                CaseId = caseId,
                FromState = previousState,
                ToState = newState,
                Reason = reason,
                Actor = actor,
                ActorSignature = signature,
                AuditHash = _security.ComputeAuditHash(
                    $"{caseId}:{previousState}:{newState}:{DateTime.UtcNow:O}"),
                TransitionedAt = DateTime.UtcNow
            });

            await _db.SaveChangesAsync();

            await _auditTrail.LogAsync("onboarding_state_transition", new
            {
                caseId,
                fromState = previousState.ToString(),
                toState = newState.ToString(),
                reason,
                actor
            });

            _logger.LogInformation("Case {CaseId} transitioned: {From} -> {To} by {Actor}",
                caseId, previousState, newState, actor);

            return caseEntity;
        }

        public async Task<OnboardingApprovalEntity> RecordApprovalAsync(
            string caseId, ApproveCaseRequest request, string actor)
        {
            var approval = new OnboardingApprovalEntity
            {
                CaseId = caseId,
                ApprovalType = "standard",
                Approver = actor,
                Decision = request.Decision,
                Reason = request.Reason,
                Conditions = JsonSerializer.Serialize(request.Conditions),
                Signature = request.Signature,
                AuditHash = _security.ComputeAuditHash(
                    $"{caseId}:approval:{actor}:{request.Decision}:{DateTime.UtcNow:O}"),
                DecidedAt = DateTime.UtcNow
            };

            _db.OnboardingApprovals.Add(approval);
            await _db.SaveChangesAsync();

            await _auditTrail.LogAsync("onboarding_approval_recorded", new
            {
                caseId,
                approver = actor,
                decision = request.Decision,
                reason = request.Reason
            });

            return approval;
        }

        public async Task<List<OnboardingStateEventEntity>> GetStateHistoryAsync(string caseId)
        {
            return await _db.OnboardingStateEvents
                .Where(e => e.CaseId == caseId)
                .OrderBy(e => e.TransitionedAt)
                .ToListAsync();
        }

        public async Task<List<OnboardingTaskEntity>> GetTasksAsync(string caseId)
        {
            return await _db.OnboardingTasks
                .Where(t => t.CaseId == caseId)
                .OrderBy(t => t.StepOrder)
                .ToListAsync();
        }

        public async Task<List<OnboardingApprovalEntity>> GetApprovalsAsync(string caseId)
        {
            return await _db.OnboardingApprovals
                .Where(a => a.CaseId == caseId)
                .OrderBy(a => a.DecidedAt)
                .ToListAsync();
        }

        public async Task<List<OnboardingArtifactEntity>> GetArtifactsAsync(string caseId)
        {
            return await _db.OnboardingArtifacts
                .Where(a => a.CaseId == caseId)
                .OrderBy(a => a.CreatedAt)
                .ToListAsync();
        }
    }
}

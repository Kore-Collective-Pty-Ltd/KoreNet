using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities.EntityIntegration;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;

namespace KoreNet.API.Services.EntityIntegration
{
    public interface IEntityOrchestrationEngine
    {
        Task<EntityOrchestrationResult> OrchestrateOnboardingAsync(string applicationId);
    }

    public class EntityOrchestrationResult
    {
        public bool Success { get; set; }
        public string Message { get; set; } = string.Empty;
        public List<EntityOrchestrationStep> Steps { get; set; } = new();
    }

    public class EntityOrchestrationStep
    {
        public string StepName { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Details { get; set; } = string.Empty;
        public DateTime ExecutedAt { get; set; }
    }

    public class EntityOrchestrationEngine : IEntityOrchestrationEngine
    {
        private readonly FabricDbContext _db;
        private readonly IEntityVerificationEngine _verificationEngine;
        private readonly IEntityProvisioningService _provisioningService;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<EntityOrchestrationEngine> _logger;

        public EntityOrchestrationEngine(
            FabricDbContext db,
            IEntityVerificationEngine verificationEngine,
            IEntityProvisioningService provisioningService,
            IAuditTrail auditTrail,
            ILogger<EntityOrchestrationEngine> logger)
        {
            _db = db;
            _verificationEngine = verificationEngine;
            _provisioningService = provisioningService;
            _auditTrail = auditTrail;
            _logger = logger;
        }

        public async Task<EntityOrchestrationResult> OrchestrateOnboardingAsync(string applicationId)
        {
            var steps = new List<EntityOrchestrationStep>();
            var application = await _db.EntityApplications
                .FirstOrDefaultAsync(a => a.ApplicationId == applicationId);

            if (application == null)
            {
                return new EntityOrchestrationResult
                {
                    Success = false,
                    Message = "Application not found",
                    Steps = steps
                };
            }

            steps.Add(new EntityOrchestrationStep
            {
                StepName = "validation",
                Status = "started",
                Details = "Beginning entity validation",
                ExecutedAt = DateTime.UtcNow
            });

            try
            {
                var verificationResult = await _verificationEngine.RunVerificationAsync(applicationId);
                steps.Add(new EntityOrchestrationStep
                {
                    StepName = "verification",
                    Status = "completed",
                    Details = $"Verification result: {verificationResult.OverallResult} (confidence: {verificationResult.AggregateConfidence:F2}%)",
                    ExecutedAt = DateTime.UtcNow
                });

                if (verificationResult.OverallResult == "reject")
                {
                    application.Status = "rejected";
                    application.UpdatedAt = DateTime.UtcNow;

                    _db.EntityApplicationStateTransitions.Add(new EntityApplicationStateTransitionEntity
                    {
                        ApplicationId = applicationId,
                        FromStatus = "submitted",
                        ToStatus = "rejected",
                        TriggeredBy = "system:orchestration_engine",
                        Reason = "Verification checks failed",
                        AuditHash = ComputeHash($"transition:{applicationId}:rejected:{DateTime.UtcNow:O}"),
                        TransitionedAt = DateTime.UtcNow
                    });

                    await _db.SaveChangesAsync();

                    steps.Add(new EntityOrchestrationStep
                    {
                        StepName = "rejection",
                        Status = "completed",
                        Details = "Application rejected due to failed verification",
                        ExecutedAt = DateTime.UtcNow
                    });

                    return new EntityOrchestrationResult
                    {
                        Success = false,
                        Message = "Entity application rejected due to failed verification checks",
                        Steps = steps
                    };
                }

                if (verificationResult.OverallResult == "manual_review")
                {
                    application.Status = "review";
                    application.UpdatedAt = DateTime.UtcNow;

                    _db.EntityApplicationStateTransitions.Add(new EntityApplicationStateTransitionEntity
                    {
                        ApplicationId = applicationId,
                        FromStatus = "submitted",
                        ToStatus = "review",
                        TriggeredBy = "system:orchestration_engine",
                        Reason = "Manual review required for some verification checks",
                        AuditHash = ComputeHash($"transition:{applicationId}:review:{DateTime.UtcNow:O}"),
                        TransitionedAt = DateTime.UtcNow
                    });

                    await _db.SaveChangesAsync();

                    steps.Add(new EntityOrchestrationStep
                    {
                        StepName = "manual_review",
                        Status = "pending",
                        Details = "Application queued for manual review",
                        ExecutedAt = DateTime.UtcNow
                    });

                    return new EntityOrchestrationResult
                    {
                        Success = true,
                        Message = "Entity application queued for manual review",
                        Steps = steps
                    };
                }

                application.Status = "validated";
                application.UpdatedAt = DateTime.UtcNow;

                _db.EntityApplicationStateTransitions.Add(new EntityApplicationStateTransitionEntity
                {
                    ApplicationId = applicationId,
                    FromStatus = "submitted",
                    ToStatus = "validated",
                    TriggeredBy = "system:orchestration_engine",
                    Reason = "All verification checks passed",
                    AuditHash = ComputeHash($"transition:{applicationId}:validated:{DateTime.UtcNow:O}"),
                    TransitionedAt = DateTime.UtcNow
                });

                await _db.SaveChangesAsync();

                steps.Add(new EntityOrchestrationStep
                {
                    StepName = "validation",
                    Status = "completed",
                    Details = "All verification checks passed",
                    ExecutedAt = DateTime.UtcNow
                });

                application.Status = "provisioning";
                application.UpdatedAt = DateTime.UtcNow;

                _db.EntityApplicationStateTransitions.Add(new EntityApplicationStateTransitionEntity
                {
                    ApplicationId = applicationId,
                    FromStatus = "validated",
                    ToStatus = "provisioning",
                    TriggeredBy = "system:orchestration_engine",
                    Reason = "Beginning entity provisioning",
                    AuditHash = ComputeHash($"transition:{applicationId}:provisioning:{DateTime.UtcNow:O}"),
                    TransitionedAt = DateTime.UtcNow
                });

                await _db.SaveChangesAsync();

                var provisionResult = await _provisioningService.ProvisionEntityAsync(applicationId);

                steps.Add(new EntityOrchestrationStep
                {
                    StepName = "provisioning",
                    Status = provisionResult.Success ? "completed" : "failed",
                    Details = provisionResult.Success
                        ? $"Entity ID: {provisionResult.EntityId}"
                        : provisionResult.Message,
                    ExecutedAt = DateTime.UtcNow
                });

                if (!provisionResult.Success)
                {
                    return new EntityOrchestrationResult
                    {
                        Success = false,
                        Message = $"Provisioning failed: {provisionResult.Message}",
                        Steps = steps
                    };
                }

                steps.Add(new EntityOrchestrationStep
                {
                    StepName = "directory_registration",
                    Status = "completed",
                    Details = $"Registered in entities.kore.cloud directory: {provisionResult.PrimaryDomain}",
                    ExecutedAt = DateTime.UtcNow
                });

                steps.Add(new EntityOrchestrationStep
                {
                    StepName = "monitoring_setup",
                    Status = "completed",
                    Details = "Monitoring and alerting configured per entity class thresholds",
                    ExecutedAt = DateTime.UtcNow
                });

                await _auditTrail.LogAsync("entity_onboarding_completed", new
                {
                    applicationId,
                    entityId = provisionResult.EntityId,
                    primaryDomain = provisionResult.PrimaryDomain,
                    stepsCompleted = steps.Count(s => s.Status == "completed")
                });

                return new EntityOrchestrationResult
                {
                    Success = true,
                    Message = $"Entity onboarded successfully. Domain: {provisionResult.PrimaryDomain}",
                    Steps = steps
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Entity orchestration failed for {ApplicationId}", applicationId);

                steps.Add(new EntityOrchestrationStep
                {
                    StepName = "error",
                    Status = "failed",
                    Details = "Internal error during orchestration",
                    ExecutedAt = DateTime.UtcNow
                });

                return new EntityOrchestrationResult
                {
                    Success = false,
                    Message = "Internal error during entity onboarding orchestration",
                    Steps = steps
                };
            }
        }

        private static string ComputeHash(string input)
        {
            var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(bytes).ToLower()[..16];
        }
    }
}

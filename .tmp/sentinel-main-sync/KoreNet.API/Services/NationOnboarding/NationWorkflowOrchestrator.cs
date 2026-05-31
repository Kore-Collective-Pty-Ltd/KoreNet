using System;
using System.Collections.Generic;
using System.Text.Json;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities.NationOnboarding;
using KoreNet.API.Models.NationOnboarding;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services.NationOnboarding
{
    public class NationWorkflowOrchestrator : INationWorkflowOrchestrator
    {
        private readonly FabricDbContext _db;
        private readonly INationVerificationEngine _verificationEngine;
        private readonly INationProvisioningOrchestrator _provisioningOrchestrator;
        private readonly INationOnboardingTelemetryService _telemetry;
        private readonly ILogger<NationWorkflowOrchestrator> _logger;

        public NationWorkflowOrchestrator(
            FabricDbContext db,
            INationVerificationEngine verificationEngine,
            INationProvisioningOrchestrator provisioningOrchestrator,
            INationOnboardingTelemetryService telemetry,
            ILogger<NationWorkflowOrchestrator> logger)
        {
            _db = db;
            _verificationEngine = verificationEngine;
            _provisioningOrchestrator = provisioningOrchestrator;
            _telemetry = telemetry;
            _logger = logger;
        }

        public async Task<NationWorkflowStatusResponse> GetWorkflowStatusAsync(string applicationId, string entityType)
        {
            var steps = new List<WorkflowStepStatus>
            {
                new() { StepName = "intake", Status = "completed" },
                new() { StepName = "validate", Status = "pending" },
                new() { StepName = "approve", Status = "pending" },
                new() { StepName = "provision", Status = "pending" },
                new() { StepName = "activate", Status = "pending" }
            };

            string currentState;
            if (entityType == "country")
            {
                var app = await _db.CountryApplications.FirstOrDefaultAsync(a => a.ApplicationId == applicationId);
                currentState = app?.State ?? "unknown";
            }
            else
            {
                var app = await _db.KingdomApplications.FirstOrDefaultAsync(a => a.ApplicationId == applicationId);
                currentState = app?.State ?? "unknown";
            }

            var stateToStep = new Dictionary<string, int>
            {
                [NationApplicationStates.Draft] = 0,
                [NationApplicationStates.Submitted] = 1,
                [NationApplicationStates.UnderReview] = 2,
                [NationApplicationStates.Validated] = 3,
                [NationApplicationStates.Provisioning] = 4,
                [NationApplicationStates.Activated] = 5
            };

            if (stateToStep.TryGetValue(currentState, out var stepIndex))
            {
                for (var i = 0; i < Math.Min(stepIndex, steps.Count); i++)
                {
                    steps[i].Status = "completed";
                    steps[i].CompletedAt = DateTime.UtcNow;
                }
                if (stepIndex < steps.Count)
                {
                    steps[stepIndex].Status = "in_progress";
                    steps[stepIndex].StartedAt = DateTime.UtcNow;
                }
            }

            return new NationWorkflowStatusResponse
            {
                TenantId = applicationId,
                EntityType = entityType,
                Steps = steps,
                CurrentStep = currentState,
                OverallStatus = currentState == NationApplicationStates.Rejected ? "rejected" : "in_progress"
            };
        }

        public async Task<bool> ExecuteIntakeWorkflowAsync(string applicationId, string entityType)
        {
            _logger.LogInformation("Executing intake workflow for {EntityType} application {ApplicationId}", entityType, applicationId);

            if (entityType == "country")
            {
                var app = await _db.CountryApplications.FirstOrDefaultAsync(a => a.ApplicationId == applicationId);
                if (app != null)
                {
                    app.State = NationApplicationStates.Submitted;
                    app.UpdatedAt = DateTime.UtcNow;
                }
            }
            else
            {
                var app = await _db.KingdomApplications.FirstOrDefaultAsync(a => a.ApplicationId == applicationId);
                if (app != null)
                {
                    app.State = NationApplicationStates.Submitted;
                    app.UpdatedAt = DateTime.UtcNow;
                }
            }

            await _db.SaveChangesAsync();
            _telemetry.RecordStateTransition(applicationId, "none", NationApplicationStates.Submitted);
            return true;
        }

        public async Task<bool> ExecuteValidationWorkflowAsync(string applicationId, string entityType)
        {
            NationVerificationResult result;
            if (entityType == "country")
            {
                result = await _verificationEngine.VerifyCountryApplicationAsync(applicationId);
                var app = await _db.CountryApplications.FirstOrDefaultAsync(a => a.ApplicationId == applicationId);
                if (app != null)
                {
                    app.RiskScore = result.RiskScore;
                    app.ValidationStatus = result.OverallResult;
                    app.UpdatedAt = DateTime.UtcNow;
                }
            }
            else
            {
                result = await _verificationEngine.VerifyKingdomApplicationAsync(applicationId);
                var app = await _db.KingdomApplications.FirstOrDefaultAsync(a => a.ApplicationId == applicationId);
                if (app != null)
                {
                    app.RiskScore = result.RiskScore;
                    app.ValidationStatus = result.OverallResult;
                    app.UpdatedAt = DateTime.UtcNow;
                }
            }

            await _db.SaveChangesAsync();
            _telemetry.RecordValidationResult(applicationId, result.OverallResult, result.RiskScore);
            return result.OverallResult != "reject";
        }

        public async Task<bool> ExecuteApprovalWorkflowAsync(string applicationId, string entityType)
        {
            if (entityType == "country")
            {
                var app = await _db.CountryApplications.FirstOrDefaultAsync(a => a.ApplicationId == applicationId);
                if (app == null || app.State != NationApplicationStates.UnderReview) return false;

                app.State = NationApplicationStates.Validated;
                app.ValidatedAt = DateTime.UtcNow;
                app.UpdatedAt = DateTime.UtcNow;

                _db.CountryApplicationStateTransitions.Add(new CountryApplicationStateTransitionEntity
                {
                    ApplicationId = applicationId,
                    FromState = NationApplicationStates.UnderReview,
                    ToState = NationApplicationStates.Validated,
                    TriggeredBy = "workflow_engine",
                    Reason = "Approval workflow completed"
                });
            }
            else
            {
                var app = await _db.KingdomApplications.FirstOrDefaultAsync(a => a.ApplicationId == applicationId);
                if (app == null || app.State != NationApplicationStates.UnderReview) return false;

                if (app.DualControlRequired && (app.GovApprovalStatus != "approved" || app.RoyalApprovalStatus != "approved"))
                {
                    _logger.LogWarning("Kingdom approval requires dual control - gov: {Gov}, royal: {Royal}",
                        app.GovApprovalStatus, app.RoyalApprovalStatus);
                    return false;
                }

                app.State = NationApplicationStates.Validated;
                app.ValidatedAt = DateTime.UtcNow;
                app.UpdatedAt = DateTime.UtcNow;

                _db.KingdomApplicationStateTransitions.Add(new KingdomApplicationStateTransitionEntity
                {
                    ApplicationId = applicationId,
                    FromState = NationApplicationStates.UnderReview,
                    ToState = NationApplicationStates.Validated,
                    TriggeredBy = "workflow_engine",
                    ApprovalChain = app.DualControlRequired ? "government+royal" : "government",
                    Reason = "Dual-control approval workflow completed"
                });
            }

            await _db.SaveChangesAsync();
            _telemetry.RecordStateTransition(applicationId, NationApplicationStates.UnderReview, NationApplicationStates.Validated);
            return true;
        }

        public async Task<bool> ExecuteProvisioningWorkflowAsync(string applicationId, string entityType)
        {
            if (entityType == "country")
                await _provisioningOrchestrator.ProvisionCountryTenantAsync(applicationId);
            else
                await _provisioningOrchestrator.ProvisionKingdomTenantAsync(applicationId);

            return true;
        }

        public async Task<bool> ExecuteActivationWorkflowAsync(string applicationId, string entityType)
        {
            var tenant = await _db.NationTenants.FirstOrDefaultAsync(t => t.ApplicationId == applicationId);
            if (tenant == null) return false;

            tenant.Status = "active";
            tenant.ActivatedAt = DateTime.UtcNow;
            tenant.UpdatedAt = DateTime.UtcNow;

            if (entityType == "country")
            {
                var app = await _db.CountryApplications.FirstOrDefaultAsync(a => a.ApplicationId == applicationId);
                if (app != null)
                {
                    app.State = NationApplicationStates.Activated;
                    app.ActivatedAt = DateTime.UtcNow;
                    app.UpdatedAt = DateTime.UtcNow;
                }
            }
            else
            {
                var app = await _db.KingdomApplications.FirstOrDefaultAsync(a => a.ApplicationId == applicationId);
                if (app != null)
                {
                    app.State = NationApplicationStates.Activated;
                    app.ActivatedAt = DateTime.UtcNow;
                    app.UpdatedAt = DateTime.UtcNow;
                }
            }

            await _db.SaveChangesAsync();
            _telemetry.RecordStateTransition(applicationId, NationApplicationStates.Provisioning, NationApplicationStates.Activated);
            _telemetry.RecordProvisioningEvent(tenant.TenantId, "tenant_activated");
            return true;
        }

        public async Task<bool> ExecuteModuleLifecycleAsync(string tenantId, string moduleName, string action)
        {
            _db.NationSovereignAuditLog.Add(new NationSovereignAuditLogEntity
            {
                TenantId = tenantId,
                Action = $"module_lifecycle_{action}",
                Actor = "workflow_engine",
                Resource = moduleName,
                Detail = JsonSerializer.Serialize(new { action, moduleName }),
                OccurredAt = DateTime.UtcNow,
                RetentionExpiresAt = DateTime.UtcNow.AddYears(7)
            });

            await _db.SaveChangesAsync();
            _logger.LogInformation("Module lifecycle: {Action} for {ModuleName} on tenant {TenantId}", action, moduleName, tenantId);
            return true;
        }

        public async Task<bool> ExecuteCredentialLifecycleAsync(string credentialId, string action)
        {
            var credential = await _db.NationTenantCredentials.FirstOrDefaultAsync(c => c.CredentialId == credentialId);
            if (credential == null) return false;

            _db.NationSovereignAuditLog.Add(new NationSovereignAuditLogEntity
            {
                TenantId = credential.TenantId,
                Action = $"credential_lifecycle_{action}",
                Actor = "workflow_engine",
                Resource = credentialId,
                Detail = JsonSerializer.Serialize(new { action, credentialType = credential.CredentialType }),
                OccurredAt = DateTime.UtcNow,
                RetentionExpiresAt = DateTime.UtcNow.AddYears(7)
            });

            await _db.SaveChangesAsync();
            _logger.LogInformation("Credential lifecycle: {Action} for {CredentialId}", action, credentialId);
            return true;
        }

        public async Task<bool> ExecuteIncidentEscalationAsync(string tenantId, string incidentId)
        {
            _db.NationSovereignAuditLog.Add(new NationSovereignAuditLogEntity
            {
                TenantId = tenantId,
                Action = "incident_escalation",
                Actor = "escalation_engine",
                Resource = incidentId,
                RiskLevel = "high",
                OccurredAt = DateTime.UtcNow,
                RetentionExpiresAt = DateTime.UtcNow.AddYears(7)
            });

            await _db.SaveChangesAsync();
            _telemetry.RecordSecurityEvent(tenantId, "incident_escalation", "high");
            _logger.LogWarning("Incident escalation for tenant {TenantId}: {IncidentId}", tenantId, incidentId);
            return true;
        }
    }
}

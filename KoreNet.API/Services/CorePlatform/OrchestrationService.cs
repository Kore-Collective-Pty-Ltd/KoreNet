using System;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Fabric.Data.Data;
using Fabric.Data.Entities.CorePlatform;

namespace KoreNet.API.Services.CorePlatform
{
    public interface IOrchestrationService
    {
        Task<OrchestrationEventEntity> StartWorkflowAsync(string tenantId, string workflowType, string stepName, string input);
        Task<OrchestrationEventEntity> CompleteStepAsync(string eventId, string output);
        Task<OrchestrationEventEntity> FailStepAsync(string eventId, string errorMessage);
        Task<OrchestrationEventEntity[]> GetWorkflowEventsAsync(string workflowId);
        Task<OrchestrationEventEntity[]> GetActiveWorkflowsAsync(string tenantId);
        Task<object> GetOrchestrationDashboardAsync(string tenantId);
    }

    public class OrchestrationService : IOrchestrationService
    {
        private readonly FabricDbContext _db;
        private readonly ILogger<OrchestrationService> _logger;

        public OrchestrationService(FabricDbContext db, ILogger<OrchestrationService> logger)
        {
            _db = db;
            _logger = logger;
        }

        public async Task<OrchestrationEventEntity> StartWorkflowAsync(string tenantId, string workflowType, string stepName, string input)
        {
            var workflowId = $"WF-{Guid.NewGuid():N}"[..32];
            var evt = new OrchestrationEventEntity
            {
                EventId = $"ORC-{Guid.NewGuid():N}"[..32],
                TenantId = tenantId,
                WorkflowType = workflowType,
                WorkflowId = workflowId,
                StepName = stepName,
                Status = "running",
                Input = input,
                AuditHash = ComputeHash(tenantId, workflowId)
            };
            _db.Set<OrchestrationEventEntity>().Add(evt);
            await _db.SaveChangesAsync();
            _logger.LogInformation("Workflow started: {WorkflowId} type={WorkflowType} step={StepName}", workflowId, workflowType, stepName);
            return evt;
        }

        public async Task<OrchestrationEventEntity> CompleteStepAsync(string eventId, string output)
        {
            var evt = await _db.Set<OrchestrationEventEntity>().FindAsync(eventId)
                ?? throw new InvalidOperationException($"Event {eventId} not found");
            evt.Status = "completed";
            evt.Output = output;
            evt.CompletedAt = DateTime.UtcNow;
            await _db.SaveChangesAsync();
            _logger.LogInformation("Workflow step completed: {EventId}", eventId);
            return evt;
        }

        public async Task<OrchestrationEventEntity> FailStepAsync(string eventId, string errorMessage)
        {
            var evt = await _db.Set<OrchestrationEventEntity>().FindAsync(eventId)
                ?? throw new InvalidOperationException($"Event {eventId} not found");
            evt.Status = "failed";
            evt.ErrorMessage = errorMessage;
            evt.CompletedAt = DateTime.UtcNow;
            evt.RetryCount++;
            await _db.SaveChangesAsync();
            _logger.LogError("Workflow step failed: {EventId} error={Error}", eventId, errorMessage);
            return evt;
        }

        public async Task<OrchestrationEventEntity[]> GetWorkflowEventsAsync(string workflowId)
        {
            return await _db.Set<OrchestrationEventEntity>().Where(e => e.WorkflowId == workflowId).OrderBy(e => e.StartedAt).ToArrayAsync();
        }

        public async Task<OrchestrationEventEntity[]> GetActiveWorkflowsAsync(string tenantId)
        {
            return await _db.Set<OrchestrationEventEntity>().Where(e => e.TenantId == tenantId && e.Status == "running").OrderByDescending(e => e.StartedAt).ToArrayAsync();
        }

        public async Task<object> GetOrchestrationDashboardAsync(string tenantId)
        {
            var total = await _db.Set<OrchestrationEventEntity>().CountAsync(e => e.TenantId == tenantId);
            var active = await _db.Set<OrchestrationEventEntity>().CountAsync(e => e.TenantId == tenantId && e.Status == "running");
            var completed = await _db.Set<OrchestrationEventEntity>().CountAsync(e => e.TenantId == tenantId && e.Status == "completed");
            var failed = await _db.Set<OrchestrationEventEntity>().CountAsync(e => e.TenantId == tenantId && e.Status == "failed");
            var byType = await _db.Set<OrchestrationEventEntity>().Where(e => e.TenantId == tenantId).GroupBy(e => e.WorkflowType).Select(g => new { type = g.Key, count = g.Count() }).ToArrayAsync();
            return new { totalEvents = total, activeWorkflows = active, completedWorkflows = completed, failedWorkflows = failed, workflowsByType = byType };
        }

        private static string ComputeHash(string tenantId, string workflowId)
        {
            using var sha = System.Security.Cryptography.SHA256.Create();
            var input = $"{tenantId}:{workflowId}:{DateTime.UtcNow:O}";
            var hash = sha.ComputeHash(System.Text.Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(hash)[..32];
        }
    }
}

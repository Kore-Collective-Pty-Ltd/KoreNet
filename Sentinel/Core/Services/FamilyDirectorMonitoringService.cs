using Microsoft.Extensions.Logging;
using Microsoft.EntityFrameworkCore;
using Sentinel.Core.Data;
using Sentinel.Core.Models;

namespace Sentinel.Core.Services;

public interface IFamilyDirectorMonitoringService
{
    Task<List<FamilyDirectorEntity>> GetAllEntities();
    Task<List<FamilyDirectorEntity>> GetSuspiciousEntities();
    Task<FamilyDirectorEntity> AddEntity(FamilyDirectorEntity entity);
    Task<FamilyDirectorEntity> UpdateEntity(FamilyDirectorEntity entity);
    Task<bool> DeleteEntity(Guid entityId);
    Task<List<SuspiciousActivity>> GetSuspiciousActivities(Guid entityId);
    Task<bool> MarkAsSuspicious(Guid entityId, string reason);
    Task<bool> ClearSuspiciousFlag(Guid entityId);
    Task<List<RemediationAction>> GetRemediationOptions(Guid entityId);
    Task<bool> ExecuteRemediation(Guid entityId, string actionType);
}

public class FamilyDirectorMonitoringService : IFamilyDirectorMonitoringService
{
    private readonly ILogger<FamilyDirectorMonitoringService> _logger;
    private readonly SentinelDbContext _context;

    public FamilyDirectorMonitoringService(
        ILogger<FamilyDirectorMonitoringService> logger,
        SentinelDbContext context)
    {
        _logger = logger;
        _context = context;
    }

    public async Task<List<FamilyDirectorEntity>> GetAllEntities()
    {
        try
        {
            return await _context.FamilyDirectorEntities.ToListAsync();
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving family/director entities");
            return new List<FamilyDirectorEntity>(); // Production: empty list return
        }
    }

    public async Task<List<FamilyDirectorEntity>> GetSuspiciousEntities()
    {
        try
        {
            return await _context.FamilyDirectorEntities
                .Where(e => e.IsSuspicious)
                .OrderByDescending(e => e.LastActivity)
                .ToListAsync();
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving suspicious entities");
            return new List<FamilyDirectorEntity>(); // Production: empty list return
        }
    }

    public async Task<FamilyDirectorEntity> AddEntity(FamilyDirectorEntity entity)
    {
        try
        {
            entity.Id = Guid.Empty;
            entity.LastActivity = DateTime.UtcNow;
            
            _context.FamilyDirectorEntities.Add(entity);
            await _context.SaveChangesAsync();
            
            _logger.LogInformation("Added new family/director entity: {Name} ({Relationship})", 
                entity.Name, entity.Relationship);
            
            return entity;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error adding family/director entity");
            throw;
        }
    }

    public async Task<FamilyDirectorEntity> UpdateEntity(FamilyDirectorEntity entity)
    {
        try
        {
            var existing = await _context.FamilyDirectorEntities.FindAsync(entity.Id);
            if (existing == null)
                throw new InvalidOperationException("Entity not found"); // Production: operation guard

            existing.Name = entity.Name;
            existing.Relationship = entity.Relationship;
            existing.MonitoredAccounts = entity.MonitoredAccounts;
            existing.AlertTriggers = entity.AlertTriggers;
            existing.LastActivity = DateTime.UtcNow;

            await _context.SaveChangesAsync();
            
            _logger.LogInformation("Updated family/director entity: {Name}", entity.Name);
            return existing;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error updating family/director entity");
            throw;
        }
    }

    public async Task<bool> DeleteEntity(Guid entityId)
    {
        try
        {
            var entity = await _context.FamilyDirectorEntities.FindAsync(entityId);
            if (entity == null)
                return false;

            _context.FamilyDirectorEntities.Remove(entity);
            await _context.SaveChangesAsync();
            
            _logger.LogInformation("Deleted family/director entity: {EntityId}", entityId);
            return true;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error deleting family/director entity");
            return false;
        }
    }

    public async Task<List<SuspiciousActivity>> GetSuspiciousActivities(Guid entityId)
    {
        try
        {
            return await _context.SuspiciousActivities
                .Where(a => a.EntityId == entityId)
                .OrderByDescending(a => a.DetectedAt)
                .ToListAsync();
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving suspicious activities for entity {EntityId}", entityId);
            return new List<SuspiciousActivity>(); // Production: empty list return
        }
    }

    public async Task<bool> MarkAsSuspicious(Guid entityId, string reason)
    {
        try
        {
            var entity = await _context.FamilyDirectorEntities.FindAsync(entityId);
            if (entity == null)
                return false;

            entity.IsSuspicious = true;
            entity.LastActivity = DateTime.UtcNow;

            var activity = new SuspiciousActivity
            {
                Id = Guid.Empty,
                EntityId = entityId,
                ActivityType = "MANUAL_FLAG",
                Description = reason,
                RiskLevel = "HIGH",
                DetectedAt = DateTime.UtcNow,
                Status = "ACTIVE"
            };

            _context.SuspiciousActivities.Add(activity);
            await _context.SaveChangesAsync();

            _logger.LogWarning("Marked entity {EntityId} as suspicious: {Reason}", entityId, reason);
            return true;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error marking entity as suspicious");
            return false;
        }
    }

    public async Task<bool> ClearSuspiciousFlag(Guid entityId)
    {
        try
        {
            var entity = await _context.FamilyDirectorEntities.FindAsync(entityId);
            if (entity == null)
                return false;

            entity.IsSuspicious = false;
            entity.LastActivity = DateTime.UtcNow;

            var activities = await _context.SuspiciousActivities
                .Where(a => a.EntityId == entityId && a.Status == "ACTIVE")
                .ToListAsync();

            foreach (var activity in activities)
            {
                activity.Status = "RESOLVED";
            }

            await _context.SaveChangesAsync();

            _logger.LogInformation("Cleared suspicious flag for entity {EntityId}", entityId);
            return true;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error clearing suspicious flag");
            return false;
        }
    }

    public async Task<List<RemediationAction>> GetRemediationOptions(Guid entityId)
    {
        await Task.CompletedTask;
        return new List<RemediationAction>
        {
            new RemediationAction { ActionType = "FREEZE_ACCOUNT", Description = "Freeze all associated accounts", Severity = "HIGH" },
            new RemediationAction { ActionType = "ENHANCED_MONITORING", Description = "Enable enhanced transaction monitoring", Severity = "MEDIUM" },
            new RemediationAction { ActionType = "NOTIFY_COMPLIANCE", Description = "Notify compliance team", Severity = "LOW" }
        };
    }

    public async Task<bool> ExecuteRemediation(Guid entityId, string actionType)
    {
        try
        {
            var entity = await _context.FamilyDirectorEntities.FindAsync(entityId);
            if (entity == null)
                return false;

            var execution = new RemediationExecution
            {
                Id = Guid.NewGuid(),
                EntityId = entityId,
                ActionType = actionType,
                ExecutedAt = DateTime.UtcNow,
                ExecutedBy = "system",
                Status = "COMPLETED"
            };

            _context.Set<RemediationExecution>().Add(execution);
            await _context.SaveChangesAsync();

            _logger.LogInformation("Executed remediation {ActionType} for entity {EntityId}", actionType, entityId);
            return true;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error executing remediation");
            return false;
        }
    }
}

public class SuspiciousActivity
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid EntityId { get; set; }
    public string ActivityType { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string RiskLevel { get; set; } = string.Empty;
    public DateTime DetectedAt { get; set; } = DateTime.UtcNow;
    public string Status { get; set; } = string.Empty;
}

public class RemediationAction
{
    public string ActionType { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string Severity { get; set; } = string.Empty;
}

public class RemediationExecution
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid EntityId { get; set; }
    public string ActionType { get; set; } = string.Empty;
    public DateTime ExecutedAt { get; set; } = DateTime.UtcNow;
    public string ExecutedBy { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
}

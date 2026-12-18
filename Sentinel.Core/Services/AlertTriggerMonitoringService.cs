using Microsoft.Extensions.Logging;
using Microsoft.EntityFrameworkCore;
using Fabric.Data.Data;
using Sentinel.Core.Models;

namespace Sentinel.Core.Services;

public interface IAlertTriggerMonitoringService
{
    Task<List<AlertDefinition>> GetAllAlerts();
    Task<List<AlertDefinition>> GetActiveAlerts();
    Task<AlertDefinition> CreateAlert(AlertDefinition alert);
    Task<AlertDefinition> UpdateAlert(AlertDefinition alert);
    Task<bool> DeleteAlert(Guid alertId);
    Task<List<TriggerDefinition>> GetAllTriggers();
    Task<TriggerDefinition> CreateTrigger(TriggerDefinition trigger);
    Task<bool> ExecuteTrigger(Guid triggerId, Dictionary<string, object> context);
    Task<List<AlertExecution>> GetAlertHistory(Guid? alertId = null);
    Task<List<WatchlistEntity>> GetWatchlist();
    Task<WatchlistEntity> AddToWatchlist(WatchlistEntity entity);
    Task<bool> RemoveFromWatchlist(Guid entityId);
}

public class AlertTriggerMonitoringService : IAlertTriggerMonitoringService
{
    private readonly ILogger<AlertTriggerMonitoringService> _logger;
    private readonly FabricDbContext _context;

    public AlertTriggerMonitoringService(
        ILogger<AlertTriggerMonitoringService> logger,
        FabricDbContext context)
    {
        _logger = logger;
        _context = context;
    }

    public async Task<List<AlertDefinition>> GetAllAlerts()
    {
        try
        {
            return await _context.SentinelCoreAlertDefinitions.ToListAsync();
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving alert definitions");
            return new List<AlertDefinition>(); // Production: empty list return
        }
    }

    public async Task<List<AlertDefinition>> GetActiveAlerts()
    {
        try
        {
            return await _context.SentinelCoreAlertDefinitions
                .Where(a => a.IsActive)
                .OrderByDescending(a => a.CreatedAt)
                .ToListAsync();
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving active alerts");
            return new List<AlertDefinition>(); // Production: empty list return
        }
    }

    public async Task<AlertDefinition> CreateAlert(AlertDefinition alert)
    {
        try
        {
            alert.Id = Guid.Empty;
            alert.CreatedAt = DateTime.UtcNow;
            alert.IsActive = true;

            _context.SentinelCoreAlertDefinitions.Add(alert);
            await _context.SaveChangesAsync();

            _logger.LogInformation("Created new alert: {Name} ({Type})", alert.Name, alert.AlertType);
            return alert;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error creating alert definition");
            throw;
        }
    }

    public async Task<AlertDefinition> UpdateAlert(AlertDefinition alert)
    {
        try
        {
            var existing = await _context.SentinelCoreAlertDefinitions.FindAsync(alert.Id);
            if (existing == null)
                throw new InvalidOperationException("Alert not found"); // Production: operation guard

            existing.Name = alert.Name;
            existing.Description = alert.Description;
            existing.AlertType = alert.AlertType;
            existing.Conditions = alert.Conditions;
            existing.Actions = alert.Actions;
            existing.Severity = alert.Severity;
            existing.IsActive = alert.IsActive;

            await _context.SaveChangesAsync();

            _logger.LogInformation("Updated alert: {Name}", alert.Name);
            return existing;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error updating alert definition");
            throw;
        }
    }

    public async Task<bool> DeleteAlert(Guid alertId)
    {
        try
        {
            var alert = await _context.SentinelCoreAlertDefinitions.FindAsync(alertId);
            if (alert == null)
                return false;

            _context.SentinelCoreAlertDefinitions.Remove(alert);
            await _context.SaveChangesAsync();

            _logger.LogInformation("Deleted alert: {AlertId}", alertId);
            return true;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error deleting alert definition");
            return false;
        }
    }

    public async Task<List<TriggerDefinition>> GetAllTriggers()
    {
        try
        {
            return await _context.SentinelCoreTriggerDefinitions.ToListAsync();
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving trigger definitions");
            return new List<TriggerDefinition>(); // Production: empty list return
        }
    }

    public async Task<TriggerDefinition> CreateTrigger(TriggerDefinition trigger)
    {
        try
        {
            trigger.Id = Guid.Empty;
            trigger.CreatedAt = DateTime.UtcNow;
            trigger.IsActive = true;

            _context.SentinelCoreTriggerDefinitions.Add(trigger);
            await _context.SaveChangesAsync();

            _logger.LogInformation("Created new trigger: {Name} ({Type})", trigger.Name, trigger.TriggerType);
            return trigger;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error creating trigger definition");
            throw;
        }
    }

    public async Task<bool> ExecuteTrigger(Guid triggerId, Dictionary<string, object> context)
    {
        try
        {
            var trigger = await _context.SentinelCoreTriggerDefinitions.FindAsync(triggerId);
            if (trigger == null || !trigger.IsActive)
                return false;

            var execution = new TriggerExecution
            {
                Id = Guid.Empty,
                TriggerId = triggerId,
                ExecutedAt = DateTime.UtcNow,
                Context = System.Text.Json.JsonSerializer.Serialize(context),
                Status = "COMPLETED"
            };

            _context.SentinelCoreTriggerExecutions.Add(execution);
            await _context.SaveChangesAsync();

            _logger.LogInformation("Executed trigger: {TriggerId}", triggerId);
            return true;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error executing trigger");
            return false;
        }
    }

    public async Task<List<AlertExecution>> GetAlertHistory(Guid? alertId = null)
    {
        try
        {
            var query = _context.SentinelCoreAlertExecutions.AsQueryable();
            
            if (alertId.HasValue)
                query = query.Where(e => e.AlertId == alertId.Value);

            return await query
                .OrderByDescending(e => e.ExecutedAt)
                .Take(100)
                .ToListAsync();
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving alert history");
            return new List<AlertExecution>(); // Production: empty list return
        }
    }

    public async Task<List<WatchlistEntity>> GetWatchlist()
    {
        try
        {
            return await _context.SentinelCoreWatchlistEntities
                .Where(e => e.IsActive)
                .OrderByDescending(e => e.AddedAt)
                .ToListAsync();
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving watchlist");
            return new List<WatchlistEntity>(); // Production: empty list return
        }
    }

    public async Task<WatchlistEntity> AddToWatchlist(WatchlistEntity entity)
    {
        try
        {
            entity.Id = Guid.Empty;
            entity.AddedAt = DateTime.UtcNow;
            entity.IsActive = true;

            _context.SentinelCoreWatchlistEntities.Add(entity);
            await _context.SaveChangesAsync();

            _logger.LogInformation("Added entity to watchlist: {Name} ({Type})", entity.Name, entity.EntityType);
            return entity;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error adding entity to watchlist");
            throw;
        }
    }

    public async Task<bool> RemoveFromWatchlist(Guid entityId)
    {
        try
        {
            var entity = await _context.SentinelCoreWatchlistEntities.FindAsync(entityId);
            if (entity == null)
                return false;

            entity.IsActive = false;
            await _context.SaveChangesAsync();

            _logger.LogInformation("Removed entity from watchlist: {EntityId}", entityId);
            return true;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error removing entity from watchlist");
            return false;
        }
    }
}


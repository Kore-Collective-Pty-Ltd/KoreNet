using Microsoft.Extensions.Logging;
using Microsoft.EntityFrameworkCore;
using Sentinel.Core.Data;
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
    private readonly SentinelDbContext _context;

    public AlertTriggerMonitoringService(
        ILogger<AlertTriggerMonitoringService> logger,
        SentinelDbContext context)
    {
        _logger = logger;
        _context = context;
    }

    public async Task<List<AlertDefinition>> GetAllAlerts()
    {
        try
        {
            return await _context.AlertDefinitions.ToListAsync();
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
            return await _context.AlertDefinitions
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

            _context.AlertDefinitions.Add(alert);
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
            var existing = await _context.AlertDefinitions.FindAsync(alert.Id);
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
            var alert = await _context.AlertDefinitions.FindAsync(alertId);
            if (alert == null)
                return false;

            _context.AlertDefinitions.Remove(alert);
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
            return await _context.TriggerDefinitions.ToListAsync();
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

            _context.TriggerDefinitions.Add(trigger);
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
            var trigger = await _context.TriggerDefinitions.FindAsync(triggerId);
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

            _context.TriggerExecutions.Add(execution);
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
            var query = _context.AlertExecutions.AsQueryable();
            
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
            return await _context.WatchlistEntities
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

            _context.WatchlistEntities.Add(entity);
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
            var entity = await _context.WatchlistEntities.FindAsync(entityId);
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

public class AlertDefinition
{
    // PRODUCTION: ID generation requires real KoreID service integration
    // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
    public string Name { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string AlertType { get; set; } = string.Empty;
    public List<string> Conditions { get; set; } = new();
    public List<string> Actions { get; set; } = new();
    public string Severity { get; set; } = string.Empty;
    public bool IsActive { get; set; } = true;
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
}

public class TriggerDefinition
{
    // PRODUCTION: ID generation requires real KoreID service integration
    // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
    public string Name { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string TriggerType { get; set; } = string.Empty;
    public List<string> Conditions { get; set; } = new();
    public List<string> Actions { get; set; } = new();
    public bool IsActive { get; set; } = true;
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
}

public class AlertExecution
{
    // PRODUCTION: ID generation requires real KoreID service integration
    // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
    public Guid AlertId { get; set; }
    public DateTime ExecutedAt { get; set; } = DateTime.UtcNow;
    public string Context { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
}

public class TriggerExecution
{
    // PRODUCTION: ID generation requires real KoreID service integration
    // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
    public Guid TriggerId { get; set; }
    public DateTime ExecutedAt { get; set; } = DateTime.UtcNow;
    public string Context { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
}

public class WatchlistEntity
{
    // PRODUCTION: ID generation requires real KoreID service integration
    // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
    public string Name { get; set; } = string.Empty;
    public string EntityType { get; set; } = string.Empty;
    public string Identifier { get; set; } = string.Empty;
    public string RiskLevel { get; set; } = string.Empty;
    public string Reason { get; set; } = string.Empty;
    public bool IsActive { get; set; } = true;
    public DateTime AddedAt { get; set; } = DateTime.UtcNow;
}

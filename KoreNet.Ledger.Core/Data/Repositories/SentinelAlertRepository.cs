using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using KoreNet.Ledger.Core.Domain;
using KoreNet.Ledger.Core.Enums;
using KoreNet.Ledger.Core.Interfaces;

namespace KoreNet.Ledger.Core.Data.Repositories;

public class SentinelAlertRepository : ISentinelAlertRepository
{
    private readonly LedgerDbContext _context;
    private readonly ILogger<SentinelAlertRepository> _logger;

    public SentinelAlertRepository(LedgerDbContext context, ILogger<SentinelAlertRepository> logger)
    {
        _context = context;
        _logger = logger;
    }

    public async Task<SentinelAlert?> GetAlertAsync(Guid alertId)
    {
        return await _context.SentinelAlerts
            .FirstOrDefaultAsync(a => a.Id == alertId);
    }

    public async Task<SentinelAlert?> GetAlertByReferenceAsync(string alertReference)
    {
        return await _context.SentinelAlerts
            .FirstOrDefaultAsync(a => a.AlertReference == alertReference);
    }

    public async Task<List<SentinelAlert>> GetActiveAlertsAsync()
    {
        return await _context.SentinelAlerts
            .Where(a => a.Status != AlertStatus.RESOLVED && 
                       a.Status != AlertStatus.CLOSED && 
                       a.Status != AlertStatus.FALSE_POSITIVE &&
                       a.Status != AlertStatus.DISMISSED)
            .OrderByDescending(a => a.Severity)
            .ThenByDescending(a => a.CreatedAtUtc)
            .ToListAsync();
    }

    public async Task<List<SentinelAlert>> GetAlertsByTypeAsync(SentinelAlertType alertType)
    {
        return await _context.SentinelAlerts
            .Where(a => a.AlertType == alertType)
            .OrderByDescending(a => a.CreatedAtUtc)
            .ToListAsync();
    }

    public async Task<List<SentinelAlert>> GetAlertsBySeverityAsync(AlertSeverity severity)
    {
        return await _context.SentinelAlerts
            .Where(a => a.Severity == severity)
            .OrderByDescending(a => a.CreatedAtUtc)
            .ToListAsync();
    }

    public async Task<List<SentinelAlert>> GetUnacknowledgedAlertsAsync()
    {
        return await _context.SentinelAlerts
            .Where(a => a.Status == AlertStatus.NEW || a.Status == AlertStatus.OPEN)
            .OrderByDescending(a => a.Severity)
            .ThenBy(a => a.CreatedAtUtc)
            .ToListAsync();
    }

    public async Task<SentinelAlert> CreateAlertAsync(SentinelAlert alert)
    {
        _context.SentinelAlerts.Add(alert);
        await _context.SaveChangesAsync();
        
        _logger.LogWarning("Created Sentinel alert {AlertReference}: {AlertType} ({Severity})", 
            alert.AlertReference, alert.AlertType, alert.Severity);
        return alert;
    }

    public async Task<SentinelAlert> UpdateAlertAsync(SentinelAlert alert)
    {
        alert.UpdatedAtUtc = DateTime.UtcNow;
        _context.SentinelAlerts.Update(alert);
        await _context.SaveChangesAsync();
        
        _logger.LogDebug("Updated Sentinel alert {AlertReference}", alert.AlertReference);
        return alert;
    }

    public async Task AddEvidenceAsync(AlertEvidence evidence)
    {
        _context.AlertEvidence.Add(evidence);
        await _context.SaveChangesAsync();
        
        _logger.LogInformation("Added evidence {EvidenceType} to alert {AlertId}", 
            evidence.EvidenceType, evidence.AlertId);
    }

    public async Task<List<AlertEvidence>> GetEvidenceForAlertAsync(Guid alertId)
    {
        return await _context.AlertEvidence
            .Where(e => e.AlertId == alertId)
            .OrderBy(e => e.CollectedAtUtc)
            .ToListAsync();
    }

    public async Task AddSoarActionAsync(SoarAction action)
    {
        _context.SoarActions.Add(action);
        await _context.SaveChangesAsync();
        
        _logger.LogInformation("Added SOAR action {ActionType} for alert {AlertId}", 
            action.ActionType, action.AlertId);
    }

    public async Task<SoarAction> UpdateSoarActionAsync(SoarAction action)
    {
        _context.SoarActions.Update(action);
        await _context.SaveChangesAsync();
        
        _logger.LogDebug("Updated SOAR action {ActionId}", action.Id);
        return action;
    }

    public async Task<List<SoarAction>> GetActionsForAlertAsync(Guid alertId)
    {
        return await _context.SoarActions
            .Where(a => a.AlertId == alertId)
            .OrderBy(a => a.InitiatedAtUtc)
            .ToListAsync();
    }

    public async Task<SentinelDetectionRule?> GetDetectionRuleAsync(string ruleId)
    {
        return await _context.SentinelDetectionRules
            .FirstOrDefaultAsync(r => r.RuleId == ruleId);
    }

    public async Task<List<SentinelDetectionRule>> GetActiveDetectionRulesAsync()
    {
        return await _context.SentinelDetectionRules
            .Where(r => r.IsEnabled)
            .OrderBy(r => r.RuleId)
            .ToListAsync();
    }

    public async Task<SentinelDetectionRule> CreateDetectionRuleAsync(SentinelDetectionRule rule)
    {
        _context.SentinelDetectionRules.Add(rule);
        await _context.SaveChangesAsync();
        
        _logger.LogInformation("Created detection rule {RuleId}: {RuleName}", rule.RuleId, rule.RuleName);
        return rule;
    }

    public async Task<SentinelDetectionRule> UpdateDetectionRuleAsync(SentinelDetectionRule rule)
    {
        _context.SentinelDetectionRules.Update(rule);
        await _context.SaveChangesAsync();
        
        _logger.LogDebug("Updated detection rule {RuleId}", rule.RuleId);
        return rule;
    }
}

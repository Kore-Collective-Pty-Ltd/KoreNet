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

    public async Task<SentinelAlert?> GetAlertAsync(Guid alertId, CancellationToken cancellationToken = default)
    {
        return await _context.SentinelAlerts
            .Include(a => a.Evidence)
            .Include(a => a.SoarActions)
            .FirstOrDefaultAsync(a => a.Id == alertId, cancellationToken);
    }

    public async Task<SentinelAlert?> GetAlertByReferenceAsync(string alertReference, CancellationToken cancellationToken = default)
    {
        return await _context.SentinelAlerts
            .Include(a => a.Evidence)
            .Include(a => a.SoarActions)
            .FirstOrDefaultAsync(a => a.AlertReference == alertReference, cancellationToken);
    }

    public async Task<List<SentinelAlert>> GetAlertsForKoreIdAsync(string koreId, CancellationToken cancellationToken = default)
    {
        return await _context.SentinelAlerts
            .Where(a => a.RelatedKoreId == koreId || a.AffectedKoreIds.Contains(koreId))
            .Include(a => a.Evidence)
            .OrderByDescending(a => a.CreatedAtUtc)
            .ToListAsync(cancellationToken);
    }

    public async Task<List<SentinelAlert>> GetAlertsRequiringEscalationAsync(CancellationToken cancellationToken = default)
    {
        return await _context.SentinelAlerts
            .Where(a => a.Status == AlertStatus.NEW || 
                       a.Status == AlertStatus.OPEN || 
                       a.Status == AlertStatus.ACKNOWLEDGED)
            .Where(a => a.Severity >= AlertSeverity.HIGH)
            .OrderByDescending(a => a.Severity)
            .ThenBy(a => a.CreatedAtUtc)
            .ToListAsync(cancellationToken);
    }

    public async Task<List<SentinelAlert>> GetActiveAlertsAsync(CancellationToken cancellationToken = default)
    {
        return await _context.SentinelAlerts
            .Where(a => a.Status != AlertStatus.RESOLVED && 
                       a.Status != AlertStatus.CLOSED && 
                       a.Status != AlertStatus.FALSE_POSITIVE &&
                       a.Status != AlertStatus.DISMISSED)
            .OrderByDescending(a => a.Severity)
            .ThenByDescending(a => a.CreatedAtUtc)
            .ToListAsync(cancellationToken);
    }

    public async Task<PagedResult<SentinelAlert>> GetAlertsPagedAsync(AlertFilter filter, int page = 1, int pageSize = 50, CancellationToken cancellationToken = default)
    {
        var query = _context.SentinelAlerts.AsQueryable();

        if (filter.AlertType.HasValue)
            query = query.Where(a => a.AlertType == filter.AlertType.Value);
        if (filter.Severity.HasValue)
            query = query.Where(a => a.Severity == filter.Severity.Value);
        if (filter.Status.HasValue)
            query = query.Where(a => a.Status == filter.Status.Value);
        if (!string.IsNullOrEmpty(filter.AssignedTo))
            query = query.Where(a => a.AssignedTo == filter.AssignedTo);
        if (filter.FromDate.HasValue)
            query = query.Where(a => a.CreatedAtUtc >= filter.FromDate.Value);
        if (filter.ToDate.HasValue)
            query = query.Where(a => a.CreatedAtUtc <= filter.ToDate.Value);
        if (!string.IsNullOrEmpty(filter.KoreId))
            query = query.Where(a => a.RelatedKoreId == filter.KoreId);

        var totalCount = await query.CountAsync(cancellationToken);
        var items = await query
            .OrderByDescending(a => a.Severity)
            .ThenByDescending(a => a.CreatedAtUtc)
            .Skip((page - 1) * pageSize)
            .Take(pageSize)
            .ToListAsync(cancellationToken);

        return new PagedResult<SentinelAlert>(items, totalCount, page, pageSize);
    }

    public async Task<List<SentinelAlert>> GetAlertsByTypeAsync(SentinelAlertType alertType, CancellationToken cancellationToken = default)
    {
        return await _context.SentinelAlerts
            .Where(a => a.AlertType == alertType)
            .OrderByDescending(a => a.CreatedAtUtc)
            .ToListAsync(cancellationToken);
    }

    public async Task<List<SentinelAlert>> GetAlertsBySeverityAsync(AlertSeverity severity, CancellationToken cancellationToken = default)
    {
        return await _context.SentinelAlerts
            .Where(a => a.Severity == severity)
            .OrderByDescending(a => a.CreatedAtUtc)
            .ToListAsync(cancellationToken);
    }

    public async Task<List<SentinelAlert>> GetUnacknowledgedAlertsAsync(CancellationToken cancellationToken = default)
    {
        return await _context.SentinelAlerts
            .Where(a => a.Status == AlertStatus.NEW || a.Status == AlertStatus.OPEN)
            .OrderByDescending(a => a.Severity)
            .ThenBy(a => a.CreatedAtUtc)
            .ToListAsync(cancellationToken);
    }

    public async Task<List<SentinelAlert>> GetAlertsAssignedToAsync(string assignedTo, CancellationToken cancellationToken = default)
    {
        return await _context.SentinelAlerts
            .Where(a => a.AssignedTo == assignedTo)
            .Where(a => a.Status != AlertStatus.RESOLVED && a.Status != AlertStatus.CLOSED)
            .OrderByDescending(a => a.Severity)
            .ThenByDescending(a => a.CreatedAtUtc)
            .ToListAsync(cancellationToken);
    }

    public async Task<SentinelAlert> CreateAlertAsync(SentinelAlert alert, CancellationToken cancellationToken = default)
    {
        alert.CreatedAtUtc = DateTime.UtcNow;
        alert.UpdatedAtUtc = DateTime.UtcNow;
        _context.SentinelAlerts.Add(alert);
        await _context.SaveChangesAsync(cancellationToken);
        
        _logger.LogWarning("Created Sentinel alert {AlertReference}: {AlertType} ({Severity})", 
            alert.AlertReference, alert.AlertType, alert.Severity);
        return alert;
    }

    public async Task<SentinelAlert> UpdateAlertAsync(SentinelAlert alert, CancellationToken cancellationToken = default)
    {
        alert.UpdatedAtUtc = DateTime.UtcNow;
        _context.SentinelAlerts.Update(alert);
        await _context.SaveChangesAsync(cancellationToken);
        
        _logger.LogDebug("Updated Sentinel alert {AlertReference}", alert.AlertReference);
        return alert;
    }

    public async Task AcknowledgeAlertAsync(Guid alertId, string acknowledgedBy, CancellationToken cancellationToken = default)
    {
        var alert = await _context.SentinelAlerts.FindAsync(new object[] { alertId }, cancellationToken);
        if (alert == null)
            throw new InvalidOperationException($"Alert {alertId} not found");

        alert.Status = AlertStatus.ACKNOWLEDGED;
        alert.AcknowledgedAtUtc = DateTime.UtcNow;
        alert.AcknowledgedBy = acknowledgedBy;
        alert.UpdatedAtUtc = DateTime.UtcNow;
        
        await _context.SaveChangesAsync(cancellationToken);
        _logger.LogInformation("Alert {AlertReference} acknowledged by {AcknowledgedBy}", 
            alert.AlertReference, acknowledgedBy);
    }

    public async Task AssignAlertAsync(Guid alertId, string assignedTo, string assignedBy, CancellationToken cancellationToken = default)
    {
        var alert = await _context.SentinelAlerts.FindAsync(new object[] { alertId }, cancellationToken);
        if (alert == null)
            throw new InvalidOperationException($"Alert {alertId} not found");

        alert.AssignedTo = assignedTo;
        alert.AssignedAtUtc = DateTime.UtcNow;
        alert.AssignedBy = assignedBy;
        alert.Status = AlertStatus.INVESTIGATING;
        alert.UpdatedAtUtc = DateTime.UtcNow;
        
        await _context.SaveChangesAsync(cancellationToken);
        _logger.LogInformation("Alert {AlertReference} assigned to {AssignedTo} by {AssignedBy}", 
            alert.AlertReference, assignedTo, assignedBy);
    }

    public async Task EscalateAlertAsync(Guid alertId, int newTier, string escalatedBy, string reason, CancellationToken cancellationToken = default)
    {
        var alert = await _context.SentinelAlerts.FindAsync(new object[] { alertId }, cancellationToken);
        if (alert == null)
            throw new InvalidOperationException($"Alert {alertId} not found");

        alert.EscalationTier = newTier;
        alert.EscalatedAtUtc = DateTime.UtcNow;
        alert.EscalatedBy = escalatedBy;
        alert.EscalationReason = reason;
        alert.Status = AlertStatus.ESCALATED;
        alert.UpdatedAtUtc = DateTime.UtcNow;
        
        await _context.SaveChangesAsync(cancellationToken);
        _logger.LogWarning("Alert {AlertReference} escalated to tier {Tier} by {EscalatedBy}: {Reason}", 
            alert.AlertReference, newTier, escalatedBy, reason);
    }

    public async Task ResolveAlertAsync(Guid alertId, string resolvedBy, string resolution, CancellationToken cancellationToken = default)
    {
        var alert = await _context.SentinelAlerts.FindAsync(new object[] { alertId }, cancellationToken);
        if (alert == null)
            throw new InvalidOperationException($"Alert {alertId} not found");

        alert.Status = AlertStatus.RESOLVED;
        alert.ResolvedAtUtc = DateTime.UtcNow;
        alert.ResolvedBy = resolvedBy;
        alert.Resolution = resolution;
        alert.UpdatedAtUtc = DateTime.UtcNow;
        
        await _context.SaveChangesAsync(cancellationToken);
        _logger.LogInformation("Alert {AlertReference} resolved by {ResolvedBy}: {Resolution}", 
            alert.AlertReference, resolvedBy, resolution);
    }

    public async Task CloseAlertAsync(Guid alertId, string reason, string closedBy, CancellationToken cancellationToken = default)
    {
        var alert = await _context.SentinelAlerts.FindAsync(new object[] { alertId }, cancellationToken);
        if (alert == null)
            throw new InvalidOperationException($"Alert {alertId} not found");

        alert.Status = AlertStatus.CLOSED;
        alert.ClosedAtUtc = DateTime.UtcNow;
        alert.ClosedBy = closedBy;
        alert.CloseReason = reason;
        alert.UpdatedAtUtc = DateTime.UtcNow;
        
        await _context.SaveChangesAsync(cancellationToken);
        _logger.LogInformation("Alert {AlertReference} closed by {ClosedBy}: {Reason}", 
            alert.AlertReference, closedBy, reason);
    }

    public async Task MarkAsFalsePositiveAsync(Guid alertId, string reason, string markedBy, CancellationToken cancellationToken = default)
    {
        var alert = await _context.SentinelAlerts.FindAsync(new object[] { alertId }, cancellationToken);
        if (alert == null)
            throw new InvalidOperationException($"Alert {alertId} not found");

        alert.Status = AlertStatus.FALSE_POSITIVE;
        alert.IsFalsePositive = true;
        alert.FalsePositiveReason = reason;
        alert.FalsePositiveMarkedBy = markedBy;
        alert.FalsePositiveMarkedAtUtc = DateTime.UtcNow;
        alert.UpdatedAtUtc = DateTime.UtcNow;
        
        await _context.SaveChangesAsync(cancellationToken);
        _logger.LogInformation("Alert {AlertReference} marked as false positive by {MarkedBy}: {Reason}", 
            alert.AlertReference, markedBy, reason);
    }

    public async Task AddEvidenceAsync(AlertEvidence evidence, CancellationToken cancellationToken = default)
    {
        evidence.CollectedAtUtc = DateTime.UtcNow;
        _context.AlertEvidence.Add(evidence);
        await _context.SaveChangesAsync(cancellationToken);
        
        _logger.LogInformation("Added evidence {EvidenceType} to alert {AlertId}", 
            evidence.EvidenceType, evidence.AlertId);
    }

    public async Task<AlertEvidence?> GetEvidenceAsync(Guid evidenceId, CancellationToken cancellationToken = default)
    {
        return await _context.AlertEvidence
            .FirstOrDefaultAsync(e => e.Id == evidenceId, cancellationToken);
    }

    public async Task<List<AlertEvidence>> GetEvidenceForAlertAsync(Guid alertId, CancellationToken cancellationToken = default)
    {
        return await _context.AlertEvidence
            .Where(e => e.AlertId == alertId)
            .OrderBy(e => e.CollectedAtUtc)
            .ToListAsync(cancellationToken);
    }

    public async Task AddSoarActionAsync(SoarAction action, CancellationToken cancellationToken = default)
    {
        action.InitiatedAtUtc = DateTime.UtcNow;
        _context.SoarActions.Add(action);
        await _context.SaveChangesAsync(cancellationToken);
        
        _logger.LogInformation("Added SOAR action {ActionType} for alert {AlertId}", 
            action.ActionType, action.AlertId);
    }

    public async Task<SoarAction?> GetSoarActionAsync(Guid actionId, CancellationToken cancellationToken = default)
    {
        return await _context.SoarActions
            .FirstOrDefaultAsync(a => a.Id == actionId, cancellationToken);
    }

    public async Task<SoarAction> UpdateSoarActionAsync(SoarAction action, CancellationToken cancellationToken = default)
    {
        _context.SoarActions.Update(action);
        await _context.SaveChangesAsync(cancellationToken);
        
        _logger.LogDebug("Updated SOAR action {ActionId}", action.Id);
        return action;
    }

    public async Task<List<SoarAction>> GetActionsForAlertAsync(Guid alertId, CancellationToken cancellationToken = default)
    {
        return await _context.SoarActions
            .Where(a => a.AlertId == alertId)
            .OrderBy(a => a.InitiatedAtUtc)
            .ToListAsync(cancellationToken);
    }

    public async Task<List<SoarAction>> GetPendingSoarActionsAsync(CancellationToken cancellationToken = default)
    {
        return await _context.SoarActions
            .Where(a => a.Status == SoarActionStatus.PENDING || a.Status == SoarActionStatus.IN_PROGRESS)
            .OrderBy(a => a.InitiatedAtUtc)
            .ToListAsync(cancellationToken);
    }

    public async Task<List<SoarAction>> GetFailedSoarActionsAsync(CancellationToken cancellationToken = default)
    {
        return await _context.SoarActions
            .Where(a => a.Status == SoarActionStatus.FAILED)
            .OrderByDescending(a => a.InitiatedAtUtc)
            .ToListAsync(cancellationToken);
    }

    public async Task<SentinelDetectionRule?> GetDetectionRuleAsync(string ruleId, CancellationToken cancellationToken = default)
    {
        return await _context.SentinelDetectionRules
            .FirstOrDefaultAsync(r => r.RuleId == ruleId, cancellationToken);
    }

    public async Task<SentinelDetectionRule?> GetDetectionRuleByIdAsync(Guid id, CancellationToken cancellationToken = default)
    {
        return await _context.SentinelDetectionRules
            .FirstOrDefaultAsync(r => r.Id == id, cancellationToken);
    }

    public async Task<List<SentinelDetectionRule>> GetActiveDetectionRulesAsync(CancellationToken cancellationToken = default)
    {
        return await _context.SentinelDetectionRules
            .Where(r => r.IsEnabled)
            .OrderBy(r => r.RuleId)
            .ToListAsync(cancellationToken);
    }

    public async Task<List<SentinelDetectionRule>> GetAllDetectionRulesAsync(CancellationToken cancellationToken = default)
    {
        return await _context.SentinelDetectionRules
            .OrderBy(r => r.RuleId)
            .ToListAsync(cancellationToken);
    }

    public async Task<SentinelDetectionRule> CreateDetectionRuleAsync(SentinelDetectionRule rule, CancellationToken cancellationToken = default)
    {
        rule.CreatedAtUtc = DateTime.UtcNow;
        _context.SentinelDetectionRules.Add(rule);
        await _context.SaveChangesAsync(cancellationToken);
        
        _logger.LogInformation("Created detection rule {RuleId}: {RuleName}", rule.RuleId, rule.RuleName);
        return rule;
    }

    public async Task<SentinelDetectionRule> UpdateDetectionRuleAsync(SentinelDetectionRule rule, CancellationToken cancellationToken = default)
    {
        rule.ModifiedAtUtc = DateTime.UtcNow;
        _context.SentinelDetectionRules.Update(rule);
        await _context.SaveChangesAsync(cancellationToken);
        
        _logger.LogDebug("Updated detection rule {RuleId}", rule.RuleId);
        return rule;
    }

    public async Task EnableDetectionRuleAsync(string ruleId, string enabledBy, CancellationToken cancellationToken = default)
    {
        var rule = await _context.SentinelDetectionRules.FirstOrDefaultAsync(r => r.RuleId == ruleId, cancellationToken);
        if (rule == null)
            throw new InvalidOperationException($"Detection rule {ruleId} not found");

        rule.IsEnabled = true;
        rule.ModifiedAtUtc = DateTime.UtcNow;
        rule.ModifiedBy = enabledBy;
        
        await _context.SaveChangesAsync(cancellationToken);
        _logger.LogInformation("Detection rule {RuleId} enabled by {EnabledBy}", ruleId, enabledBy);
    }

    public async Task DisableDetectionRuleAsync(string ruleId, string reason, string disabledBy, CancellationToken cancellationToken = default)
    {
        var rule = await _context.SentinelDetectionRules.FirstOrDefaultAsync(r => r.RuleId == ruleId, cancellationToken);
        if (rule == null)
            throw new InvalidOperationException($"Detection rule {ruleId} not found");

        rule.IsEnabled = false;
        rule.DisabledReason = reason;
        rule.ModifiedAtUtc = DateTime.UtcNow;
        rule.ModifiedBy = disabledBy;
        
        await _context.SaveChangesAsync(cancellationToken);
        _logger.LogWarning("Detection rule {RuleId} disabled by {DisabledBy}: {Reason}", ruleId, disabledBy, reason);
    }

    public async Task<Dictionary<SentinelAlertType, int>> GetAlertCountsByTypeAsync(CancellationToken cancellationToken = default)
    {
        return await _context.SentinelAlerts
            .Where(a => a.Status != AlertStatus.RESOLVED && a.Status != AlertStatus.CLOSED)
            .GroupBy(a => a.AlertType)
            .Select(g => new { AlertType = g.Key, Count = g.Count() })
            .ToDictionaryAsync(x => x.AlertType, x => x.Count, cancellationToken);
    }

    public async Task<Dictionary<AlertSeverity, int>> GetAlertCountsBySeverityAsync(CancellationToken cancellationToken = default)
    {
        return await _context.SentinelAlerts
            .Where(a => a.Status != AlertStatus.RESOLVED && a.Status != AlertStatus.CLOSED)
            .GroupBy(a => a.Severity)
            .Select(g => new { Severity = g.Key, Count = g.Count() })
            .ToDictionaryAsync(x => x.Severity, x => x.Count, cancellationToken);
    }

    public async Task<int> GetOpenAlertCountAsync(CancellationToken cancellationToken = default)
    {
        return await _context.SentinelAlerts
            .CountAsync(a => a.Status != AlertStatus.RESOLVED && 
                           a.Status != AlertStatus.CLOSED && 
                           a.Status != AlertStatus.FALSE_POSITIVE &&
                           a.Status != AlertStatus.DISMISSED, cancellationToken);
    }
}

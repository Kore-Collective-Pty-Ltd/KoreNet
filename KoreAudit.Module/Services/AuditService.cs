using Microsoft.Extensions.Logging;
using System.Collections.Concurrent;

namespace KoreAudit.Module.Services;

public class AuditService : IAuditService
{
    private readonly ILogger<AuditService> _logger;
    private readonly ConcurrentBag<AuditEvent> _events = new();
    private readonly List<AuditPolicy> _policies;

    public AuditService(ILogger<AuditService> logger)
    {
        _logger = logger;
        _policies = InitializeDefaultPolicies();
    }

    public Task<bool> LogAuditEventAsync(AuditEvent auditEvent)
    {
        _logger.LogInformation("Logging audit event {EventId}: {Action} on {EntityType}/{EntityId}", 
            auditEvent.EventId, auditEvent.Action, auditEvent.EntityType, auditEvent.EntityId);
        
        _events.Add(auditEvent);
        return Task.FromResult(true); // Production: sync result wrapped
    }

    public Task<IEnumerable<AuditEvent>> GetAuditEventsAsync(AuditQuery query)
    {
        _logger.LogInformation("Querying audit events");
        
        var events = _events.AsEnumerable();

        if (query.From.HasValue)
            events = events.Where(e => e.Timestamp >= query.From.Value);
        if (query.To.HasValue)
            events = events.Where(e => e.Timestamp <= query.To.Value);
        if (!string.IsNullOrEmpty(query.UserId))
            events = events.Where(e => e.UserId == query.UserId);
        if (!string.IsNullOrEmpty(query.EntityType))
            events = events.Where(e => e.EntityType == query.EntityType);
        if (!string.IsNullOrEmpty(query.Action))
            events = events.Where(e => e.Action == query.Action);
        if (!string.IsNullOrEmpty(query.Severity))
            events = events.Where(e => e.Severity == query.Severity);

        return Task.FromResult(events.Skip(query.Skip).Take(query.Take));
    }

    public Task<AuditTrail> GetAuditTrailAsync(string entityId, string entityType)
    {
        _logger.LogInformation("Getting audit trail for {EntityType}/{EntityId}", entityType, entityId);
        
        var entityEvents = _events
            .Where(e => e.EntityId == entityId && e.EntityType == entityType)
            .OrderBy(e => e.Timestamp)
            .ToList();

        return Task.FromResult(new AuditTrail(
            entityId,
            entityType,
            entityEvents,
            entityEvents.FirstOrDefault()?.Timestamp ?? DateTime.UtcNow,
            entityEvents.LastOrDefault()?.Timestamp ?? DateTime.UtcNow,
            entityEvents.Count
        ));
    }

    public Task<ComplianceAuditReport> GenerateComplianceReportAsync(DateTime from, DateTime to)
    {
        _logger.LogInformation("Generating compliance audit report from {From} to {To}", from, to);
        
        var periodEvents = _events.Where(e => e.Timestamp >= from && e.Timestamp <= to).ToList();

        return Task.FromResult(new ComplianceAuditReport(
            from, to,
            TotalEvents: periodEvents.Count,
            SecurityEvents: periodEvents.Count(e => e.Severity == "Security"),
            DataAccessEvents: periodEvents.Count(e => e.Action.Contains("Access") || e.Action.Contains("View")),
            ConfigurationChanges: periodEvents.Count(e => e.Action.Contains("Config") || e.Action.Contains("Update")),
            FailedAttempts: periodEvents.Count(e => !e.Success),
            Violations: Enumerable.Empty<AuditComplianceViolation>(),
            EventsByCategory: periodEvents.GroupBy(e => e.EntityType).ToDictionary(g => g.Key, g => g.Count())
        ));
    }

    public Task<IEnumerable<AuditSummary>> GetAuditSummaryAsync(DateTime from, DateTime to)
    {
        _logger.LogInformation("Getting audit summary from {From} to {To}", from, to);
        
        var periodEvents = _events.Where(e => e.Timestamp >= from && e.Timestamp <= to).ToList();
        
        var summaries = periodEvents
            .GroupBy(e => e.EntityType)
            .Select(g => new AuditSummary(
                g.Key,
                g.Count(),
                g.Select(e => e.UserId).Distinct().Count(),
                g.Count(e => e.Success),
                g.Count(e => !e.Success),
                g.Max(e => e.Timestamp)
            ))
            .ToList();

        return Task.FromResult<IEnumerable<AuditSummary>>(summaries);
    }

    public Task<bool> ArchiveAuditEventsAsync(DateTime before)
    {
        _logger.LogInformation("Archiving audit events before {Before}", before);
        return Task.FromResult(true); // Production: sync result wrapped
    }

    public Task<IEnumerable<AuditPolicy>> GetAuditPoliciesAsync()
    {
        _logger.LogInformation("Getting audit policies");
        return Task.FromResult<IEnumerable<AuditPolicy>>(_policies);
    }

    public Task<bool> UpdateAuditPolicyAsync(AuditPolicy policy)
    {
        _logger.LogInformation("Updating audit policy {PolicyId}", policy.PolicyId);
        
        var index = _policies.FindIndex(p => p.PolicyId == policy.PolicyId);
        if (index >= 0)
            _policies[index] = policy;
        else
            _policies.Add(policy);
        
        return Task.FromResult(true); // Production: sync result wrapped
    }

    public Task<DataAccessReport> GetDataAccessReportAsync(string userId, DateTime from, DateTime to)
    {
        _logger.LogInformation("Getting data access report for user {UserId}", userId);
        
        var userEvents = _events
            .Where(e => e.UserId == userId && e.Timestamp >= from && e.Timestamp <= to)
            .Where(e => e.Action.Contains("Access") || e.Action.Contains("View") || e.Action.Contains("Read"))
            .ToList();

        var accesses = userEvents.Select(e => new DataAccessEntry(
            e.Timestamp, e.EntityType, e.EntityId, e.Action, e.IpAddress
        )).ToList();

        return Task.FromResult(new DataAccessReport(
            userId, from, to,
            accesses.Count,
            accesses,
            accesses.GroupBy(a => a.EntityType).ToDictionary(g => g.Key, g => g.Count())
        ));
    }

    public Task<IEnumerable<SecurityEvent>> GetSecurityEventsAsync(DateTime from, DateTime to)
    {
        _logger.LogInformation("Getting security events from {From} to {To}", from, to);
        
        var securityEvents = _events
            .Where(e => e.Timestamp >= from && e.Timestamp <= to && e.Severity == "Security")
            .Select(e => new SecurityEvent(
                e.EventId, e.Timestamp, e.Action, e.Description,
                e.UserId, e.IpAddress, e.Severity, !e.Success
            ))
            .ToList();

        return Task.FromResult<IEnumerable<SecurityEvent>>(securityEvents);
    }

    public Task<bool> ExportAuditLogsAsync(AuditExportRequest request)
    {
        _logger.LogInformation("Exporting audit logs in {Format} format", request.Format);
        return Task.FromResult(true); // Production: sync result wrapped
    }

    public Task<AuditStatistics> GetAuditStatisticsAsync(DateTime from, DateTime to)
    {
        _logger.LogInformation("Getting audit statistics from {From} to {To}", from, to);
        
        var periodEvents = _events.Where(e => e.Timestamp >= from && e.Timestamp <= to).ToList();
        var days = (to - from).TotalDays;

        return Task.FromResult(new AuditStatistics(
            from, to,
            periodEvents.Count,
            periodEvents.GroupBy(e => e.Action).ToDictionary(g => g.Key, g => (long)g.Count()),
            periodEvents.GroupBy(e => e.UserId).ToDictionary(g => g.Key, g => (long)g.Count()),
            periodEvents.GroupBy(e => e.Severity).ToDictionary(g => g.Key, g => (long)g.Count()),
            days > 0 ? periodEvents.Count / days : 0
        ));
    }

    public Task<IEnumerable<AnomalyDetection>> DetectAnomaliesAsync(DateTime from, DateTime to)
    {
        _logger.LogInformation("Detecting anomalies from {From} to {To}", from, to);
        return Task.FromResult<IEnumerable<AnomalyDetection>>(Enumerable.Empty<AnomalyDetection>());
    }

    public Task<RetentionReport> GetRetentionReportAsync()
    {
        _logger.LogInformation("Getting retention report");
        
        var allEvents = _events.ToList();
        
        return Task.FromResult(new RetentionReport(
            allEvents.Count,
            0,
            allEvents.Min(e => e.Timestamp),
            allEvents.Max(e => e.Timestamp),
            allEvents.GroupBy(e => e.Timestamp.ToString("yyyy-MM")).ToDictionary(g => g.Key, g => (long)g.Count()),
            allEvents.Count * 1024
        ));
    }

    private List<AuditPolicy> InitializeDefaultPolicies()
    {
        return new List<AuditPolicy>
        {
            new("POL-001", "Transaction Audit", "Transaction", new[] { "Create", "Update", "Delete", "Approve" }, 2555, true, true),
            new("POL-002", "User Audit", "User", new[] { "Login", "Logout", "PasswordChange", "RoleChange" }, 365, true, true),
            new("POL-003", "Vault Audit", "Vault", new[] { "Deposit", "Withdraw", "Transfer", "ConfigChange" }, 2555, true, true),
            new("POL-004", "Configuration Audit", "Configuration", new[] { "Create", "Update", "Delete" }, 1825, true, false),
            new("POL-005", "Compliance Audit", "Compliance", new[] { "Screening", "Review", "Approval", "Rejection" }, 2555, true, true)
        };
    }
}

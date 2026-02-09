using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using KoreReconcile.Data.Entities;
using System.Security.Cryptography;

namespace KoreReconcile.Data.Repositories
{
    /// <summary>
    /// Repository implementation for ReconcileLeg entities.
    /// </summary>
    public class ReconcileLegRepository : IReconcileLegRepository
    {
        private readonly ReconcileDbContext _context;
        private readonly ILogger<ReconcileLegRepository> _logger;

        public ReconcileLegRepository(ReconcileDbContext context, ILogger<ReconcileLegRepository> logger)
        {
            _context = context;
            _logger = logger;
        }

        public async Task<ReconcileLegEntity?> GetByIdAsync(long id, CancellationToken cancellationToken = default)
        {
            return await _context.Legs.AsNoTracking().FirstOrDefaultAsync(l => l.Id == id, cancellationToken);
        }

        public async Task<IEnumerable<ReconcileLegEntity>> GetByTransactionIdAsync(long transactionId, CancellationToken cancellationToken = default)
        {
            return await _context.Legs.AsNoTracking().Where(l => l.TransactionId == transactionId).ToListAsync(cancellationToken);
        }

        public async Task<ReconcileLegEntity?> GetByTransactionIdAndLegTypeAsync(long transactionId, string legType, CancellationToken cancellationToken = default)
        {
            return await _context.Legs.AsNoTracking().FirstOrDefaultAsync(l => l.TransactionId == transactionId && l.LegType == legType, cancellationToken);
        }

        public async Task<IEnumerable<ReconcileLegEntity>> GetByBankCodeAsync(string bankCode, CancellationToken cancellationToken = default)
        {
            return await _context.Legs.AsNoTracking().Where(l => l.BankCode == bankCode).ToListAsync(cancellationToken);
        }

        public async Task<IEnumerable<ReconcileLegEntity>> GetByStatusAsync(string status, CancellationToken cancellationToken = default)
        {
            return await _context.Legs.AsNoTracking().Where(l => l.Status == status).ToListAsync(cancellationToken);
        }

        public async Task<IEnumerable<ReconcileLegEntity>> GetPendingPollAsync(DateTime cutoffTime, int limit = 100, CancellationToken cancellationToken = default)
        {
            return await _context.Legs.AsNoTracking()
                .Where(l => l.LastPollAt == null || l.LastPollAt <= cutoffTime)
                .Where(l => l.Status != "CONFIRMED" && l.Status != "FAILED")
                .OrderBy(l => l.LastPollAt)
                .Take(limit)
                .ToListAsync(cancellationToken);
        }

        public async Task<ReconcileLegEntity> CreateAsync(ReconcileLegEntity entity, CancellationToken cancellationToken = default)
        {
            entity.CreatedAt = DateTime.UtcNow;
            entity.StatusEnteredAt = DateTime.UtcNow;
            _context.Legs.Add(entity);
            await _context.SaveChangesAsync(cancellationToken);
            _logger.LogInformation("Created reconcile leg {LegId} for transaction {TransactionId}", entity.Id, entity.TransactionId);
            return entity;
        }

        public async Task<ReconcileLegEntity> UpdateAsync(ReconcileLegEntity entity, CancellationToken cancellationToken = default)
        {
            entity.UpdatedAt = DateTime.UtcNow;
            _context.Legs.Update(entity);
            await _context.SaveChangesAsync(cancellationToken);
            return entity;
        }

        public async Task<bool> UpdateStatusAsync(long id, string newStatus, string? previousStatus, CancellationToken cancellationToken = default)
        {
            var entity = await _context.Legs.FindAsync(new object[] { id }, cancellationToken);
            if (entity == null) return false;
            entity.PreviousStatus = previousStatus ?? entity.Status;
            entity.Status = newStatus;
            entity.StatusEnteredAt = DateTime.UtcNow;
            entity.UpdatedAt = DateTime.UtcNow;
            await _context.SaveChangesAsync(cancellationToken);
            return true;
        }

        public async Task<bool> SetDebitConfirmedAsync(long id, DateTime confirmedAt, string? nostroRef, CancellationToken cancellationToken = default)
        {
            var entity = await _context.Legs.FindAsync(new object[] { id }, cancellationToken);
            if (entity == null) return false;
            entity.DebitConfirmed = true;
            entity.DebitConfirmedAt = confirmedAt;
            entity.NostroRef = nostroRef;
            entity.UpdatedAt = DateTime.UtcNow;
            await _context.SaveChangesAsync(cancellationToken);
            _logger.LogInformation("Debit confirmed for leg {LegId}", id);
            return true;
        }

        public async Task<bool> SetCreditConfirmedAsync(long id, DateTime confirmedAt, string? externalRef, CancellationToken cancellationToken = default)
        {
            var entity = await _context.Legs.FindAsync(new object[] { id }, cancellationToken);
            if (entity == null) return false;
            entity.CreditConfirmed = true;
            entity.CreditConfirmedAt = confirmedAt;
            entity.ExternalRef = externalRef;
            entity.UpdatedAt = DateTime.UtcNow;
            await _context.SaveChangesAsync(cancellationToken);
            _logger.LogInformation("Credit confirmed for leg {LegId}", id);
            return true;
        }

        public async Task<bool> SetInboundVisibleAsync(long id, DateTime visibleAt, CancellationToken cancellationToken = default)
        {
            var entity = await _context.Legs.FindAsync(new object[] { id }, cancellationToken);
            if (entity == null) return false;
            entity.InboundVisible = true;
            entity.InboundVisibleAt = visibleAt;
            entity.UpdatedAt = DateTime.UtcNow;
            await _context.SaveChangesAsync(cancellationToken);
            return true;
        }

        public async Task<bool> SetUetrMismatchAsync(long id, string observedUetr, bool isTruncated, CancellationToken cancellationToken = default)
        {
            var entity = await _context.Legs.FindAsync(new object[] { id }, cancellationToken);
            if (entity == null) return false;
            entity.ObservedUetr = observedUetr;
            entity.UetrMismatch = true;
            entity.UetrTruncated = isTruncated;
            entity.UpdatedAt = DateTime.UtcNow;
            await _context.SaveChangesAsync(cancellationToken);
            _logger.LogWarning("UETR mismatch detected for leg {LegId}: observed {ObservedUetr}, truncated: {IsTruncated}", id, observedUetr, isTruncated);
            return true;
        }

        public async Task<bool> SetGpiStatusAsync(long id, string gpiStatus, string? gpiUetr, DateTime lastUpdate, CancellationToken cancellationToken = default)
        {
            var entity = await _context.Legs.FindAsync(new object[] { id }, cancellationToken);
            if (entity == null) return false;
            entity.GpiStatus = gpiStatus;
            entity.GpiUetr = gpiUetr;
            entity.GpiLastUpdate = lastUpdate;
            entity.UpdatedAt = DateTime.UtcNow;
            await _context.SaveChangesAsync(cancellationToken);
            return true;
        }

        public async Task<bool> ExistsAsync(long id, CancellationToken cancellationToken = default)
        {
            return await _context.Legs.AnyAsync(l => l.Id == id, cancellationToken);
        }

        public async Task<int> CountByTransactionIdAsync(long transactionId, CancellationToken cancellationToken = default)
        {
            return await _context.Legs.CountAsync(l => l.TransactionId == transactionId, cancellationToken);
        }
    }

    /// <summary>
    /// Repository implementation for ReconcileEvidence entities.
    /// </summary>
    public class ReconcileEvidenceRepository : IReconcileEvidenceRepository
    {
        private readonly ReconcileDbContext _context;
        private readonly ILogger<ReconcileEvidenceRepository> _logger;

        public ReconcileEvidenceRepository(ReconcileDbContext context, ILogger<ReconcileEvidenceRepository> logger)
        {
            _context = context;
            _logger = logger;
        }

        public async Task<ReconcileEvidenceEntity?> GetByIdAsync(long id, CancellationToken cancellationToken = default)
        {
            return await _context.Evidence.AsNoTracking().FirstOrDefaultAsync(e => e.Id == id, cancellationToken);
        }

        public async Task<IEnumerable<ReconcileEvidenceEntity>> GetByTransactionIdAsync(long transactionId, CancellationToken cancellationToken = default)
        {
            return await _context.Evidence.AsNoTracking().Where(e => e.TransactionId == transactionId).OrderByDescending(e => e.ObservedAt).ToListAsync(cancellationToken);
        }

        public async Task<IEnumerable<ReconcileEvidenceEntity>> GetByLegIdAsync(long legId, CancellationToken cancellationToken = default)
        {
            return await _context.Evidence.AsNoTracking().Where(e => e.LegId == legId).OrderByDescending(e => e.ObservedAt).ToListAsync(cancellationToken);
        }

        public async Task<IEnumerable<ReconcileEvidenceEntity>> GetByPollRunIdAsync(long pollRunId, CancellationToken cancellationToken = default)
        {
            return await _context.Evidence.AsNoTracking().Where(e => e.PollRunId == pollRunId).ToListAsync(cancellationToken);
        }

        public async Task<IEnumerable<ReconcileEvidenceEntity>> GetByEvidenceTypeAsync(string evidenceType, CancellationToken cancellationToken = default)
        {
            return await _context.Evidence.AsNoTracking().Where(e => e.EvidenceType == evidenceType).ToListAsync(cancellationToken);
        }

        public async Task<IEnumerable<ReconcileEvidenceEntity>> GetBySourceBankAsync(string sourceBank, CancellationToken cancellationToken = default)
        {
            return await _context.Evidence.AsNoTracking().Where(e => e.SourceBank == sourceBank).ToListAsync(cancellationToken);
        }

        public async Task<IEnumerable<ReconcileEvidenceEntity>> GetByTransactionIdAndEvidenceTypeAsync(long transactionId, string evidenceType, CancellationToken cancellationToken = default)
        {
            return await _context.Evidence.AsNoTracking().Where(e => e.TransactionId == transactionId && e.EvidenceType == evidenceType).OrderByDescending(e => e.ObservedAt).ToListAsync(cancellationToken);
        }

        public async Task<ReconcileEvidenceEntity?> GetLatestByTransactionIdAsync(long transactionId, CancellationToken cancellationToken = default)
        {
            return await _context.Evidence.AsNoTracking().Where(e => e.TransactionId == transactionId).OrderByDescending(e => e.ObservedAt).FirstOrDefaultAsync(cancellationToken);
        }

        public async Task<ReconcileEvidenceEntity?> GetLatestByTransactionIdAndEvidenceTypeAsync(long transactionId, string evidenceType, CancellationToken cancellationToken = default)
        {
            return await _context.Evidence.AsNoTracking().Where(e => e.TransactionId == transactionId && e.EvidenceType == evidenceType).OrderByDescending(e => e.ObservedAt).FirstOrDefaultAsync(cancellationToken);
        }

        public async Task<ReconcileEvidenceEntity> CreateAsync(ReconcileEvidenceEntity entity, CancellationToken cancellationToken = default)
        {
            entity.CreatedAt = DateTime.UtcNow;
            _context.Evidence.Add(entity);
            await _context.SaveChangesAsync(cancellationToken);
            _logger.LogInformation("Created evidence {EvidenceId} of type {EvidenceType} for transaction {TransactionId}", entity.Id, entity.EvidenceType, entity.TransactionId);
            return entity;
        }

        public async Task<IEnumerable<ReconcileEvidenceEntity>> CreateManyAsync(IEnumerable<ReconcileEvidenceEntity> entities, CancellationToken cancellationToken = default)
        {
            var entityList = entities.ToList();
            foreach (var entity in entityList)
            {
                entity.CreatedAt = DateTime.UtcNow;
            }
            _context.Evidence.AddRange(entityList);
            await _context.SaveChangesAsync(cancellationToken);
            _logger.LogInformation("Created {Count} evidence records", entityList.Count);
            return entityList;
        }

        public async Task<bool> ExistsAsync(long id, CancellationToken cancellationToken = default)
        {
            return await _context.Evidence.AnyAsync(e => e.Id == id, cancellationToken);
        }

        public async Task<int> CountByTransactionIdAsync(long transactionId, CancellationToken cancellationToken = default)
        {
            return await _context.Evidence.CountAsync(e => e.TransactionId == transactionId, cancellationToken);
        }

        public async Task<int> CountByEvidenceTypeAsync(string evidenceType, CancellationToken cancellationToken = default)
        {
            return await _context.Evidence.CountAsync(e => e.EvidenceType == evidenceType, cancellationToken);
        }
    }

    /// <summary>
    /// Repository implementation for ReconcilePollRun entities.
    /// </summary>
    public class ReconcilePollRunRepository : IReconcilePollRunRepository
    {
        private readonly ReconcileDbContext _context;
        private readonly ILogger<ReconcilePollRunRepository> _logger;

        public ReconcilePollRunRepository(ReconcileDbContext context, ILogger<ReconcilePollRunRepository> logger)
        {
            _context = context;
            _logger = logger;
        }

        public async Task<ReconcilePollRunEntity?> GetByIdAsync(long id, CancellationToken cancellationToken = default)
        {
            return await _context.PollRuns.AsNoTracking().FirstOrDefaultAsync(p => p.Id == id, cancellationToken);
        }

        public async Task<IEnumerable<ReconcilePollRunEntity>> GetByTransactionIdAsync(long transactionId, CancellationToken cancellationToken = default)
        {
            return await _context.PollRuns.AsNoTracking().Where(p => p.TransactionId == transactionId).OrderByDescending(p => p.StartedAt).ToListAsync(cancellationToken);
        }

        public async Task<IEnumerable<ReconcilePollRunEntity>> GetByOutcomeAsync(string outcome, CancellationToken cancellationToken = default)
        {
            return await _context.PollRuns.AsNoTracking().Where(p => p.Outcome == outcome).ToListAsync(cancellationToken);
        }

        public async Task<IEnumerable<ReconcilePollRunEntity>> GetByConnectorNameAsync(string connectorName, CancellationToken cancellationToken = default)
        {
            return await _context.PollRuns.AsNoTracking().Where(p => p.ConnectorName == connectorName).ToListAsync(cancellationToken);
        }

        public async Task<IEnumerable<ReconcilePollRunEntity>> GetPendingAsync(CancellationToken cancellationToken = default)
        {
            return await _context.PollRuns.AsNoTracking().Where(p => p.Outcome == PollOutcomes.PENDING).ToListAsync(cancellationToken);
        }

        public async Task<IEnumerable<ReconcilePollRunEntity>> GetFailedAsync(int limit = 100, CancellationToken cancellationToken = default)
        {
            return await _context.PollRuns.AsNoTracking().Where(p => p.Outcome.StartsWith("FAILED")).OrderByDescending(p => p.StartedAt).Take(limit).ToListAsync(cancellationToken);
        }

        public async Task<ReconcilePollRunEntity?> GetLatestByTransactionIdAsync(long transactionId, CancellationToken cancellationToken = default)
        {
            return await _context.PollRuns.AsNoTracking().Where(p => p.TransactionId == transactionId).OrderByDescending(p => p.StartedAt).FirstOrDefaultAsync(cancellationToken);
        }

        public async Task<ReconcilePollRunEntity> CreateAsync(ReconcilePollRunEntity entity, CancellationToken cancellationToken = default)
        {
            entity.CreatedAt = DateTime.UtcNow;
            entity.StartedAt = DateTime.UtcNow;
            _context.PollRuns.Add(entity);
            await _context.SaveChangesAsync(cancellationToken);
            return entity;
        }

        public async Task<ReconcilePollRunEntity> UpdateAsync(ReconcilePollRunEntity entity, CancellationToken cancellationToken = default)
        {
            _context.PollRuns.Update(entity);
            await _context.SaveChangesAsync(cancellationToken);
            return entity;
        }

        public async Task<bool> CompleteAsync(long id, string outcome, string? outcomeDetail, int? durationMs, CancellationToken cancellationToken = default)
        {
            var entity = await _context.PollRuns.FindAsync(new object[] { id }, cancellationToken);
            if (entity == null) return false;
            entity.Outcome = outcome;
            entity.OutcomeDetail = outcomeDetail;
            entity.DurationMs = durationMs;
            entity.FinishedAt = DateTime.UtcNow;
            await _context.SaveChangesAsync(cancellationToken);
            return true;
        }

        public async Task<bool> FailAsync(long id, string error, string? errorCode, CancellationToken cancellationToken = default)
        {
            var entity = await _context.PollRuns.FindAsync(new object[] { id }, cancellationToken);
            if (entity == null) return false;
            entity.Outcome = PollOutcomes.FAILED;
            entity.Error = error;
            entity.ErrorCode = errorCode;
            entity.FinishedAt = DateTime.UtcNow;
            await _context.SaveChangesAsync(cancellationToken);
            _logger.LogWarning("Poll run {PollRunId} failed: {Error}", id, error);
            return true;
        }

        public async Task<bool> SetStateChangedAsync(long id, string previousState, string newState, string eventTriggered, CancellationToken cancellationToken = default)
        {
            var entity = await _context.PollRuns.FindAsync(new object[] { id }, cancellationToken);
            if (entity == null) return false;
            entity.StateChanged = true;
            entity.PreviousState = previousState;
            entity.NewState = newState;
            entity.EventTriggered = eventTriggered;
            await _context.SaveChangesAsync(cancellationToken);
            return true;
        }

        public async Task<bool> ExistsAsync(long id, CancellationToken cancellationToken = default)
        {
            return await _context.PollRuns.AnyAsync(p => p.Id == id, cancellationToken);
        }

        public async Task<int> CountByTransactionIdAsync(long transactionId, CancellationToken cancellationToken = default)
        {
            return await _context.PollRuns.CountAsync(p => p.TransactionId == transactionId, cancellationToken);
        }

        public async Task<int> CountByOutcomeAsync(string outcome, CancellationToken cancellationToken = default)
        {
            return await _context.PollRuns.CountAsync(p => p.Outcome == outcome, cancellationToken);
        }

        public async Task<double> GetAverageDurationMsAsync(string connectorName, DateTime since, CancellationToken cancellationToken = default)
        {
            var avg = await _context.PollRuns
                .Where(p => p.ConnectorName == connectorName && p.StartedAt >= since && p.DurationMs != null)
                .AverageAsync(p => (double?)p.DurationMs, cancellationToken);
            return avg ?? 0;
        }
    }

    /// <summary>
    /// Repository implementation for ReconcileIncident entities.
    /// </summary>
    public class ReconcileIncidentRepository : IReconcileIncidentRepository
    {
        private readonly ReconcileDbContext _context;
        private readonly ILogger<ReconcileIncidentRepository> _logger;

        public ReconcileIncidentRepository(ReconcileDbContext context, ILogger<ReconcileIncidentRepository> logger)
        {
            _context = context;
            _logger = logger;
        }

        public async Task<ReconcileIncidentEntity?> GetByIdAsync(long id, CancellationToken cancellationToken = default)
        {
            return await _context.Incidents.AsNoTracking().FirstOrDefaultAsync(i => i.Id == id, cancellationToken);
        }

        public async Task<ReconcileIncidentEntity?> GetByIncidentIdAsync(string incidentId, CancellationToken cancellationToken = default)
        {
            return await _context.Incidents.AsNoTracking().FirstOrDefaultAsync(i => i.IncidentId == incidentId, cancellationToken);
        }

        public async Task<IEnumerable<ReconcileIncidentEntity>> GetByTransactionIdAsync(long transactionId, CancellationToken cancellationToken = default)
        {
            return await _context.Incidents.AsNoTracking().Where(i => i.TransactionId == transactionId).OrderByDescending(i => i.CreatedAt).ToListAsync(cancellationToken);
        }

        public async Task<IEnumerable<ReconcileIncidentEntity>> GetByStatusAsync(string status, CancellationToken cancellationToken = default)
        {
            return await _context.Incidents.AsNoTracking().Where(i => i.Status == status).OrderByDescending(i => i.CreatedAt).ToListAsync(cancellationToken);
        }

        public async Task<IEnumerable<ReconcileIncidentEntity>> GetBySeverityAsync(string severity, CancellationToken cancellationToken = default)
        {
            return await _context.Incidents.AsNoTracking().Where(i => i.Severity == severity).OrderByDescending(i => i.CreatedAt).ToListAsync(cancellationToken);
        }

        public async Task<IEnumerable<ReconcileIncidentEntity>> GetByCategoryAsync(string category, CancellationToken cancellationToken = default)
        {
            return await _context.Incidents.AsNoTracking().Where(i => i.Category == category).OrderByDescending(i => i.CreatedAt).ToListAsync(cancellationToken);
        }

        public async Task<IEnumerable<ReconcileIncidentEntity>> GetByEscalationTargetAsync(string escalationTarget, CancellationToken cancellationToken = default)
        {
            return await _context.Incidents.AsNoTracking().Where(i => i.EscalationTarget == escalationTarget).OrderByDescending(i => i.CreatedAt).ToListAsync(cancellationToken);
        }

        public async Task<IEnumerable<ReconcileIncidentEntity>> GetOpenAsync(CancellationToken cancellationToken = default)
        {
            return await _context.Incidents.AsNoTracking().Where(i => i.Status != IncidentStatuses.CLOSED).OrderByDescending(i => i.CreatedAt).ToListAsync(cancellationToken);
        }

        public async Task<IEnumerable<ReconcileIncidentEntity>> GetOpenBySeverityAsync(string severity, CancellationToken cancellationToken = default)
        {
            return await _context.Incidents.AsNoTracking().Where(i => i.Status != IncidentStatuses.CLOSED && i.Severity == severity).OrderByDescending(i => i.CreatedAt).ToListAsync(cancellationToken);
        }

        public async Task<IEnumerable<ReconcileIncidentEntity>> GetPendingEscalationAsync(CancellationToken cancellationToken = default)
        {
            return await _context.Incidents.AsNoTracking().Where(i => !i.EscalationSent && i.Status == IncidentStatuses.OPEN).OrderBy(i => i.CreatedAt).ToListAsync(cancellationToken);
        }

        public async Task<IEnumerable<ReconcileIncidentEntity>> GetUnacknowledgedAsync(CancellationToken cancellationToken = default)
        {
            return await _context.Incidents.AsNoTracking().Where(i => !i.Acknowledged && i.Status != IncidentStatuses.CLOSED).OrderBy(i => i.CreatedAt).ToListAsync(cancellationToken);
        }

        public async Task<IEnumerable<ReconcileIncidentEntity>> GetWithAutomationPausedAsync(CancellationToken cancellationToken = default)
        {
            return await _context.Incidents.AsNoTracking().Where(i => i.AutomationPaused).ToListAsync(cancellationToken);
        }

        public async Task<ReconcileIncidentEntity> CreateAsync(ReconcileIncidentEntity entity, CancellationToken cancellationToken = default)
        {
            entity.CreatedAt = DateTime.UtcNow;
            entity.IncidentId = $"INC-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..8].ToUpperInvariant()}";
            _context.Incidents.Add(entity);
            await _context.SaveChangesAsync(cancellationToken);
            _logger.LogInformation("Created incident {IncidentId} for transaction {TransactionId} with category {Category}", entity.IncidentId, entity.TransactionId, entity.Category);
            return entity;
        }

        public async Task<ReconcileIncidentEntity> UpdateAsync(ReconcileIncidentEntity entity, CancellationToken cancellationToken = default)
        {
            entity.UpdatedAt = DateTime.UtcNow;
            _context.Incidents.Update(entity);
            await _context.SaveChangesAsync(cancellationToken);
            return entity;
        }

        public async Task<bool> UpdateStatusAsync(long id, string newStatus, string? previousStatus, string? updatedBy, CancellationToken cancellationToken = default)
        {
            var entity = await _context.Incidents.FindAsync(new object[] { id }, cancellationToken);
            if (entity == null) return false;
            entity.PreviousStatus = previousStatus ?? entity.Status;
            entity.Status = newStatus;
            entity.StatusChangedAt = DateTime.UtcNow;
            entity.UpdatedAt = DateTime.UtcNow;
            entity.UpdatedBy = updatedBy;
            await _context.SaveChangesAsync(cancellationToken);
            _logger.LogInformation("Updated incident {IncidentId} status from {PreviousStatus} to {NewStatus}", entity.IncidentId, entity.PreviousStatus, newStatus);
            return true;
        }

        public async Task<bool> AcknowledgeAsync(long id, string acknowledgedBy, string? notes, CancellationToken cancellationToken = default)
        {
            var entity = await _context.Incidents.FindAsync(new object[] { id }, cancellationToken);
            if (entity == null) return false;
            entity.Acknowledged = true;
            entity.AcknowledgedAt = DateTime.UtcNow;
            entity.AcknowledgedBy = acknowledgedBy;
            entity.AcknowledgmentNotes = notes;
            entity.Status = IncidentStatuses.ACKNOWLEDGED;
            entity.StatusChangedAt = DateTime.UtcNow;
            entity.UpdatedAt = DateTime.UtcNow;
            await _context.SaveChangesAsync(cancellationToken);
            _logger.LogInformation("Incident {IncidentId} acknowledged by {AcknowledgedBy}", entity.IncidentId, acknowledgedBy);
            return true;
        }

        public async Task<bool> SetEscalationSentAsync(long id, string channel, string? deliveryStatus, CancellationToken cancellationToken = default)
        {
            var entity = await _context.Incidents.FindAsync(new object[] { id }, cancellationToken);
            if (entity == null) return false;
            entity.EscalationSent = true;
            entity.EscalationSentAt = DateTime.UtcNow;
            entity.EscalationChannel = channel;
            entity.EscalationDeliveryStatus = deliveryStatus;
            entity.EscalationCount++;
            entity.LastEscalationAt = DateTime.UtcNow;
            entity.UpdatedAt = DateTime.UtcNow;
            await _context.SaveChangesAsync(cancellationToken);
            return true;
        }

        public async Task<bool> SetEscalationFailedAsync(long id, string error, CancellationToken cancellationToken = default)
        {
            var entity = await _context.Incidents.FindAsync(new object[] { id }, cancellationToken);
            if (entity == null) return false;
            entity.EscalationDeliveryStatus = EscalationDeliveryStatuses.FAILED;
            entity.EscalationDeliveryError = error;
            entity.UpdatedAt = DateTime.UtcNow;
            await _context.SaveChangesAsync(cancellationToken);
            _logger.LogWarning("Escalation failed for incident {IncidentId}: {Error}", entity.IncidentId, error);
            return true;
        }

        public async Task<bool> PauseAutomationAsync(long id, CancellationToken cancellationToken = default)
        {
            var entity = await _context.Incidents.FindAsync(new object[] { id }, cancellationToken);
            if (entity == null) return false;
            entity.AutomationPaused = true;
            entity.AutomationPausedAt = DateTime.UtcNow;
            entity.UpdatedAt = DateTime.UtcNow;
            await _context.SaveChangesAsync(cancellationToken);
            _logger.LogWarning("Automation paused for incident {IncidentId}", entity.IncidentId);
            return true;
        }

        public async Task<bool> ResumeAutomationAsync(long id, CancellationToken cancellationToken = default)
        {
            var entity = await _context.Incidents.FindAsync(new object[] { id }, cancellationToken);
            if (entity == null) return false;
            entity.AutomationPaused = false;
            entity.AutomationResumedAt = DateTime.UtcNow;
            entity.UpdatedAt = DateTime.UtcNow;
            await _context.SaveChangesAsync(cancellationToken);
            _logger.LogInformation("Automation resumed for incident {IncidentId}", entity.IncidentId);
            return true;
        }

        public async Task<bool> CloseAsync(long id, string? resolutionNotes, string? resolutionAction, string? closedBy, CancellationToken cancellationToken = default)
        {
            var entity = await _context.Incidents.FindAsync(new object[] { id }, cancellationToken);
            if (entity == null) return false;
            entity.Status = IncidentStatuses.CLOSED;
            entity.StatusChangedAt = DateTime.UtcNow;
            entity.ResolutionNotes = resolutionNotes;
            entity.ResolutionAction = resolutionAction;
            entity.ClosedAt = DateTime.UtcNow;
            entity.ClosedBy = closedBy;
            entity.UpdatedAt = DateTime.UtcNow;
            await _context.SaveChangesAsync(cancellationToken);
            _logger.LogInformation("Incident {IncidentId} closed by {ClosedBy}", entity.IncidentId, closedBy);
            return true;
        }

        public async Task<bool> UpdateInstructionPayloadAsync(long id, string instructionPayloadJson, string version, CancellationToken cancellationToken = default)
        {
            var entity = await _context.Incidents.FindAsync(new object[] { id }, cancellationToken);
            if (entity == null) return false;
            entity.InstructionPayloadJson = instructionPayloadJson;
            entity.InstructionPayloadVersion = version;
            entity.InstructionPayloadGeneratedAt = DateTime.UtcNow;
            entity.UpdatedAt = DateTime.UtcNow;
            await _context.SaveChangesAsync(cancellationToken);
            return true;
        }

        public async Task<bool> ExistsAsync(long id, CancellationToken cancellationToken = default)
        {
            return await _context.Incidents.AnyAsync(i => i.Id == id, cancellationToken);
        }

        public async Task<bool> ExistsByIncidentIdAsync(string incidentId, CancellationToken cancellationToken = default)
        {
            return await _context.Incidents.AnyAsync(i => i.IncidentId == incidentId, cancellationToken);
        }

        public async Task<int> CountByStatusAsync(string status, CancellationToken cancellationToken = default)
        {
            return await _context.Incidents.CountAsync(i => i.Status == status, cancellationToken);
        }

        public async Task<int> CountBySeverityAsync(string severity, CancellationToken cancellationToken = default)
        {
            return await _context.Incidents.CountAsync(i => i.Severity == severity, cancellationToken);
        }

        public async Task<int> CountByCategoryAsync(string category, CancellationToken cancellationToken = default)
        {
            return await _context.Incidents.CountAsync(i => i.Category == category, cancellationToken);
        }

        public async Task<int> CountOpenAsync(CancellationToken cancellationToken = default)
        {
            return await _context.Incidents.CountAsync(i => i.Status != IncidentStatuses.CLOSED, cancellationToken);
        }

        public async Task<ReconcileIncidentEntity?> GetWithHistoryAsync(long id, CancellationToken cancellationToken = default)
        {
            return await _context.Incidents.AsNoTracking().Include(i => i.History.OrderByDescending(h => h.CreatedAt)).FirstOrDefaultAsync(i => i.Id == id, cancellationToken);
        }
    }

    /// <summary>
    /// Repository implementation for ReconcileIncidentHistory entities.
    /// </summary>
    public class ReconcileIncidentHistoryRepository : IReconcileIncidentHistoryRepository
    {
        private readonly ReconcileDbContext _context;

        public ReconcileIncidentHistoryRepository(ReconcileDbContext context)
        {
            _context = context;
        }

        public async Task<ReconcileIncidentHistoryEntity?> GetByIdAsync(long id, CancellationToken cancellationToken = default)
        {
            return await _context.IncidentHistory.AsNoTracking().FirstOrDefaultAsync(h => h.Id == id, cancellationToken);
        }

        public async Task<IEnumerable<ReconcileIncidentHistoryEntity>> GetByIncidentIdAsync(long incidentId, CancellationToken cancellationToken = default)
        {
            return await _context.IncidentHistory.AsNoTracking().Where(h => h.IncidentId == incidentId).OrderByDescending(h => h.CreatedAt).ToListAsync(cancellationToken);
        }

        public async Task<IEnumerable<ReconcileIncidentHistoryEntity>> GetByActionTypeAsync(string actionType, CancellationToken cancellationToken = default)
        {
            return await _context.IncidentHistory.AsNoTracking().Where(h => h.ActionType == actionType).ToListAsync(cancellationToken);
        }

        public async Task<ReconcileIncidentHistoryEntity> CreateAsync(ReconcileIncidentHistoryEntity entity, CancellationToken cancellationToken = default)
        {
            entity.CreatedAt = DateTime.UtcNow;
            _context.IncidentHistory.Add(entity);
            await _context.SaveChangesAsync(cancellationToken);
            return entity;
        }

        public async Task<int> CountByIncidentIdAsync(long incidentId, CancellationToken cancellationToken = default)
        {
            return await _context.IncidentHistory.CountAsync(h => h.IncidentId == incidentId, cancellationToken);
        }
    }

    /// <summary>
    /// Repository implementation for DuplicateGuard entities.
    /// </summary>
    public class DuplicateGuardRepository : IDuplicateGuardRepository
    {
        private readonly ReconcileDbContext _context;
        private readonly ILogger<DuplicateGuardRepository> _logger;

        public DuplicateGuardRepository(ReconcileDbContext context, ILogger<DuplicateGuardRepository> logger)
        {
            _context = context;
            _logger = logger;
        }

        public async Task<DuplicateGuardEntity?> GetByIdAsync(long id, CancellationToken cancellationToken = default)
        {
            return await _context.DuplicateGuards.AsNoTracking().FirstOrDefaultAsync(d => d.Id == id, cancellationToken);
        }

        public async Task<DuplicateGuardEntity?> GetByIdempotencyKeyAsync(string idempotencyKey, CancellationToken cancellationToken = default)
        {
            return await _context.DuplicateGuards.AsNoTracking().FirstOrDefaultAsync(d => d.IdempotencyKey == idempotencyKey, cancellationToken);
        }

        public async Task<DuplicateGuardEntity?> GetByUetrAsync(string uetr, CancellationToken cancellationToken = default)
        {
            var normalizedUetr = uetr.ToLowerInvariant();
            return await _context.DuplicateGuards.AsNoTracking().FirstOrDefaultAsync(d => d.Uetr == normalizedUetr, cancellationToken);
        }

        public async Task<IEnumerable<DuplicateGuardEntity>> GetByTransactionIdAsync(long transactionId, CancellationToken cancellationToken = default)
        {
            return await _context.DuplicateGuards.AsNoTracking().Where(d => d.TransactionId == transactionId).ToListAsync(cancellationToken);
        }

        public async Task<IEnumerable<DuplicateGuardEntity>> GetByStatusAsync(string status, CancellationToken cancellationToken = default)
        {
            return await _context.DuplicateGuards.AsNoTracking().Where(d => d.Status == status).ToListAsync(cancellationToken);
        }

        public async Task<IEnumerable<DuplicateGuardEntity>> GetExpiredAsync(DateTime cutoffTime, CancellationToken cancellationToken = default)
        {
            return await _context.DuplicateGuards.AsNoTracking().Where(d => d.ExpiresAt <= cutoffTime && d.Status == DuplicateGuardStatuses.ACTIVE).ToListAsync(cancellationToken);
        }

        public async Task<IEnumerable<DuplicateGuardEntity>> GetActiveByBeneficiaryKeyAsync(string beneficiaryKey, CancellationToken cancellationToken = default)
        {
            return await _context.DuplicateGuards.AsNoTracking().Where(d => d.BeneficiaryKey == beneficiaryKey && d.Status == DuplicateGuardStatuses.ACTIVE).ToListAsync(cancellationToken);
        }

        public async Task<DuplicateGuardEntity> CreateAsync(DuplicateGuardEntity entity, CancellationToken cancellationToken = default)
        {
            entity.CreatedAt = DateTime.UtcNow;
            entity.Uetr = entity.Uetr.ToLowerInvariant();
            _context.DuplicateGuards.Add(entity);
            await _context.SaveChangesAsync(cancellationToken);
            _logger.LogInformation("Created duplicate guard for UETR {Uetr} with idempotency key {IdempotencyKey}", entity.Uetr, entity.IdempotencyKey);
            return entity;
        }

        public async Task<DuplicateGuardEntity> UpdateAsync(DuplicateGuardEntity entity, CancellationToken cancellationToken = default)
        {
            entity.UpdatedAt = DateTime.UtcNow;
            _context.DuplicateGuards.Update(entity);
            await _context.SaveChangesAsync(cancellationToken);
            return entity;
        }

        public async Task<bool> UpdateStatusAsync(long id, string newStatus, CancellationToken cancellationToken = default)
        {
            var entity = await _context.DuplicateGuards.FindAsync(new object[] { id }, cancellationToken);
            if (entity == null) return false;
            entity.Status = newStatus;
            entity.UpdatedAt = DateTime.UtcNow;
            await _context.SaveChangesAsync(cancellationToken);
            return true;
        }

        public async Task<bool> IncrementDuplicateCountAsync(long id, string duplicateUetr, CancellationToken cancellationToken = default)
        {
            var entity = await _context.DuplicateGuards.FindAsync(new object[] { id }, cancellationToken);
            if (entity == null) return false;
            entity.DuplicateCount++;
            entity.LastDuplicateAt = DateTime.UtcNow;
            entity.LastDuplicateUetr = duplicateUetr;
            var existingUetrs = entity.DuplicateUetrs?.ToList() ?? new List<string>();
            existingUetrs.Add(duplicateUetr);
            entity.DuplicateUetrs = existingUetrs.ToArray();
            entity.Status = DuplicateGuardStatuses.DUPLICATE_DETECTED;
            entity.UpdatedAt = DateTime.UtcNow;
            await _context.SaveChangesAsync(cancellationToken);
            _logger.LogWarning("Duplicate detected for guard {GuardId}: {DuplicateUetr}", id, duplicateUetr);
            return true;
        }

        public async Task<bool> AcquireLockAsync(long id, string lockHolder, CancellationToken cancellationToken = default)
        {
            var entity = await _context.DuplicateGuards.FindAsync(new object[] { id }, cancellationToken);
            if (entity == null || entity.LockHolder != null) return false;
            entity.LockHolder = lockHolder;
            entity.LockAcquiredAt = DateTime.UtcNow;
            entity.UpdatedAt = DateTime.UtcNow;
            await _context.SaveChangesAsync(cancellationToken);
            return true;
        }

        public async Task<bool> ReleaseLockAsync(long id, CancellationToken cancellationToken = default)
        {
            var entity = await _context.DuplicateGuards.FindAsync(new object[] { id }, cancellationToken);
            if (entity == null) return false;
            entity.LockHolder = null;
            entity.LockReleasedAt = DateTime.UtcNow;
            entity.UpdatedAt = DateTime.UtcNow;
            await _context.SaveChangesAsync(cancellationToken);
            return true;
        }

        public async Task<int> ExpireOldGuardsAsync(DateTime cutoffTime, CancellationToken cancellationToken = default)
        {
            var expiredGuards = await _context.DuplicateGuards.Where(d => d.ExpiresAt <= cutoffTime && d.Status == DuplicateGuardStatuses.ACTIVE).ToListAsync(cancellationToken);
            foreach (var guard in expiredGuards)
            {
                guard.Status = DuplicateGuardStatuses.EXPIRED;
                guard.UpdatedAt = DateTime.UtcNow;
            }
            await _context.SaveChangesAsync(cancellationToken);
            if (expiredGuards.Count > 0)
            {
                _logger.LogInformation("Expired {Count} duplicate guards", expiredGuards.Count);
            }
            return expiredGuards.Count;
        }

        public async Task<bool> ExistsAsync(long id, CancellationToken cancellationToken = default)
        {
            return await _context.DuplicateGuards.AnyAsync(d => d.Id == id, cancellationToken);
        }

        public async Task<bool> ExistsByIdempotencyKeyAsync(string idempotencyKey, CancellationToken cancellationToken = default)
        {
            return await _context.DuplicateGuards.AnyAsync(d => d.IdempotencyKey == idempotencyKey, cancellationToken);
        }

        public async Task<bool> IsActiveByIdempotencyKeyAsync(string idempotencyKey, CancellationToken cancellationToken = default)
        {
            return await _context.DuplicateGuards.AnyAsync(d => d.IdempotencyKey == idempotencyKey && d.Status == DuplicateGuardStatuses.ACTIVE, cancellationToken);
        }
    }

    /// <summary>
    /// Repository implementation for CorridorConfiguration entities.
    /// </summary>
    public class CorridorConfigurationRepository : ICorridorConfigurationRepository
    {
        private readonly ReconcileDbContext _context;
        private readonly ILogger<CorridorConfigurationRepository> _logger;

        public CorridorConfigurationRepository(ReconcileDbContext context, ILogger<CorridorConfigurationRepository> logger)
        {
            _context = context;
            _logger = logger;
        }

        public async Task<CorridorConfigurationEntity?> GetByIdAsync(long id, CancellationToken cancellationToken = default)
        {
            return await _context.CorridorConfigurations.AsNoTracking().FirstOrDefaultAsync(c => c.Id == id, cancellationToken);
        }

        public async Task<CorridorConfigurationEntity?> GetByCorridorCodeAsync(string corridorCode, CancellationToken cancellationToken = default)
        {
            return await _context.CorridorConfigurations.AsNoTracking().FirstOrDefaultAsync(c => c.CorridorCode == corridorCode, cancellationToken);
        }

        public async Task<CorridorConfigurationEntity?> GetDefaultAsync(CancellationToken cancellationToken = default)
        {
            return await _context.CorridorConfigurations.AsNoTracking().FirstOrDefaultAsync(c => c.CorridorCode == "DEFAULT", cancellationToken);
        }

        public async Task<IEnumerable<CorridorConfigurationEntity>> GetAllActiveAsync(CancellationToken cancellationToken = default)
        {
            return await _context.CorridorConfigurations.AsNoTracking().Where(c => c.IsActive).OrderBy(c => c.Priority).ToListAsync(cancellationToken);
        }

        public async Task<IEnumerable<CorridorConfigurationEntity>> GetBySenderBankCodeAsync(string senderBankCode, CancellationToken cancellationToken = default)
        {
            return await _context.CorridorConfigurations.AsNoTracking().Where(c => c.SenderBankCode == senderBankCode && c.IsActive).ToListAsync(cancellationToken);
        }

        public async Task<IEnumerable<CorridorConfigurationEntity>> GetByBeneficiaryBankCodeAsync(string beneficiaryBankCode, CancellationToken cancellationToken = default)
        {
            return await _context.CorridorConfigurations.AsNoTracking().Where(c => c.BeneficiaryBankCode == beneficiaryBankCode && c.IsActive).ToListAsync(cancellationToken);
        }

        public async Task<IEnumerable<CorridorConfigurationEntity>> GetByCurrencyAsync(string currency, CancellationToken cancellationToken = default)
        {
            return await _context.CorridorConfigurations.AsNoTracking().Where(c => c.Currency == currency && c.IsActive).ToListAsync(cancellationToken);
        }

        public async Task<IEnumerable<CorridorConfigurationEntity>> GetByRegionAsync(string region, CancellationToken cancellationToken = default)
        {
            return await _context.CorridorConfigurations.AsNoTracking().Where(c => c.Region == region && c.IsActive).ToListAsync(cancellationToken);
        }

        public async Task<CorridorConfigurationEntity?> GetBestMatchAsync(string? senderBankCode, string? beneficiaryBankCode, string? currency, CancellationToken cancellationToken = default)
        {
            var configs = await _context.CorridorConfigurations.AsNoTracking().Where(c => c.IsActive).OrderBy(c => c.Priority).ToListAsync(cancellationToken);
            var match = configs.FirstOrDefault(c =>
                (c.SenderBankCode == null || c.SenderBankCode == senderBankCode) &&
                (c.BeneficiaryBankCode == null || c.BeneficiaryBankCode == beneficiaryBankCode) &&
                (c.Currency == null || c.Currency == currency) &&
                c.CorridorCode != "DEFAULT");
            return match ?? configs.FirstOrDefault(c => c.CorridorCode == "DEFAULT");
        }

        public async Task<CorridorConfigurationEntity> CreateAsync(CorridorConfigurationEntity entity, CancellationToken cancellationToken = default)
        {
            entity.CreatedAt = DateTime.UtcNow;
            _context.CorridorConfigurations.Add(entity);
            await _context.SaveChangesAsync(cancellationToken);
            _logger.LogInformation("Created corridor configuration {CorridorCode}", entity.CorridorCode);
            return entity;
        }

        public async Task<CorridorConfigurationEntity> UpdateAsync(CorridorConfigurationEntity entity, CancellationToken cancellationToken = default)
        {
            entity.UpdatedAt = DateTime.UtcNow;
            _context.CorridorConfigurations.Update(entity);
            await _context.SaveChangesAsync(cancellationToken);
            return entity;
        }

        public async Task<bool> SetActiveAsync(long id, bool isActive, CancellationToken cancellationToken = default)
        {
            var entity = await _context.CorridorConfigurations.FindAsync(new object[] { id }, cancellationToken);
            if (entity == null) return false;
            entity.IsActive = isActive;
            entity.UpdatedAt = DateTime.UtcNow;
            await _context.SaveChangesAsync(cancellationToken);
            return true;
        }

        public async Task<bool> ExistsAsync(long id, CancellationToken cancellationToken = default)
        {
            return await _context.CorridorConfigurations.AnyAsync(c => c.Id == id, cancellationToken);
        }

        public async Task<bool> ExistsByCorridorCodeAsync(string corridorCode, CancellationToken cancellationToken = default)
        {
            return await _context.CorridorConfigurations.AnyAsync(c => c.CorridorCode == corridorCode, cancellationToken);
        }

        public async Task<int> CountActiveAsync(CancellationToken cancellationToken = default)
        {
            return await _context.CorridorConfigurations.CountAsync(c => c.IsActive, cancellationToken);
        }
    }
}

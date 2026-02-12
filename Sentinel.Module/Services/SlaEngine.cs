using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Sentinel.Module.Data;
using Sentinel.Module.Entities;
using Sentinel.Module.Enums;
using Sentinel.Module.Models;

namespace Sentinel.Module.Services;

/// <summary>
/// Production implementation of the SLA engine.
/// Manages expected evidence, SLA profiles, and timeout breach detection.
/// </summary>
public class SlaEngine : ISlaEngine
{
    private readonly SentinelDbContext _dbContext;
    private readonly ILogger<SlaEngine> _logger;

    public SlaEngine(
        SentinelDbContext dbContext,
        ILogger<SlaEngine> logger)
    {
        _dbContext = dbContext;
        _logger = logger;
    }

    /// <inheritdoc />
    public async Task<IReadOnlyList<ExpectedEvidence>> CreateExpectedEvidenceAsync(
        Guid transactionId,
        RailType railType,
        CancellationToken cancellationToken = default)
    {
        _logger.LogInformation(
            "Creating expected evidence for transaction {TransactionId}, rail type {RailType}",
            transactionId, railType);

        var transaction = await _dbContext.Transactions
            .FirstOrDefaultAsync(t => t.Id == transactionId, cancellationToken);

        if (transaction == null)
        {
            throw new InvalidOperationException($"Transaction {transactionId} not found");
        }

        var profile = GetSlaProfile(railType);
        var createdExpectations = new List<ExpectedEvidence>();
        var now = DateTime.UtcNow;

        foreach (var expectation in profile.Expectations)
        {
            // Check if expectation already exists
            var exists = await _dbContext.ExpectedEvidences
                .AnyAsync(e =>
                    e.TransactionId == transactionId &&
                    e.EvidenceType == expectation.EvidenceType,
                    cancellationToken);

            if (exists)
            {
                continue;
            }

            var expectedEvidence = new ExpectedEvidence
            {
                Id = new Guid(RandomNumberGenerator.GetBytes(16)),
                TransactionId = transactionId,
                EvidenceType = expectation.EvidenceType,
                Status = ExpectedEvidenceStatus.PENDING,
                DueByUtc = transaction.CreatedAt.AddMinutes(expectation.SlaMinutes),
                SlaMinutes = expectation.SlaMinutes,
                RailType = railType,
                SlaProfile = profile.ProfileName,
                CorrelationId = transaction.CorrelationId,
                CreatedAt = now
            };

            _dbContext.ExpectedEvidences.Add(expectedEvidence);
            createdExpectations.Add(expectedEvidence);
        }

        if (createdExpectations.Count > 0)
        {
            await _dbContext.SaveChangesAsync(cancellationToken);

            _logger.LogInformation(
                "Created {Count} expected evidence records for transaction {TransactionId}",
                createdExpectations.Count, transactionId);
        }

        return createdExpectations;
    }

    /// <inheritdoc />
    public async Task<ExpectedEvidence?> MarkEvidenceObservedAsync(
        Guid transactionId,
        EvidenceType evidenceType,
        Guid observedEvidenceId,
        CancellationToken cancellationToken = default)
    {
        var expectedEvidence = await _dbContext.ExpectedEvidences
            .FirstOrDefaultAsync(e =>
                e.TransactionId == transactionId &&
                e.EvidenceType == evidenceType &&
                e.Status == ExpectedEvidenceStatus.PENDING,
                cancellationToken);

        if (expectedEvidence == null)
        {
            _logger.LogDebug(
                "No pending expected evidence found for transaction {TransactionId}, type {EvidenceType}",
                transactionId, evidenceType);
            return null;
        }

        expectedEvidence.Status = ExpectedEvidenceStatus.OBSERVED;
        expectedEvidence.ObservedEvidenceId = observedEvidenceId;
        expectedEvidence.ObservedAt = DateTime.UtcNow;
        expectedEvidence.StatusUpdatedAt = DateTime.UtcNow;
        expectedEvidence.UpdatedAt = DateTime.UtcNow;

        await _dbContext.SaveChangesAsync(cancellationToken);

        _logger.LogInformation(
            "Marked expected evidence as observed: {ExpectedEvidenceId} for transaction {TransactionId}",
            expectedEvidence.Id, transactionId);

        return expectedEvidence;
    }

    /// <inheritdoc />
    public async Task<IReadOnlyList<SlaBreachResult>> CheckForSlaBreachesAsync(
        CancellationToken cancellationToken = default)
    {
        var now = DateTime.UtcNow;
        var breachResults = new List<SlaBreachResult>();

        // Find all pending expected evidence that is overdue
        var overdueExpectations = await _dbContext.ExpectedEvidences
            .Include(e => e.Transaction)
            .Where(e =>
                e.Status == ExpectedEvidenceStatus.PENDING &&
                e.DueByUtc < now &&
                !e.TimeoutBreachRecorded)
            .ToListAsync(cancellationToken);

        _logger.LogInformation(
            "Found {Count} overdue expected evidence records",
            overdueExpectations.Count);

        foreach (var expectation in overdueExpectations)
        {
            try
            {
                var breachResult = await ProcessSlaBreachAsync(expectation, now, cancellationToken);
                breachResults.Add(breachResult);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "Error processing SLA breach for expected evidence {ExpectedEvidenceId}",
                    expectation.Id);
            }
        }

        return breachResults;
    }

    private async Task<SlaBreachResult> ProcessSlaBreachAsync(
        ExpectedEvidence expectation,
        DateTime now,
        CancellationToken cancellationToken)
    {
        var overdueSeconds = (long)(now - expectation.DueByUtc).TotalSeconds;

        _logger.LogWarning(
            "SLA breach detected for transaction {TransactionId}, evidence type {EvidenceType}, overdue by {OverdueSeconds}s",
            expectation.TransactionId, expectation.EvidenceType, overdueSeconds);

        // Create TIMEOUT_BREACH evidence (system-generated)
        var timeoutEvidence = new ExternalObservation
        {
            Id = new Guid(RandomNumberGenerator.GetBytes(16)),
            TransactionId = expectation.TransactionId,
            EvidenceType = EvidenceType.TIMEOUT_BREACH,
            Source = EvidenceSource.SYSTEM,
            ObservedAt = now,
            ReceivedAt = now,
            PayloadHash = ComputeTimeoutHash(expectation.Id, expectation.EvidenceType, now),
            CorrelationId = expectation.CorrelationId,
            IsSystemGenerated = true,
            QualifiesForTransition = false,
            MetadataJson = JsonSerializer.Serialize(new
            {
                expectedEvidenceId = expectation.Id,
                expectedEvidenceType = expectation.EvidenceType.ToString(),
                dueByUtc = expectation.DueByUtc,
                overdueSeconds = overdueSeconds
            }),
            CreatedAt = now
        };

        _dbContext.ExternalObservations.Add(timeoutEvidence);

        // Update expected evidence
        expectation.Status = ExpectedEvidenceStatus.MISSED;
        expectation.TimeoutBreachRecorded = true;
        expectation.TimeoutBreachEvidenceId = timeoutEvidence.Id;
        expectation.TimeoutBreachAt = now;
        expectation.StatusUpdatedAt = now;
        expectation.UpdatedAt = now;

        // Create EVIDENCE_MISSING sentinel event
        var missingEvent = new SentinelEvent
        {
            Id = new Guid(RandomNumberGenerator.GetBytes(16)),
            TransactionId = expectation.TransactionId,
            EventType = SentinelEventType.EVIDENCE_MISSING,
            Severity = Severity.HIGH,
            OccurredAt = now,
            Description = $"Expected evidence {expectation.EvidenceType} not received by deadline ({expectation.DueByUtc:O})",
            Actor = "SENTINEL_SLA_ENGINE",
            CorrelationId = expectation.CorrelationId,
            EvidenceId = timeoutEvidence.Id,
            KoreId = expectation.Transaction?.KoreId,
            EventHash = ComputeEventHash(timeoutEvidence.Id, SentinelEventType.EVIDENCE_MISSING, now),
            CreatedAt = now
        };

        _dbContext.SentinelEvents.Add(missingEvent);

        // Create SLA_BREACH sentinel event
        var breachEvent = new SentinelEvent
        {
            Id = new Guid(RandomNumberGenerator.GetBytes(16)),
            TransactionId = expectation.TransactionId,
            EventType = SentinelEventType.SLA_BREACH,
            Severity = Severity.HIGH,
            OccurredAt = now,
            Description = $"SLA breach: {expectation.EvidenceType} overdue by {overdueSeconds}s",
            Actor = "SENTINEL_SLA_ENGINE",
            CorrelationId = expectation.CorrelationId,
            EvidenceId = timeoutEvidence.Id,
            KoreId = expectation.Transaction?.KoreId,
            EventDataJson = JsonSerializer.Serialize(new
            {
                expectedEvidenceId = expectation.Id,
                evidenceType = expectation.EvidenceType.ToString(),
                dueByUtc = expectation.DueByUtc,
                overdueSeconds = overdueSeconds,
                slaProfile = expectation.SlaProfile
            }),
            EventHash = ComputeEventHash(timeoutEvidence.Id, SentinelEventType.SLA_BREACH, now),
            CreatedAt = now
        };

        _dbContext.SentinelEvents.Add(breachEvent);

        await _dbContext.SaveChangesAsync(cancellationToken);

        return new SlaBreachResult
        {
            TransactionId = expectation.TransactionId,
            KoreId = expectation.Transaction?.KoreId ?? string.Empty,
            ExpectedEvidenceId = expectation.Id,
            MissedEvidenceType = expectation.EvidenceType,
            DueByUtc = expectation.DueByUtc,
            OverdueSeconds = overdueSeconds,
            TimeoutBreachEvidenceId = timeoutEvidence.Id,
            SentinelEventId = breachEvent.Id,
            EscalationTriggered = false // Escalation handled separately
        };
    }

    /// <inheritdoc />
    public SlaProfile GetSlaProfile(RailType railType)
    {
        return SlaProfiles.GetProfile(railType);
    }

    /// <inheritdoc />
    public async Task<IReadOnlyList<ExpectedEvidence>> GetPendingExpectedEvidenceAsync(
        Guid transactionId,
        CancellationToken cancellationToken = default)
    {
        return await _dbContext.ExpectedEvidences
            .Where(e =>
                e.TransactionId == transactionId &&
                e.Status == ExpectedEvidenceStatus.PENDING)
            .OrderBy(e => e.DueByUtc)
            .ToListAsync(cancellationToken);
    }

    /// <inheritdoc />
    public async Task<IReadOnlyList<ExpectedEvidence>> GetMissedExpectedEvidenceAsync(
        Guid transactionId,
        CancellationToken cancellationToken = default)
    {
        return await _dbContext.ExpectedEvidences
            .Where(e =>
                e.TransactionId == transactionId &&
                e.Status == ExpectedEvidenceStatus.MISSED)
            .OrderBy(e => e.DueByUtc)
            .ToListAsync(cancellationToken);
    }

    private string ComputeTimeoutHash(Guid expectedEvidenceId, EvidenceType evidenceType, DateTime timestamp)
    {
        var data = $"TIMEOUT|{expectedEvidenceId}|{evidenceType}|{timestamp:O}";
        using var sha256 = SHA256.Create();
        var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(data));
        return Convert.ToHexString(hashBytes).ToLowerInvariant();
    }

    private string ComputeEventHash(Guid evidenceId, SentinelEventType eventType, DateTime occurredAt)
    {
        var data = $"{evidenceId}|{eventType}|{occurredAt:O}";
        using var sha256 = SHA256.Create();
        var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(data));
        return Convert.ToHexString(hashBytes).ToLowerInvariant();
    }
}

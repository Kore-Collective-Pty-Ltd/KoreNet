using System.Text.Json;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Fabric.Data.Data;
using Sentinel.Module.Entities;
using Sentinel.Module.Enums;
using Sentinel.Module.Models;
using System.Security.Cryptography;

namespace Sentinel.Module.Services;

/// <summary>
/// INTERNAL ONLY - Transcendental Readiness Service.
/// Tracks divergence and patterns for internal analysis.
/// NOT EXPOSED via API or UI.
/// </summary>
public class TranscendentalService : ITranscendentalService
{
    private readonly FabricDbContext _dbContext;
    private readonly ILogger<TranscendentalService> _logger;

    public TranscendentalService(
        FabricDbContext dbContext,
        ILogger<TranscendentalService> logger)
    {
        _dbContext = dbContext;
        _logger = logger;
    }

    /// <inheritdoc />
    public async Task<DivergenceRecord> RecordDivergenceAsync(
        Guid transactionId,
        TransactionState intendedState,
        TransactionState observedState,
        CancellationToken cancellationToken = default)
    {
        _logger.LogWarning(
            "Recording divergence for transaction {TransactionId}: intended {IntendedState}, observed {ObservedState}",
            transactionId, intendedState, observedState);

        var transaction = await _dbContext.SentinelTransactions
            .FirstOrDefaultAsync(t => t.Id == transactionId, cancellationToken);

        if (transaction == null)
        {
            throw new InvalidOperationException($"Transaction {transactionId} not found");
        }

        var now = DateTime.UtcNow;

        var divergence = new DivergenceRecord
        {
            Id = Guid.NewGuid(),
            TransactionId = transactionId,
            KoreId = transaction.KoreId,
            IntendedState = intendedState,
            ObservedState = observedState,
            DetectedAt = now,
            IsActive = true,
            RailType = transaction.RailType,
            Counterparty = transaction.Counterparty,
            AmountBand = GetAmountBand(transaction.Amount),
            Amount = transaction.Amount,
            Currency = transaction.Currency,
            CorrelationId = transaction.CorrelationId,
            CreatedAt = now
        };

        _dbContext.SentinelDivergenceRecords.Add(divergence);
        await _dbContext.SaveChangesAsync(cancellationToken);

        // Track pattern
        await TrackPatternAsync(
            transaction.RailType,
            transaction.Counterparty ?? "UNKNOWN",
            divergence.AmountBand ?? "ALL",
            PatternTypes.STATE_DIVERGENCE,
            null,
            transactionId,
            cancellationToken);

        return divergence;
    }

    /// <inheritdoc />
    public async Task<DivergenceRecord> ResolveDivergenceAsync(
        Guid divergenceId,
        string rootCause,
        CancellationToken cancellationToken = default)
    {
        var divergence = await _dbContext.SentinelDivergenceRecords
            .FirstOrDefaultAsync(d => d.Id == divergenceId, cancellationToken);

        if (divergence == null)
        {
            throw new InvalidOperationException($"Divergence record {divergenceId} not found");
        }

        var now = DateTime.UtcNow;
        divergence.IsActive = false;
        divergence.ResolvedAt = now;
        divergence.DurationSeconds = (long)(now - divergence.DetectedAt).TotalSeconds;
        divergence.RootCause = rootCause;
        divergence.UpdatedAt = now;

        await _dbContext.SaveChangesAsync(cancellationToken);

        _logger.LogInformation(
            "Resolved divergence {DivergenceId} for transaction {TransactionId}: {RootCause}",
            divergenceId, divergence.TransactionId, rootCause);

        return divergence;
    }

    /// <inheritdoc />
    public async Task<PatternTracker> TrackPatternAsync(
        RailType railType,
        string counterparty,
        string amountBand,
        string patternType,
        long? delaySeconds,
        Guid transactionId,
        CancellationToken cancellationToken = default)
    {
        var now = DateTime.UtcNow;

        // Find or create pattern tracker
        var tracker = await _dbContext.SentinelPatternTrackers
            .FirstOrDefaultAsync(p =>
                p.RailType == railType &&
                p.Counterparty == counterparty &&
                p.AmountBand == amountBand &&
                p.PatternType == patternType,
                cancellationToken);

        if (tracker == null)
        {
            tracker = new PatternTracker
            {
                Id = Guid.NewGuid(),
                RailType = railType,
                Counterparty = counterparty,
                AmountBand = amountBand,
                PatternType = patternType,
                OccurrenceCount = 0,
                FirstOccurrenceAt = now,
                LastOccurrenceAt = now,
                CreatedAt = now
            };
            _dbContext.SentinelPatternTrackers.Add(tracker);
        }

        // Update occurrence count
        tracker.OccurrenceCount++;
        tracker.LastOccurrenceAt = now;
        tracker.UpdatedAt = now;

        // Update delay statistics if applicable
        if (delaySeconds.HasValue)
        {
            if (tracker.AvgDelaySeconds == null)
            {
                tracker.AvgDelaySeconds = delaySeconds.Value;
                tracker.MinDelaySeconds = delaySeconds.Value;
                tracker.MaxDelaySeconds = delaySeconds.Value;
            }
            else
            {
                // Running average
                tracker.AvgDelaySeconds = ((tracker.AvgDelaySeconds * (tracker.OccurrenceCount - 1)) + delaySeconds.Value) / tracker.OccurrenceCount;
                tracker.MinDelaySeconds = Math.Min(tracker.MinDelaySeconds ?? delaySeconds.Value, delaySeconds.Value);
                tracker.MaxDelaySeconds = Math.Max(tracker.MaxDelaySeconds ?? delaySeconds.Value, delaySeconds.Value);
            }
        }

        // Update sample transaction IDs (keep last 10)
        var sampleIds = string.IsNullOrEmpty(tracker.SampleTransactionIdsJson)
            ? new List<Guid>()
            : JsonSerializer.Deserialize<List<Guid>>(tracker.SampleTransactionIdsJson) ?? new List<Guid>();

        sampleIds.Add(transactionId);
        if (sampleIds.Count > 10)
        {
            sampleIds = sampleIds.TakeLast(10).ToList();
        }
        tracker.SampleTransactionIdsJson = JsonSerializer.Serialize(sampleIds);

        // Check if pattern should be flagged
        CheckAndFlagPattern(tracker);

        await _dbContext.SaveChangesAsync(cancellationToken);

        return tracker;
    }

    private void CheckAndFlagPattern(PatternTracker tracker)
    {
        // Flag if occurrence count exceeds threshold
        var threshold = tracker.FlagThreshold ?? 10;

        if (tracker.OccurrenceCount >= threshold && !tracker.IsFlagged)
        {
            tracker.IsFlagged = true;
            tracker.FlaggedAt = DateTime.UtcNow;
            tracker.FlagReason = $"Occurrence count ({tracker.OccurrenceCount}) exceeded threshold ({threshold})";

            _logger.LogWarning(
                "Pattern flagged: {PatternType} for {RailType}/{Counterparty}/{AmountBand} - {Reason}",
                tracker.PatternType, tracker.RailType, tracker.Counterparty, tracker.AmountBand, tracker.FlagReason);
        }
    }

    /// <inheritdoc />
    public async Task<IReadOnlyList<DivergenceRecord>> GetActiveDivergencesAsync(
        Guid transactionId,
        CancellationToken cancellationToken = default)
    {
        return await _dbContext.SentinelDivergenceRecords
            .Where(d => d.TransactionId == transactionId && d.IsActive)
            .OrderByDescending(d => d.DetectedAt)
            .ToListAsync(cancellationToken);
    }

    /// <inheritdoc />
    public async Task<IReadOnlyList<PatternTracker>> GetPatternsAsync(
        RailType railType,
        string? counterparty,
        CancellationToken cancellationToken = default)
    {
        var query = _dbContext.SentinelPatternTrackers
            .Where(p => p.RailType == railType);

        if (!string.IsNullOrEmpty(counterparty))
        {
            query = query.Where(p => p.Counterparty == counterparty);
        }

        return await query
            .OrderByDescending(p => p.OccurrenceCount)
            .ToListAsync(cancellationToken);
    }

    /// <inheritdoc />
    public async Task<IReadOnlyList<PatternTracker>> GetFlaggedPatternsAsync(
        CancellationToken cancellationToken = default)
    {
        return await _dbContext.SentinelPatternTrackers
            .Where(p => p.IsFlagged)
            .OrderByDescending(p => p.OccurrenceCount)
            .ToListAsync(cancellationToken);
    }

    /// <inheritdoc />
    public async Task UpdatePatternStatisticsAsync(
        CancellationToken cancellationToken = default)
    {
        var now = DateTime.UtcNow;
        var last24h = now.AddHours(-24);
        var last7d = now.AddDays(-7);
        var last30d = now.AddDays(-30);

        var patterns = await _dbContext.SentinelPatternTrackers.ToListAsync(cancellationToken);

        foreach (var pattern in patterns)
        {
            // Get sample transaction IDs
            var sampleIds = string.IsNullOrEmpty(pattern.SampleTransactionIdsJson)
                ? new List<Guid>()
                : JsonSerializer.Deserialize<List<Guid>>(pattern.SampleTransactionIdsJson) ?? new List<Guid>();

            // Count occurrences in time windows (simplified - in production would query events)
            // For now, estimate based on occurrence rate
            var daysSinceFirst = (now - pattern.FirstOccurrenceAt).TotalDays;
            if (daysSinceFirst > 0)
            {
                var dailyRate = pattern.OccurrenceCount / daysSinceFirst;
                pattern.Occurrences24h = (int)Math.Min(dailyRate, pattern.OccurrenceCount);
                pattern.Occurrences7d = (int)Math.Min(dailyRate * 7, pattern.OccurrenceCount);
                pattern.Occurrences30d = (int)Math.Min(dailyRate * 30, pattern.OccurrenceCount);
                pattern.DelayFrequency = dailyRate;
            }

            // Calculate trend
            if (pattern.Occurrences7d > 0 && pattern.Occurrences30d > 0)
            {
                var weeklyRate = pattern.Occurrences7d / 7.0;
                var monthlyRate = pattern.Occurrences30d / 30.0;

                if (weeklyRate > monthlyRate * 1.2)
                {
                    pattern.TrendDirection = 1; // Increasing
                    pattern.TrendPercentage7d = ((weeklyRate - monthlyRate) / monthlyRate) * 100;
                }
                else if (weeklyRate < monthlyRate * 0.8)
                {
                    pattern.TrendDirection = -1; // Decreasing
                    pattern.TrendPercentage7d = ((weeklyRate - monthlyRate) / monthlyRate) * 100;
                }
                else
                {
                    pattern.TrendDirection = 0; // Stable
                    pattern.TrendPercentage7d = 0;
                }
            }

            pattern.UpdatedAt = now;
        }

        await _dbContext.SaveChangesAsync(cancellationToken);

        _logger.LogInformation("Updated statistics for {Count} patterns", patterns.Count);
    }

    /// <inheritdoc />
    public string GetAmountBand(decimal amount)
    {
        return amount switch
        {
            < 10_000 => "0-10K",
            < 100_000 => "10K-100K",
            < 1_000_000 => "100K-1M",
            _ => "1M+"
        };
    }
}

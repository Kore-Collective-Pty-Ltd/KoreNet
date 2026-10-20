using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Transactions;
using Microsoft.Data.SqlClient;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using QuestPDF.Fluent;
using QuestPDF.Helpers;
using QuestPDF.Infrastructure;
using Sentinel.LedgerFinality.Data;
using Sentinel.LedgerFinality.Entities;
using Sentinel.LedgerFinality.Enums;
using Sentinel.LedgerFinality.Models;

namespace Sentinel.LedgerFinality.Services;

/// <summary>
/// Phase 8: Cross-Bank Pattern Correlation Service
/// Exposes systemic behavior quietly by correlating patterns across bank, corridor, account type, and delay patterns.
/// Generates PATTERN_EXPOSURE_REPORT for regulator escalation and risk weighting.
/// </summary>
public interface IPatternCorrelationService
{
    Task AnalyzeTransactionAsync(Guid transactionId);
    Task<IEnumerable<PatternTracker>> DetectPatternsAsync(string? bankCode = null, string? corridor = null);
    Task<PatternExposureReport> GenerateExposureReportAsync(PatternReportRequest request);
    Task<IEnumerable<PatternTracker>> GetActivePatternsAsync();
    Task<IEnumerable<PatternTracker>> GetPatternsForBankAsync(string bankCode);
    Task ElevateCounterpartyRiskAsync(string bankCode, int riskIncrease);
}

public class PatternCorrelationService : IPatternCorrelationService
{
    private readonly LedgerFinalityDbContext _dbContext;
    private readonly ILickSignatureService _lickService;
    private readonly ILogger<PatternCorrelationService> _logger;

    public PatternCorrelationService(
        LedgerFinalityDbContext dbContext,
        ILickSignatureService lickService,
        ILogger<PatternCorrelationService> logger)
    {
        _dbContext = dbContext;
        _lickService = lickService;
        _logger = logger;

        // Configure QuestPDF license
        QuestPDF.Settings.License = LicenseType.Community;
    }

    public async Task AnalyzeTransactionAsync(Guid transactionId)
    {
        var transaction = await _dbContext.Transactions
            .Include(t => t.StateTransitions)
            .Include(t => t.ViolationEvents)
            .Include(t => t.NarrativeLocks)
            .FirstOrDefaultAsync(t => t.Id == transactionId);

        if (transaction == null)
        {
            throw new ArgumentException($"Transaction {transactionId} not found");
        }

        // Analyze for various pattern types
        await AnalyzeSystematicDelayAsync(transaction);
        await AnalyzeCorridorDelayAsync(transaction);
        await AnalyzeAccountTypeDiscriminationAsync(transaction);
        await AnalyzeAmountThresholdDelayAsync(transaction);
        await AnalyzeTimeOfDayDelayAsync(transaction);
        await AnalyzeNarrativeManipulationAsync(transaction);

        await _dbContext.SaveChangesAsync();

        _logger.LogInformation(
            "Completed pattern analysis for transaction {TransactionId}",
            transactionId);
    }

    public async Task<IEnumerable<PatternTracker>> DetectPatternsAsync(string? bankCode = null, string? corridor = null)
    {
        var query = _dbContext.PatternTrackers.AsQueryable();

        if (!string.IsNullOrEmpty(bankCode))
        {
            query = query.Where(p => p.BankCode == bankCode);
        }

        if (!string.IsNullOrEmpty(corridor))
        {
            query = query.Where(p => p.Corridor == corridor);
        }

        return await query
            .Where(p => p.IsActive && p.ConfidenceScore >= PatternDetectionConfiguration.ConfidenceThresholdForExposure)
            .OrderByDescending(p => p.ConfidenceScore)
            .ToListAsync();
    }

    public async Task<PatternExposureReport> GenerateExposureReportAsync(PatternReportRequest request)
    {
        var patterns = await _dbContext.PatternTrackers
            .Where(p => p.IsActive)
            .Where(p => request.BankCode == null || p.BankCode == request.BankCode)
            .Where(p => request.Corridor == null || p.Corridor == request.Corridor)
            .Where(p => p.LastOccurrenceAt >= request.PeriodStart && p.LastOccurrenceAt <= request.PeriodEnd)
            .ToListAsync();

        var totalTransactions = await _dbContext.Transactions
            .Where(t => t.CreatedAt >= request.PeriodStart && t.CreatedAt <= request.PeriodEnd)
            .Where(t => request.BankCode == null || t.ReceiverBankCode == request.BankCode)
            .Where(t => request.Corridor == null || t.Corridor == request.Corridor)
            .CountAsync();

        var totalViolations = await _dbContext.ViolationEvents
            .Where(v => v.DetectedAt >= request.PeriodStart && v.DetectedAt <= request.PeriodEnd)
            .Where(v => request.BankCode == null || v.ResponsibleBankCode == request.BankCode)
            .CountAsync();

        var reportReference = $"PER-{request.BankCode ?? "ALL"}-{DateTime.UtcNow:yyyyMMddHHmmss}";

        var report = new PatternExposureReport
        {
            ReportReference = reportReference,
            Title = $"Pattern Exposure Report - {request.BankCode ?? "All Banks"} - {request.PeriodStart:yyyy-MM-dd} to {request.PeriodEnd:yyyy-MM-dd}",
            PeriodStart = request.PeriodStart,
            PeriodEnd = request.PeriodEnd,
            TargetBankCode = request.BankCode,
            TargetBankName = request.BankCode, // Would be resolved from bank registry
            TargetCorridor = request.Corridor,
            PatternCount = patterns.Count,
            TotalTransactionsAnalyzed = totalTransactions,
            TotalViolationsDetected = totalViolations,
            OverallRiskScore = CalculateOverallRiskScore(patterns),
            ExecutiveSummary = BuildExecutiveSummary(patterns, totalTransactions, totalViolations),
            PatternDetailsJson = BuildPatternDetails(patterns),
            StatisticalAnalysisJson = BuildStatisticalAnalysis(patterns, totalTransactions, totalViolations),
            RecommendationsJson = BuildRecommendations(patterns),
            ReportHash = "" // Will be computed after all content is built
        };

        // Compute report hash
        report.ReportHash = ComputeHash($"{report.ReportReference}|{report.PatternDetailsJson}|{DateTime.UtcNow:O}");

        // Generate LICK signature
        report.LickSignature = await _lickService.GenerateSignatureAsync(
            $"{report.Id}|{report.ReportReference}|{report.ReportHash}");

        // Generate PDF
        var pdfBytes = GenerateReportPdf(report, patterns);
        report.PdfBase64 = Convert.ToBase64String(pdfBytes);
        report.PdfHash = ComputeHash(report.PdfBase64);

        _dbContext.PatternExposureReports.Add(report);
        await _dbContext.SaveChangesAsync();

        _logger.LogInformation(
            "Generated pattern exposure report {ReportId} with reference {Reference}. Patterns: {PatternCount}, Risk Score: {RiskScore}",
            report.Id, reportReference, patterns.Count, report.OverallRiskScore);

        return report;
    }

    public async Task<IEnumerable<PatternTracker>> GetActivePatternsAsync()
    {
        return await _dbContext.PatternTrackers
            .Where(p => p.IsActive)
            .OrderByDescending(p => p.RiskWeight)
            .ThenByDescending(p => p.ConfidenceScore)
            .ToListAsync();
    }

    public async Task<IEnumerable<PatternTracker>> GetPatternsForBankAsync(string bankCode)
    {
        return await _dbContext.PatternTrackers
            .Where(p => p.BankCode == bankCode && p.IsActive)
            .OrderByDescending(p => p.RiskWeight)
            .ToListAsync();
    }

    public async Task ElevateCounterpartyRiskAsync(string bankCode, int riskIncrease)
    {
        var patterns = await _dbContext.PatternTrackers
            .Where(p => p.BankCode == bankCode && p.IsActive)
            .ToListAsync();

        foreach (var pattern in patterns)
        {
            pattern.RiskWeight = Math.Min(pattern.RiskWeight + riskIncrease, 10);
            if (pattern.RiskWeight >= PatternDetectionConfiguration.RiskWeightThresholdForElevation && !pattern.HasElevatedRisk)
            {
                pattern.HasElevatedRisk = true;
                pattern.RiskElevatedAt = DateTime.UtcNow;
            }
            pattern.UpdatedAt = DateTime.UtcNow;
        }

        await _dbContext.SaveChangesAsync();

        _logger.LogWarning(
            "Elevated counterparty risk for bank {BankCode} by {RiskIncrease}. Affected patterns: {Count}",
            bankCode, riskIncrease, patterns.Count);
    }

    private async Task AnalyzeSystematicDelayAsync(LedgerFinalityTransaction transaction)
    {
        if (!transaction.SettledAt.HasValue || !transaction.PostedAt.HasValue)
        {
            // Check for delay pattern even if not yet posted
            if (transaction.SettledAt.HasValue && transaction.CurrentState == LedgerState.SETTLED)
            {
                var delayMinutes = (DateTime.UtcNow - transaction.SettledAt.Value).TotalMinutes;
                if (delayMinutes > 60) // More than 1 hour delay
                {
                    await UpdateOrCreatePatternAsync(
                        PatternType.SYSTEMATIC_DELAY,
                        transaction.ReceiverBankCode,
                        null,
                        null,
                        (int)delayMinutes,
                        transaction.Id);
                }
            }
            return;
        }

        var postingDelay = (transaction.PostedAt.Value - transaction.SettledAt.Value).TotalMinutes;
        if (postingDelay > 60) // More than 1 hour delay
        {
            await UpdateOrCreatePatternAsync(
                PatternType.SYSTEMATIC_DELAY,
                transaction.ReceiverBankCode,
                null,
                null,
                (int)postingDelay,
                transaction.Id);
        }
    }

    private async Task AnalyzeCorridorDelayAsync(LedgerFinalityTransaction transaction)
    {
        if (!transaction.SettledAt.HasValue) return;

        var delayMinutes = transaction.PostedAt.HasValue
            ? (transaction.PostedAt.Value - transaction.SettledAt.Value).TotalMinutes
            : (DateTime.UtcNow - transaction.SettledAt.Value).TotalMinutes;

        if (delayMinutes > 120) // More than 2 hours delay
        {
            await UpdateOrCreatePatternAsync(
                PatternType.CORRIDOR_DELAY,
                transaction.ReceiverBankCode,
                transaction.Corridor,
                null,
                (int)delayMinutes,
                transaction.Id);
        }
    }

    private async Task AnalyzeAccountTypeDiscriminationAsync(LedgerFinalityTransaction transaction)
    {
        // Check if this account type has different treatment
        // Fetch data first, then calculate in memory (PostgreSQL compatible)
        var transactionsWithDelays = await _dbContext.Transactions
            .Where(t => t.ReceiverBankCode == transaction.ReceiverBankCode)
            .Where(t => t.SettledAt.HasValue && t.PostedAt.HasValue)
            .Select(t => new
            {
                t.AccountType,
                DelayMinutes = (t.PostedAt!.Value - t.SettledAt!.Value).TotalMinutes
            })
            .ToListAsync();

        var accountTypeDelays = transactionsWithDelays
            .GroupBy(t => t.AccountType)
            .Select(g => new
            {
                AccountType = g.Key,
                AvgDelayMinutes = g.Average(t => t.DelayMinutes)
            })
            .ToList();

        if (accountTypeDelays.Count < 2) return;

        var avgDelay = accountTypeDelays.Average(a => a.AvgDelayMinutes);
        var thisAccountDelay = accountTypeDelays.FirstOrDefault(a => a.AccountType == transaction.AccountType);

        if (thisAccountDelay != null && thisAccountDelay.AvgDelayMinutes > avgDelay * 1.5)
        {
            await UpdateOrCreatePatternAsync(
                PatternType.ACCOUNT_TYPE_DISCRIMINATION,
                transaction.ReceiverBankCode,
                null,
                transaction.AccountType,
                (int)thisAccountDelay.AvgDelayMinutes,
                transaction.Id);
        }
    }

    private async Task AnalyzeAmountThresholdDelayAsync(LedgerFinalityTransaction transaction)
    {
        // Check if high-value transactions have longer delays
        var highValueThreshold = 100000000L; // 1M in minor units

        if (transaction.AmountMinorUnits < highValueThreshold) return;

        if (!transaction.SettledAt.HasValue) return;

        var delayMinutes = transaction.PostedAt.HasValue
            ? (transaction.PostedAt.Value - transaction.SettledAt.Value).TotalMinutes
            : (DateTime.UtcNow - transaction.SettledAt.Value).TotalMinutes;

        if (delayMinutes > 240) // More than 4 hours for high-value
        {
            await UpdateOrCreatePatternAsync(
                PatternType.AMOUNT_THRESHOLD_DELAY,
                transaction.ReceiverBankCode,
                null,
                null,
                (int)delayMinutes,
                transaction.Id,
                transaction.AmountMinorUnits);
        }
    }

    private async Task AnalyzeTimeOfDayDelayAsync(LedgerFinalityTransaction transaction)
    {
        if (!transaction.SettledAt.HasValue) return;

        var settlementHour = transaction.SettledAt.Value.Hour;

        // Check for delays during specific time windows (e.g., end of day)
        if (settlementHour >= 15 && settlementHour <= 18) // 3 PM - 6 PM
        {
            var delayMinutes = transaction.PostedAt.HasValue
                ? (transaction.PostedAt.Value - transaction.SettledAt.Value).TotalMinutes
                : (DateTime.UtcNow - transaction.SettledAt.Value).TotalMinutes;

            if (delayMinutes > 180) // More than 3 hours
            {
                await UpdateOrCreatePatternAsync(
                    PatternType.TIME_OF_DAY_DELAY,
                    transaction.ReceiverBankCode,
                    null,
                    null,
                    (int)delayMinutes,
                    transaction.Id,
                    timeOfDayStart: 15,
                    timeOfDayEnd: 18);
            }
        }
    }

    private async Task AnalyzeNarrativeManipulationAsync(LedgerFinalityTransaction transaction)
    {
        var narrativesWithDrift = transaction.NarrativeLocks
            .Where(n => n.DriftDetected || n.CredibilityBreachTriggered)
            .ToList();

        if (narrativesWithDrift.Any())
        {
            await UpdateOrCreatePatternAsync(
                PatternType.NARRATIVE_MANIPULATION,
                transaction.ReceiverBankCode,
                null,
                null,
                0,
                transaction.Id);
        }
    }

    private async Task UpdateOrCreatePatternAsync(
        PatternType patternType,
        string bankCode,
        string? corridor,
        string? accountType,
        int delayMinutes,
        Guid transactionId,
        long? amountThreshold = null,
        int? timeOfDayStart = null,
        int? timeOfDayEnd = null)
    {
        var patternConfig = PatternDetectionConfiguration.PatternConfigs[patternType];
        var patternCode = $"{patternType}-{bankCode}-{corridor ?? "ALL"}-{accountType ?? "ALL"}";

        // Fast path: single-statement atomic upsert on an isolated, ambient-
        // transaction-suppressed connection. The tracker table has a handful of
        // globally shared rows; the previous EF read-modify-write held row locks
        // for the duration of the caller's entire unit of work, serializing
        // every service in the fleet behind one hot row (LCK_M_S_XACT_MODIFY
        // commit convoy). This holds the lock for one statement only.
        var atomicResult = await TryAtomicPatternIncrementAsync(
            patternCode, delayMinutes, transactionId, patternConfig.MinOccurrences);

        if (atomicResult.HasValue)
        {
            if (atomicResult.Value.NewlyExposed)
            {
                _logger.LogWarning(
                    "Pattern {PatternCode} exposed for bank {BankCode}. Occurrences: {Count}, Confidence: {Confidence}",
                    patternCode, bankCode, atomicResult.Value.OccurrenceCount, atomicResult.Value.ConfidenceScore);
            }
            return;
        }

        // Cold path: first occurrence of this pattern code — insert via EF.
        // Rare by construction (PatternCode is unique); races resolve to the
        // unique index, which surfaces as DbUpdateException at SaveChanges —
        // unchanged from prior behavior.
        {
            // Create new pattern
            var newPattern = new PatternTracker
            {
                PatternType = patternType,
                PatternCode = patternCode,
                Description = patternConfig.Description,
                BankCode = bankCode,
                BankName = bankCode, // Would be resolved from bank registry
                Corridor = corridor,
                AccountType = accountType,
                Currency = null,
                AmountThresholdMinorUnits = amountThreshold,
                TimeOfDayStart = timeOfDayStart.HasValue ? TimeSpan.FromHours(timeOfDayStart.Value) : null,
                TimeOfDayEnd = timeOfDayEnd.HasValue ? TimeSpan.FromHours(timeOfDayEnd.Value) : null,
                OccurrenceCount = 1,
                FirstOccurrenceAt = DateTime.UtcNow,
                LastOccurrenceAt = DateTime.UtcNow,
                AverageDelayMinutes = delayMinutes,
                MaxDelayMinutes = delayMinutes,
                MinDelayMinutes = delayMinutes,
                ConfidenceScore = 10,
                RiskWeight = patternConfig.BaseRiskWeight,
                ContributingTransactionIdsJson = JsonSerializer.Serialize(new List<Guid> { transactionId }),
                IsActive = true,
                RecordHash = ComputeHash($"{patternCode}|{DateTime.UtcNow:O}")
            };

            newPattern.LickSignature = await _lickService.GenerateSignatureAsync(
                $"{newPattern.Id}|{newPattern.PatternCode}|{newPattern.CreatedAt:O}");

            _dbContext.PatternTrackers.Add(newPattern);

            _logger.LogInformation(
                "Created new pattern {PatternCode} for bank {BankCode}",
                patternCode, bankCode);
        }
    }

    private readonly record struct PatternIncrementResult(
        int OccurrenceCount, int ConfidenceScore, bool NewlyExposed, bool Skipped = false);

    /// <summary>
    /// Atomically increments an existing pattern_tracker row in a single
    /// autocommit statement on a dedicated connection with the ambient
    /// transaction suppressed. Returns null when no row exists for the
    /// pattern code (caller inserts via EF).
    /// </summary>
    private async Task<PatternIncrementResult?> TryAtomicPatternIncrementAsync(
        string patternCode,
        int delayMinutes,
        Guid transactionId,
        int minOccurrences)
    {
        var connectionString = _dbContext.Database.IsRelational()
            ? _dbContext.Database.GetConnectionString()
            : null;
        if (string.IsNullOrEmpty(connectionString))
        {
            // No direct connection string — preserve prior behavior via the
            // tracked EF path rather than failing the analysis.
            var existing = await _dbContext.PatternTrackers
                .FirstOrDefaultAsync(p => p.PatternCode == patternCode);
            if (existing == null) return null;

            var now = DateTime.UtcNow;
            existing.OccurrenceCount++;
            existing.LastOccurrenceAt = now;
            existing.UpdatedAt = now;
            var currentAvg = existing.AverageDelayMinutes ?? 0;
            existing.AverageDelayMinutes =
                ((currentAvg * (existing.OccurrenceCount - 1)) + delayMinutes) / existing.OccurrenceCount;
            existing.MaxDelayMinutes = Math.Max(existing.MaxDelayMinutes ?? 0, delayMinutes);
            existing.MinDelayMinutes = Math.Min(existing.MinDelayMinutes ?? double.MaxValue, delayMinutes);
            existing.ConfidenceScore = (int)Math.Min(
                (existing.OccurrenceCount * 10) + ((existing.AverageDelayMinutes ?? 0) / 60), 100);
            var ids = JsonSerializer.Deserialize<List<Guid>>(existing.ContributingTransactionIdsJson ?? "[]") ?? new List<Guid>();
            if (!ids.Contains(transactionId))
            {
                ids.Add(transactionId);
                existing.ContributingTransactionIdsJson = JsonSerializer.Serialize(ids);
            }
            var newlyExposed = !existing.IsExposed &&
                existing.OccurrenceCount >= minOccurrences &&
                existing.ConfidenceScore >= PatternDetectionConfiguration.ConfidenceThresholdForExposure;
            if (newlyExposed)
            {
                existing.IsExposed = true;
                existing.ExposedAt = now;
            }
            return new PatternIncrementResult(existing.OccurrenceCount, existing.ConfidenceScore, newlyExposed);
        }

        // Hot-path hardening:
        // - LOCK_TIMEOUT keeps a contended hot row from parking a fleet
        //   worker thread for seconds; a lock timeout drops the increment
        //   (telemetry, not financial state) instead of joining a convoy.
        // - ContributingTransactionIdsJson is write-only and not maintained
        //   here: parsing and rewriting the blob under the row lock was the
        //   dominant per-statement cost. Cold-path insert still populates it.
        const string sql = @"
SET LOCK_TIMEOUT 750;
UPDATE t SET
    OccurrenceCount = c.NewCount,
    LastOccurrenceAt = @now,
    UpdatedAt = @now,
    AverageDelayMinutes = a.NewAvg,
    MaxDelayMinutes = CASE WHEN @delayMinutes > COALESCE(t.MaxDelayMinutes, 0) THEN CAST(@delayMinutes AS float) ELSE t.MaxDelayMinutes END,
    MinDelayMinutes = CASE WHEN @delayMinutes < COALESCE(t.MinDelayMinutes, 1.0E308) THEN CAST(@delayMinutes AS float) ELSE t.MinDelayMinutes END,
    ConfidenceScore = cf.NewConfidence,
    IsExposed = CASE WHEN t.IsExposed = 0 AND c.NewCount >= @minOccurrences AND cf.NewConfidence >= @confThreshold
                     THEN CAST(1 AS bit) ELSE t.IsExposed END,
    ExposedAt = CASE WHEN t.IsExposed = 0 AND c.NewCount >= @minOccurrences AND cf.NewConfidence >= @confThreshold
                     THEN @now ELSE t.ExposedAt END
OUTPUT inserted.OccurrenceCount, inserted.ConfidenceScore, inserted.IsExposed, deleted.IsExposed
FROM ledger_finality.pattern_trackers AS t WITH (UPDLOCK, ROWLOCK)
CROSS APPLY (SELECT t.OccurrenceCount + 1 AS NewCount) c
CROSS APPLY (SELECT ((COALESCE(t.AverageDelayMinutes, 0) * t.OccurrenceCount) + CAST(@delayMinutes AS float)) / (t.OccurrenceCount + 1) AS NewAvg) a
CROSS APPLY (SELECT CASE WHEN c.NewCount * 10 + a.NewAvg / 60.0 >= 100 THEN 100 ELSE CAST(c.NewCount * 10 + a.NewAvg / 60.0 AS int) END AS NewConfidence) cf
WHERE t.PatternCode = @patternCode;";

        var utcNow = DateTime.UtcNow;

        // Suppress any ambient transaction so this statement commits
        // immediately and cannot ride the caller's unit of work.
        using var scope = new TransactionScope(
            TransactionScopeOption.Suppress,
            TransactionScopeAsyncFlowOption.Enabled);

        // Belt-and-braces: Enlist=false makes ambient enlistment physically
        // impossible for this connection regardless of ambient state.
        var dedicatedConnectionString = new SqlConnectionStringBuilder(connectionString)
        {
            Enlist = false
        }.ConnectionString;

        await using var connection = new SqlConnection(dedicatedConnectionString);
        await connection.OpenAsync();
        await using var command = connection.CreateCommand();
        command.CommandText = sql;
        command.CommandTimeout = 15;
        command.Parameters.AddWithValue("@patternCode", patternCode);
        command.Parameters.AddWithValue("@delayMinutes", (double)delayMinutes);
        command.Parameters.AddWithValue("@now", utcNow);
        command.Parameters.AddWithValue("@minOccurrences", minOccurrences);
        command.Parameters.AddWithValue("@confThreshold", PatternDetectionConfiguration.ConfidenceThresholdForExposure);

        System.Data.Common.DbDataReader reader;
        try
        {
            reader = await command.ExecuteReaderAsync();
        }
        catch (SqlException ex) when (ex.Number == 1222)
        {
            // LOCK_TIMEOUT — a hot pattern row stayed contended past the
            // budget. Drop this increment instead of queueing behind the
            // convoy; the tracker is aggregate telemetry, not ledger state.
            // Skipped (not null) so the caller does not fall into the cold
            // insert path for a row that exists.
            _logger.LogDebug(
                "Pattern increment skipped on lock timeout for {PatternCode}",
                patternCode);
            return new PatternIncrementResult(0, 0, false, Skipped: true);
        }

        await using (reader)
        {
            if (!await reader.ReadAsync()) return null;

            var occurrenceCount = reader.GetInt32(0);
            var confidenceScore = reader.GetInt32(1);
            var isExposed = reader.GetBoolean(2);
            var wasExposed = reader.GetBoolean(3);
            scope.Complete();

            return new PatternIncrementResult(occurrenceCount, confidenceScore, isExposed && !wasExposed);
        }
    }

    private int CalculateOverallRiskScore(List<PatternTracker> patterns)
    {
        if (!patterns.Any()) return 0;

        var weightedScore = patterns.Sum(p => p.ConfidenceScore * p.RiskWeight);
        var maxPossibleScore = patterns.Count * 100 * 10; // Max confidence * max risk weight

        return (int)((weightedScore / (double)maxPossibleScore) * 100);
    }

    private string BuildExecutiveSummary(List<PatternTracker> patterns, int totalTransactions, int totalViolations)
    {
        var highRiskPatterns = patterns.Where(p => p.RiskWeight >= 7).ToList();
        var exposedPatterns = patterns.Where(p => p.IsExposed).ToList();

        return $@"EXECUTIVE SUMMARY

This Pattern Exposure Report identifies {patterns.Count} distinct behavioral patterns across the analyzed transaction set.

KEY FINDINGS:
- Total Transactions Analyzed: {totalTransactions:N0}
- Total Violations Detected: {totalViolations:N0}
- Violation Rate: {(totalTransactions > 0 ? (totalViolations * 100.0 / totalTransactions) : 0):F2}%
- High-Risk Patterns Identified: {highRiskPatterns.Count}
- Patterns Meeting Exposure Threshold: {exposedPatterns.Count}

RISK ASSESSMENT:
{(highRiskPatterns.Any() ? $"The following high-risk patterns require immediate attention:\n{string.Join("\n", highRiskPatterns.Select(p => $"- {p.PatternType}: {p.Description} (Risk Weight: {p.RiskWeight}/10)"))}" : "No high-risk patterns identified in this period.")}

PATTERN DISTRIBUTION:
{string.Join("\n", patterns.GroupBy(p => p.PatternType).Select(g => $"- {g.Key}: {g.Count()} patterns"))}

This report is auto-generated by the KoreNet Sentinel Pattern Correlation Engine.
";
    }

    private string BuildPatternDetails(List<PatternTracker> patterns)
    {
        return JsonSerializer.Serialize(patterns.Select(p => new
        {
            PatternCode = p.PatternCode,
            PatternType = p.PatternType.ToString(),
            Description = p.Description,
            BankCode = p.BankCode,
            Corridor = p.Corridor,
            AccountType = p.AccountType,
            OccurrenceCount = p.OccurrenceCount,
            AverageDelayMinutes = p.AverageDelayMinutes,
            MaxDelayMinutes = p.MaxDelayMinutes,
            MinDelayMinutes = p.MinDelayMinutes,
            ConfidenceScore = p.ConfidenceScore,
            RiskWeight = p.RiskWeight,
            IsExposed = p.IsExposed,
            FirstOccurrence = p.FirstOccurrenceAt,
            LastOccurrence = p.LastOccurrenceAt
        }).ToList(), new JsonSerializerOptions { WriteIndented = true });
    }

    private string BuildStatisticalAnalysis(List<PatternTracker> patterns, int totalTransactions, int totalViolations)
    {
        return JsonSerializer.Serialize(new
        {
            TotalPatterns = patterns.Count,
            TotalTransactions = totalTransactions,
            TotalViolations = totalViolations,
            ViolationRate = totalTransactions > 0 ? (totalViolations * 100.0 / totalTransactions) : 0,
            AverageConfidenceScore = patterns.Any() ? patterns.Average(p => p.ConfidenceScore) : 0,
            AverageRiskWeight = patterns.Any() ? patterns.Average(p => p.RiskWeight) : 0,
            PatternsByType = patterns.GroupBy(p => p.PatternType).ToDictionary(g => g.Key.ToString(), g => g.Count()),
            HighRiskPatternCount = patterns.Count(p => p.RiskWeight >= 7),
            ExposedPatternCount = patterns.Count(p => p.IsExposed)
        }, new JsonSerializerOptions { WriteIndented = true });
    }

    private string BuildRecommendations(List<PatternTracker> patterns)
    {
        var recommendations = new List<object>();

        var highRiskPatterns = patterns.Where(p => p.RiskWeight >= 7).ToList();
        if (highRiskPatterns.Any())
        {
            recommendations.Add(new
            {
                Priority = "HIGH",
                Recommendation = "Immediate regulatory escalation recommended for high-risk patterns",
                AffectedPatterns = highRiskPatterns.Select(p => p.PatternCode).ToList()
            });
        }

        var narrativePatterns = patterns.Where(p => p.PatternType == PatternType.NARRATIVE_MANIPULATION).ToList();
        if (narrativePatterns.Any())
        {
            recommendations.Add(new
            {
                Priority = "HIGH",
                Recommendation = "Investigate narrative manipulation patterns for potential fraud indicators",
                AffectedPatterns = narrativePatterns.Select(p => p.PatternCode).ToList()
            });
        }

        var systematicDelays = patterns.Where(p => p.PatternType == PatternType.SYSTEMATIC_DELAY && p.AverageDelayMinutes > 240).ToList();
        if (systematicDelays.Any())
        {
            recommendations.Add(new
            {
                Priority = "MEDIUM",
                Recommendation = "Review correspondent banking relationships for institutions with systematic delays",
                AffectedPatterns = systematicDelays.Select(p => p.PatternCode).ToList()
            });
        }

        return JsonSerializer.Serialize(recommendations, new JsonSerializerOptions { WriteIndented = true });
    }

    private byte[] GenerateReportPdf(PatternExposureReport report, List<PatternTracker> patterns)
    {
        var document = Document.Create(container =>
        {
            container.Page(page =>
            {
                page.Size(PageSizes.A4);
                page.Margin(50);
                page.DefaultTextStyle(x => x.FontSize(10));

                page.Header().Element(c => ComposeHeader(c, report));
                page.Content().Element(c => ComposeContent(c, report, patterns));
                page.Footer().Element(ComposeFooter);
            });
        });

        return document.GeneratePdf();
    }

    private void ComposeHeader(IContainer container, PatternExposureReport report)
    {
        container.Row(row =>
        {
            row.RelativeItem().Column(column =>
            {
                column.Item().Text("PATTERN EXPOSURE REPORT").Bold().FontSize(16);
                column.Item().Text(report.Title).FontSize(10);
                column.Item().Text($"Reference: {report.ReportReference}").FontSize(8);
                column.Item().Text($"Generated: {report.GeneratedAt:O}").FontSize(8);
            });
        });
    }

    private void ComposeContent(IContainer container, PatternExposureReport report, List<PatternTracker> patterns)
    {
        container.PaddingVertical(20).Column(column =>
        {
            // Executive Summary
            column.Item().Text("EXECUTIVE SUMMARY").Bold().FontSize(12);
            column.Item().Text(report.ExecutiveSummary).FontSize(9);
            column.Item().PaddingVertical(10).LineHorizontal(1);

            // Key Metrics
            column.Item().Text("KEY METRICS").Bold().FontSize(12);
            column.Item().Text($"Patterns Detected: {report.PatternCount}");
            column.Item().Text($"Transactions Analyzed: {report.TotalTransactionsAnalyzed:N0}");
            column.Item().Text($"Violations Detected: {report.TotalViolationsDetected:N0}");
            column.Item().Text($"Overall Risk Score: {report.OverallRiskScore}/100");
            column.Item().PaddingVertical(10).LineHorizontal(1);

            // Pattern Summary
            column.Item().Text("PATTERN SUMMARY").Bold().FontSize(12);
            foreach (var pattern in patterns.Take(10))
            {
                column.Item().Text($"- {pattern.PatternType}: {pattern.BankCode} ({pattern.OccurrenceCount} occurrences, Risk: {pattern.RiskWeight}/10)").FontSize(9);
            }

            // Integrity
            column.Item().PaddingVertical(10).LineHorizontal(1);
            column.Item().Text("INTEGRITY VERIFICATION").Bold().FontSize(12);
            column.Item().Text($"Report Hash: {report.ReportHash}").FontSize(8);
            column.Item().Text($"LICK Signature: {report.LickSignature}").FontSize(8);
        });
    }

    private void ComposeFooter(IContainer container)
    {
        container.AlignCenter().Text(text =>
        {
            text.Span("Page ");
            text.CurrentPageNumber();
            text.Span(" of ");
            text.TotalPages();
            text.Span(" | KoreNet Sentinel Pattern Correlation | CONFIDENTIAL");
        });
    }

    private static string ComputeHash(string data)
    {
        var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(data));
        return Convert.ToHexString(bytes).ToLowerInvariant();
    }
}

public class PatternReportRequest
{
    public DateTime PeriodStart { get; set; }
    public DateTime PeriodEnd { get; set; }
    public string? BankCode { get; set; }
    public string? Corridor { get; set; }
}

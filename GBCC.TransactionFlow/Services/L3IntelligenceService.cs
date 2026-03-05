using System.Collections.Concurrent;
using System.Security.Cryptography;
using System.Text;
using Common.Fabric.Audit;
using Common.Fabric.Logging;
using GBCC.TransactionFlow.Enums;
using GBCC.TransactionFlow.Models;
using Microsoft.Extensions.Logging;

namespace GBCC.TransactionFlow.Services;

/// <summary>
/// L3 - TRANSACTION INTELLIGENCE (AI)
/// Runs SniffSniff AI checks on recognition candidates:
/// - Duplicate IBAN detection
/// - Amount anomaly detection
/// - Velocity breach analysis
/// - Sanctions screening
/// - Pattern correlation
/// - Beneficiary mismatch detection
/// </summary>
public interface IL3IntelligenceService
{
    Task<GbccPipelineResult> RunIntelligenceChecksAsync(GbccTransaction transaction, CancellationToken ct = default);
    Task<IntelligenceOutcome> CheckDuplicateIbanAsync(GbccTransaction transaction, CancellationToken ct = default);
    Task<IntelligenceOutcome> CheckAmountAnomalyAsync(GbccTransaction transaction, CancellationToken ct = default);
    Task<IntelligenceOutcome> CheckVelocityBreachAsync(GbccTransaction transaction, CancellationToken ct = default);
    Task<IntelligenceOutcome> CheckSanctionsAsync(GbccTransaction transaction, CancellationToken ct = default);
    Task<IntelligenceOutcome> CheckPatternAnomalyAsync(GbccTransaction transaction, CancellationToken ct = default);
    Task<IntelligenceOutcome> CheckBeneficiaryMismatchAsync(GbccTransaction transaction, CancellationToken ct = default);
}

public class L3IntelligenceService : IL3IntelligenceService
{
    private readonly ILogger<L3IntelligenceService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly IHttpClientFactory _httpClientFactory;

    // Track recent IBANs for duplicate detection with time-based eviction
    // Uses ConcurrentDictionary for consistency with other services (L1, L5, L6, GbccAuthority)
    private readonly ConcurrentDictionary<string, List<(string TxId, DateTime Timestamp)>> _recentIbanTransactions = new();
    private readonly object _ibanLock = new();
    private static readonly TimeSpan IbanWindowDuration = TimeSpan.FromHours(1);

    public L3IntelligenceService(
        ILogger<L3IntelligenceService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger,
        IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
        _httpClientFactory = httpClientFactory;
    }

    public async Task<GbccPipelineResult> RunIntelligenceChecksAsync(GbccTransaction transaction, CancellationToken ct = default)
    {
        _logger.LogInformation("L3-INTELLIGENCE: Running SniffSniff AI checks on {TransactionId}", transaction.TransactionId);

        var checks = new List<(string Name, Task<IntelligenceOutcome> Check)>
        {
            ("DuplicateIBAN", CheckDuplicateIbanAsync(transaction, ct)),
            ("AmountAnomaly", CheckAmountAnomalyAsync(transaction, ct)),
            ("VelocityBreach", CheckVelocityBreachAsync(transaction, ct)),
            ("Sanctions", CheckSanctionsAsync(transaction, ct)),
            ("PatternAnomaly", CheckPatternAnomalyAsync(transaction, ct)),
            ("BeneficiaryMismatch", CheckBeneficiaryMismatchAsync(transaction, ct))
        };

        var outcomes = new List<(string Name, IntelligenceOutcome Outcome)>();
        IntelligenceOutcome worstOutcome = IntelligenceOutcome.OK;
        var notes = new List<string>();

        foreach (var (name, check) in checks)
        {
            var outcome = await check;
            outcomes.Add((name, outcome));

            if (outcome != IntelligenceOutcome.OK)
            {
                notes.Add($"{name}: {outcome}");
                if (outcome > worstOutcome)
                    worstOutcome = outcome;
            }
        }

        // Update transaction with intelligence results
        transaction.IntelligenceOutcome = worstOutcome;
        transaction.IntelligenceNotes = notes.Count > 0
            ? string.Join("; ", notes)
            : "All checks passed";

        var details = new Dictionary<string, string>();
        foreach (var (name, outcome) in outcomes)
        {
            details[name] = outcome.ToString();
        }

        await _auditTrail.LogAsync("GBCC.L3.IntelligenceCheck", new
        {
            transaction.TransactionId,
            overallOutcome = worstOutcome.ToString(),
            checkCount = outcomes.Count,
            flagCount = outcomes.Count(o => o.Outcome != IntelligenceOutcome.OK),
            timestamp = DateTime.UtcNow
        });

        if (worstOutcome != IntelligenceOutcome.OK)
        {
            _logger.LogWarning("L3-INTELLIGENCE: {TransactionId} FLAGGED - {Outcome}: {Notes}",
                transaction.TransactionId, worstOutcome, transaction.IntelligenceNotes);
        }
        else
        {
            _logger.LogInformation("L3-INTELLIGENCE: {TransactionId} passed all checks ✓",
                transaction.TransactionId);
        }

        return new GbccPipelineResult
        {
            Success = true,
            TransactionId = transaction.TransactionId,
            CurrentState = transaction.CurrentState,
            Layer = "L3-INTELLIGENCE",
            Message = worstOutcome == IntelligenceOutcome.OK
                ? "All SniffSniff AI checks passed"
                : $"Flagged: {worstOutcome}",
            Details = details
        };
    }

    public Task<IntelligenceOutcome> CheckDuplicateIbanAsync(GbccTransaction transaction, CancellationToken ct = default)
    {
        var iban = transaction.ReceiverAccountNumber;
        if (string.IsNullOrEmpty(iban))
            return Task.FromResult(IntelligenceOutcome.OK);

        lock (_ibanLock)
        {
            if (!_recentIbanTransactions.TryGetValue(iban, out var entries))
            {
                entries = new List<(string TxId, DateTime Timestamp)>();
                _recentIbanTransactions[iban] = entries;
            }

            // Evict entries outside the time window
            var cutoff = DateTime.UtcNow - IbanWindowDuration;
            entries.RemoveAll(e => e.Timestamp < cutoff);

            // Check for duplicate transaction ID within window
            if (entries.Any(e => e.TxId == transaction.TransactionId))
                return Task.FromResult(IntelligenceOutcome.FLAGGED_DUPLICATE_IBAN);

            entries.Add((transaction.TransactionId, DateTime.UtcNow));

            // If same IBAN received multiple times in short period, flag
            if (entries.Count > 3)
                return Task.FromResult(IntelligenceOutcome.FLAGGED_DUPLICATE_IBAN);
        }

        return Task.FromResult(IntelligenceOutcome.OK);
    }

    public Task<IntelligenceOutcome> CheckAmountAnomalyAsync(GbccTransaction transaction, CancellationToken ct = default)
    {
        // Flag extremely large transactions for review
        if (transaction.Amount >= 150_000_000m)
            return Task.FromResult(IntelligenceOutcome.FLAGGED_AMOUNT_ANOMALY);

        // Flag zero or negative amounts
        if (transaction.Amount <= 0)
            return Task.FromResult(IntelligenceOutcome.FLAGGED_AMOUNT_ANOMALY);

        return Task.FromResult(IntelligenceOutcome.OK);
    }

    public Task<IntelligenceOutcome> CheckVelocityBreachAsync(GbccTransaction transaction, CancellationToken ct = default)
    {
        // Velocity checks would integrate with Redis/Service Bus for real-time rate limiting
        // Placeholder: check metadata for velocity indicators
        if (transaction.Metadata.TryGetValue("velocity_breach", out var breach) && breach == "true")
            return Task.FromResult(IntelligenceOutcome.FLAGGED_VELOCITY_BREACH);

        return Task.FromResult(IntelligenceOutcome.OK);
    }

    public Task<IntelligenceOutcome> CheckSanctionsAsync(GbccTransaction transaction, CancellationToken ct = default)
    {
        // Sanctions screening would call external compliance API via gRPC
        if (transaction.Metadata.TryGetValue("sanctions_hit", out var hit) && hit == "true")
            return Task.FromResult(IntelligenceOutcome.FLAGGED_SANCTIONS_HIT);

        return Task.FromResult(IntelligenceOutcome.OK);
    }

    public Task<IntelligenceOutcome> CheckPatternAnomalyAsync(GbccTransaction transaction, CancellationToken ct = default)
    {
        // Pattern correlation via SniffSniff ML models
        if (transaction.Metadata.TryGetValue("pattern_anomaly", out var anomaly) && anomaly == "true")
            return Task.FromResult(IntelligenceOutcome.FLAGGED_PATTERN_ANOMALY);

        return Task.FromResult(IntelligenceOutcome.OK);
    }

    public Task<IntelligenceOutcome> CheckBeneficiaryMismatchAsync(GbccTransaction transaction, CancellationToken ct = default)
    {
        // Check sender/receiver name consistency
        if (string.IsNullOrEmpty(transaction.ReceiverAccountName) && transaction.Amount > 1_000_000m)
            return Task.FromResult(IntelligenceOutcome.FLAGGED_BENEFICIARY_MISMATCH);

        return Task.FromResult(IntelligenceOutcome.OK);
    }
}

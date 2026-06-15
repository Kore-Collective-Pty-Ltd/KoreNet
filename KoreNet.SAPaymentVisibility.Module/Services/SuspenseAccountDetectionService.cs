using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using KoreNet.SAPaymentVisibility.Module.Data;
using KoreNet.SAPaymentVisibility.Module.Models;
using KoreNet.SAPaymentVisibility.Module.Telemetry;

namespace KoreNet.SAPaymentVisibility.Module.Services;

public interface ISuspenseAccountDetectionService
{
    Task<SuspenseDetectionResult> DetectAsync(string koreId, SuspenseCheckData checkData, CancellationToken ct = default);
    Task<List<SuspenseDetectionRecord>> GetUnresolvedAsync(int maxAgeHours = 72, CancellationToken ct = default);
    Task<SuspenseDetectionRecord> ResolveAsync(long detectionId, string resolutionAction, CancellationToken ct = default);
    Task RunBatchDetectionAsync(CancellationToken ct = default);
}

public sealed class SuspenseAccountDetectionService : ISuspenseAccountDetectionService
{
    private readonly SAPaymentVisibilityDbContext _db;
    private readonly ISAPaymentVisibilityStateService _stateService;
    private readonly IImmutableAuditLogger _auditLogger;
    private readonly SAVisibilityTelemetry _telemetry;
    private readonly ILogger<SuspenseAccountDetectionService> _logger;

    private static readonly HashSet<string> SuspenseIndicators = new(StringComparer.OrdinalIgnoreCase)
    {
        "SUSPENSE", "LIMBO", "FLOAT", "HOLDING", "TRANSIT", "CLEARING_SUSPENSE",
        "UNALLOCATED", "UNMATCHED", "ORPHAN", "NOSTRO_SUSPENSE", "VOSTRO_SUSPENSE",
        "GL_SUSPENSE", "PENDING_ALLOCATION", "UNCLAIMED"
    };

    public SuspenseAccountDetectionService(
        SAPaymentVisibilityDbContext db,
        ISAPaymentVisibilityStateService stateService,
        IImmutableAuditLogger auditLogger,
        SAVisibilityTelemetry telemetry,
        ILogger<SuspenseAccountDetectionService> logger)
    {
        _db = db;
        _stateService = stateService;
        _auditLogger = auditLogger;
        _telemetry = telemetry;
        _logger = logger;
    }

    public async Task<SuspenseDetectionResult> DetectAsync(
        string koreId,
        SuspenseCheckData checkData,
        CancellationToken ct = default)
    {
        _logger.LogInformation("Running suspense account detection for KoreId {KoreId}", koreId);

        var result = new SuspenseDetectionResult { KoreId = koreId };
        var reasons = new List<string>();

        if (!string.IsNullOrEmpty(checkData.PostingAccountType) &&
            SuspenseIndicators.Contains(checkData.PostingAccountType))
        {
            reasons.Add($"Posting to suspense account type: {checkData.PostingAccountType}");
        }

        if (!string.IsNullOrEmpty(checkData.PostingAccountId) &&
            IsSuspenseAccountPattern(checkData.PostingAccountId))
        {
            reasons.Add($"Account ID matches suspense pattern: {checkData.PostingAccountId}");
        }

        if (checkData.IsPosted && !checkData.IsSpendable && !checkData.HasLegalHold)
        {
            reasons.Add("POSTED but not SPENDABLE and no legal hold - funds may be in suspense");
        }

        if (checkData.DebitPosted && !checkData.CreditPosted)
        {
            reasons.Add("Debit posted without corresponding credit - one-sided posting detected");
        }

        if (checkData.SettlementConfirmed && !checkData.BeneficiaryCredited)
        {
            reasons.Add("Settlement confirmed but beneficiary not credited - funds in transit/suspense");
        }

        if (checkData.DaysSincePosting > 3 && !checkData.IsReconciled)
        {
            reasons.Add($"Posted {checkData.DaysSincePosting} days ago without reconciliation");
        }

        if (!string.IsNullOrEmpty(checkData.NarrativeText))
        {
            var narrative = checkData.NarrativeText.ToUpperInvariant();
            foreach (var indicator in SuspenseIndicators)
            {
                if (narrative.Contains(indicator))
                {
                    reasons.Add($"Narrative contains suspense indicator: {indicator}");
                    break;
                }
            }
        }

        result.SuspenseDetected = reasons.Count > 0;
        result.Reasons = reasons;

        if (result.SuspenseDetected)
        {
            var record = new SuspenseDetectionRecord
            {
                KoreId = koreId,
                SuspenseAccountId = checkData.PostingAccountId ?? "UNKNOWN",
                Amount = checkData.Amount,
                Currency = checkData.Currency,
                Reason = string.Join("; ", reasons)
            };

            _db.SuspenseDetections.Add(record);

            var entry = await _stateService.GetByKoreIdAsync(koreId, ct);
            if (entry != null)
            {
                entry.SuspenseDetected = true;
                entry.SuspenseAccountId = checkData.PostingAccountId;

                if (entry.State == SAPaymentState.POSTED || entry.State == SAPaymentState.SETTLED)
                {
                    await _stateService.TransitionAsync(koreId, SAPaymentState.SUSPENDED, "SUSPENSE_DETECTED",
                        new Dictionary<string, object>
                        {
                            ["reasons"] = string.Join("; ", reasons),
                            ["suspense_account"] = checkData.PostingAccountId ?? "UNKNOWN",
                            ["amount"] = checkData.Amount
                        }, ct);
                }
            }

            await _db.SaveChangesAsync(ct);

            result.DetectionRecordId = record.Id;
            _telemetry.RecordSuspenseDetection(checkData.PostingAccountId ?? "UNKNOWN");

            _logger.LogWarning("Suspense detected for KoreId {KoreId}: {Reasons}", koreId, string.Join("; ", reasons));
        }

        await _auditLogger.LogAsync(koreId, "SUSPENSE_DETECTION", new
        {
            result.SuspenseDetected,
            reasons,
            accountType = checkData.PostingAccountType,
            accountId = checkData.PostingAccountId,
            amount = checkData.Amount,
            isPosted = checkData.IsPosted,
            isSpendable = checkData.IsSpendable
        }, ct);

        return result;
    }

    public async Task<List<SuspenseDetectionRecord>> GetUnresolvedAsync(int maxAgeHours = 72, CancellationToken ct = default)
    {
        var cutoff = DateTime.UtcNow.AddHours(-maxAgeHours);
        return await _db.SuspenseDetections
            .Where(d => d.ResolvedAt == null && d.DetectedAt >= cutoff)
            .OrderByDescending(d => d.DetectedAt)
            .ToListAsync(ct);
    }

    public async Task<SuspenseDetectionRecord> ResolveAsync(long detectionId, string resolutionAction, CancellationToken ct = default)
    {
        var record = await _db.SuspenseDetections.FindAsync(new object[] { detectionId }, ct)
            ?? throw new InvalidOperationException($"Suspense detection {detectionId} not found");

        record.ResolvedAt = DateTime.UtcNow;
        record.ResolutionAction = resolutionAction;

        var entry = await _stateService.GetByKoreIdAsync(record.KoreId, ct);
        if (entry != null && entry.State == SAPaymentState.SUSPENDED)
        {
            await _stateService.TransitionAsync(record.KoreId, SAPaymentState.POSTED, "SUSPENSE_RESOLVED",
                new Dictionary<string, object>
                {
                    ["resolution_action"] = resolutionAction,
                    ["detection_id"] = detectionId
                }, ct);
        }

        await _db.SaveChangesAsync(ct);

        await _auditLogger.LogAsync(record.KoreId, "SUSPENSE_RESOLVED", new
        {
            detectionId,
            resolutionAction,
            suspenseAccountId = record.SuspenseAccountId,
            amount = record.Amount
        }, ct);

        _telemetry.RecordSuspenseResolution();

        return record;
    }

    public async Task RunBatchDetectionAsync(CancellationToken ct = default)
    {
        _logger.LogInformation("Starting batch suspense detection");

        var postedEntries = await _db.VisibilityEntries
            .Where(e => (e.State == SAPaymentState.POSTED || e.State == SAPaymentState.SETTLED)
                     && !e.SuspenseDetected
                     && e.UpdatedAt < DateTime.UtcNow.AddHours(-1))
            .Take(500)
            .ToListAsync(ct);

        _logger.LogInformation("Checking {Count} entries for suspense conditions", postedEntries.Count);

        foreach (var entry in postedEntries)
        {
            ct.ThrowIfCancellationRequested();

            var checkData = new SuspenseCheckData
            {
                Amount = entry.Amount,
                Currency = entry.Currency,
                IsPosted = entry.State == SAPaymentState.POSTED,
                IsSpendable = false,
                HasLegalHold = false,
                IsReconciled = entry.State == SAPaymentState.RECONCILED,
                DebitPosted = entry.LedgerPostedAt.HasValue,
                CreditPosted = entry.DebitCreditBalanced == true,
                SettlementConfirmed = entry.SettlementConfirmedAt.HasValue,
                BeneficiaryCredited = entry.DebitCreditBalanced == true,
                DaysSincePosting = entry.LedgerPostedAt.HasValue
                    ? (int)(DateTime.UtcNow - entry.LedgerPostedAt.Value).TotalDays
                    : 0
            };

            await DetectAsync(entry.KoreId, checkData, ct);
        }

        _logger.LogInformation("Batch suspense detection completed");
    }

    private static bool IsSuspenseAccountPattern(string accountId)
    {
        var upper = accountId.ToUpperInvariant();
        return upper.Contains("SUSP") || upper.Contains("LIMBO") || upper.Contains("FLOAT")
            || upper.Contains("TRANSIT") || upper.Contains("CLEARING") || upper.Contains("UNALLOC")
            || upper.StartsWith("99") || upper.StartsWith("GL-SUSP");
    }
}

public sealed class SuspenseCheckData
{
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "ZAR";
    public string? PostingAccountType { get; set; }
    public string? PostingAccountId { get; set; }
    public bool IsPosted { get; set; }
    public bool IsSpendable { get; set; }
    public bool HasLegalHold { get; set; }
    public bool IsReconciled { get; set; }
    public bool DebitPosted { get; set; }
    public bool CreditPosted { get; set; }
    public bool SettlementConfirmed { get; set; }
    public bool BeneficiaryCredited { get; set; }
    public int DaysSincePosting { get; set; }
    public string? NarrativeText { get; set; }
}

public sealed class SuspenseDetectionResult
{
    public string KoreId { get; set; } = string.Empty;
    public bool SuspenseDetected { get; set; }
    public long? DetectionRecordId { get; set; }
    public List<string> Reasons { get; set; } = new();
}

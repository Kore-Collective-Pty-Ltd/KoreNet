using System;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Sentinel.Inbound.Module.Data;
using Sentinel.Inbound.Module.Data.Entities;

namespace Sentinel.Inbound.Module.Services.ShadowMode;

/// <summary>
/// Detects Shadow Mode exit criteria from incident data.
/// Exit Criteria:
/// 1. ACK-without-POST: Bank acknowledged but funds not posted
/// 2. Visibility mismatch: Funds visible in one system but not another
/// 3. Spendability block without legal hold: Funds blocked without formal freeze
/// </summary>
public interface IExitCriteriaDetector
{
    Task<ExitCriteriaDetectionResult> DetectFromIncidentAsync(long incidentId, CancellationToken ct = default);
    Task<ExitCriteriaDetectionResult> DetectFromIncidentAsync(SentinelInboundIncidentEntity incident, CancellationToken ct = default);
    Task ScanAllActiveIncidentsAsync(CancellationToken ct = default);
}

public class ExitCriteriaDetector : IExitCriteriaDetector
{
    private readonly ILogger<ExitCriteriaDetector> _logger;
    private readonly SentinelInboundDbContext _dbContext;
    private readonly IShadowModeService _shadowModeService;

    public ExitCriteriaDetector(
        ILogger<ExitCriteriaDetector> logger,
        SentinelInboundDbContext dbContext,
        IShadowModeService shadowModeService)
    {
        _logger = logger;
        _dbContext = dbContext;
        _shadowModeService = shadowModeService;
    }

    public async Task<ExitCriteriaDetectionResult> DetectFromIncidentAsync(long incidentId, CancellationToken ct = default)
    {
        var incident = await _dbContext.Incidents.FindAsync(new object[] { incidentId }, ct);
        if (incident == null)
        {
            return new ExitCriteriaDetectionResult
            {
                Success = false,
                Error = $"Incident {incidentId} not found"
            };
        }

        return await DetectFromIncidentAsync(incident, ct);
    }

    public async Task<ExitCriteriaDetectionResult> DetectFromIncidentAsync(SentinelInboundIncidentEntity incident, CancellationToken ct = default)
    {
        var result = new ExitCriteriaDetectionResult
        {
            Success = true,
            IncidentId = incident.IncidentId,
            KoreId = incident.KoreId
        };

        if (!_shadowModeService.IsActive)
        {
            result.ShadowModeActive = false;
            return result;
        }

        result.ShadowModeActive = true;

        if (DetectAckWithoutPost(incident))
        {
            result.AckWithoutPostDetected = true;
            await _shadowModeService.RecordAckWithoutPostAsync(
                incident.IncidentId,
                incident.KoreId,
                incident.BankBrand,
                $"Settlement confirmed at {incident.SettlementConfirmedAtUtc:O} but LedgerPosted=false",
                ct);
        }

        if (DetectVisibilityMismatch(incident))
        {
            result.VisibilityMismatchDetected = true;
            await _shadowModeService.RecordVisibilityMismatchAsync(
                incident.IncidentId,
                incident.KoreId,
                "SETTLEMENT_SYSTEM",
                "CUSTOMER_LEDGER",
                $"SettlementConfirmed={incident.SettlementConfirmed}, LedgerPosted={incident.LedgerPosted}, OpsConfirmed={incident.OpsConfirmedReceived}",
                ct);
        }

        if (DetectSpendabilityBlockWithoutLegalHold(incident))
        {
            result.SpendabilityBlockDetected = true;
            await _shadowModeService.RecordSpendabilityBlockAsync(
                incident.IncidentId,
                incident.KoreId,
                DetermineBlockReason(incident),
                incident.FreezeNoticeServed,
                $"Status={incident.Status}, FreezeNoticeServed={incident.FreezeNoticeServed}",
                ct);
        }

        if (result.AnyDetected)
        {
            _logger.LogWarning(
                "SHADOW MODE EXIT CRITERIA DETECTED: IncidentId={IncidentId}, KoreId={KoreId}, " +
                "AckWithoutPost={AckWithoutPost}, VisibilityMismatch={VisibilityMismatch}, SpendabilityBlock={SpendabilityBlock}",
                incident.IncidentId, incident.KoreId,
                result.AckWithoutPostDetected, result.VisibilityMismatchDetected, result.SpendabilityBlockDetected);
        }

        return result;
    }

    public async Task ScanAllActiveIncidentsAsync(CancellationToken ct = default)
    {
        if (!_shadowModeService.IsActive)
        {
            _logger.LogInformation("Shadow Mode not active, skipping incident scan");
            return;
        }

        _logger.LogInformation("Starting Shadow Mode exit criteria scan for all active incidents");

        var activeIncidents = await _dbContext.Incidents
            .Where(i => i.IsArmed && !i.IsViolation && i.Status != IncidentStatus.ResolvedPosted)
            .ToListAsync(ct);

        var detectionCount = 0;
        foreach (var incident in activeIncidents)
        {
            var result = await DetectFromIncidentAsync(incident, ct);
            if (result.AnyDetected)
            {
                detectionCount++;
            }
        }

        _logger.LogInformation(
            "Shadow Mode exit criteria scan complete: ScannedIncidents={Scanned}, DetectionsFound={Detections}",
            activeIncidents.Count, detectionCount);
    }

    private static bool DetectAckWithoutPost(SentinelInboundIncidentEntity incident)
    {
        return incident.SettlementConfirmed &&
               incident.OpsConfirmedReceived &&
               !incident.LedgerPosted &&
               !incident.RejectReturned;
    }

    private static bool DetectVisibilityMismatch(SentinelInboundIncidentEntity incident)
    {
        return incident.SettlementConfirmed && !incident.LedgerPosted;
    }

    private static bool DetectSpendabilityBlockWithoutLegalHold(SentinelInboundIncidentEntity incident)
    {
        var isBlocked = incident.Status == IncidentStatus.Blocked ||
                        incident.Status == IncidentStatus.ComplianceHold ||
                        incident.Status == IncidentStatus.InternalReview ||
                        (incident.SettlementConfirmed && !incident.LedgerPosted && incident.IsArmed);

        return isBlocked && !incident.FreezeNoticeServed;
    }

    private static string DetermineBlockReason(SentinelInboundIncidentEntity incident)
    {
        if (incident.Status == IncidentStatus.ComplianceHold)
            return "COMPLIANCE_HOLD";
        if (incident.Status == IncidentStatus.InternalReview)
            return "INTERNAL_REVIEW";
        if (incident.Status == IncidentStatus.Blocked)
            return "BLOCKED";
        if (incident.SettlementConfirmed && !incident.LedgerPosted)
            return "SETTLEMENT_WITHOUT_POSTING";
        return "UNKNOWN";
    }
}

public class ExitCriteriaDetectionResult
{
    public bool Success { get; set; }
    public string? Error { get; set; }
    public string? IncidentId { get; set; }
    public string? KoreId { get; set; }
    public bool ShadowModeActive { get; set; }
    public bool AckWithoutPostDetected { get; set; }
    public bool VisibilityMismatchDetected { get; set; }
    public bool SpendabilityBlockDetected { get; set; }

    public bool AnyDetected => AckWithoutPostDetected || VisibilityMismatchDetected || SpendabilityBlockDetected;
}

public static class IncidentStatus
{
    public const string Pending = "PENDING";
    public const string Armed = "ARMED";
    public const string Violation = "VIOLATION";
    public const string ResolvedPosted = "RESOLVED_POSTED";
    public const string ResolvedRejected = "RESOLVED_REJECTED";
    public const string ResolvedFrozen = "RESOLVED_FROZEN";
    public const string Blocked = "BLOCKED";
    public const string ComplianceHold = "COMPLIANCE_HOLD";
    public const string InternalReview = "INTERNAL_REVIEW";
}

public static class ResolutionType
{
    public const string FundsPostedToCustomerLedger = "FUNDS_POSTED_TO_CUSTOMER_LEDGER";
    public const string FundsFormallyRejectedAndReturned = "FUNDS_FORMALLY_REJECTED_AND_RETURNED";
    public const string FormalLegalFreezeIssuedAndServed = "FORMAL_LEGAL_FREEZE_ISSUED_AND_SERVED";
}

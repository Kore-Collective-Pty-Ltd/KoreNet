using System.Text.Json;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using KoreNet.SAPaymentVisibility.Module.Configuration;
using KoreNet.SAPaymentVisibility.Module.Data;
using KoreNet.SAPaymentVisibility.Module.Models;
using KoreNet.SAPaymentVisibility.Module.Telemetry;

namespace KoreNet.SAPaymentVisibility.Module.Services;

public interface IComplianceHoldDetectionService
{
    Task<ComplianceHoldResult> DetectAndApplyHoldAsync(string koreId, ComplianceScreeningData screeningData, CancellationToken ct = default);
    Task<SAPaymentVisibilityEntry> ReleaseHoldAsync(string koreId, string releasedBy, string releaseReason, CancellationToken ct = default);
    Task<List<SAPaymentVisibilityEntry>> GetActiveHoldsAsync(CancellationToken ct = default);
    Task<List<SAPaymentVisibilityEntry>> GetOverdueHoldsAsync(int thresholdMinutes, CancellationToken ct = default);
}

public sealed class ComplianceHoldDetectionService : IComplianceHoldDetectionService
{
    private readonly SAPaymentVisibilityDbContext _db;
    private readonly ISAPaymentVisibilityStateService _stateService;
    private readonly IImmutableAuditLogger _auditLogger;
    private readonly ISAVisibilityEventPublisher _eventPublisher;
    private readonly SAVisibilityTelemetry _telemetry;
    private readonly SAPaymentVisibilityConfig _config;
    private readonly ILogger<ComplianceHoldDetectionService> _logger;

    private static readonly Dictionary<string, ComplianceHoldType> HoldTypeMap = new(StringComparer.OrdinalIgnoreCase)
    {
        ["FIC_S29"] = ComplianceHoldType.FIC_SECTION_29,
        ["FIC_SECTION_29"] = ComplianceHoldType.FIC_SECTION_29,
        ["FIC_S29A"] = ComplianceHoldType.FIC_SECTION_29A,
        ["FIC_SECTION_29A"] = ComplianceHoldType.FIC_SECTION_29A,
        ["SARB_DIRECTIVE"] = ComplianceHoldType.SARB_DIRECTIVE,
        ["SARB"] = ComplianceHoldType.SARB_DIRECTIVE,
        ["AML"] = ComplianceHoldType.AML_SCREENING,
        ["AML_SCREENING"] = ComplianceHoldType.AML_SCREENING,
        ["AML_HOLD"] = ComplianceHoldType.AML_SCREENING,
        ["PEP"] = ComplianceHoldType.PEP_MATCH,
        ["PEP_MATCH"] = ComplianceHoldType.PEP_MATCH,
        ["PEP_SCREENING"] = ComplianceHoldType.PEP_MATCH,
        ["OFAC"] = ComplianceHoldType.OFAC_SDN,
        ["OFAC_SDN"] = ComplianceHoldType.OFAC_SDN,
        ["SANCTIONS"] = ComplianceHoldType.SANCTIONS_MATCH,
        ["SANCTIONS_MATCH"] = ComplianceHoldType.SANCTIONS_MATCH,
        ["FRAUD"] = ComplianceHoldType.FRAUD_SUSPECTED,
        ["FRAUD_SUSPECTED"] = ComplianceHoldType.FRAUD_SUSPECTED,
        ["FRAUD_PENDING"] = ComplianceHoldType.FRAUD_SUSPECTED,
        ["SOURCE_OF_FUNDS"] = ComplianceHoldType.SOURCE_OF_FUNDS,
        ["SOF"] = ComplianceHoldType.SOURCE_OF_FUNDS,
        ["BENEFICIAL_OWNERSHIP"] = ComplianceHoldType.BENEFICIAL_OWNERSHIP,
        ["UBO"] = ComplianceHoldType.BENEFICIAL_OWNERSHIP,
        ["THRESHOLD"] = ComplianceHoldType.THRESHOLD_BREACH,
        ["THRESHOLD_BREACH"] = ComplianceHoldType.THRESHOLD_BREACH,
        ["OPS_REVIEW"] = ComplianceHoldType.MANUAL_OPS_REVIEW,
        ["MANUAL_REVIEW"] = ComplianceHoldType.MANUAL_OPS_REVIEW,
        ["INTERNAL_REVIEW"] = ComplianceHoldType.MANUAL_OPS_REVIEW,
    };

    public ComplianceHoldDetectionService(
        SAPaymentVisibilityDbContext db,
        ISAPaymentVisibilityStateService stateService,
        IImmutableAuditLogger auditLogger,
        ISAVisibilityEventPublisher eventPublisher,
        SAVisibilityTelemetry telemetry,
        IOptions<SAPaymentVisibilityConfig> config,
        ILogger<ComplianceHoldDetectionService> logger)
    {
        _db = db;
        _stateService = stateService;
        _auditLogger = auditLogger;
        _eventPublisher = eventPublisher;
        _telemetry = telemetry;
        _config = config.Value;
        _logger = logger;
    }

    public async Task<ComplianceHoldResult> DetectAndApplyHoldAsync(
        string koreId,
        ComplianceScreeningData screeningData,
        CancellationToken ct = default)
    {
        _logger.LogInformation("Running compliance hold detection for KoreId {KoreId}", koreId);

        var result = new ComplianceHoldResult { KoreId = koreId };

        var holdFlags = new List<ComplianceHoldFlag>();

        if (screeningData.AmlScreeningTriggered)
        {
            holdFlags.Add(new ComplianceHoldFlag
            {
                Type = ComplianceHoldType.AML_SCREENING,
                Reason = screeningData.AmlReason ?? "AML screening triggered",
                Severity = "HIGH",
                RegulatoryReference = "FIC Act Section 28A"
            });
        }

        if (screeningData.PepMatchFound)
        {
            holdFlags.Add(new ComplianceHoldFlag
            {
                Type = ComplianceHoldType.PEP_MATCH,
                Reason = screeningData.PepMatchDetails ?? "PEP match identified",
                Severity = "HIGH",
                RegulatoryReference = "FIC Act Schedule 3A"
            });
        }

        if (screeningData.OfacSdnMatch)
        {
            holdFlags.Add(new ComplianceHoldFlag
            {
                Type = ComplianceHoldType.OFAC_SDN,
                Reason = screeningData.OfacMatchDetails ?? "OFAC SDN list match",
                Severity = "CRITICAL",
                RegulatoryReference = "OFAC Regulations / FIC Act Section 26A"
            });
        }

        if (screeningData.SanctionsMatch)
        {
            holdFlags.Add(new ComplianceHoldFlag
            {
                Type = ComplianceHoldType.SANCTIONS_MATCH,
                Reason = screeningData.SanctionsDetails ?? "Sanctions list match",
                Severity = "CRITICAL",
                RegulatoryReference = "UN/EU/SARB Sanctions Directives"
            });
        }

        if (screeningData.FraudSuspected)
        {
            holdFlags.Add(new ComplianceHoldFlag
            {
                Type = ComplianceHoldType.FRAUD_SUSPECTED,
                Reason = screeningData.FraudDetails ?? "Fraud suspected",
                Severity = "CRITICAL",
                RegulatoryReference = "Prevention and Combating of Corrupt Activities Act"
            });
        }

        if (screeningData.Amount >= _config.Compliance.LargeValueThreshold)
        {
            holdFlags.Add(new ComplianceHoldFlag
            {
                Type = ComplianceHoldType.THRESHOLD_BREACH,
                Reason = $"Amount {screeningData.Amount:N2} {screeningData.Currency} exceeds threshold {_config.Compliance.LargeValueThreshold:N2}",
                Severity = "MEDIUM",
                RegulatoryReference = "FIC Act Section 28"
            });
        }

        if (!string.IsNullOrEmpty(screeningData.FicDirective))
        {
            var ficType = screeningData.FicDirective.Contains("29A", StringComparison.OrdinalIgnoreCase)
                ? ComplianceHoldType.FIC_SECTION_29A
                : ComplianceHoldType.FIC_SECTION_29;

            holdFlags.Add(new ComplianceHoldFlag
            {
                Type = ficType,
                Reason = screeningData.FicDirective,
                Severity = "CRITICAL",
                RegulatoryReference = $"FIC Act {screeningData.FicDirective}"
            });
        }

        if (!string.IsNullOrEmpty(screeningData.SarbDirective))
        {
            holdFlags.Add(new ComplianceHoldFlag
            {
                Type = ComplianceHoldType.SARB_DIRECTIVE,
                Reason = screeningData.SarbDirective,
                Severity = "CRITICAL",
                RegulatoryReference = "SARB Banking Supervision Directive"
            });
        }

        if (screeningData.SourceOfFundsRequired && !screeningData.SourceOfFundsVerified)
        {
            holdFlags.Add(new ComplianceHoldFlag
            {
                Type = ComplianceHoldType.SOURCE_OF_FUNDS,
                Reason = "Source of funds verification pending",
                Severity = "HIGH",
                RegulatoryReference = "FIC Act Section 21"
            });
        }

        result.HoldFlags = holdFlags;
        result.HoldRequired = holdFlags.Count > 0;

        if (result.HoldRequired)
        {
            var primaryHold = holdFlags.OrderByDescending(f => f.Severity switch
            {
                "CRITICAL" => 3,
                "HIGH" => 2,
                "MEDIUM" => 1,
                _ => 0
            }).First();

            result.PrimaryHoldType = primaryHold.Type;

            var entry = await _stateService.TransitionAsync(koreId, SAPaymentState.COMPLIANCE_HELD, "COMPLIANCE_HOLD_APPLIED",
                new Dictionary<string, object>
                {
                    ["hold_type"] = primaryHold.Type.ToString(),
                    ["hold_count"] = holdFlags.Count,
                    ["hold_reasons"] = string.Join("; ", holdFlags.Select(f => f.Reason)),
                    ["regulatory_references"] = string.Join("; ", holdFlags.Select(f => f.RegulatoryReference))
                }, ct);

            entry.ComplianceHoldType = primaryHold.Type;
            entry.ComplianceHoldAt = DateTime.UtcNow;
            await _db.SaveChangesAsync(ct);

            _telemetry.RecordComplianceHold(primaryHold.Type);

            if (_config.Compliance.AutoGenerateFicReport &&
                holdFlags.Any(f => f.Type is ComplianceHoldType.FIC_SECTION_29 or ComplianceHoldType.FIC_SECTION_29A
                                 or ComplianceHoldType.AML_SCREENING or ComplianceHoldType.FRAUD_SUSPECTED))
            {
                await GenerateFicReportAsync(koreId, holdFlags, screeningData, ct);
            }

            _logger.LogWarning("Compliance hold applied for KoreId {KoreId}: {HoldType} ({Count} flags)", koreId, primaryHold.Type, holdFlags.Count);
        }
        else
        {
            _logger.LogInformation("No compliance holds detected for KoreId {KoreId}", koreId);
        }

        await _auditLogger.LogAsync(koreId, "COMPLIANCE_HOLD_DETECTION", new
        {
            result.HoldRequired,
            holdFlagCount = holdFlags.Count,
            holdTypes = holdFlags.Select(f => f.Type.ToString()).ToList(),
            holdReasons = holdFlags.Select(f => f.Reason).ToList(),
            screeningData.Amount,
            screeningData.Currency
        }, ct);

        return result;
    }

    public async Task<SAPaymentVisibilityEntry> ReleaseHoldAsync(
        string koreId,
        string releasedBy,
        string releaseReason,
        CancellationToken ct = default)
    {
        _logger.LogInformation("Releasing compliance hold for KoreId {KoreId} by {ReleasedBy}", koreId, releasedBy);

        var entry = await _stateService.TransitionAsync(koreId, SAPaymentState.HOLD_RELEASED, "COMPLIANCE_HOLD_RELEASED",
            new Dictionary<string, object>
            {
                ["released_by"] = releasedBy,
                ["release_reason"] = releaseReason,
                ["released_at"] = DateTime.UtcNow.ToString("O")
            }, ct);

        entry.ComplianceHoldReleasedAt = DateTime.UtcNow;
        entry.ComplianceHoldReleasedBy = releasedBy;
        await _db.SaveChangesAsync(ct);

        _telemetry.RecordComplianceHoldRelease(entry.ComplianceHoldType ?? ComplianceHoldType.MANUAL_OPS_REVIEW);

        await _auditLogger.LogAsync(koreId, "COMPLIANCE_HOLD_RELEASED", new
        {
            releasedBy,
            releaseReason,
            holdType = entry.ComplianceHoldType?.ToString(),
            holdDuration = entry.ComplianceHoldAt.HasValue
                ? (DateTime.UtcNow - entry.ComplianceHoldAt.Value).TotalMinutes
                : 0
        }, ct);

        _logger.LogInformation("Compliance hold released for KoreId {KoreId} by {ReleasedBy}: {Reason}", koreId, releasedBy, releaseReason);

        return entry;
    }

    public async Task<List<SAPaymentVisibilityEntry>> GetActiveHoldsAsync(CancellationToken ct = default)
    {
        return await _db.VisibilityEntries
            .Where(e => e.State == SAPaymentState.COMPLIANCE_HELD)
            .OrderBy(e => e.ComplianceHoldAt)
            .ToListAsync(ct);
    }

    public async Task<List<SAPaymentVisibilityEntry>> GetOverdueHoldsAsync(int thresholdMinutes, CancellationToken ct = default)
    {
        var cutoff = DateTime.UtcNow.AddMinutes(-thresholdMinutes);
        return await _db.VisibilityEntries
            .Where(e => e.State == SAPaymentState.COMPLIANCE_HELD && e.ComplianceHoldAt < cutoff)
            .OrderBy(e => e.ComplianceHoldAt)
            .ToListAsync(ct);
    }

    public static ComplianceHoldType? MapHoldFlag(string flag)
    {
        if (string.IsNullOrWhiteSpace(flag))
            return null;
        return HoldTypeMap.TryGetValue(flag.Trim(), out var holdType) ? holdType : null;
    }

    private async Task GenerateFicReportAsync(
        string koreId,
        List<ComplianceHoldFlag> holdFlags,
        ComplianceScreeningData screeningData,
        CancellationToken ct)
    {
        _logger.LogInformation("Auto-generating FIC suspicious activity report for KoreId {KoreId}", koreId);

        await _auditLogger.LogAsync(koreId, "FIC_REPORT_GENERATED", new
        {
            reportType = "SUSPICIOUS_ACTIVITY",
            holdFlags = holdFlags.Select(f => new { type = f.Type.ToString(), f.Reason, f.RegulatoryReference }).ToList(),
            amount = screeningData.Amount,
            currency = screeningData.Currency,
            endpoint = _config.Compliance.FicReportEndpoint,
            generatedAt = DateTime.UtcNow
        }, ct);

        _telemetry.RecordFicReportGenerated();
    }
}

public sealed class ComplianceScreeningData
{
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "ZAR";
    public bool AmlScreeningTriggered { get; set; }
    public string? AmlReason { get; set; }
    public bool PepMatchFound { get; set; }
    public string? PepMatchDetails { get; set; }
    public bool OfacSdnMatch { get; set; }
    public string? OfacMatchDetails { get; set; }
    public bool SanctionsMatch { get; set; }
    public string? SanctionsDetails { get; set; }
    public bool FraudSuspected { get; set; }
    public string? FraudDetails { get; set; }
    public string? FicDirective { get; set; }
    public string? SarbDirective { get; set; }
    public bool SourceOfFundsRequired { get; set; }
    public bool SourceOfFundsVerified { get; set; }
}

public sealed class ComplianceHoldResult
{
    public string KoreId { get; set; } = string.Empty;
    public bool HoldRequired { get; set; }
    public ComplianceHoldType? PrimaryHoldType { get; set; }
    public List<ComplianceHoldFlag> HoldFlags { get; set; } = new();
}

public sealed class ComplianceHoldFlag
{
    public ComplianceHoldType Type { get; set; }
    public string Reason { get; set; } = string.Empty;
    public string Severity { get; set; } = string.Empty;
    public string RegulatoryReference { get; set; } = string.Empty;
}

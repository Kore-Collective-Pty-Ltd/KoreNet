using System;
using System.Security.Cryptography;
using System.Text;
using System.Threading.Tasks;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Fabric.Data.Data;
using Sentinel.Inbound.Module.Data.Entities;
using Sentinel.Inbound.Module.Models;

namespace Sentinel.Inbound.Module.Services;

/// <summary>
/// Violation Detector for detecting illegal third state.
/// VIOLATION RULE:
/// At slaDueAtUtc:
/// - ledgerPosted == false
/// - rejectReturned == false
/// - freezeNoticeServed == false
/// => VIOLATION
/// 
/// There are ONLY THREE lawful end states:
/// 1) FundsPostedToCustomerLedger
/// 2) FundsFormallyRejectedAndReturned
/// 3) FormalLegalFreezeIssuedAndServed
/// </summary>
public interface IViolationDetector
{
    Task<ViolationResult> CheckViolationAsync(long incidentId);
    Task<ViolationResult> CheckViolationByKoreIdAsync(string koreId);
    bool IsInViolation(SentinelInboundIncidentEntity incident);
    bool IsInLawfulEndState(SentinelInboundIncidentEntity incident);
    Task<ViolationResult> MarkViolationAsync(long incidentId);
    Task<ViolationResult> ResolveIncidentAsync(long incidentId, string resolutionType, string? notes = null);
}

public class ViolationResult
{
    public bool Success { get; set; }
    public bool IsViolation { get; set; }
    public bool IsLawfulEndState { get; set; }
    public string? Status { get; set; }
    public string? ResolutionType { get; set; }
    public DateTime? ViolationDetectedAtUtc { get; set; }
    public DateTime? ResolvedAtUtc { get; set; }
    public string? ErrorMessage { get; set; }
    public TimeSpan? TimeOverdue { get; set; }
}

public class ViolationDetector : IViolationDetector
{
    private readonly ILogger<ViolationDetector> _logger;
    private readonly FabricDbContext _dbContext;

    public ViolationDetector(
        ILogger<ViolationDetector> logger,
        FabricDbContext dbContext)
    {
        _logger = logger;
        _dbContext = dbContext;
    }

    public async Task<ViolationResult> CheckViolationAsync(long incidentId)
    {
        var incident = await _dbContext.SentinelInboundIncidents.FindAsync(incidentId);
        if (incident == null)
        {
            return new ViolationResult
            {
                Success = false,
                ErrorMessage = $"Incident {incidentId} not found"
            };
        }

        return EvaluateViolation(incident);
    }

    public async Task<ViolationResult> CheckViolationByKoreIdAsync(string koreId)
    {
        var incident = await _dbContext.SentinelInboundIncidents
            .FirstOrDefaultAsync(i => i.KoreId == koreId);

        if (incident == null)
        {
            return new ViolationResult
            {
                Success = false,
                ErrorMessage = $"Incident with KoreId {koreId} not found"
            };
        }

        return EvaluateViolation(incident);
    }

    public bool IsInViolation(SentinelInboundIncidentEntity incident)
    {
        if (!incident.IsArmed || incident.SlaDueAtUtc == null)
        {
            return false;
        }

        var now = DateTime.UtcNow;
        var slaDue = incident.SlaDueAtUtc.Value;

        if (now < slaDue)
        {
            return false;
        }

        var notPosted = !incident.LedgerPosted;
        var notRejected = !incident.RejectReturned;
        var notFrozen = !incident.FreezeNoticeServed;

        return notPosted && notRejected && notFrozen;
    }

    public bool IsInLawfulEndState(SentinelInboundIncidentEntity incident)
    {
        return incident.LedgerPosted || incident.RejectReturned || incident.FreezeNoticeServed;
    }

    public async Task<ViolationResult> MarkViolationAsync(long incidentId)
    {
        var incident = await _dbContext.SentinelInboundIncidents.FindAsync(incidentId);
        if (incident == null)
        {
            return new ViolationResult
            {
                Success = false,
                ErrorMessage = $"Incident {incidentId} not found"
            };
        }

        if (!IsInViolation(incident))
        {
            _logger.LogInformation(
                "Incident {IncidentId} is not in violation state",
                incidentId);

            return new ViolationResult
            {
                Success = true,
                IsViolation = false,
                Status = incident.Status
            };
        }

        var now = DateTime.UtcNow;
        var previousStatus = incident.Status;

        incident.IsViolation = true;
        incident.ViolationDetectedAtUtc = now;
        incident.Status = IncidentStatus.Violation;
        incident.UpdatedAtUtc = now;

        var transition = new SentinelInboundTransitionEntity
        {
            IncidentId = incident.Id,
            FromStatus = previousStatus,
            ToStatus = IncidentStatus.Violation,
            Trigger = "SLA_BREACH",
            TriggeredBy = "SYSTEM",
            Notes = $"Violation detected: SLA breached at {incident.SlaDueAtUtc:O}. " +
                    $"Funds not posted, not rejected, not frozen.",
            DataHash = ComputeTransitionHash(incident, "SLA_BREACH"),
            TransitionedAtUtc = now
        };

        _dbContext.SentinelInboundTransitions.Add(transition);

        var evidence = CreateViolationEvidence(incident);
        _dbContext.SentinelInboundEvidence.Add(evidence);

        await _dbContext.SaveChangesAsync();

        var timeOverdue = now - incident.SlaDueAtUtc!.Value;

        _logger.LogCritical(
            "VIOLATION DETECTED: IncidentId={IncidentId}, KoreId={KoreId}, " +
            "SLA Due={SlaDue}, Time Overdue={TimeOverdue}",
            incident.Id, incident.KoreId, incident.SlaDueAtUtc, timeOverdue);

        return new ViolationResult
        {
            Success = true,
            IsViolation = true,
            Status = incident.Status,
            ViolationDetectedAtUtc = now,
            TimeOverdue = timeOverdue
        };
    }

    public async Task<ViolationResult> ResolveIncidentAsync(long incidentId, string resolutionType, string? notes = null)
    {
        var incident = await _dbContext.SentinelInboundIncidents.FindAsync(incidentId);
        if (incident == null)
        {
            return new ViolationResult
            {
                Success = false,
                ErrorMessage = $"Incident {incidentId} not found"
            };
        }

        var now = DateTime.UtcNow;
        var previousStatus = incident.Status;
        string newStatus;

        switch (resolutionType)
        {
            case ResolutionType.FundsPostedToCustomerLedger:
                incident.LedgerPosted = true;
                incident.LedgerPostedAtUtc = now;
                newStatus = IncidentStatus.ResolvedPosted;
                break;

            case ResolutionType.FundsFormallyRejectedAndReturned:
                incident.RejectReturned = true;
                incident.RejectReturnedAtUtc = now;
                newStatus = IncidentStatus.ResolvedRejected;
                break;

            case ResolutionType.FormalLegalFreezeIssuedAndServed:
                incident.FreezeNoticeServed = true;
                incident.FreezeNoticeServedAtUtc = now;
                newStatus = IncidentStatus.ResolvedFrozen;
                break;

            default:
                return new ViolationResult
                {
                    Success = false,
                    ErrorMessage = $"Invalid resolution type: {resolutionType}"
                };
        }

        incident.Status = newStatus;
        incident.ResolutionType = resolutionType;
        incident.ResolvedAtUtc = now;
        incident.ResolutionNotes = notes;
        incident.UpdatedAtUtc = now;

        var transition = new SentinelInboundTransitionEntity
        {
            IncidentId = incident.Id,
            FromStatus = previousStatus,
            ToStatus = newStatus,
            Trigger = "RESOLUTION",
            TriggeredBy = "SYSTEM",
            Notes = $"Resolved: {resolutionType}. {notes}",
            DataHash = ComputeTransitionHash(incident, "RESOLUTION"),
            TransitionedAtUtc = now
        };

        _dbContext.SentinelInboundTransitions.Add(transition);

        var evidence = CreateResolutionEvidence(incident, resolutionType);
        _dbContext.SentinelInboundEvidence.Add(evidence);

        await _dbContext.SaveChangesAsync();

        _logger.LogInformation(
            "Incident resolved: IncidentId={IncidentId}, KoreId={KoreId}, " +
            "Resolution={Resolution}",
            incident.Id, incident.KoreId, resolutionType);

        return new ViolationResult
        {
            Success = true,
            IsViolation = incident.IsViolation,
            IsLawfulEndState = true,
            Status = newStatus,
            ResolutionType = resolutionType,
            ResolvedAtUtc = now
        };
    }

    private ViolationResult EvaluateViolation(SentinelInboundIncidentEntity incident)
    {
        var isViolation = IsInViolation(incident);
        var isLawfulEndState = IsInLawfulEndState(incident);

        TimeSpan? timeOverdue = null;
        if (isViolation && incident.SlaDueAtUtc.HasValue)
        {
            timeOverdue = DateTime.UtcNow - incident.SlaDueAtUtc.Value;
        }

        return new ViolationResult
        {
            Success = true,
            IsViolation = isViolation,
            IsLawfulEndState = isLawfulEndState,
            Status = incident.Status,
            ResolutionType = incident.ResolutionType,
            ViolationDetectedAtUtc = incident.ViolationDetectedAtUtc,
            ResolvedAtUtc = incident.ResolvedAtUtc,
            TimeOverdue = timeOverdue
        };
    }

    private SentinelInboundEvidenceEntity CreateViolationEvidence(SentinelInboundIncidentEntity incident)
    {
        var content = $"VIOLATION_DETECTED|{incident.Id}|{incident.KoreId}|" +
                      $"{incident.SlaDueAtUtc:O}|{DateTime.UtcNow:O}|" +
                      $"LedgerPosted={incident.LedgerPosted}|" +
                      $"RejectReturned={incident.RejectReturned}|" +
                      $"FreezeNoticeServed={incident.FreezeNoticeServed}";

        var contentHash = ComputeSha256Hash(content);
        var previousHash = GetLastEvidenceHash(incident.Id);

        return new SentinelInboundEvidenceEntity
        {
            EvidenceId = Guid.NewGuid().ToString(),
            IncidentId = incident.Id,
            EvidenceType = "VIOLATION_DETECTION",
            Description = "Violation detected: SLA breached without lawful end state",
            ContentHash = contentHash,
            PreviousHash = previousHash,
            ChainPosition = GetNextChainPosition(incident.Id),
            CollectedAtUtc = DateTime.UtcNow,
            CollectedBy = "SYSTEM"
        };
    }

    private SentinelInboundEvidenceEntity CreateResolutionEvidence(
        SentinelInboundIncidentEntity incident,
        string resolutionType)
    {
        var content = $"RESOLUTION|{incident.Id}|{incident.KoreId}|" +
                      $"{resolutionType}|{DateTime.UtcNow:O}";

        var contentHash = ComputeSha256Hash(content);
        var previousHash = GetLastEvidenceHash(incident.Id);

        return new SentinelInboundEvidenceEntity
        {
            EvidenceId = Guid.NewGuid().ToString(),
            IncidentId = incident.Id,
            EvidenceType = "RESOLUTION",
            Description = $"Incident resolved: {resolutionType}",
            ContentHash = contentHash,
            PreviousHash = previousHash,
            ChainPosition = GetNextChainPosition(incident.Id),
            CollectedAtUtc = DateTime.UtcNow,
            CollectedBy = "SYSTEM"
        };
    }

    private string? GetLastEvidenceHash(long incidentId)
    {
        var lastEvidence = _dbContext.SentinelInboundEvidence
            .Where(e => e.IncidentId == incidentId)
            .OrderByDescending(e => e.ChainPosition)
            .FirstOrDefault();

        return lastEvidence?.ContentHash;
    }

    private int GetNextChainPosition(long incidentId)
    {
        var maxPosition = _dbContext.SentinelInboundEvidence
            .Where(e => e.IncidentId == incidentId)
            .Max(e => (int?)e.ChainPosition) ?? 0;

        return maxPosition + 1;
    }

    private static string ComputeTransitionHash(SentinelInboundIncidentEntity incident, string trigger)
    {
        var data = $"{incident.Id}|{incident.Status}|{trigger}|{DateTime.UtcNow:O}";
        return ComputeSha256Hash(data);
    }

    private static string ComputeSha256Hash(string data)
    {
        var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(data));
        return Convert.ToHexString(bytes).ToLowerInvariant();
    }
}

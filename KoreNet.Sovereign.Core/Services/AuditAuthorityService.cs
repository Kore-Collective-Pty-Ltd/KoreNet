using KoreNet.Sovereign.Core.Data;
using KoreNet.Sovereign.Core.Domain;
using KoreNet.Sovereign.Core.Enums;
using KoreNet.Sovereign.Core.Interfaces;
using Microsoft.EntityFrameworkCore;
using System.Security.Cryptography;

namespace KoreNet.Sovereign.Core.Services;

public class AuditAuthorityService : IAuditAuthorityService
{
    private readonly SovereignDbContext _context;
    private readonly IConstitutionalEnforcementService _constitutionalService;

    public AuditAuthorityService(SovereignDbContext context, IConstitutionalEnforcementService constitutionalService)
    {
        _context = context;
        _constitutionalService = constitutionalService;
    }

    public async Task<AuditAuthority> GetAuthorityAsync(Guid id, CancellationToken ct = default)
    {
        return await _context.AuditAuthorities.FindAsync(new object[] { id }, ct)
            ?? throw new InvalidOperationException($"Audit authority with ID {id} not found");
    }

    public async Task<AuditAuthority> CreateAuthorityAsync(AuditAuthority authority, CancellationToken ct = default)
    {
        authority.Id = authority.Id == Guid.Empty ? new Guid(RandomNumberGenerator.GetBytes(16)) : authority.Id;
        authority.CreatedAtUtc = DateTime.UtcNow;
        authority.ModifiedAtUtc = DateTime.UtcNow;
        authority.IsActive = true;
        _context.AuditAuthorities.Add(authority);
        await _context.SaveChangesAsync(ct);
        return authority;
    }

    public async Task<AuditEngagement> GetEngagementAsync(Guid id, CancellationToken ct = default)
    {
        return await _context.AuditEngagements.FindAsync(new object[] { id }, ct)
            ?? throw new InvalidOperationException($"Audit engagement with ID {id} not found");
    }

    public async Task<AuditEngagement> CreateEngagementAsync(AuditEngagement engagement, CancellationToken ct = default)
    {
        engagement.Id = engagement.Id == Guid.Empty ? new Guid(RandomNumberGenerator.GetBytes(16)) : engagement.Id;
        engagement.CreatedAtUtc = DateTime.UtcNow;
        engagement.ModifiedAtUtc = DateTime.UtcNow;
        _context.AuditEngagements.Add(engagement);
        await _context.SaveChangesAsync(ct);
        return engagement;
    }

    public async Task<AuditEngagement> StartEngagementAsync(Guid engagementId, CancellationToken ct = default)
    {
        var engagement = await GetEngagementAsync(engagementId, ct);
        engagement.FieldworkStartUtc = DateTime.UtcNow;
        engagement.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return engagement;
    }

    public async Task<AuditEngagement> CompleteEngagementAsync(Guid engagementId, CancellationToken ct = default)
    {
        var engagement = await GetEngagementAsync(engagementId, ct);
        engagement.IsCompleted = true;
        engagement.CompletedAtUtc = DateTime.UtcNow;
        engagement.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return engagement;
    }

    public async Task<IEnumerable<AuditEngagement>> GetEngagementsByAuthorityAsync(Guid authorityId, CancellationToken ct = default)
    {
        return await _context.AuditEngagements.Where(e => e.AuditAuthorityId == authorityId).ToListAsync(ct);
    }

    public async Task<AuditFinding> GetFindingAsync(Guid id, CancellationToken ct = default)
    {
        return await _context.AuditFindings.FindAsync(new object[] { id }, ct)
            ?? throw new InvalidOperationException($"Audit finding with ID {id} not found");
    }

    public async Task<AuditFinding> RecordFindingAsync(AuditFinding finding, CancellationToken ct = default)
    {
        finding.Id = finding.Id == Guid.Empty ? new Guid(RandomNumberGenerator.GetBytes(16)) : finding.Id;
        finding.CreatedAtUtc = DateTime.UtcNow;
        finding.ModifiedAtUtc = DateTime.UtcNow;
        _context.AuditFindings.Add(finding);
        await _context.SaveChangesAsync(ct);
        return finding;
    }

    public async Task<AuditFinding> ResolveFindingAsync(Guid findingId, string resolution, CancellationToken ct = default)
    {
        var finding = await GetFindingAsync(findingId, ct);
        finding.IsRemediated = true;
        finding.RemediatedAtUtc = DateTime.UtcNow;
        finding.RemediationEvidence = resolution;
        finding.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return finding;
    }

    public async Task<IEnumerable<AuditFinding>> GetFindingsByEngagementAsync(Guid engagementId, CancellationToken ct = default)
    {
        return await _context.AuditFindings.Where(f => f.EngagementId == engagementId).ToListAsync(ct);
    }

    public async Task<IEnumerable<AuditFinding>> GetUnresolvedFindingsAsync(Guid authorityId, CancellationToken ct = default)
    {
        var engagementIds = await _context.AuditEngagements
            .Where(e => e.AuditAuthorityId == authorityId)
            .Select(e => e.Id)
            .ToListAsync(ct);
        return await _context.AuditFindings
            .Where(f => engagementIds.Contains(f.EngagementId) && !f.IsRemediated)
            .ToListAsync(ct);
    }

    public async Task<AuditReport> GetReportAsync(Guid id, CancellationToken ct = default)
    {
        return await _context.AuditReports.FindAsync(new object[] { id }, ct)
            ?? throw new InvalidOperationException($"Audit report with ID {id} not found");
    }

    public async Task<AuditReport> CreateReportAsync(AuditReport report, CancellationToken ct = default)
    {
        report.Id = report.Id == Guid.Empty ? new Guid(RandomNumberGenerator.GetBytes(16)) : report.Id;
        report.CreatedAtUtc = DateTime.UtcNow;
        report.ModifiedAtUtc = DateTime.UtcNow;
        _context.AuditReports.Add(report);
        await _context.SaveChangesAsync(ct);
        return report;
    }

    public async Task<AuditReport> PublishReportAsync(Guid reportId, CancellationToken ct = default)
    {
        var report = await GetReportAsync(reportId, ct);
        report.IsPublished = true;
        report.PublishedAtUtc = DateTime.UtcNow;
        report.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return report;
    }

    public async Task<IEnumerable<AuditReport>> GetPublishedReportsAsync(Guid authorityId, CancellationToken ct = default)
    {
        return await _context.AuditReports
            .Where(r => r.AuditAuthorityId == authorityId && r.IsPublished)
            .OrderByDescending(r => r.PublishedAtUtc)
            .ToListAsync(ct);
    }

    public async Task<ForensicInvestigation> GetInvestigationAsync(Guid id, CancellationToken ct = default)
    {
        return await _context.ForensicInvestigations.FindAsync(new object[] { id }, ct)
            ?? throw new InvalidOperationException($"Forensic investigation with ID {id} not found");
    }

    public async Task<ForensicInvestigation> InitiateInvestigationAsync(ForensicInvestigation investigation, CancellationToken ct = default)
    {
        investigation.Id = investigation.Id == Guid.Empty ? new Guid(RandomNumberGenerator.GetBytes(16)) : investigation.Id;
        investigation.InitiatedAtUtc = DateTime.UtcNow;
        investigation.CreatedAtUtc = DateTime.UtcNow;
        investigation.ModifiedAtUtc = DateTime.UtcNow;
        _context.ForensicInvestigations.Add(investigation);
        await _context.SaveChangesAsync(ct);
        return investigation;
    }

    public async Task<ForensicInvestigation> CompleteInvestigationAsync(Guid investigationId, string conclusions, CancellationToken ct = default)
    {
        var investigation = await GetInvestigationAsync(investigationId, ct);
        investigation.CompletedAtUtc = DateTime.UtcNow;
        investigation.Conclusions = conclusions;
        investigation.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return investigation;
    }

    public async Task<ForensicInvestigation> SubmitAsEvidenceAsync(Guid investigationId, string courtReference, CancellationToken ct = default)
    {
        var investigation = await GetInvestigationAsync(investigationId, ct);
        investigation.ReferredToLaw = true;
        investigation.LawEnforcementReference = courtReference;
        investigation.ReferredAtUtc = DateTime.UtcNow;
        investigation.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return investigation;
    }

    public async Task<IEnumerable<ForensicInvestigation>> GetActiveInvestigationsAsync(Guid authorityId, CancellationToken ct = default)
    {
        return await _context.ForensicInvestigations
            .Where(i => i.AuditAuthorityId == authorityId && i.CompletedAtUtc == null)
            .ToListAsync(ct);
    }

    public async Task<GovernanceAudit> GetGovernanceAuditAsync(Guid id, CancellationToken ct = default)
    {
        return await _context.GovernanceAudits.FindAsync(new object[] { id }, ct)
            ?? throw new InvalidOperationException($"Governance audit with ID {id} not found");
    }

    public async Task<GovernanceAudit> InitiateGovernanceAuditAsync(GovernanceAudit audit, CancellationToken ct = default)
    {
        audit.Id = audit.Id == Guid.Empty ? new Guid(RandomNumberGenerator.GetBytes(16)) : audit.Id;
        audit.AuditPeriodStart = DateTime.UtcNow;
        audit.CreatedAtUtc = DateTime.UtcNow;
        audit.ModifiedAtUtc = DateTime.UtcNow;
        _context.GovernanceAudits.Add(audit);
        await _context.SaveChangesAsync(ct);
        return audit;
    }

    public async Task<GovernanceAudit> CompleteGovernanceAuditAsync(Guid auditId, string findings, CancellationToken ct = default)
    {
        var audit = await GetGovernanceAuditAsync(auditId, ct);
        audit.CompletedAtUtc = DateTime.UtcNow;
        audit.Findings = findings;
        audit.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return audit;
    }

    public async Task<IEnumerable<GovernanceAudit>> GetGovernanceAuditsByEntityAsync(Guid entityId, CancellationToken ct = default)
    {
        return await _context.GovernanceAudits.Where(a => a.InstitutionId == entityId.ToString()).ToListAsync(ct);
    }
}

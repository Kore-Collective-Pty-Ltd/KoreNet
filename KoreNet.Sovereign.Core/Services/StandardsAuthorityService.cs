using KoreNet.Sovereign.Core.Data;
using KoreNet.Sovereign.Core.Domain;
using KoreNet.Sovereign.Core.Enums;
using KoreNet.Sovereign.Core.Interfaces;
using Microsoft.EntityFrameworkCore;
using System.Security.Cryptography;

namespace KoreNet.Sovereign.Core.Services;

public class StandardsAuthorityService : IStandardsAuthorityService
{
    private readonly SovereignDbContext _context;
    private readonly IConstitutionalEnforcementService _constitutionalService;

    public StandardsAuthorityService(SovereignDbContext context, IConstitutionalEnforcementService constitutionalService)
    {
        _context = context;
        _constitutionalService = constitutionalService;
    }

    public async Task<StandardsAuthority> GetAuthorityAsync(Guid id, CancellationToken ct = default)
    {
        return await _context.StandardsAuthorities.FindAsync(new object[] { id }, ct)
            ?? throw new InvalidOperationException($"Standards authority with ID {id} not found");
    }

    public async Task<StandardsAuthority> CreateAuthorityAsync(StandardsAuthority authority, CancellationToken ct = default)
    {
        authority.Id = authority.Id == Guid.Empty ? new Guid(RandomNumberGenerator.GetBytes(16)) : authority.Id;
        authority.CreatedAtUtc = DateTime.UtcNow;
        authority.ModifiedAtUtc = DateTime.UtcNow;
        authority.IsActive = true;
        _context.StandardsAuthorities.Add(authority);
        await _context.SaveChangesAsync(ct);
        return authority;
    }

    public async Task<Standard> GetStandardAsync(Guid id, CancellationToken ct = default)
    {
        return await _context.Standards.FindAsync(new object[] { id }, ct)
            ?? throw new InvalidOperationException($"Standard with ID {id} not found");
    }

    public async Task<Standard> CreateStandardAsync(Standard standard, CancellationToken ct = default)
    {
        standard.Id = standard.Id == Guid.Empty ? new Guid(RandomNumberGenerator.GetBytes(16)) : standard.Id;
        standard.CreatedAtUtc = DateTime.UtcNow;
        standard.ModifiedAtUtc = DateTime.UtcNow;
        standard.IsActive = true;
        _context.Standards.Add(standard);
        await _context.SaveChangesAsync(ct);
        return standard;
    }

    public async Task<Standard> PublishStandardAsync(Guid standardId, CancellationToken ct = default)
    {
        var standard = await GetStandardAsync(standardId, ct);
        standard.PublishedAtUtc = DateTime.UtcNow;
        standard.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return standard;
    }

    public async Task<Standard> RetireStandardAsync(Guid standardId, string reason, CancellationToken ct = default)
    {
        var standard = await GetStandardAsync(standardId, ct);
        standard.SupersededDateUtc = DateTime.UtcNow;
        standard.IsActive = false;
        standard.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return standard;
    }

    public async Task<IEnumerable<Standard>> GetStandardsByAuthorityAsync(Guid authorityId, CancellationToken ct = default)
    {
        return await _context.Standards.Where(s => s.StandardsAuthorityId == authorityId && s.IsActive).ToListAsync(ct);
    }

    public async Task<Certification> GetCertificationAsync(Guid id, CancellationToken ct = default)
    {
        return await _context.Certifications.FindAsync(new object[] { id }, ct)
            ?? throw new InvalidOperationException($"Certification with ID {id} not found");
    }

    public async Task<Certification> IssueCertificationAsync(Certification certification, CancellationToken ct = default)
    {
        certification.Id = certification.Id == Guid.Empty ? new Guid(RandomNumberGenerator.GetBytes(16)) : certification.Id;
        certification.CertificationDateUtc = DateTime.UtcNow;
        certification.Status = CertificationStatus.CERTIFIED;
        certification.CreatedAtUtc = DateTime.UtcNow;
        certification.ModifiedAtUtc = DateTime.UtcNow;
        _context.Certifications.Add(certification);
        await _context.SaveChangesAsync(ct);
        return certification;
    }

    public async Task<Certification> RevokeCertificationAsync(Guid certificationId, string reason, CancellationToken ct = default)
    {
        var certification = await GetCertificationAsync(certificationId, ct);
        certification.RevokedAtUtc = DateTime.UtcNow;
        certification.RevocationReason = reason;
        certification.Status = CertificationStatus.REVOKED;
        certification.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return certification;
    }

    public async Task<Certification> RenewCertificationAsync(Guid certificationId, DateTime newExpiryDate, CancellationToken ct = default)
    {
        var certification = await GetCertificationAsync(certificationId, ct);
        certification.ExpiryDateUtc = newExpiryDate;
        certification.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return certification;
    }

    public async Task<IEnumerable<Certification>> GetCertificationsByEntityAsync(Guid entityId, CancellationToken ct = default)
    {
        return await _context.Certifications.Where(c => c.CertifiedEntityId == entityId.ToString() && c.Status == CertificationStatus.CERTIFIED).ToListAsync(ct);
    }

    public async Task<AuditorAccreditation> GetAccreditationAsync(Guid id, CancellationToken ct = default)
    {
        return await _context.AuditorAccreditations.FindAsync(new object[] { id }, ct)
            ?? throw new InvalidOperationException($"Auditor accreditation with ID {id} not found");
    }

    public async Task<AuditorAccreditation> GrantAccreditationAsync(AuditorAccreditation accreditation, CancellationToken ct = default)
    {
        accreditation.Id = accreditation.Id == Guid.Empty ? new Guid(RandomNumberGenerator.GetBytes(16)) : accreditation.Id;
        accreditation.AccreditedDateUtc = DateTime.UtcNow;
        accreditation.Status = CertificationStatus.CERTIFIED;
        accreditation.CreatedAtUtc = DateTime.UtcNow;
        accreditation.ModifiedAtUtc = DateTime.UtcNow;
        _context.AuditorAccreditations.Add(accreditation);
        await _context.SaveChangesAsync(ct);
        return accreditation;
    }

    public async Task<AuditorAccreditation> SuspendAccreditationAsync(Guid accreditationId, string reason, CancellationToken ct = default)
    {
        var accreditation = await GetAccreditationAsync(accreditationId, ct);
        accreditation.SuspendedAtUtc = DateTime.UtcNow;
        accreditation.SuspensionReason = reason;
        accreditation.Status = CertificationStatus.SUSPENDED;
        accreditation.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return accreditation;
    }

    public async Task<AuditorAccreditation> RevokeAccreditationAsync(Guid accreditationId, string reason, CancellationToken ct = default)
    {
        var accreditation = await GetAccreditationAsync(accreditationId, ct);
        accreditation.RevokedAtUtc = DateTime.UtcNow;
        accreditation.RevocationReason = reason;
        accreditation.Status = CertificationStatus.REVOKED;
        accreditation.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return accreditation;
    }

    public async Task<IEnumerable<AuditorAccreditation>> GetActiveAccreditationsAsync(Guid authorityId, CancellationToken ct = default)
    {
        return await _context.AuditorAccreditations
            .Where(a => a.StandardsAuthorityId == authorityId && a.Status == CertificationStatus.CERTIFIED)
            .ToListAsync(ct);
    }

    public async Task<ConformityAssessment> GetAssessmentAsync(Guid id, CancellationToken ct = default)
    {
        return await _context.ConformityAssessments.FindAsync(new object[] { id }, ct)
            ?? throw new InvalidOperationException($"Conformity assessment with ID {id} not found");
    }

    public async Task<ConformityAssessment> InitiateAssessmentAsync(ConformityAssessment assessment, CancellationToken ct = default)
    {
        assessment.Id = assessment.Id == Guid.Empty ? new Guid(RandomNumberGenerator.GetBytes(16)) : assessment.Id;
        assessment.AssessmentDateUtc = DateTime.UtcNow;
        assessment.CreatedAtUtc = DateTime.UtcNow;
        _context.ConformityAssessments.Add(assessment);
        await _context.SaveChangesAsync(ct);
        return assessment;
    }

    public async Task<ConformityAssessment> CompleteAssessmentAsync(Guid assessmentId, bool isConformant, string findings, CancellationToken ct = default)
    {
        var assessment = await GetAssessmentAsync(assessmentId, ct);
        assessment.IsConformant = isConformant;
        assessment.OverallConclusion = findings;
        await _context.SaveChangesAsync(ct);
        return assessment;
    }

    public async Task<IEnumerable<ConformityAssessment>> GetAssessmentsByStandardAsync(Guid standardId, CancellationToken ct = default)
    {
        return await _context.ConformityAssessments.Where(a => a.StandardId == standardId).ToListAsync(ct);
    }
}

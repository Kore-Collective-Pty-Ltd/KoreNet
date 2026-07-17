using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using KoreNet.Ledger.Core.Domain;
using KoreNet.Ledger.Core.Enums;
using KoreNet.Ledger.Core.Interfaces;

namespace KoreNet.Ledger.Core.Data.Repositories;

public class InstitutionalIdentityRepository : IInstitutionalIdentityRepository
{
    private readonly LedgerDbContext _context;
    private readonly ILogger<InstitutionalIdentityRepository> _logger;

    public InstitutionalIdentityRepository(LedgerDbContext context, ILogger<InstitutionalIdentityRepository> logger)
    {
        _context = context;
        _logger = logger;
    }

    public async Task<InstitutionalIdentity?> GetIdentityAsync(Guid identityId, CancellationToken cancellationToken = default)
    {
        return await _context.InstitutionalIdentities
            .Include(i => i.Signatories)
            .Include(i => i.Mandates)
            .Include(i => i.RoleAssignments)
            .FirstOrDefaultAsync(i => i.Id == identityId, cancellationToken);
    }

    public async Task<InstitutionalIdentity?> GetIdentityByCodeAsync(string institutionCode, CancellationToken cancellationToken = default)
    {
        return await _context.InstitutionalIdentities
            .Include(i => i.Signatories)
            .Include(i => i.Mandates)
            .Include(i => i.RoleAssignments)
            .FirstOrDefaultAsync(i => i.InstitutionCode == institutionCode, cancellationToken);
    }

    public async Task<InstitutionalIdentity?> GetIdentityByLeiAsync(string lei, CancellationToken cancellationToken = default)
    {
        return await _context.InstitutionalIdentities
            .Include(i => i.Signatories)
            .Include(i => i.Mandates)
            .FirstOrDefaultAsync(i => i.Lei == lei, cancellationToken);
    }

    public async Task<InstitutionalIdentity?> GetIdentityByBicAsync(string bicCode, CancellationToken cancellationToken = default)
    {
        return await _context.InstitutionalIdentities
            .Include(i => i.Signatories)
            .Include(i => i.Mandates)
            .FirstOrDefaultAsync(i => i.BicCode == bicCode, cancellationToken);
    }

    public async Task<List<InstitutionalIdentity>> GetActiveIdentitiesAsync(CancellationToken cancellationToken = default)
    {
        return await _context.InstitutionalIdentities
            .Where(i => i.IsActive && !i.IsSuspended)
            .Include(i => i.Signatories.Where(s => s.IsActive && !s.IsSuspended))
            .Include(i => i.Mandates.Where(m => m.IsActive))
            .Include(i => i.RoleAssignments.Where(r => r.IsActive))
            .ToListAsync(cancellationToken);
    }

    public async Task<PagedResult<InstitutionalIdentity>> GetIdentitiesPagedAsync(IdentityFilter filter, int page = 1, int pageSize = 50, CancellationToken cancellationToken = default)
    {
        var query = _context.InstitutionalIdentities.AsQueryable();

        if (filter.IsActive.HasValue)
            query = query.Where(i => i.IsActive == filter.IsActive.Value);
        if (filter.IsSuspended.HasValue)
            query = query.Where(i => i.IsSuspended == filter.IsSuspended.Value);
        if (!string.IsNullOrEmpty(filter.Country))
            query = query.Where(i => i.Country == filter.Country);
        if (!string.IsNullOrEmpty(filter.BicCode))
            query = query.Where(i => i.BicCode == filter.BicCode);

        var totalCount = await query.CountAsync(cancellationToken);
        var items = await query
            .OrderBy(i => i.InstitutionName)
            .Skip((page - 1) * pageSize)
            .Take(pageSize)
            .ToListAsync(cancellationToken);

        return new PagedResult<InstitutionalIdentity>(items, totalCount, page, pageSize);
    }

    public async Task<List<InstitutionalIdentity>> GetIdentitiesByCountryAsync(string country, CancellationToken cancellationToken = default)
    {
        return await _context.InstitutionalIdentities
            .Where(i => i.Country == country && i.IsActive)
            .OrderBy(i => i.InstitutionName)
            .ToListAsync(cancellationToken);
    }

    public async Task<InstitutionalIdentity> CreateIdentityAsync(InstitutionalIdentity identity, CancellationToken cancellationToken = default)
    {
        identity.CreatedAtUtc = DateTime.UtcNow;
        identity.ModifiedAtUtc = DateTime.UtcNow;
        _context.InstitutionalIdentities.Add(identity);
        await _context.SaveChangesAsync(cancellationToken);
        
        _logger.LogInformation("Created institutional identity {InstitutionCode}", identity.InstitutionCode);
        return identity;
    }

    public async Task<InstitutionalIdentity> UpdateIdentityAsync(InstitutionalIdentity identity, CancellationToken cancellationToken = default)
    {
        identity.ModifiedAtUtc = DateTime.UtcNow;
        _context.InstitutionalIdentities.Update(identity);
        await _context.SaveChangesAsync(cancellationToken);
        
        _logger.LogDebug("Updated institutional identity {InstitutionCode}", identity.InstitutionCode);
        return identity;
    }

    public async Task SuspendIdentityAsync(Guid identityId, string reason, string suspendedBy, CancellationToken cancellationToken = default)
    {
        var identity = await _context.InstitutionalIdentities.FindAsync(new object[] { identityId }, cancellationToken);
        if (identity == null)
            throw new InvalidOperationException($"Identity {identityId} not found");

        identity.IsSuspended = true;
        identity.SuspendedAtUtc = DateTime.UtcNow;
        identity.SuspendedBy = suspendedBy;
        identity.SuspensionReason = reason;
        identity.ModifiedAtUtc = DateTime.UtcNow;
        
        await _context.SaveChangesAsync(cancellationToken);
        _logger.LogWarning("Suspended institutional identity {InstitutionCode} by {SuspendedBy}: {Reason}", 
            identity.InstitutionCode, suspendedBy, reason);
    }

    public async Task ReactivateIdentityAsync(Guid identityId, string reason, string reactivatedBy, CancellationToken cancellationToken = default)
    {
        var identity = await _context.InstitutionalIdentities.FindAsync(new object[] { identityId }, cancellationToken);
        if (identity == null)
            throw new InvalidOperationException($"Identity {identityId} not found");

        identity.IsSuspended = false;
        identity.SuspendedAtUtc = null;
        identity.SuspendedBy = null;
        identity.SuspensionReason = null;
        identity.ModifiedAtUtc = DateTime.UtcNow;
        
        await _context.SaveChangesAsync(cancellationToken);
        _logger.LogInformation("Reactivated institutional identity {InstitutionCode} by {ReactivatedBy}: {Reason}", 
            identity.InstitutionCode, reactivatedBy, reason);
    }

    public async Task<AuthorizedSignatory?> GetSignatoryAsync(Guid signatoryId, CancellationToken cancellationToken = default)
    {
        return await _context.AuthorizedSignatories
            .FirstOrDefaultAsync(s => s.Id == signatoryId, cancellationToken);
    }

    public async Task<AuthorizedSignatory?> GetSignatoryByUserIdAsync(Guid institutionId, string userId, CancellationToken cancellationToken = default)
    {
        return await _context.AuthorizedSignatories
            .FirstOrDefaultAsync(s => s.InstitutionId == institutionId && s.UserId == userId, cancellationToken);
    }

    public async Task<List<AuthorizedSignatory>> GetSignatoriesForInstitutionAsync(Guid institutionId, CancellationToken cancellationToken = default)
    {
        return await _context.AuthorizedSignatories
            .Where(s => s.InstitutionId == institutionId)
            .OrderBy(s => s.UserName)
            .ToListAsync(cancellationToken);
    }

    public async Task<List<AuthorizedSignatory>> GetActiveSignatoriesForInstitutionAsync(Guid institutionId, CancellationToken cancellationToken = default)
    {
        return await _context.AuthorizedSignatories
            .Where(s => s.InstitutionId == institutionId && s.IsActive && !s.IsSuspended)
            .OrderBy(s => s.UserName)
            .ToListAsync(cancellationToken);
    }

    public async Task<List<AuthorizedSignatory>> GetSignatoriesByRoleAsync(Guid institutionId, InstitutionalRole role, CancellationToken cancellationToken = default)
    {
        return await _context.AuthorizedSignatories
            .Where(s => s.InstitutionId == institutionId && s.Role == role && s.IsActive)
            .OrderBy(s => s.UserName)
            .ToListAsync(cancellationToken);
    }

    public async Task<AuthorizedSignatory> AddSignatoryAsync(AuthorizedSignatory signatory, CancellationToken cancellationToken = default)
    {
        signatory.CreatedAtUtc = DateTime.UtcNow;
        signatory.ModifiedAtUtc = DateTime.UtcNow;
        _context.AuthorizedSignatories.Add(signatory);
        await _context.SaveChangesAsync(cancellationToken);
        
        _logger.LogInformation("Added signatory {UserName} to institution {InstitutionId}", 
            signatory.UserName, signatory.InstitutionId);
        return signatory;
    }

    public async Task<AuthorizedSignatory> UpdateSignatoryAsync(AuthorizedSignatory signatory, CancellationToken cancellationToken = default)
    {
        signatory.ModifiedAtUtc = DateTime.UtcNow;
        _context.AuthorizedSignatories.Update(signatory);
        await _context.SaveChangesAsync(cancellationToken);
        
        _logger.LogDebug("Updated signatory {UserName}", signatory.UserName);
        return signatory;
    }

    public async Task SuspendSignatoryAsync(Guid signatoryId, string reason, string suspendedBy, CancellationToken cancellationToken = default)
    {
        var signatory = await _context.AuthorizedSignatories.FindAsync(new object[] { signatoryId }, cancellationToken);
        if (signatory == null)
            throw new InvalidOperationException($"Signatory {signatoryId} not found");

        signatory.IsSuspended = true;
        signatory.SuspendedAtUtc = DateTime.UtcNow;
        signatory.SuspendedBy = suspendedBy;
        signatory.SuspensionReason = reason;
        signatory.ModifiedAtUtc = DateTime.UtcNow;
        
        await _context.SaveChangesAsync(cancellationToken);
        _logger.LogWarning("Suspended signatory {UserName} by {SuspendedBy}: {Reason}", 
            signatory.UserName, suspendedBy, reason);
    }

    public async Task<SigningMandate?> GetMandateAsync(Guid mandateId, CancellationToken cancellationToken = default)
    {
        return await _context.SigningMandates
            .FirstOrDefaultAsync(m => m.Id == mandateId, cancellationToken);
    }

    public async Task<SigningMandate?> GetMandateByCodeAsync(string mandateCode, CancellationToken cancellationToken = default)
    {
        return await _context.SigningMandates
            .FirstOrDefaultAsync(m => m.MandateCode == mandateCode, cancellationToken);
    }

    public async Task<List<SigningMandate>> GetMandatesForInstitutionAsync(Guid institutionId, CancellationToken cancellationToken = default)
    {
        return await _context.SigningMandates
            .Where(m => m.InstitutionId == institutionId)
            .OrderBy(m => m.MandateCode)
            .ToListAsync(cancellationToken);
    }

    public async Task<List<SigningMandate>> GetActiveMandatesForInstitutionAsync(Guid institutionId, CancellationToken cancellationToken = default)
    {
        var now = DateTime.UtcNow;
        return await _context.SigningMandates
            .Where(m => m.InstitutionId == institutionId && m.IsActive)
            .Where(m => m.EffectiveFrom <= now)
            .Where(m => !m.EffectiveTo.HasValue || m.EffectiveTo.Value > now)
            .OrderBy(m => m.MandateCode)
            .ToListAsync(cancellationToken);
    }

    public async Task<SigningMandate?> GetApplicableMandateForAmountAsync(Guid institutionId, decimal amount, CancellationToken cancellationToken = default)
    {
        var now = DateTime.UtcNow;
        return await _context.SigningMandates
            .Where(m => m.InstitutionId == institutionId && m.IsActive)
            .Where(m => m.EffectiveFrom <= now)
            .Where(m => !m.EffectiveTo.HasValue || m.EffectiveTo.Value > now)
            .Where(m => !m.AmountThreshold.HasValue || m.AmountThreshold.Value <= amount)
            .OrderByDescending(m => m.AmountThreshold)
            .FirstOrDefaultAsync(cancellationToken);
    }

    public async Task<SigningMandate> AddMandateAsync(SigningMandate mandate, CancellationToken cancellationToken = default)
    {
        mandate.CreatedAtUtc = DateTime.UtcNow;
        _context.SigningMandates.Add(mandate);
        await _context.SaveChangesAsync(cancellationToken);
        
        _logger.LogInformation("Added mandate {MandateCode} to institution {InstitutionId}", 
            mandate.MandateCode, mandate.InstitutionId);
        return mandate;
    }

    public async Task<SigningMandate> UpdateMandateAsync(SigningMandate mandate, CancellationToken cancellationToken = default)
    {
        _context.SigningMandates.Update(mandate);
        await _context.SaveChangesAsync(cancellationToken);
        
        _logger.LogDebug("Updated mandate {MandateCode}", mandate.MandateCode);
        return mandate;
    }

    public async Task DeactivateMandateAsync(Guid mandateId, string reason, string deactivatedBy, CancellationToken cancellationToken = default)
    {
        var mandate = await _context.SigningMandates.FindAsync(new object[] { mandateId }, cancellationToken);
        if (mandate == null)
            throw new InvalidOperationException($"Mandate {mandateId} not found");

        mandate.IsActive = false;
        mandate.EffectiveTo = DateTime.UtcNow;
        
        await _context.SaveChangesAsync(cancellationToken);
        _logger.LogWarning("Deactivated mandate {MandateCode} by {DeactivatedBy}: {Reason}", 
            mandate.MandateCode, deactivatedBy, reason);
    }

    public async Task<SigningSession> CreateSigningSessionAsync(SigningSession session, CancellationToken cancellationToken = default)
    {
        session.CreatedAtUtc = DateTime.UtcNow;
        _context.SigningSessions.Add(session);
        await _context.SaveChangesAsync(cancellationToken);
        
        _logger.LogInformation("Created signing session {SessionReference}", session.SessionReference);
        return session;
    }

    public async Task<SigningSession?> GetSigningSessionAsync(Guid sessionId, CancellationToken cancellationToken = default)
    {
        return await _context.SigningSessions
            .Include(s => s.Signatures)
            .FirstOrDefaultAsync(s => s.Id == sessionId, cancellationToken);
    }

    public async Task<SigningSession?> GetSigningSessionByReferenceAsync(string sessionReference, CancellationToken cancellationToken = default)
    {
        return await _context.SigningSessions
            .Include(s => s.Signatures)
            .FirstOrDefaultAsync(s => s.SessionReference == sessionReference, cancellationToken);
    }

    public async Task<List<SigningSession>> GetPendingSigningSessionsAsync(Guid institutionId, CancellationToken cancellationToken = default)
    {
        return await _context.SigningSessions
            .Where(s => s.InstitutionId == institutionId && s.Status == SigningSessionStatus.PENDING)
            .Include(s => s.Signatures)
            .OrderByDescending(s => s.CreatedAtUtc)
            .ToListAsync(cancellationToken);
    }

    public async Task<List<SigningSession>> GetExpiredSigningSessionsAsync(CancellationToken cancellationToken = default)
    {
        var now = DateTime.UtcNow;
        return await _context.SigningSessions
            .Where(s => s.Status == SigningSessionStatus.PENDING && s.ExpiresAtUtc < now)
            .ToListAsync(cancellationToken);
    }

    public async Task<SigningSession> UpdateSigningSessionAsync(SigningSession session, CancellationToken cancellationToken = default)
    {
        _context.SigningSessions.Update(session);
        await _context.SaveChangesAsync(cancellationToken);
        
        _logger.LogDebug("Updated signing session {SessionReference}", session.SessionReference);
        return session;
    }

    public async Task AddSignatureRecordAsync(SignatureRecord record, CancellationToken cancellationToken = default)
    {
        record.SignedAtUtc = DateTime.UtcNow;
        _context.SignatureRecords.Add(record);
        await _context.SaveChangesAsync(cancellationToken);
        
        _logger.LogInformation("Added signature from {SignatoryName} to session {SessionId}", 
            record.SignatoryName, record.SessionId);
    }

    public async Task<List<SignatureRecord>> GetSignaturesForSessionAsync(Guid sessionId, CancellationToken cancellationToken = default)
    {
        return await _context.SignatureRecords
            .Where(s => s.SessionId == sessionId)
            .OrderBy(s => s.SignedAtUtc)
            .ToListAsync(cancellationToken);
    }

    public async Task<bool> ValidateDualControlAsync(Guid sessionId, CancellationToken cancellationToken = default)
    {
        var session = await _context.SigningSessions
            .Include(s => s.Signatures)
            .FirstOrDefaultAsync(s => s.Id == sessionId, cancellationToken);

        if (session == null)
            return false;

        var mandate = await _context.SigningMandates.FindAsync(new object[] { session.MandateId }, cancellationToken);
        if (mandate == null)
            return false;

        var validSignatures = session.Signatures.Count(s => s.IsValid);
        return validSignatures >= mandate.RequiredSignatures;
    }

    public async Task<RoleAssignment?> GetRoleAssignmentAsync(Guid assignmentId, CancellationToken cancellationToken = default)
    {
        return await _context.RoleAssignments
            .FirstOrDefaultAsync(r => r.Id == assignmentId, cancellationToken);
    }

    public async Task<List<RoleAssignment>> GetRoleAssignmentsForIdentityAsync(Guid identityId, CancellationToken cancellationToken = default)
    {
        return await _context.RoleAssignments
            .Where(r => r.InstitutionId == identityId)
            .OrderBy(r => r.Role)
            .ToListAsync(cancellationToken);
    }

    public async Task<List<RoleAssignment>> GetRoleAssignmentsForUserAsync(Guid institutionId, string userId, CancellationToken cancellationToken = default)
    {
        var now = DateTime.UtcNow;
        return await _context.RoleAssignments
            .Where(r => r.InstitutionId == institutionId && r.UserId == userId && r.IsActive)
            .Where(r => r.EffectiveFrom <= now)
            .Where(r => !r.EffectiveTo.HasValue || r.EffectiveTo.Value > now)
            .ToListAsync(cancellationToken);
    }

    public async Task<RoleAssignment> AddRoleAssignmentAsync(RoleAssignment assignment, CancellationToken cancellationToken = default)
    {
        assignment.CreatedAtUtc = DateTime.UtcNow;
        _context.RoleAssignments.Add(assignment);
        await _context.SaveChangesAsync(cancellationToken);
        
        _logger.LogInformation("Added role assignment {Role} for user {UserId} at institution {InstitutionId}", 
            assignment.Role, assignment.UserId, assignment.InstitutionId);
        return assignment;
    }

    public async Task<RoleAssignment> UpdateRoleAssignmentAsync(RoleAssignment assignment, CancellationToken cancellationToken = default)
    {
        _context.RoleAssignments.Update(assignment);
        await _context.SaveChangesAsync(cancellationToken);
        
        _logger.LogDebug("Updated role assignment {Id}", assignment.Id);
        return assignment;
    }

    public async Task RevokeRoleAssignmentAsync(Guid assignmentId, string reason, string revokedBy, CancellationToken cancellationToken = default)
    {
        var assignment = await _context.RoleAssignments.FindAsync(new object[] { assignmentId }, cancellationToken);
        if (assignment == null)
            throw new InvalidOperationException($"Role assignment {assignmentId} not found");

        assignment.IsActive = false;
        assignment.EffectiveTo = DateTime.UtcNow;
        assignment.RevokedBy = revokedBy;
        assignment.RevocationReason = reason;
        
        await _context.SaveChangesAsync(cancellationToken);
        _logger.LogWarning("Revoked role assignment {Id} by {RevokedBy}: {Reason}", 
            assignmentId, revokedBy, reason);
    }
}

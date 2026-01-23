using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using KoreNet.Ledger.Core.Domain;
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

    public async Task<InstitutionalIdentity?> GetIdentityAsync(Guid identityId)
    {
        return await _context.InstitutionalIdentities
            .Include(i => i.Signatories)
            .Include(i => i.Mandates)
            .Include(i => i.RoleAssignments)
            .FirstOrDefaultAsync(i => i.Id == identityId);
    }

    public async Task<InstitutionalIdentity?> GetIdentityByCodeAsync(string institutionCode)
    {
        return await _context.InstitutionalIdentities
            .Include(i => i.Signatories)
            .Include(i => i.Mandates)
            .Include(i => i.RoleAssignments)
            .FirstOrDefaultAsync(i => i.InstitutionCode == institutionCode);
    }

    public async Task<List<InstitutionalIdentity>> GetActiveIdentitiesAsync()
    {
        return await _context.InstitutionalIdentities
            .Where(i => i.IsActive && !i.IsSuspended)
            .Include(i => i.Signatories.Where(s => s.IsActive && !s.IsSuspended))
            .Include(i => i.Mandates.Where(m => m.IsActive))
            .Include(i => i.RoleAssignments.Where(r => r.IsActive))
            .ToListAsync();
    }

    public async Task<InstitutionalIdentity> CreateIdentityAsync(InstitutionalIdentity identity)
    {
        _context.InstitutionalIdentities.Add(identity);
        await _context.SaveChangesAsync();
        
        _logger.LogInformation("Created institutional identity {InstitutionCode}", identity.InstitutionCode);
        return identity;
    }

    public async Task<InstitutionalIdentity> UpdateIdentityAsync(InstitutionalIdentity identity)
    {
        identity.ModifiedAtUtc = DateTime.UtcNow;
        _context.InstitutionalIdentities.Update(identity);
        await _context.SaveChangesAsync();
        
        _logger.LogDebug("Updated institutional identity {InstitutionCode}", identity.InstitutionCode);
        return identity;
    }

    public async Task<AuthorizedSignatory?> GetSignatoryAsync(Guid signatoryId)
    {
        return await _context.AuthorizedSignatories
            .FirstOrDefaultAsync(s => s.Id == signatoryId);
    }

    public async Task<List<AuthorizedSignatory>> GetSignatoriesForInstitutionAsync(Guid institutionId)
    {
        return await _context.AuthorizedSignatories
            .Where(s => s.InstitutionId == institutionId)
            .OrderBy(s => s.UserName)
            .ToListAsync();
    }

    public async Task<AuthorizedSignatory> AddSignatoryAsync(AuthorizedSignatory signatory)
    {
        _context.AuthorizedSignatories.Add(signatory);
        await _context.SaveChangesAsync();
        
        _logger.LogInformation("Added signatory {UserName} to institution {InstitutionId}", 
            signatory.UserName, signatory.InstitutionId);
        return signatory;
    }

    public async Task<AuthorizedSignatory> UpdateSignatoryAsync(AuthorizedSignatory signatory)
    {
        signatory.ModifiedAtUtc = DateTime.UtcNow;
        _context.AuthorizedSignatories.Update(signatory);
        await _context.SaveChangesAsync();
        
        _logger.LogDebug("Updated signatory {UserName}", signatory.UserName);
        return signatory;
    }

    public async Task<SigningMandate?> GetMandateAsync(Guid mandateId)
    {
        return await _context.SigningMandates
            .FirstOrDefaultAsync(m => m.Id == mandateId);
    }

    public async Task<List<SigningMandate>> GetMandatesForInstitutionAsync(Guid institutionId)
    {
        return await _context.SigningMandates
            .Where(m => m.InstitutionId == institutionId)
            .OrderBy(m => m.MandateCode)
            .ToListAsync();
    }

    public async Task<SigningMandate> AddMandateAsync(SigningMandate mandate)
    {
        _context.SigningMandates.Add(mandate);
        await _context.SaveChangesAsync();
        
        _logger.LogInformation("Added mandate {MandateCode} to institution {InstitutionId}", 
            mandate.MandateCode, mandate.InstitutionId);
        return mandate;
    }

    public async Task<SigningSession> CreateSigningSessionAsync(SigningSession session)
    {
        _context.SigningSessions.Add(session);
        await _context.SaveChangesAsync();
        
        _logger.LogInformation("Created signing session {SessionReference}", session.SessionReference);
        return session;
    }

    public async Task<SigningSession?> GetSigningSessionAsync(Guid sessionId)
    {
        return await _context.SigningSessions
            .Include(s => s.Signatures)
            .FirstOrDefaultAsync(s => s.Id == sessionId);
    }

    public async Task<SigningSession> UpdateSigningSessionAsync(SigningSession session)
    {
        _context.SigningSessions.Update(session);
        await _context.SaveChangesAsync();
        
        _logger.LogDebug("Updated signing session {SessionReference}", session.SessionReference);
        return session;
    }

    public async Task AddSignatureRecordAsync(SignatureRecord record)
    {
        _context.SignatureRecords.Add(record);
        await _context.SaveChangesAsync();
        
        _logger.LogInformation("Added signature from {SignatoryName} to session {SessionId}", 
            record.SignatoryName, record.SessionId);
    }
}

using KoreNet.Sovereign.Core.Data;
using KoreNet.Sovereign.Core.Domain;
using KoreNet.Sovereign.Core.Enums;
using KoreNet.Sovereign.Core.Interfaces;
using Microsoft.EntityFrameworkCore;
using System.Security.Cryptography;

namespace KoreNet.Sovereign.Core.Services;

public class CustodialTrustService : ICustodialTrustService
{
    private readonly SovereignDbContext _context;

    public CustodialTrustService(SovereignDbContext context)
    {
        _context = context;
    }

    public async Task<CustodialTrust> GetTrustAsync(Guid id, CancellationToken ct = default)
    {
        return await _context.CustodialTrusts
            .Include(t => t.TitleRegistry)
            .Include(t => t.BeneficialOwnerships)
            .Include(t => t.VaultAttestations)
            .FirstOrDefaultAsync(t => t.Id == id, ct)
            ?? throw new InvalidOperationException($"Custodial trust with ID {id} not found");
    }

    public async Task<CustodialTrust> CreateTrustAsync(CustodialTrust trust, CancellationToken ct = default)
    {
        trust.Id = trust.Id == Guid.Empty ? new Guid(RandomNumberGenerator.GetBytes(16)) : trust.Id;
        trust.CreatedAtUtc = DateTime.UtcNow;
        trust.ModifiedAtUtc = DateTime.UtcNow;
        trust.EstablishedAtUtc = DateTime.UtcNow;
        trust.IsActive = true;
        _context.CustodialTrusts.Add(trust);
        await _context.SaveChangesAsync(ct);
        return trust;
    }

    public async Task<TitleRegistration> GetTitleAsync(Guid id, CancellationToken ct = default)
    {
        return await _context.TitleRegistrations.FindAsync(new object[] { id }, ct)
            ?? throw new InvalidOperationException($"Title registration with ID {id} not found");
    }

    public async Task<TitleRegistration> RegisterTitleAsync(TitleRegistration title, CancellationToken ct = default)
    {
        title.Id = title.Id == Guid.Empty ? new Guid(RandomNumberGenerator.GetBytes(16)) : title.Id;
        title.RegistrationDateUtc = DateTime.UtcNow;
        title.CreatedAtUtc = DateTime.UtcNow;
        title.ModifiedAtUtc = DateTime.UtcNow;
        title.IsActive = true;
        _context.TitleRegistrations.Add(title);
        await _context.SaveChangesAsync(ct);
        return title;
    }

    public async Task<TitleRegistration> TransferTitleAsync(Guid titleId, string newOwnerId, string newOwnerName, string reason, CancellationToken ct = default)
    {
        var title = await GetTitleAsync(titleId, ct);
        title.PreviousOwnerId = title.LegalOwnerId;
        title.PreviousOwnerName = title.LegalOwnerName;
        title.LegalOwnerId = newOwnerId;
        title.LegalOwnerName = newOwnerName;
        title.TransferDateUtc = DateTime.UtcNow;
        title.ModifiedAtUtc = DateTime.UtcNow;

        var transfer = new TitleTransfer
        {
            Id = new Guid(RandomNumberGenerator.GetBytes(16)),
            TitleRegistrationId = titleId,
            TransferorId = title.PreviousOwnerId,
            TransferorName = title.PreviousOwnerName,
            TransfereeId = newOwnerId,
            TransfereeName = newOwnerName,
            TransferReason = reason,
            TransferDateUtc = DateTime.UtcNow
        };
        _context.TitleTransfers.Add(transfer);
        await _context.SaveChangesAsync(ct);
        return title;
    }

    public async Task<TitleRegistration> CancelTitleAsync(Guid titleId, string reason, CancellationToken ct = default)
    {
        var title = await GetTitleAsync(titleId, ct);
        title.CancelledAtUtc = DateTime.UtcNow;
        title.CancellationReason = reason;
        title.IsActive = false;
        title.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return title;
    }

    public async Task<IEnumerable<TitleRegistration>> GetTitlesByOwnerAsync(string ownerId, CancellationToken ct = default)
    {
        return await _context.TitleRegistrations
            .Where(t => t.LegalOwnerId == ownerId && t.IsActive)
            .ToListAsync(ct);
    }

    public async Task<BeneficialOwnership> GetBeneficialOwnershipAsync(Guid id, CancellationToken ct = default)
    {
        return await _context.BeneficialOwnerships.FindAsync(new object[] { id }, ct)
            ?? throw new InvalidOperationException($"Beneficial ownership with ID {id} not found");
    }

    public async Task<BeneficialOwnership> RegisterBeneficialOwnershipAsync(BeneficialOwnership ownership, CancellationToken ct = default)
    {
        ownership.Id = ownership.Id == Guid.Empty ? new Guid(RandomNumberGenerator.GetBytes(16)) : ownership.Id;
        ownership.EffectiveDateUtc = DateTime.UtcNow;
        ownership.CreatedAtUtc = DateTime.UtcNow;
        ownership.ModifiedAtUtc = DateTime.UtcNow;
        ownership.IsActive = true;
        _context.BeneficialOwnerships.Add(ownership);
        await _context.SaveChangesAsync(ct);
        return ownership;
    }

    public async Task<BeneficialOwnership> TerminateBeneficialOwnershipAsync(Guid ownershipId, CancellationToken ct = default)
    {
        var ownership = await GetBeneficialOwnershipAsync(ownershipId, ct);
        ownership.TerminationDateUtc = DateTime.UtcNow;
        ownership.IsActive = false;
        ownership.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return ownership;
    }

    public async Task<IEnumerable<BeneficialOwnership>> GetBeneficialOwnershipsByAssetAsync(string assetId, CancellationToken ct = default)
    {
        return await _context.BeneficialOwnerships
            .Where(o => o.AssetId == assetId && o.IsActive)
            .ToListAsync(ct);
    }

    public async Task<VaultAttestation> GetVaultAttestationAsync(Guid id, CancellationToken ct = default)
    {
        return await _context.VaultAttestations
            .Include(v => v.AssetLines)
            .FirstOrDefaultAsync(v => v.Id == id, ct)
            ?? throw new InvalidOperationException($"Vault attestation with ID {id} not found");
    }

    public async Task<VaultAttestation> CreateVaultAttestationAsync(VaultAttestation attestation, CancellationToken ct = default)
    {
        attestation.Id = attestation.Id == Guid.Empty ? new Guid(RandomNumberGenerator.GetBytes(16)) : attestation.Id;
        attestation.AttestationDateUtc = DateTime.UtcNow;
        attestation.CreatedAtUtc = DateTime.UtcNow;
        attestation.IsPublished = false;
        _context.VaultAttestations.Add(attestation);
        await _context.SaveChangesAsync(ct);
        return attestation;
    }

    public async Task<VaultAttestation> PublishVaultAttestationAsync(Guid attestationId, CancellationToken ct = default)
    {
        var attestation = await GetVaultAttestationAsync(attestationId, ct);
        attestation.IsPublished = true;
        attestation.PublishedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return attestation;
    }

    public async Task<IEnumerable<VaultAttestation>> GetVaultAttestationsByTrustAsync(Guid trustId, CancellationToken ct = default)
    {
        return await _context.VaultAttestations
            .Where(v => v.CustodialTrustId == trustId)
            .OrderByDescending(v => v.AttestationDateUtc)
            .ToListAsync(ct);
    }

    public async Task<RehypothecationControl> GetRehypothecationControlAsync(Guid id, CancellationToken ct = default)
    {
        return await _context.RehypothecationControls.FindAsync(new object[] { id }, ct)
            ?? throw new InvalidOperationException($"Rehypothecation control with ID {id} not found");
    }

    public async Task<RehypothecationControl> CreateRehypothecationControlAsync(RehypothecationControl control, CancellationToken ct = default)
    {
        control.Id = control.Id == Guid.Empty ? new Guid(RandomNumberGenerator.GetBytes(16)) : control.Id;
        control.EffectiveDateUtc = DateTime.UtcNow;
        control.CreatedAtUtc = DateTime.UtcNow;
        control.ModifiedAtUtc = DateTime.UtcNow;
        control.IsActive = true;
        control.Status = RehypothecationStatus.PROHIBITED;
        _context.RehypothecationControls.Add(control);
        await _context.SaveChangesAsync(ct);
        return control;
    }

    public async Task<RehypothecationControl> AllowRehypothecationAsync(Guid controlId, decimal limit, string consentedBy, CancellationToken ct = default)
    {
        var control = await GetRehypothecationControlAsync(controlId, ct);
        control.RehypothecationAllowed = true;
        control.RehypothecationLimit = limit;
        control.ConsentedBy = consentedBy;
        control.ConsentDateUtc = DateTime.UtcNow;
        control.Status = RehypothecationStatus.ALLOWED_WITH_CONSENT;
        control.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return control;
    }

    public async Task<RehypothecationControl> ProhibitRehypothecationAsync(Guid controlId, CancellationToken ct = default)
    {
        var control = await GetRehypothecationControlAsync(controlId, ct);
        control.RehypothecationAllowed = false;
        control.Status = RehypothecationStatus.PROHIBITED;
        control.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return control;
    }

    public async Task<IEnumerable<RehypothecationControl>> GetRehypothecationControlsByAssetAsync(string assetId, CancellationToken ct = default)
    {
        return await _context.RehypothecationControls
            .Where(c => c.AssetId == assetId && c.IsActive)
            .ToListAsync(ct);
    }
}

using KoreNet.Sovereign.Core.Data;
using KoreNet.Sovereign.Core.Domain;
using KoreNet.Sovereign.Core.Enums;
using KoreNet.Sovereign.Core.Interfaces;
using Microsoft.EntityFrameworkCore;
using System.Security.Cryptography;

namespace KoreNet.Sovereign.Core.Services;

public class CentralBankService : ICentralBankService
{
    private readonly SovereignDbContext _context;
    private readonly IConstitutionalEnforcementService _constitutionalService;

    public CentralBankService(SovereignDbContext context, IConstitutionalEnforcementService constitutionalService)
    {
        _context = context;
        _constitutionalService = constitutionalService;
    }

    public async Task<CentralBank> GetBankAsync(Guid id, CancellationToken ct = default)
    {
        return await _context.CentralBanks.FindAsync(new object[] { id }, ct)
            ?? throw new InvalidOperationException($"Central bank with ID {id} not found");
    }

    public async Task<CentralBank> CreateBankAsync(CentralBank bank, CancellationToken ct = default)
    {
        bank.Id = bank.Id == Guid.Empty ? new Guid(RandomNumberGenerator.GetBytes(16)) : bank.Id;
        bank.CreatedAtUtc = DateTime.UtcNow;
        bank.ModifiedAtUtc = DateTime.UtcNow;
        bank.IsActive = true;
        _context.CentralBanks.Add(bank);
        await _context.SaveChangesAsync(ct);
        return bank;
    }

    public async Task<License> GetLicenseAsync(Guid id, CancellationToken ct = default)
    {
        return await _context.Licenses.FindAsync(new object[] { id }, ct)
            ?? throw new InvalidOperationException($"License with ID {id} not found");
    }

    public async Task<License> IssueLicenseAsync(License license, CancellationToken ct = default)
    {
        license.Id = license.Id == Guid.Empty ? new Guid(RandomNumberGenerator.GetBytes(16)) : license.Id;
        license.GrantedDateUtc = DateTime.UtcNow;
        license.EffectiveDateUtc = DateTime.UtcNow;
        license.Status = LicenseStatus.ACTIVE;
        license.CreatedAtUtc = DateTime.UtcNow;
        license.ModifiedAtUtc = DateTime.UtcNow;
        _context.Licenses.Add(license);
        await _context.SaveChangesAsync(ct);
        return license;
    }

    public async Task<License> SuspendLicenseAsync(Guid licenseId, string reason, CancellationToken ct = default)
    {
        var license = await GetLicenseAsync(licenseId, ct);
        license.Status = LicenseStatus.SUSPENDED;
        license.SuspendedDateUtc = DateTime.UtcNow;
        license.SuspensionReason = reason;
        license.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return license;
    }

    public async Task<License> RevokeLicenseAsync(Guid licenseId, string reason, CancellationToken ct = default)
    {
        var license = await GetLicenseAsync(licenseId, ct);
        license.Status = LicenseStatus.REVOKED;
        license.RevokedDateUtc = DateTime.UtcNow;
        license.RevocationReason = reason;
        license.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return license;
    }

    public async Task<IEnumerable<License>> GetLicensesByStatusAsync(LicenseStatus status, CancellationToken ct = default)
    {
        return await _context.Licenses.Where(l => l.Status == status).ToListAsync(ct);
    }

    public async Task<SupervisoryAction> GetSupervisionAsync(Guid id, CancellationToken ct = default)
    {
        return await _context.SupervisoryActions.FindAsync(new object[] { id }, ct)
            ?? throw new InvalidOperationException($"Supervisory action with ID {id} not found");
    }

    public async Task<SupervisoryAction> InitiateSupervisionAsync(SupervisoryAction action, CancellationToken ct = default)
    {
        action.Id = action.Id == Guid.Empty ? new Guid(RandomNumberGenerator.GetBytes(16)) : action.Id;
        action.InitiatedAtUtc = DateTime.UtcNow;
        _context.SupervisoryActions.Add(action);
        await _context.SaveChangesAsync(ct);
        return action;
    }

    public async Task<SupervisoryAction> CompleteSupervisionAsync(Guid actionId, string findings, CancellationToken ct = default)
    {
        var action = await GetSupervisionAsync(actionId, ct);
        action.CompletedAtUtc = DateTime.UtcNow;
        action.Findings = findings;
        await _context.SaveChangesAsync(ct);
        return action;
    }

    public async Task<ResolutionAction> GetResolutionAsync(Guid id, CancellationToken ct = default)
    {
        return await _context.ResolutionActions.FindAsync(new object[] { id }, ct)
            ?? throw new InvalidOperationException($"Resolution action with ID {id} not found");
    }

    public async Task<ResolutionAction> InitiateResolutionAsync(ResolutionAction action, CancellationToken ct = default)
    {
        action.Id = action.Id == Guid.Empty ? new Guid(RandomNumberGenerator.GetBytes(16)) : action.Id;
        action.InitiatedAtUtc = DateTime.UtcNow;
        _context.ResolutionActions.Add(action);
        await _context.SaveChangesAsync(ct);
        return action;
    }

    public async Task<ResolutionAction> CompleteResolutionAsync(Guid actionId, string outcome, CancellationToken ct = default)
    {
        var action = await GetResolutionAsync(actionId, ct);
        action.CompletedAtUtc = DateTime.UtcNow;
        action.ResolutionPlan = outcome;
        action.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return action;
    }

    public async Task<LenderOfLastResortFacility> GetLolrFacilityAsync(Guid id, CancellationToken ct = default)
    {
        return await _context.LolrFacilities.FindAsync(new object[] { id }, ct)
            ?? throw new InvalidOperationException($"LOLR facility with ID {id} not found");
    }

    public async Task<LenderOfLastResortFacility> CreateLolrFacilityAsync(LenderOfLastResortFacility facility, CancellationToken ct = default)
    {
        facility.Id = facility.Id == Guid.Empty ? new Guid(RandomNumberGenerator.GetBytes(16)) : facility.Id;
        facility.CreatedAtUtc = DateTime.UtcNow;
        _context.LolrFacilities.Add(facility);
        await _context.SaveChangesAsync(ct);
        return facility;
    }

    public async Task<LolrDrawdown> DrawdownLolrAsync(Guid facilityId, decimal amount, string purpose, CancellationToken ct = default)
    {
        var drawdown = new LolrDrawdown
        {
            Id = new Guid(RandomNumberGenerator.GetBytes(16)),
            FacilityId = facilityId,
            Amount = amount,
            Purpose = purpose,
            DrawdownDateUtc = DateTime.UtcNow
        };
        _context.LolrDrawdowns.Add(drawdown);
        await _context.SaveChangesAsync(ct);
        return drawdown;
    }

    public async Task<LolrRepayment> RepayLolrAsync(Guid facilityId, decimal amount, CancellationToken ct = default)
    {
        var repayment = new LolrRepayment
        {
            Id = new Guid(RandomNumberGenerator.GetBytes(16)),
            FacilityId = facilityId,
            PrincipalAmount = amount,
            InterestAmount = 0,
            RepaymentDateUtc = DateTime.UtcNow
        };
        _context.LolrRepayments.Add(repayment);
        await _context.SaveChangesAsync(ct);
        return repayment;
    }
}

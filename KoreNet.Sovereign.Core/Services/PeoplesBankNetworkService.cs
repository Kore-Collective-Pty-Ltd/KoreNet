using KoreNet.Sovereign.Core.Data;
using KoreNet.Sovereign.Core.Domain;
using KoreNet.Sovereign.Core.Enums;
using KoreNet.Sovereign.Core.Interfaces;
using Microsoft.EntityFrameworkCore;
using System.Security.Cryptography;

namespace KoreNet.Sovereign.Core.Services;

public class PeoplesBankNetworkService : IPeoplesBankNetworkService
{
    private readonly SovereignDbContext _context;

    public PeoplesBankNetworkService(SovereignDbContext context)
    {
        _context = context;
    }

    public async Task<PeoplesBankNetwork> GetNetworkAsync(Guid id, CancellationToken ct = default)
    {
        return await _context.PeoplesBankNetworks
            .Include(n => n.Members)
            .Include(n => n.Services)
            .FirstOrDefaultAsync(n => n.Id == id, ct)
            ?? throw new InvalidOperationException($"People's bank network with ID {id} not found");
    }

    public async Task<PeoplesBankNetwork> CreateNetworkAsync(PeoplesBankNetwork network, CancellationToken ct = default)
    {
        network.Id = network.Id == Guid.Empty ? new Guid(RandomNumberGenerator.GetBytes(16)) : network.Id;
        network.CreatedAtUtc = DateTime.UtcNow;
        network.ModifiedAtUtc = DateTime.UtcNow;
        network.EstablishedAtUtc = DateTime.UtcNow;
        network.IsActive = true;
        _context.PeoplesBankNetworks.Add(network);
        await _context.SaveChangesAsync(ct);
        return network;
    }

    public async Task<NetworkMember> GetMemberBankAsync(Guid id, CancellationToken ct = default)
    {
        return await _context.NetworkMembers.FindAsync(new object[] { id }, ct)
            ?? throw new InvalidOperationException($"Network member with ID {id} not found");
    }

    public async Task<NetworkMember> RegisterMemberBankAsync(NetworkMember member, CancellationToken ct = default)
    {
        member.Id = member.Id == Guid.Empty ? new Guid(RandomNumberGenerator.GetBytes(16)) : member.Id;
        member.JoinedAtUtc = DateTime.UtcNow;
        member.CreatedAtUtc = DateTime.UtcNow;
        member.ModifiedAtUtc = DateTime.UtcNow;
        member.IsActive = true;
        _context.NetworkMembers.Add(member);
        await _context.SaveChangesAsync(ct);
        return member;
    }

    public async Task<NetworkMember> ActivateMemberBankAsync(Guid memberId, CancellationToken ct = default)
    {
        var member = await GetMemberBankAsync(memberId, ct);
        member.IsActive = true;
        member.SuspendedAtUtc = null;
        member.SuspensionReason = null;
        member.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return member;
    }

    public async Task<NetworkMember> SuspendMemberBankAsync(Guid memberId, string reason, CancellationToken ct = default)
    {
        var member = await GetMemberBankAsync(memberId, ct);
        member.SuspendedAtUtc = DateTime.UtcNow;
        member.SuspensionReason = reason;
        member.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return member;
    }

    public async Task<NetworkMember> TerminateMemberBankAsync(Guid memberId, string reason, CancellationToken ct = default)
    {
        var member = await GetMemberBankAsync(memberId, ct);
        member.TerminatedAtUtc = DateTime.UtcNow;
        member.TerminationReason = reason;
        member.IsActive = false;
        member.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return member;
    }

    public async Task<IEnumerable<NetworkMember>> GetMemberBanksByNetworkAsync(Guid networkId, CancellationToken ct = default)
    {
        return await _context.NetworkMembers
            .Where(m => m.NetworkId == networkId && m.IsActive)
            .ToListAsync(ct);
    }

    public async Task<NetworkService> GetServiceAsync(Guid id, CancellationToken ct = default)
    {
        return await _context.NetworkServices.FindAsync(new object[] { id }, ct)
            ?? throw new InvalidOperationException($"Network service with ID {id} not found");
    }

    public async Task<NetworkService> CreateServiceAsync(NetworkService service, CancellationToken ct = default)
    {
        service.Id = service.Id == Guid.Empty ? new Guid(RandomNumberGenerator.GetBytes(16)) : service.Id;
        service.CreatedAtUtc = DateTime.UtcNow;
        service.ModifiedAtUtc = DateTime.UtcNow;
        service.IsActive = true;
        _context.NetworkServices.Add(service);
        await _context.SaveChangesAsync(ct);
        return service;
    }

    public async Task<NetworkService> ActivateServiceAsync(Guid serviceId, CancellationToken ct = default)
    {
        var service = await GetServiceAsync(serviceId, ct);
        service.IsActive = true;
        service.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return service;
    }

    public async Task<NetworkService> SuspendServiceAsync(Guid serviceId, string reason, CancellationToken ct = default)
    {
        var service = await GetServiceAsync(serviceId, ct);
        service.IsActive = false;
        service.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return service;
    }

    public async Task<IEnumerable<NetworkService>> GetServicesByNetworkAsync(Guid networkId, CancellationToken ct = default)
    {
        return await _context.NetworkServices
            .Where(s => s.NetworkId == networkId && s.IsActive)
            .ToListAsync(ct);
    }

    public async Task<NetworkSettlement> GetSettlementAsync(Guid id, CancellationToken ct = default)
    {
        return await _context.NetworkSettlements
            .Include(s => s.Positions)
            .Include(s => s.Instructions)
            .FirstOrDefaultAsync(s => s.Id == id, ct)
            ?? throw new InvalidOperationException($"Network settlement with ID {id} not found");
    }

    public async Task<NetworkSettlement> InitiateSettlementAsync(NetworkSettlement settlement, CancellationToken ct = default)
    {
        settlement.Id = settlement.Id == Guid.Empty ? new Guid(RandomNumberGenerator.GetBytes(16)) : settlement.Id;
        settlement.InitiatedAtUtc = DateTime.UtcNow;
        settlement.SettlementStatus = "INITIATED";
        settlement.CreatedAtUtc = DateTime.UtcNow;
        settlement.ModifiedAtUtc = DateTime.UtcNow;
        _context.NetworkSettlements.Add(settlement);
        await _context.SaveChangesAsync(ct);
        return settlement;
    }

    public async Task<NetworkSettlement> ProcessSettlementAsync(Guid settlementId, CancellationToken ct = default)
    {
        var settlement = await GetSettlementAsync(settlementId, ct);
        settlement.SettlementStatus = "PROCESSING";
        settlement.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return settlement;
    }

    public async Task<NetworkSettlement> CompleteSettlementAsync(Guid settlementId, CancellationToken ct = default)
    {
        var settlement = await GetSettlementAsync(settlementId, ct);
        settlement.CompletedAtUtc = DateTime.UtcNow;
        settlement.SettlementStatus = "COMPLETED";
        settlement.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return settlement;
    }

    public async Task<NetworkSettlement> FailSettlementAsync(Guid settlementId, string reason, CancellationToken ct = default)
    {
        var settlement = await GetSettlementAsync(settlementId, ct);
        settlement.FailedAtUtc = DateTime.UtcNow;
        settlement.FailureReason = reason;
        settlement.SettlementStatus = "FAILED";
        settlement.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return settlement;
    }

    public async Task<IEnumerable<NetworkSettlement>> GetSettlementsByStatusAsync(string status, CancellationToken ct = default)
    {
        return await _context.NetworkSettlements
            .Where(s => s.SettlementStatus == status)
            .OrderByDescending(s => s.CreatedAtUtc)
            .ToListAsync(ct);
    }

    public async Task<NetworkAgreement> GetAgreementAsync(Guid id, CancellationToken ct = default)
    {
        return await _context.NetworkAgreements
            .Include(a => a.Signatures)
            .FirstOrDefaultAsync(a => a.Id == id, ct)
            ?? throw new InvalidOperationException($"Network agreement with ID {id} not found");
    }

    public async Task<NetworkAgreement> CreateAgreementAsync(NetworkAgreement agreement, CancellationToken ct = default)
    {
        agreement.Id = agreement.Id == Guid.Empty ? new Guid(RandomNumberGenerator.GetBytes(16)) : agreement.Id;
        agreement.CreatedAtUtc = DateTime.UtcNow;
        agreement.ModifiedAtUtc = DateTime.UtcNow;
        agreement.IsActive = true;
        _context.NetworkAgreements.Add(agreement);
        await _context.SaveChangesAsync(ct);
        return agreement;
    }

    public async Task<NetworkAgreement> ExecuteAgreementAsync(Guid agreementId, CancellationToken ct = default)
    {
        var agreement = await GetAgreementAsync(agreementId, ct);
        agreement.EffectiveDateUtc = DateTime.UtcNow;
        agreement.IsActive = true;
        agreement.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return agreement;
    }

    public async Task<NetworkAgreement> TerminateAgreementAsync(Guid agreementId, string reason, CancellationToken ct = default)
    {
        var agreement = await GetAgreementAsync(agreementId, ct);
        agreement.TerminatedAtUtc = DateTime.UtcNow;
        agreement.TerminationReason = reason;
        agreement.IsActive = false;
        agreement.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return agreement;
    }

    public async Task<IEnumerable<NetworkAgreement>> GetAgreementsByMemberAsync(Guid memberId, CancellationToken ct = default)
    {
        return await _context.NetworkAgreements
            .Where(a => a.PartyMemberIds.Contains(memberId) && a.IsActive)
            .ToListAsync(ct);
    }

    public async Task<CorrespondentRelationship> GetCorrespondentAsync(Guid id, CancellationToken ct = default)
    {
        return await _context.CorrespondentRelationships.FindAsync(new object[] { id }, ct)
            ?? throw new InvalidOperationException($"Correspondent relationship with ID {id} not found");
    }

    public async Task<CorrespondentRelationship> EstablishCorrespondentAsync(CorrespondentRelationship relationship, CancellationToken ct = default)
    {
        relationship.Id = relationship.Id == Guid.Empty ? new Guid(RandomNumberGenerator.GetBytes(16)) : relationship.Id;
        relationship.EffectiveDateUtc = DateTime.UtcNow;
        relationship.IsActive = true;
        relationship.CreatedAtUtc = DateTime.UtcNow;
        relationship.ModifiedAtUtc = DateTime.UtcNow;
        _context.CorrespondentRelationships.Add(relationship);
        await _context.SaveChangesAsync(ct);
        return relationship;
    }

    public async Task<CorrespondentRelationship> SuspendCorrespondentAsync(Guid relationshipId, string reason, CancellationToken ct = default)
    {
        var relationship = await GetCorrespondentAsync(relationshipId, ct);
        relationship.IsActive = false;
        relationship.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return relationship;
    }

    public async Task<CorrespondentRelationship> TerminateCorrespondentAsync(Guid relationshipId, string reason, CancellationToken ct = default)
    {
        var relationship = await GetCorrespondentAsync(relationshipId, ct);
        relationship.TerminatedAtUtc = DateTime.UtcNow;
        relationship.IsActive = false;
        relationship.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return relationship;
    }

    public async Task<IEnumerable<CorrespondentRelationship>> GetCorrespondentsByMemberAsync(Guid memberId, CancellationToken ct = default)
    {
        return await _context.CorrespondentRelationships
            .Where(r => (r.PrincipalMemberId == memberId || r.CorrespondentMemberId == memberId) && r.IsActive)
            .ToListAsync(ct);
    }
}

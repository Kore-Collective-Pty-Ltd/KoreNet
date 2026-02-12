using KoreNet.Sovereign.Core.Data;
using KoreNet.Sovereign.Core.Domain;
using KoreNet.Sovereign.Core.Enums;
using KoreNet.Sovereign.Core.Interfaces;
using Microsoft.EntityFrameworkCore;
using System.Security.Cryptography;

namespace KoreNet.Sovereign.Core.Services;

public class SovereignDaoService : ISovereignDaoService
{
    private readonly SovereignDbContext _context;
    private readonly IConstitutionalEnforcementService _constitutionalService;

    public SovereignDaoService(SovereignDbContext context, IConstitutionalEnforcementService constitutionalService)
    {
        _context = context;
        _constitutionalService = constitutionalService;
    }

    public async Task<SovereignDAO> GetDaoAsync(Guid id, CancellationToken ct = default)
    {
        return await _context.SovereignDAOs
            .Include(d => d.Chambers)
            .FirstOrDefaultAsync(d => d.Id == id, ct)
            ?? throw new InvalidOperationException($"DAO with ID {id} not found");
    }

    public async Task<SovereignDAO> CreateDaoAsync(SovereignDAO dao, CancellationToken ct = default)
    {
        dao.Id = dao.Id == Guid.Empty ? new Guid(RandomNumberGenerator.GetBytes(16)) : dao.Id;
        dao.CreatedAtUtc = DateTime.UtcNow;
        dao.ModifiedAtUtc = DateTime.UtcNow;
        dao.IsActive = true;
        _context.SovereignDAOs.Add(dao);
        await _context.SaveChangesAsync(ct);
        return dao;
    }

    public async Task<SovereignDAO> UpdateDaoAsync(SovereignDAO dao, CancellationToken ct = default)
    {
        dao.ModifiedAtUtc = DateTime.UtcNow;
        _context.SovereignDAOs.Update(dao);
        await _context.SaveChangesAsync(ct);
        return dao;
    }

    public async Task<Chamber> GetChamberAsync(Guid id, CancellationToken ct = default)
    {
        return await _context.Chambers.FindAsync(new object[] { id }, ct)
            ?? throw new InvalidOperationException($"Chamber with ID {id} not found");
    }

    public async Task<Chamber> CreateChamberAsync(Chamber chamber, CancellationToken ct = default)
    {
        chamber.Id = chamber.Id == Guid.Empty ? new Guid(RandomNumberGenerator.GetBytes(16)) : chamber.Id;
        chamber.CreatedAtUtc = DateTime.UtcNow;
        chamber.ModifiedAtUtc = DateTime.UtcNow;
        chamber.IsActive = true;
        _context.Chambers.Add(chamber);
        await _context.SaveChangesAsync(ct);
        return chamber;
    }

    public async Task<ChamberMember> AddMemberAsync(ChamberMember member, CancellationToken ct = default)
    {
        member.Id = member.Id == Guid.Empty ? new Guid(RandomNumberGenerator.GetBytes(16)) : member.Id;
        member.JoinedAtUtc = DateTime.UtcNow;
        member.IsActive = true;
        _context.ChamberMembers.Add(member);
        await _context.SaveChangesAsync(ct);
        return member;
    }

    public async Task<ChamberMember> RemoveMemberAsync(Guid memberId, string reason, CancellationToken ct = default)
    {
        var member = await _context.ChamberMembers.FindAsync(new object[] { memberId }, ct)
            ?? throw new InvalidOperationException($"Member with ID {memberId} not found");
        member.IsActive = false;
        member.SuspendedAtUtc = DateTime.UtcNow;
        member.SuspensionReason = reason;
        await _context.SaveChangesAsync(ct);
        return member;
    }

    public async Task<GovernanceProposal> GetProposalAsync(Guid id, CancellationToken ct = default)
    {
        return await _context.GovernanceProposals.FindAsync(new object[] { id }, ct)
            ?? throw new InvalidOperationException($"Proposal with ID {id} not found");
    }

    public async Task<GovernanceProposal> SubmitProposalAsync(GovernanceProposal proposal, CancellationToken ct = default)
    {
        proposal.Id = proposal.Id == Guid.Empty ? new Guid(RandomNumberGenerator.GetBytes(16)) : proposal.Id;
        proposal.SubmittedAtUtc = DateTime.UtcNow;
        proposal.Status = ProposalStatus.SUBMITTED;
        _context.GovernanceProposals.Add(proposal);
        await _context.SaveChangesAsync(ct);
        return proposal;
    }

    public async Task<ChamberVote> RecordVoteAsync(ChamberVote vote, CancellationToken ct = default)
    {
        vote.Id = vote.Id == Guid.Empty ? new Guid(RandomNumberGenerator.GetBytes(16)) : vote.Id;
        vote.VotedAtUtc = DateTime.UtcNow;
        _context.ChamberVotes.Add(vote);
        await _context.SaveChangesAsync(ct);
        return vote;
    }

    public async Task<GovernanceProposal> ExecuteProposalAsync(Guid proposalId, CancellationToken ct = default)
    {
        var proposal = await GetProposalAsync(proposalId, ct);
        proposal.Status = ProposalStatus.ENACTED;
        proposal.EnactedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return proposal;
    }

    public async Task<IEnumerable<GovernanceProposal>> GetProposalsByStatusAsync(ProposalStatus status, CancellationToken ct = default)
    {
        return await _context.GovernanceProposals.Where(p => p.Status == status).ToListAsync(ct);
    }

    public async Task<IEnumerable<ChamberVote>> GetVotesForProposalAsync(Guid proposalId, CancellationToken ct = default)
    {
        return await _context.ChamberVotes.Where(v => v.ProposalId == proposalId).ToListAsync(ct);
    }
}

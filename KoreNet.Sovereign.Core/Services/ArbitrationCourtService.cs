using KoreNet.Sovereign.Core.Data;
using KoreNet.Sovereign.Core.Domain;
using KoreNet.Sovereign.Core.Enums;
using KoreNet.Sovereign.Core.Interfaces;
using Microsoft.EntityFrameworkCore;
using System.Security.Cryptography;

namespace KoreNet.Sovereign.Core.Services;

public class ArbitrationCourtService : IArbitrationCourtService
{
    private readonly SovereignDbContext _context;
    private readonly IConstitutionalEnforcementService _constitutionalService;

    public ArbitrationCourtService(SovereignDbContext context, IConstitutionalEnforcementService constitutionalService)
    {
        _context = context;
        _constitutionalService = constitutionalService;
    }

    public async Task<ArbitrationCourt> GetCourtAsync(Guid id, CancellationToken ct = default)
    {
        return await _context.ArbitrationCourts.FindAsync(new object[] { id }, ct)
            ?? throw new InvalidOperationException($"Arbitration court with ID {id} not found");
    }

    public async Task<ArbitrationCourt> CreateCourtAsync(ArbitrationCourt court, CancellationToken ct = default)
    {
        court.Id = court.Id == Guid.Empty ? new Guid(RandomNumberGenerator.GetBytes(16)) : court.Id;
        court.CreatedAtUtc = DateTime.UtcNow;
        court.ModifiedAtUtc = DateTime.UtcNow;
        court.IsActive = true;
        _context.ArbitrationCourts.Add(court);
        await _context.SaveChangesAsync(ct);
        return court;
    }

    public async Task<Arbitrator> GetArbitratorAsync(Guid id, CancellationToken ct = default)
    {
        return await _context.Arbitrators.FindAsync(new object[] { id }, ct)
            ?? throw new InvalidOperationException($"Arbitrator with ID {id} not found");
    }

    public async Task<Arbitrator> AppointArbitratorAsync(Arbitrator arbitrator, CancellationToken ct = default)
    {
        arbitrator.Id = arbitrator.Id == Guid.Empty ? new Guid(RandomNumberGenerator.GetBytes(16)) : arbitrator.Id;
        arbitrator.AppointedAtUtc = DateTime.UtcNow;
        arbitrator.CreatedAtUtc = DateTime.UtcNow;
        arbitrator.ModifiedAtUtc = DateTime.UtcNow;
        arbitrator.IsActive = true;
        _context.Arbitrators.Add(arbitrator);
        await _context.SaveChangesAsync(ct);
        return arbitrator;
    }

    public async Task<Arbitrator> SuspendArbitratorAsync(Guid arbitratorId, string reason, CancellationToken ct = default)
    {
        var arbitrator = await GetArbitratorAsync(arbitratorId, ct);
        arbitrator.IsActive = false;
        arbitrator.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return arbitrator;
    }

    public async Task<Arbitrator> TerminateArbitratorAsync(Guid arbitratorId, string reason, CancellationToken ct = default)
    {
        var arbitrator = await GetArbitratorAsync(arbitratorId, ct);
        arbitrator.TermEndUtc = DateTime.UtcNow;
        arbitrator.IsActive = false;
        arbitrator.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return arbitrator;
    }

    public async Task<IEnumerable<Arbitrator>> GetActiveArbitratorsAsync(Guid courtId, CancellationToken ct = default)
    {
        return await _context.Arbitrators
            .Where(a => a.ArbitrationCourtId == courtId && a.IsActive)
            .ToListAsync(ct);
    }

    public async Task<Dispute> GetDisputeAsync(Guid id, CancellationToken ct = default)
    {
        return await _context.Disputes.FindAsync(new object[] { id }, ct)
            ?? throw new InvalidOperationException($"Dispute with ID {id} not found");
    }

    public async Task<Dispute> FileDisputeAsync(Dispute dispute, CancellationToken ct = default)
    {
        dispute.Id = dispute.Id == Guid.Empty ? new Guid(RandomNumberGenerator.GetBytes(16)) : dispute.Id;
        dispute.FiledAtUtc = DateTime.UtcNow;
        dispute.CreatedAtUtc = DateTime.UtcNow;
        dispute.ModifiedAtUtc = DateTime.UtcNow;
        _context.Disputes.Add(dispute);
        await _context.SaveChangesAsync(ct);
        return dispute;
    }

    public async Task<Dispute> AssignArbitratorsAsync(Guid disputeId, List<Guid> arbitratorIds, CancellationToken ct = default)
    {
        var dispute = await GetDisputeAsync(disputeId, ct);
        dispute.AssignedArbitratorIds = arbitratorIds;
        dispute.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return dispute;
    }

    public async Task<Dispute> AcceptDisputeAsync(Guid disputeId, CancellationToken ct = default)
    {
        var dispute = await GetDisputeAsync(disputeId, ct);
        dispute.AcknowledgedAtUtc = DateTime.UtcNow;
        dispute.Status = DisputeStatus.ACKNOWLEDGED;
        dispute.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return dispute;
    }

    public async Task<Dispute> DismissDisputeAsync(Guid disputeId, string reason, CancellationToken ct = default)
    {
        var dispute = await GetDisputeAsync(disputeId, ct);
        dispute.DismissedAtUtc = DateTime.UtcNow;
        dispute.DismissalReason = reason;
        dispute.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return dispute;
    }

    public async Task<IEnumerable<Dispute>> GetDisputesByStatusAsync(DisputeStatus status, CancellationToken ct = default)
    {
        return await _context.Disputes.Where(d => d.Status == status).ToListAsync(ct);
    }

    public async Task<IEnumerable<Dispute>> GetDisputesByArbitratorAsync(Guid arbitratorId, CancellationToken ct = default)
    {
        return await _context.Disputes
            .Where(d => d.AssignedArbitratorIds != null && d.AssignedArbitratorIds.Contains(arbitratorId))
            .ToListAsync(ct);
    }

    public async Task<ArbitrationRuling> GetRulingAsync(Guid id, CancellationToken ct = default)
    {
        return await _context.ArbitrationRulings.FindAsync(new object[] { id }, ct)
            ?? throw new InvalidOperationException($"Arbitration ruling with ID {id} not found");
    }

    public async Task<ArbitrationRuling> IssueRulingAsync(ArbitrationRuling ruling, CancellationToken ct = default)
    {
        ruling.Id = ruling.Id == Guid.Empty ? new Guid(RandomNumberGenerator.GetBytes(16)) : ruling.Id;
        ruling.IssuedAtUtc = DateTime.UtcNow;
        ruling.CreatedAtUtc = DateTime.UtcNow;
        ruling.ModifiedAtUtc = DateTime.UtcNow;
        _context.ArbitrationRulings.Add(ruling);
        await _context.SaveChangesAsync(ct);
        return ruling;
    }

    public async Task<ArbitrationRuling> AppealRulingAsync(Guid rulingId, string appealReason, CancellationToken ct = default)
    {
        var ruling = await GetRulingAsync(rulingId, ct);
        ruling.IsAppealed = true;
        ruling.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return ruling;
    }

    public async Task<ArbitrationRuling> FinalizeRulingAsync(Guid rulingId, CancellationToken ct = default)
    {
        var ruling = await GetRulingAsync(rulingId, ct);
        ruling.IsFinal = true;
        ruling.IsBinding = true;
        ruling.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return ruling;
    }

    public async Task<IEnumerable<ArbitrationRuling>> GetRulingsByDisputeAsync(Guid disputeId, CancellationToken ct = default)
    {
        return await _context.ArbitrationRulings.Where(r => r.DisputeId == disputeId).ToListAsync(ct);
    }

    public async Task<EnforcementAction> GetEnforcementAsync(Guid id, CancellationToken ct = default)
    {
        return await _context.EnforcementActions.FindAsync(new object[] { id }, ct)
            ?? throw new InvalidOperationException($"Enforcement action with ID {id} not found");
    }

    public async Task<EnforcementAction> InitiateEnforcementAsync(EnforcementAction enforcement, CancellationToken ct = default)
    {
        enforcement.Id = enforcement.Id == Guid.Empty ? new Guid(RandomNumberGenerator.GetBytes(16)) : enforcement.Id;
        enforcement.InitiatedAtUtc = DateTime.UtcNow;
        enforcement.CreatedAtUtc = DateTime.UtcNow;
        enforcement.ModifiedAtUtc = DateTime.UtcNow;
        _context.EnforcementActions.Add(enforcement);
        await _context.SaveChangesAsync(ct);
        return enforcement;
    }

    public async Task<EnforcementAction> ExecuteEnforcementAsync(Guid enforcementId, CancellationToken ct = default)
    {
        var enforcement = await GetEnforcementAsync(enforcementId, ct);
        enforcement.ExecutedAtUtc = DateTime.UtcNow;
        enforcement.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return enforcement;
    }

    public async Task<EnforcementAction> CompleteEnforcementAsync(Guid enforcementId, string outcome, CancellationToken ct = default)
    {
        var enforcement = await GetEnforcementAsync(enforcementId, ct);
        enforcement.IsExecuted = true;
        enforcement.ExecutedAtUtc = DateTime.UtcNow;
        enforcement.ExecutionResult = outcome;
        enforcement.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return enforcement;
    }

    public async Task<IEnumerable<EnforcementAction>> GetEnforcementsByRulingAsync(Guid rulingId, CancellationToken ct = default)
    {
        return await _context.EnforcementActions.Where(e => e.RulingId == rulingId).ToListAsync(ct);
    }
}

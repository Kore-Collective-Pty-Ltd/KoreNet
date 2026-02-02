using KoreNet.Sovereign.Core.Data;
using KoreNet.Sovereign.Core.Domain;
using KoreNet.Sovereign.Core.Enums;
using KoreNet.Sovereign.Core.Interfaces;
using Microsoft.EntityFrameworkCore;
using System.Security.Cryptography;

namespace KoreNet.Sovereign.Core.Services;

public class SovereignTreasuryService : ISovereignTreasuryService
{
    private readonly SovereignDbContext _context;
    private readonly IConstitutionalEnforcementService _constitutionalService;

    public SovereignTreasuryService(SovereignDbContext context, IConstitutionalEnforcementService constitutionalService)
    {
        _context = context;
        _constitutionalService = constitutionalService;
    }

    public async Task<SovereignTreasury> GetTreasuryAsync(Guid id, CancellationToken ct = default)
    {
        return await _context.SovereignTreasuries.FindAsync(new object[] { id }, ct)
            ?? throw new InvalidOperationException($"Treasury with ID {id} not found");
    }

    public async Task<SovereignTreasury> CreateTreasuryAsync(SovereignTreasury treasury, CancellationToken ct = default)
    {
        treasury.Id = treasury.Id == Guid.Empty ? new Guid(RandomNumberGenerator.GetBytes(16)) : treasury.Id;
        treasury.CreatedAtUtc = DateTime.UtcNow;
        treasury.ModifiedAtUtc = DateTime.UtcNow;
        treasury.IsActive = true;
        _context.SovereignTreasuries.Add(treasury);
        await _context.SaveChangesAsync(ct);
        return treasury;
    }

    public async Task<Budget> GetBudgetAsync(Guid id, CancellationToken ct = default)
    {
        return await _context.Budgets.FindAsync(new object[] { id }, ct)
            ?? throw new InvalidOperationException($"Budget with ID {id} not found");
    }

    public async Task<Budget> CreateBudgetAsync(Budget budget, CancellationToken ct = default)
    {
        budget.Id = budget.Id == Guid.Empty ? new Guid(RandomNumberGenerator.GetBytes(16)) : budget.Id;
        budget.CreatedAtUtc = DateTime.UtcNow;
        budget.ModifiedAtUtc = DateTime.UtcNow;
        budget.IsActive = true;
        _context.Budgets.Add(budget);
        await _context.SaveChangesAsync(ct);
        return budget;
    }

    public async Task<Budget> ApproveBudgetAsync(Guid budgetId, string approvedBy, CancellationToken ct = default)
    {
        var budget = await GetBudgetAsync(budgetId, ct);
        budget.ApprovedAtUtc = DateTime.UtcNow;
        budget.ApprovedBy = approvedBy;
        budget.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return budget;
    }

    public async Task<BudgetTransfer> TransferBudgetAsync(Guid fromBudgetId, Guid toBudgetId, decimal amount, string reason, CancellationToken ct = default)
    {
        var transfer = new BudgetTransfer
        {
            Id = new Guid(RandomNumberGenerator.GetBytes(16)),
            SourceBudgetId = fromBudgetId,
            DestinationBudgetId = toBudgetId,
            Amount = amount,
            Justification = reason,
            ExecutedAtUtc = DateTime.UtcNow,
            ApprovedAtUtc = DateTime.UtcNow
        };
        _context.BudgetTransfers.Add(transfer);
        await _context.SaveChangesAsync(ct);
        return transfer;
    }

    public async Task<IEnumerable<Budget>> GetBudgetsByFiscalYearAsync(int fiscalYear, CancellationToken ct = default)
    {
        var startDate = new DateTime(fiscalYear, 1, 1);
        var endDate = new DateTime(fiscalYear, 12, 31);
        return await _context.Budgets.Where(b => b.FiscalYearStart >= startDate && b.FiscalYearEnd <= endDate).ToListAsync(ct);
    }

    public async Task<SovereignGuarantee> GetGuaranteeAsync(Guid id, CancellationToken ct = default)
    {
        return await _context.SovereignGuarantees.FindAsync(new object[] { id }, ct)
            ?? throw new InvalidOperationException($"Guarantee with ID {id} not found");
    }

    public async Task<SovereignGuarantee> IssueGuaranteeAsync(SovereignGuarantee guarantee, CancellationToken ct = default)
    {
        guarantee.Id = guarantee.Id == Guid.Empty ? new Guid(RandomNumberGenerator.GetBytes(16)) : guarantee.Id;
        guarantee.IssuedAtUtc = DateTime.UtcNow;
        guarantee.IsActive = true;
        _context.SovereignGuarantees.Add(guarantee);
        await _context.SaveChangesAsync(ct);
        return guarantee;
    }

    public async Task<SovereignGuarantee> CallGuaranteeAsync(Guid guaranteeId, decimal amount, string reason, CancellationToken ct = default)
    {
        var guarantee = await GetGuaranteeAsync(guaranteeId, ct);
        guarantee.CalledAtUtc = DateTime.UtcNow;
        guarantee.CalledAmount = amount;
        guarantee.IsCalled = true;
        await _context.SaveChangesAsync(ct);
        return guarantee;
    }

    public async Task<SovereignGuarantee> ReleaseGuaranteeAsync(Guid guaranteeId, CancellationToken ct = default)
    {
        var guarantee = await GetGuaranteeAsync(guaranteeId, ct);
        guarantee.ExpiryDateUtc = DateTime.UtcNow;
        guarantee.IsActive = false;
        guarantee.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return guarantee;
    }

    public async Task<IEnumerable<SovereignGuarantee>> GetActiveGuaranteesAsync(Guid treasuryId, CancellationToken ct = default)
    {
        return await _context.SovereignGuarantees.Where(g => g.TreasuryId == treasuryId && g.IsActive).ToListAsync(ct);
    }

    public async Task<ReserveAllocation> GetAllocationAsync(Guid id, CancellationToken ct = default)
    {
        return await _context.ReserveAllocations.FindAsync(new object[] { id }, ct)
            ?? throw new InvalidOperationException($"Reserve allocation with ID {id} not found");
    }

    public async Task<ReserveAllocation> CreateAllocationAsync(ReserveAllocation allocation, CancellationToken ct = default)
    {
        allocation.Id = allocation.Id == Guid.Empty ? new Guid(RandomNumberGenerator.GetBytes(16)) : allocation.Id;
        allocation.AllocatedAtUtc = DateTime.UtcNow;
        allocation.IsActive = true;
        _context.ReserveAllocations.Add(allocation);
        await _context.SaveChangesAsync(ct);
        return allocation;
    }

    public async Task<ReserveAllocation> ReleaseAllocationAsync(Guid allocationId, CancellationToken ct = default)
    {
        var allocation = await GetAllocationAsync(allocationId, ct);
        allocation.IsRevoked = true;
        allocation.RevocationReason = "Released";
        allocation.IsActive = false;
        allocation.ModifiedAtUtc = DateTime.UtcNow;
        await _context.SaveChangesAsync(ct);
        return allocation;
    }

    public async Task<IEnumerable<ReserveAllocation>> GetAllocationsByTreasuryAsync(Guid treasuryId, CancellationToken ct = default)
    {
        return await _context.ReserveAllocations.Where(a => a.TreasuryId == treasuryId && a.IsActive).ToListAsync(ct);
    }
}

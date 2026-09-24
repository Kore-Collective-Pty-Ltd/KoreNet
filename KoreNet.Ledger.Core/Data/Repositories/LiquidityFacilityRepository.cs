using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using KoreNet.Ledger.Core.Domain;
using KoreNet.Ledger.Core.Enums;
using KoreNet.Ledger.Core.Interfaces;

namespace KoreNet.Ledger.Core.Data.Repositories;

public class LiquidityFacilityRepository : ILiquidityFacilityRepository
{
    private readonly LedgerDbContext _context;
    private readonly ILogger<LiquidityFacilityRepository> _logger;

    public LiquidityFacilityRepository(LedgerDbContext context, ILogger<LiquidityFacilityRepository> logger)
    {
        _context = context;
        _logger = logger;
    }

    public async Task<LiquidityFacility?> GetFacilityAsync(Guid facilityId, CancellationToken cancellationToken = default)
    {
        return await _context.LiquidityFacilities
            .Include(f => f.Deposits)
            .Include(f => f.Drawdowns)
            .Include(f => f.Exposures)
            .FirstOrDefaultAsync(f => f.Id == facilityId, cancellationToken);
    }

    public async Task<LiquidityFacility?> GetFacilityByCodeAsync(string facilityCode, CancellationToken cancellationToken = default)
    {
        return await _context.LiquidityFacilities
            .Include(f => f.Deposits)
            .Include(f => f.Drawdowns)
            .Include(f => f.Exposures)
            .FirstOrDefaultAsync(f => f.FacilityCode == facilityCode, cancellationToken);
    }

    public async Task<List<LiquidityFacility>> GetActiveFacilitiesAsync(CancellationToken cancellationToken = default)
    {
        return await _context.LiquidityFacilities
            .Where(f => f.IsActive && !f.IsFrozen)
            .Include(f => f.Deposits.Where(d => d.IsActive))
            .Include(f => f.Drawdowns.Where(d => d.Status == DrawdownStatus.ACTIVE || d.Status == DrawdownStatus.PARTIALLY_REPAID))
            .ToListAsync(cancellationToken);
    }

    public async Task<List<LiquidityFacility>> GetFacilitiesByTypeAsync(LiquidityFacilityType type, CancellationToken cancellationToken = default)
    {
        return await _context.LiquidityFacilities
            .Where(f => f.FacilityType == type)
            .ToListAsync(cancellationToken);
    }

    public async Task<PagedResult<LiquidityFacility>> GetFacilitiesPagedAsync(FacilityFilter filter, int page = 1, int pageSize = 50, CancellationToken cancellationToken = default)
    {
        var query = _context.LiquidityFacilities.AsQueryable();

        if (filter.Type.HasValue)
            query = query.Where(f => f.FacilityType == filter.Type.Value);
        if (!string.IsNullOrEmpty(filter.Currency))
            query = query.Where(f => f.Currency == filter.Currency);
        if (filter.IsActive.HasValue)
            query = query.Where(f => f.IsActive == filter.IsActive.Value);
        if (filter.IsFrozen.HasValue)
            query = query.Where(f => f.IsFrozen == filter.IsFrozen.Value);
        if (filter.MinAvailableLimit.HasValue)
            query = query.Where(f => (f.TotalLimit - f.UtilizedAmount) >= filter.MinAvailableLimit.Value);

        var totalCount = await query.CountAsync(cancellationToken);
        var items = await query
            .OrderBy(f => f.FacilityCode)
            .Skip((page - 1) * pageSize)
            .Take(pageSize)
            .ToListAsync(cancellationToken);

        return new PagedResult<LiquidityFacility>(items, totalCount, page, pageSize);
    }

    public async Task<List<LiquidityFacility>> GetFacilitiesByCurrencyAsync(string currency, CancellationToken cancellationToken = default)
    {
        return await _context.LiquidityFacilities
            .Where(f => f.Currency == currency && f.IsActive)
            .ToListAsync(cancellationToken);
    }

    public async Task<List<LiquidityFacility>> GetFacilitiesNearLimitAsync(decimal utilizationThreshold = 0.9m, CancellationToken cancellationToken = default)
    {
        return await _context.LiquidityFacilities
            .Where(f => f.IsActive && f.TotalLimit > 0)
            .Where(f => (f.UtilizedAmount / f.TotalLimit) >= utilizationThreshold)
            .OrderByDescending(f => f.UtilizedAmount / f.TotalLimit)
            .ToListAsync(cancellationToken);
    }

    public async Task<LiquidityFacility> CreateFacilityAsync(LiquidityFacility facility, CancellationToken cancellationToken = default)
    {
        facility.CreatedAtUtc = DateTime.UtcNow;
        facility.ModifiedAtUtc = DateTime.UtcNow;
        _context.LiquidityFacilities.Add(facility);
        await _context.SaveChangesAsync(cancellationToken);
        
        _logger.LogInformation("Created liquidity facility {FacilityCode} ({FacilityType})", 
            facility.FacilityCode, facility.FacilityType);
        return facility;
    }

    public async Task<LiquidityFacility> UpdateFacilityAsync(LiquidityFacility facility, CancellationToken cancellationToken = default)
    {
        facility.ModifiedAtUtc = DateTime.UtcNow;
        _context.LiquidityFacilities.Update(facility);
        await _context.SaveChangesAsync(cancellationToken);
        
        _logger.LogDebug("Updated liquidity facility {FacilityCode}", facility.FacilityCode);
        return facility;
    }

    public async Task FreezeFacilityAsync(Guid facilityId, string reason, string frozenBy, CancellationToken cancellationToken = default)
    {
        var facility = await _context.LiquidityFacilities.FindAsync(new object[] { facilityId }, cancellationToken);
        if (facility == null)
            throw new InvalidOperationException($"Facility {facilityId} not found");

        facility.IsFrozen = true;
        facility.FrozenAtUtc = DateTime.UtcNow;
        facility.FrozenBy = frozenBy;
        facility.FreezeReason = reason;
        facility.ModifiedAtUtc = DateTime.UtcNow;
        
        await _context.SaveChangesAsync(cancellationToken);
        _logger.LogWarning("Froze liquidity facility {FacilityCode} by {FrozenBy}: {Reason}", 
            facility.FacilityCode, frozenBy, reason);
    }

    public async Task UnfreezeFacilityAsync(Guid facilityId, string reason, string unfrozenBy, CancellationToken cancellationToken = default)
    {
        var facility = await _context.LiquidityFacilities.FindAsync(new object[] { facilityId }, cancellationToken);
        if (facility == null)
            throw new InvalidOperationException($"Facility {facilityId} not found");

        facility.IsFrozen = false;
        facility.FrozenAtUtc = null;
        facility.FrozenBy = null;
        facility.FreezeReason = null;
        facility.ModifiedAtUtc = DateTime.UtcNow;
        
        await _context.SaveChangesAsync(cancellationToken);
        _logger.LogInformation("Unfroze liquidity facility {FacilityCode} by {UnfrozenBy}: {Reason}", 
            facility.FacilityCode, unfrozenBy, reason);
    }

    public async Task AddDepositAsync(RecognizedLiquidityDeposit deposit, CancellationToken cancellationToken = default)
    {
        deposit.CreatedAtUtc = DateTime.UtcNow;
        _context.LiquidityDeposits.Add(deposit);
        await _context.SaveChangesAsync(cancellationToken);
        
        _logger.LogInformation("Added deposit {DepositReference} to facility {FacilityId}", 
            deposit.DepositReference, deposit.FacilityId);
    }

    public async Task<RecognizedLiquidityDeposit?> GetDepositAsync(Guid depositId, CancellationToken cancellationToken = default)
    {
        return await _context.LiquidityDeposits
            .FirstOrDefaultAsync(d => d.Id == depositId, cancellationToken);
    }

    public async Task<RecognizedLiquidityDeposit?> GetDepositByReferenceAsync(string depositReference, CancellationToken cancellationToken = default)
    {
        return await _context.LiquidityDeposits
            .FirstOrDefaultAsync(d => d.DepositReference == depositReference, cancellationToken);
    }

    public async Task<List<RecognizedLiquidityDeposit>> GetDepositsForFacilityAsync(Guid facilityId, CancellationToken cancellationToken = default)
    {
        return await _context.LiquidityDeposits
            .Where(d => d.FacilityId == facilityId)
            .OrderByDescending(d => d.CreatedAtUtc)
            .ToListAsync(cancellationToken);
    }

    public async Task<RecognizedLiquidityDeposit> UpdateDepositAsync(RecognizedLiquidityDeposit deposit, CancellationToken cancellationToken = default)
    {
        deposit.ModifiedAtUtc = DateTime.UtcNow;
        _context.LiquidityDeposits.Update(deposit);
        await _context.SaveChangesAsync(cancellationToken);
        
        _logger.LogDebug("Updated deposit {DepositReference}", deposit.DepositReference);
        return deposit;
    }

    public async Task AddDrawdownAsync(FacilityDrawdown drawdown, CancellationToken cancellationToken = default)
    {
        drawdown.CreatedAtUtc = DateTime.UtcNow;
        _context.FacilityDrawdowns.Add(drawdown);
        await _context.SaveChangesAsync(cancellationToken);
        
        _logger.LogInformation("Added drawdown {DrawdownReference} to facility {FacilityId}", 
            drawdown.DrawdownReference, drawdown.FacilityId);
    }

    public async Task<FacilityDrawdown?> GetDrawdownAsync(Guid drawdownId, CancellationToken cancellationToken = default)
    {
        return await _context.FacilityDrawdowns
            .FirstOrDefaultAsync(d => d.Id == drawdownId, cancellationToken);
    }

    public async Task<FacilityDrawdown?> GetDrawdownByReferenceAsync(string drawdownReference, CancellationToken cancellationToken = default)
    {
        return await _context.FacilityDrawdowns
            .FirstOrDefaultAsync(d => d.DrawdownReference == drawdownReference, cancellationToken);
    }

    public async Task<List<FacilityDrawdown>> GetDrawdownsForFacilityAsync(Guid facilityId, DrawdownStatus? status = null, CancellationToken cancellationToken = default)
    {
        var query = _context.FacilityDrawdowns.Where(d => d.FacilityId == facilityId);
        
        if (status.HasValue)
            query = query.Where(d => d.Status == status.Value);
            
        return await query
            .OrderByDescending(d => d.CreatedAtUtc)
            .ToListAsync(cancellationToken);
    }

    public async Task<FacilityDrawdown> UpdateDrawdownAsync(FacilityDrawdown drawdown, CancellationToken cancellationToken = default)
    {
        drawdown.ModifiedAtUtc = DateTime.UtcNow;
        _context.FacilityDrawdowns.Update(drawdown);
        await _context.SaveChangesAsync(cancellationToken);
        
        _logger.LogDebug("Updated drawdown {DrawdownReference}", drawdown.DrawdownReference);
        return drawdown;
    }

    public async Task<List<FacilityDrawdown>> GetOverdueDrawdownsAsync(CancellationToken cancellationToken = default)
    {
        var now = DateTime.UtcNow;
        return await _context.FacilityDrawdowns
            .Where(d => d.Status == DrawdownStatus.ACTIVE || d.Status == DrawdownStatus.PARTIALLY_REPAID)
            .Where(d => d.MaturityDate < now)
            .OrderBy(d => d.MaturityDate)
            .ToListAsync(cancellationToken);
    }

    public async Task UpdateExposureAsync(CounterpartyExposure exposure, CancellationToken cancellationToken = default)
    {
        var existing = await _context.CounterpartyExposures
            .FirstOrDefaultAsync(e => e.FacilityId == exposure.FacilityId && e.CounterpartyId == exposure.CounterpartyId, cancellationToken);
            
        if (existing != null)
        {
            existing.CurrentExposure = exposure.CurrentExposure;
            existing.PotentialExposure = exposure.PotentialExposure;
            existing.UtilizationPercentage = exposure.UtilizationPercentage;
            existing.LastUpdatedUtc = DateTime.UtcNow;
            _context.CounterpartyExposures.Update(existing);
        }
        else
        {
            exposure.LastUpdatedUtc = DateTime.UtcNow;
            _context.CounterpartyExposures.Add(exposure);
        }
        
        await _context.SaveChangesAsync(cancellationToken);
    }

    public async Task<List<CounterpartyExposure>> GetExposuresAsync(Guid facilityId, CancellationToken cancellationToken = default)
    {
        return await _context.CounterpartyExposures
            .Where(e => e.FacilityId == facilityId)
            .OrderByDescending(e => e.CurrentExposure)
            .ToListAsync(cancellationToken);
    }

    public async Task<decimal> GetTotalExposureForCounterpartyAsync(string counterpartyId, CancellationToken cancellationToken = default)
    {
        return await _context.CounterpartyExposures
            .Where(e => e.CounterpartyId == counterpartyId)
            .SumAsync(e => e.CurrentExposure, cancellationToken);
    }

    public async Task<List<CounterpartyExposure>> GetExposuresExceedingLimitAsync(CancellationToken cancellationToken = default)
    {
        return await _context.CounterpartyExposures
            .Where(e => e.CurrentExposure > e.ExposureLimit)
            .OrderByDescending(e => e.CurrentExposure - e.ExposureLimit)
            .ToListAsync(cancellationToken);
    }

    public async Task<Dictionary<string, decimal>> GetExposureSummaryByCounterpartyAsync(CancellationToken cancellationToken = default)
    {
        return await _context.CounterpartyExposures
            .GroupBy(e => e.CounterpartyId)
            .Select(g => new { CounterpartyId = g.Key, TotalExposure = g.Sum(e => e.CurrentExposure) })
            .ToDictionaryAsync(x => x.CounterpartyId, x => x.TotalExposure, cancellationToken);
    }

    public async Task RecalculateFacilityUtilizationAsync(Guid facilityId, CancellationToken cancellationToken = default)
    {
        var facility = await _context.LiquidityFacilities
            .Include(f => f.Drawdowns)
            .FirstOrDefaultAsync(f => f.Id == facilityId, cancellationToken);
            
        if (facility == null)
            throw new InvalidOperationException($"Facility {facilityId} not found");

        var activeDrawdowns = facility.Drawdowns
            .Where(d => d.Status == DrawdownStatus.ACTIVE || d.Status == DrawdownStatus.PARTIALLY_REPAID);
            
        facility.UtilizedAmount = activeDrawdowns.Sum(d => d.OutstandingAmount);
        facility.ModifiedAtUtc = DateTime.UtcNow;
        
        await _context.SaveChangesAsync(cancellationToken);
        _logger.LogInformation("Recalculated utilization for facility {FacilityCode}: {Utilized}/{Total}", 
            facility.FacilityCode, facility.UtilizedAmount, facility.TotalLimit);
    }
}

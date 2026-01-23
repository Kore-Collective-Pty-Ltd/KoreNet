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

    public async Task<LiquidityFacility?> GetFacilityAsync(Guid facilityId)
    {
        return await _context.LiquidityFacilities
            .Include(f => f.Deposits)
            .Include(f => f.Drawdowns)
            .Include(f => f.Exposures)
            .FirstOrDefaultAsync(f => f.Id == facilityId);
    }

    public async Task<LiquidityFacility?> GetFacilityByCodeAsync(string facilityCode)
    {
        return await _context.LiquidityFacilities
            .Include(f => f.Deposits)
            .Include(f => f.Drawdowns)
            .Include(f => f.Exposures)
            .FirstOrDefaultAsync(f => f.FacilityCode == facilityCode);
    }

    public async Task<List<LiquidityFacility>> GetActiveFacilitiesAsync()
    {
        return await _context.LiquidityFacilities
            .Where(f => f.IsActive && !f.IsFrozen)
            .Include(f => f.Deposits.Where(d => d.IsActive))
            .Include(f => f.Drawdowns.Where(d => d.Status == DrawdownStatus.ACTIVE || d.Status == DrawdownStatus.PARTIALLY_REPAID))
            .ToListAsync();
    }

    public async Task<List<LiquidityFacility>> GetFacilitiesByTypeAsync(LiquidityFacilityType type)
    {
        return await _context.LiquidityFacilities
            .Where(f => f.FacilityType == type)
            .ToListAsync();
    }

    public async Task<LiquidityFacility> CreateFacilityAsync(LiquidityFacility facility)
    {
        _context.LiquidityFacilities.Add(facility);
        await _context.SaveChangesAsync();
        
        _logger.LogInformation("Created liquidity facility {FacilityCode} ({FacilityType})", 
            facility.FacilityCode, facility.FacilityType);
        return facility;
    }

    public async Task<LiquidityFacility> UpdateFacilityAsync(LiquidityFacility facility)
    {
        facility.ModifiedAtUtc = DateTime.UtcNow;
        _context.LiquidityFacilities.Update(facility);
        await _context.SaveChangesAsync();
        
        _logger.LogDebug("Updated liquidity facility {FacilityCode}", facility.FacilityCode);
        return facility;
    }

    public async Task AddDepositAsync(RecognizedLiquidityDeposit deposit)
    {
        _context.LiquidityDeposits.Add(deposit);
        await _context.SaveChangesAsync();
        
        _logger.LogInformation("Added deposit {DepositReference} to facility {FacilityId}", 
            deposit.DepositReference, deposit.FacilityId);
    }

    public async Task AddDrawdownAsync(FacilityDrawdown drawdown)
    {
        _context.FacilityDrawdowns.Add(drawdown);
        await _context.SaveChangesAsync();
        
        _logger.LogInformation("Added drawdown {DrawdownReference} to facility {FacilityId}", 
            drawdown.DrawdownReference, drawdown.FacilityId);
    }

    public async Task UpdateExposureAsync(CounterpartyExposure exposure)
    {
        var existing = await _context.CounterpartyExposures
            .FirstOrDefaultAsync(e => e.FacilityId == exposure.FacilityId && e.CounterpartyId == exposure.CounterpartyId);
            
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
            _context.CounterpartyExposures.Add(exposure);
        }
        
        await _context.SaveChangesAsync();
    }

    public async Task<List<CounterpartyExposure>> GetExposuresAsync(Guid facilityId)
    {
        return await _context.CounterpartyExposures
            .Where(e => e.FacilityId == facilityId)
            .OrderByDescending(e => e.CurrentExposure)
            .ToListAsync();
    }

    public async Task<decimal> GetTotalExposureForCounterpartyAsync(string counterpartyId)
    {
        return await _context.CounterpartyExposures
            .Where(e => e.CounterpartyId == counterpartyId)
            .SumAsync(e => e.CurrentExposure);
    }
}

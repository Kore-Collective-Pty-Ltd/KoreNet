using Microsoft.Extensions.Logging;
using Microsoft.EntityFrameworkCore;
using Sentinel.Core.Models;
using Sentinel.Core.Data;

namespace Sentinel.Core.Services;

public interface IBondIssuanceService
{
    Task<string> IssueBond(BondIssuanceRequest request);
    Task<List<Bond>> GetIssuedBonds();
    Task<bool> ValidateBondIssuance(BondIssuanceRequest request);
}

public class BondIssuanceService : IBondIssuanceService
{
    private readonly ILogger<BondIssuanceService> _logger;
    private readonly ILICKValidationService _lickValidation;
    private readonly SentinelDbContext _dbContext;

    public BondIssuanceService(
        ILogger<BondIssuanceService> logger, 
        ILICKValidationService lickValidation,
        SentinelDbContext dbContext)
    {
        _logger = logger;
        _lickValidation = lickValidation;
        _dbContext = dbContext;
    }

    public async Task<string> IssueBond(BondIssuanceRequest request)
    {
        try
        {
            _logger.LogInformation("Issuing {BondType} bond with value {Value}", request.BondType, request.Value);
            
            var isValid = await ValidateBondIssuance(request);
            if (!isValid)
            {
                throw new InvalidOperationException("Bond issuance validation failed");
            }
            
            var bondGuid = Guid.NewGuid();
            var bond = new Bond
            {
                Id = bondGuid,
                Type = request.BondType,
                Value = request.Value,
                MaturityDate = request.MaturityDate,
                IsActive = true,
                Beneficiary = request.Beneficiary,
                Guarantor = request.Guarantor
            };

            _dbContext.Bonds.Add(bond);
            await _dbContext.SaveChangesAsync();
            
            var bondIdString = string.Format("BOND-{0}-{1:yyyyMMdd}-{2}", request.BondType.ToUpper(), DateTime.UtcNow, bondGuid.ToString("N").Substring(0, 8).ToUpper());
            _logger.LogInformation("Bond issued and persisted to database: {BondId}", bondIdString);
            return bondIdString;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error issuing bond");
            throw;
        }
    }

    public async Task<List<Bond>> GetIssuedBonds()
    {
        _logger.LogInformation("Retrieving all bonds from database");
        var bonds = await _dbContext.Bonds.ToListAsync();
        _logger.LogInformation("Retrieved {Count} bonds from database", bonds.Count);
        return bonds;
    }

    public async Task<bool> ValidateBondIssuance(BondIssuanceRequest request)
    {
        await Task.CompletedTask;
        return request.Value > 0 && !string.IsNullOrEmpty(request.BondType) && request.MaturityDate > DateTime.UtcNow;
    }
}

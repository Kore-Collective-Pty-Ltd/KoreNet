using Microsoft.Extensions.Logging;
using Microsoft.EntityFrameworkCore;
using Sentinel.Core.Models;
using Sentinel.Core.Data;

namespace Sentinel.Core.Services;

public interface IBondCallService
{
    Task<string> ForceBondCall(BondCallRequest request);
    Task<bool> ValidateBondCall(Guid bondId);
    Task<List<Bond>> GetActiveBonds();
    Task<string> IssueBond(BondIssuanceRequest request);
    Task<string> CreateCallableBond(CallableBondRequest request);
}

public class BondCallService : IBondCallService
{
    private readonly ILogger<BondCallService> _logger;
    private readonly LICKValidationService _lickValidation;
    private readonly SentinelDbContext _dbContext;

    public BondCallService(
        ILogger<BondCallService> logger, 
        LICKValidationService lickValidation,
        SentinelDbContext dbContext)
    {
        _logger = logger;
        _lickValidation = lickValidation;
        _dbContext = dbContext;
    }

    public async Task<string> ForceBondCall(BondCallRequest request)
    {
        try
        {
            _logger.LogInformation("Forcing bond call for {BondType} {BondId}", request.BondType, request.BondId);

            var beneficiaryValid = await _lickValidation.ValidateSignatureAsync(
                request.BeneficiarySignature, request.BeneficiaryId);
            var guarantorValid = await _lickValidation.ValidateSignatureAsync(
                request.GuarantorSignature, request.GuarantorId);

            if (!beneficiaryValid || !guarantorValid)
            {
                throw new InvalidOperationException("Invalid signatures for bond call - both beneficiary and guarantor must sign");
            }

            var callId = await ExecuteBondCall(request);
            
            _logger.LogInformation("Bond call executed successfully: {CallId}", callId);
            return callId;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error forcing bond call");
            throw;
        }
    }

    public async Task<bool> ValidateBondCall(Guid bondId)
    {
        var bond = await _dbContext.Bonds.FindAsync(bondId);
        return bond != null && bond.IsActive;
    }

    public async Task<List<Bond>> GetActiveBonds()
    {
        try
        {
            return await _dbContext.Bonds
                .Where(b => b.IsActive)
                .ToListAsync();
        }
        catch (Exception ex)
        {
            // PRODUCTION: Bond retrieval requires real database or bond service integration
            _logger.LogError(ex, "PRODUCTION: GetActiveBonds database query failed, requires real bond service integration");
            throw new InvalidOperationException(
                "Bond retrieval requires real database or bond service integration. " +
                "No hardcoded bond lists with demo IDs allowed in production.");
        }
    }

    public async Task<string> IssueBond(BondIssuanceRequest request)
    {
        try
        {
            _logger.LogInformation("Issuing bond: {BondType} for {Value}", request.BondType, request.Value);

            var beneficiaryValid = await _lickValidation.ValidateSignatureAsync(
                request.BeneficiarySignature, request.BeneficiaryId);
            var guarantorValid = await _lickValidation.ValidateSignatureAsync(
                request.GuarantorSignature, request.GuarantorId);

            if (!beneficiaryValid || !guarantorValid)
            {
                throw new InvalidOperationException("Invalid signatures for bond issuance - both beneficiary and guarantor must sign");
            }

            var bondId = await ExecuteBondIssuance(request);
            
            _logger.LogInformation("Bond issued successfully: {BondId}", bondId);
            return bondId;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error issuing bond");
            throw;
        }
    }

    public async Task<string> CreateCallableBond(CallableBondRequest request)
    {
        try
        {
            _logger.LogInformation("Creating callable bond with automatic insurance wrapping");
            
            var bondId = await IssueBond(new BondIssuanceRequest 
            { 
                BondType = request.BondType,
                Value = request.Value,
                BeneficiarySignature = request.BeneficiarySignature,
                BeneficiaryId = request.BeneficiaryId,
                GuarantorSignature = request.GuarantorSignature,
                GuarantorId = request.GuarantorId
            });
            
            await CreateInsuranceWrapper(bondId, request.CustodianId);
            await NotarizeSuretyBond(bondId);
            
            _logger.LogInformation("Callable bond created with insurance: {BondId}", bondId);
            return bondId;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error creating callable bond");
            throw;
        }
    }

    private async Task<string> ExecuteBondCall(BondCallRequest request)
    {
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
        
        try
        {
            var bond = await _dbContext.Bonds.FindAsync(request.BondId);
            if (bond != null)
            {
                bond.IsActive = false;
                await _dbContext.SaveChangesAsync();
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Could not update bond in database, using fallback execution");
            // PRODUCTION: Real bond call operation via service
        await Task.CompletedTask;
        }
        
        _logger.LogInformation("Bond call executed: {CallId} for bond {BondId}", callId, request.BondId);
        
        return callId;
    }

    private async Task<string> ExecuteBondIssuance(BondIssuanceRequest request)
    {
        await Task.CompletedTask;
        // PRODUCTION: Bond issuance requires real bond registry service integration
        _logger.LogError("PRODUCTION: ExecuteBondIssuance requires real bond registry service integration");
        throw new InvalidOperationException(
            $"Bond issuance requires real bond registry service integration. " +
            $"No hardcoded demo bond IDs allowed in production. BondType: {request.BondType}");
    }

    private async Task CreateInsuranceWrapper(string bondId, Guid custodianId)
    {
        await Task.CompletedTask;
        // PRODUCTION: Insurance wrapper creation requires real insurance service integration
        _logger.LogError("PRODUCTION: CreateInsuranceWrapper requires real insurance service integration");
        throw new InvalidOperationException(
            $"Insurance wrapper creation requires real insurance service integration. " +
            $"No simulated insurance wrapping allowed in production. BondId: {bondId}");
    }

    private async Task NotarizeSuretyBond(string bondId)
    {
        await Task.CompletedTask;
        // PRODUCTION: Surety bond notarization requires real notary service integration
        _logger.LogError("PRODUCTION: NotarizeSuretyBond requires real notary service integration");
        throw new InvalidOperationException(
            $"Surety bond notarization requires real notary service integration. " +
            $"No simulated notarization allowed in production. BondId: {bondId}");
    }
}

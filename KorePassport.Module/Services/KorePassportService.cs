using Common.Fabric.Models;
using Common.Fabric.Services;

namespace KorePassport.Module.Services;

public class KorePassportService : IKorePassportService
{
    private readonly ILogger<KorePassportService> _logger;
    private readonly Common.Fabric.Services.IKorePassportService _fabricPassportService;
    private readonly IGlobalContextService _globalContextService;
    private readonly IValidationPipelineService _validationPipeline;
    
    public KorePassportService(
        ILogger<KorePassportService> logger,
        Common.Fabric.Services.IKorePassportService fabricPassportService,
        IGlobalContextService globalContextService,
        IValidationPipelineService validationPipeline)
    {
        _logger = logger;
        _fabricPassportService = fabricPassportService;
        _globalContextService = globalContextService;
        _validationPipeline = validationPipeline;
    }
    
    public Task<HealthStatus> GetHealthAsync()
    {
        return Task.FromResult(new HealthStatus(
            IsHealthy: true,
            Version: "7.7.7",
            Timestamp: DateTime.UtcNow
        ));
    }
    
    public async Task<PassportCreationResult> CreatePassportAsync(PassportRequest request)
    {
        try
        {
            _logger.LogInformation("Creating passport for {EntityName} with clearance level {ClearanceLevel}", 
                request.EntityName, request.ClearanceLevel);
            
            var passport = await _fabricPassportService.CreatePassportAsync(
                request.KoreId,
                request.EntityType,
                request.EntityName,
                request.Roles,
                request.ClearanceLevel
            );
            
            var context = await _globalContextService.CreateContextAsync("passport_creation", passport);
            var isValid = await _fabricPassportService.ValidatePassportAsync(passport);
            
            if (!isValid)
            {
                return new PassportCreationResult
                {
                    Success = false,
                    Message = "Passport validation failed",
                    PassportId = passport.PassportId
                };
            }
            
            var jwtToken = await _fabricPassportService.GenerateJwtTokenAsync(passport);
            
            return new PassportCreationResult
            {
                Success = true,
                Message = "Passport created successfully",
                PassportId = passport.PassportId,
                KoreId = passport.KoreId,
                JwtToken = jwtToken,
                ExpiresAt = passport.ExpiresAt,
                ClearanceLevel = passport.ClearanceLevel,
                Roles = passport.Roles,
                TransactionLimits = passport.TransactionLimits,
                AllowedRails = passport.AllowedRails
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error creating passport for {EntityName}", request.EntityName);
            return new PassportCreationResult
            {
                Success = false,
                Message = $"Error creating passport: {ex.Message}"
            };
        }
    }
    
    public async Task<PassportValidationResult> ValidatePassportAsync(string passportId, string jwtToken)
    {
        try
        {
            var passport = await _fabricPassportService.CreatePassportFromJwtAsync(jwtToken);
            var isValid = await _fabricPassportService.ValidatePassportAsync(passport);
            var context = await _globalContextService.CreateContextAsync("passport_validation", passport);
            var validationResult = await _validationPipeline.ValidateIdentityAsync(context);
            
            return new PassportValidationResult
            {
                IsValid = isValid && validationResult.IsValid,
                Message = validationResult.Message,
                PassportId = passport.PassportId,
                KoreId = passport.KoreId,
                EntityName = passport.EntityName,
                ClearanceLevel = passport.ClearanceLevel,
                ExpiresAt = passport.ExpiresAt,
                ValidationDetails = validationResult.Details
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error validating passport {PassportId}", passportId);
            return new PassportValidationResult
            {
                IsValid = false,
                Message = $"Validation error: {ex.Message}"
            };
        }
    }
    
    public async Task<PassportEnrichmentResult> EnrichPassportAsync(string jwtToken, Dictionary<string, string> headers)
    {
        try
        {
            var passport = await _fabricPassportService.CreatePassportFromJwtAsync(jwtToken);
            var enrichedPassport = await _fabricPassportService.EnrichPassportAsync(passport, headers);
            
            return new PassportEnrichmentResult
            {
                Success = true,
                Message = "Passport enriched successfully",
                PassportId = enrichedPassport.PassportId,
                HasMtls = enrichedPassport.Mtls != null,
                HasLick = enrichedPassport.Lick != null,
                DeviceId = enrichedPassport.DeviceId,
                IpAddress = enrichedPassport.IpAddress
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error enriching passport");
            return new PassportEnrichmentResult
            {
                Success = false,
                Message = $"Enrichment error: {ex.Message}"
            };
        }
    }
}

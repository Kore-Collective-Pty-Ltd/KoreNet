using KoreOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services;

public interface IValidationService
{
    Task<ValidationResult> ValidateOrchestrationRequestAsync(OrchestrationRequest request);
}

public class ValidationService : IValidationService
{
    private readonly ILogger<ValidationService> _logger;

    public ValidationService(ILogger<ValidationService> logger)
    {
        _logger = logger;
    }

    public async Task<ValidationResult> ValidateOrchestrationRequestAsync(OrchestrationRequest request)
    {
        var result = new ValidationResult { IsValid = true };

        if (string.IsNullOrWhiteSpace(request.RequestId))
        {
            result.IsValid = false;
            result.Errors.Add("RequestId is required");
        }

        if (string.IsNullOrWhiteSpace(request.UserId))
        {
            result.IsValid = false;
            result.Errors.Add("UserId is required");
        }

        if (request.EnableBlockchainIntegration && string.IsNullOrWhiteSpace(request.VaultId))
        {
            result.Warnings.Add("Blockchain integration enabled but no VaultId provided");
        }

        if (request.RequiredPersonas.Count == 0)
        {
            result.Warnings.Add("No personas specified for orchestration");
        }

        if (request.Level >= AccessLevel.Military)
        {
            result.ValidationData["securityLevel"] = "maximum";
            result.ValidationData["requiresMultiSig"] = true;
        }

        _logger.LogInformation("Validation completed: IsValid={IsValid}, Errors={ErrorCount}, Warnings={WarningCount}",
            result.IsValid, result.Errors.Count, result.Warnings.Count);

        return result;
    }
}

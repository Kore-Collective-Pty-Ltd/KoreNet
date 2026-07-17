using Fabric.Data.Protos.Omniversal;
using Common.Fabric.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services;

public class PersonaValidationService : IPersonaValidationService
{
    private readonly ISentinelPersonaService _sentinelPersonaService;
    private readonly IConfiguration _configuration;
    private readonly ILogger<PersonaValidationService> _logger;

    public PersonaValidationService(
        ISentinelPersonaService sentinelPersonaService,
        IConfiguration configuration,
        ILogger<PersonaValidationService> logger)
    {
        _sentinelPersonaService = sentinelPersonaService;
        _configuration = configuration;
        _logger = logger;
    }

    public async Task<PersonaValidationResponse> ValidatePersonaAsync(PersonaValidationRequest request, CancellationToken ct = default)
    {
        try
        {
            _logger.LogInformation("Validating persona: {PersonaType} for KoreId: {KoreId}, Operation: {OperationType}", 
                request.PersonaType, request.KoreId, request.OperationType);

            var response = new PersonaValidationResponse
            {
                CorrelationId = request.CorrelationId,
                IsAuthorized = true
            };

            var personaLimits = GetPersonaLimits(request.PersonaType);
            foreach (var limit in personaLimits)
            {
                response.Limits[limit.Key] = limit.Value;
            }

            if (request.Amount > 0)
            {
                var maxAmount = GetMaxTransactionAmount(request.PersonaType, request.Jurisdiction);
                if (request.Amount > maxAmount)
                {
                    response.IsAuthorized = false;
                    response.PolicyViolations.Add($"Amount {request.Amount} exceeds maximum {maxAmount} for {request.PersonaType} persona");
                }
            }

            var requiredApprovals = GetRequiredApprovals(request.PersonaType, request.Amount, request.OperationType);
            foreach (var approval in requiredApprovals)
            {
                response.RequiredApprovals.Add(approval);
            }

            if (!IsJurisdictionAllowed(request.PersonaType, request.Jurisdiction))
            {
                response.IsAuthorized = false;
                response.PolicyViolations.Add($"Jurisdiction {request.Jurisdiction} not allowed for {request.PersonaType} persona");
            }

            try
            {
                var sentinelResult = await _sentinelPersonaService.ValidatePersonaAccessAsync(new { data = (request.KoreId, request.PersonaType, request.OperationType, request.Amount) }, ct);

                if (sentinelResult is PersonaValidationResponse sentinelResponse && !sentinelResponse.IsAuthorized)
                {
                    response.IsAuthorized = false;
                    foreach (var violation in sentinelResponse.PolicyViolations)
                    {
                        response.PolicyViolations.Add($"Sentinel: {violation}");
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Sentinel persona validation unavailable, using local validation only");
            }

            _logger.LogInformation("Persona validation result: {IsAuthorized}, Violations: {ViolationCount}", 
                response.IsAuthorized, response.PolicyViolations.Count);

            return response;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Persona validation failed for KoreId: {KoreId}", request.KoreId);
            throw;
        }
    }

    private Dictionary<string, string> GetPersonaLimits(string personaType)
    {
        return personaType switch
        {
            "SOVEREIGN" => new Dictionary<string, string>
            {
                ["daily_limit"] = "UNLIMITED",
                ["weekly_limit"] = "UNLIMITED",
                ["per_transaction_limit"] = "UNLIMITED",
                ["approval_threshold"] = "150000000"
            },
            "INSTITUTIONAL" => new Dictionary<string, string>
            {
                ["daily_limit"] = "100000000",
                ["weekly_limit"] = "500000000",
                ["per_transaction_limit"] = "50000000",
                ["approval_threshold"] = "10000000"
            },
            "CORPORATE" => new Dictionary<string, string>
            {
                ["daily_limit"] = "10000000",
                ["weekly_limit"] = "50000000",
                ["per_transaction_limit"] = "5000000",
                ["approval_threshold"] = "1000000"
            },
            "RETAIL" => new Dictionary<string, string>
            {
                ["daily_limit"] = "100000",
                ["weekly_limit"] = "500000",
                ["per_transaction_limit"] = "50000",
                ["approval_threshold"] = "10000"
            },
            _ => new Dictionary<string, string>
            {
                ["daily_limit"] = "10000",
                ["weekly_limit"] = "50000",
                ["per_transaction_limit"] = "5000",
                ["approval_threshold"] = "1000"
            }
        };
    }

    private double GetMaxTransactionAmount(string personaType, string jurisdiction)
    {
        var baseLimit = personaType switch
        {
            "SOVEREIGN" => double.MaxValue,
            "INSTITUTIONAL" => 50000000,
            "CORPORATE" => 5000000,
            "RETAIL" => 50000,
            _ => 5000
        };

        if (jurisdiction == "SARB") baseLimit *= 0.8;
        if (jurisdiction == "INTERNATIONAL") baseLimit *= 1.2;

        return baseLimit;
    }

    private List<string> GetRequiredApprovals(string personaType, double amount, string operationType)
    {
        var approvals = new List<string>();

        if (personaType == "SOVEREIGN" && amount > 150000000)
        {
            approvals.Add("KCSA_VAULT_AUTHORIZATION");
            approvals.Add("MULTI_SIGNATURE_3_OF_5");
        }
        else if (personaType == "INSTITUTIONAL" && amount > 10000000)
        {
            approvals.Add("COMPLIANCE_OFFICER");
            approvals.Add("MULTI_SIGNATURE_2_OF_3");
        }
        else if (personaType == "CORPORATE" && amount > 1000000)
        {
            approvals.Add("TREASURY_MANAGER");
        }

        if (operationType == "CROSS_BORDER" && amount > 100000)
        {
            approvals.Add("AML_COMPLIANCE_CHECK");
        }

        return approvals;
    }

    private bool IsJurisdictionAllowed(string personaType, string jurisdiction)
    {
        if (personaType == "SOVEREIGN") return true;
        if (jurisdiction == "SANCTIONED") return false;
        return true;
    }
}

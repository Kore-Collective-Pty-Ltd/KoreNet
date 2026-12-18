using KoreNet.AccountsOrchestrator.Module.Interfaces;
using KoreNet.AccountsOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreNet.AccountsOrchestrator.Module.Services;

public class AuthorityModelService : IAuthorityModelService
{
    private readonly ILogger<AuthorityModelService> _logger;
    private readonly AuthorityModel _authorityModel;

    public AuthorityModelService(ILogger<AuthorityModelService> logger)
    {
        _logger = logger;
        _authorityModel = InitializeAuthorityModel();
    }

    private static AuthorityModel InitializeAuthorityModel()
    {
        return new AuthorityModel
        {
            OperatingEntity = new OperatingEntity
            {
                Name = "Kore Collective Pty Ltd",
                HoldsBankAccounts = true
            },
            SovereignGovernance = new SovereignGovernance
            {
                Name = "Kore Nation Sovereign DAO Cooperative",
                HoldsBankAccounts = false,
                TradingProhibited = true,
                Functions = new List<string> { "governance", "mandate_issuance" }
            },
            OwnershipEntity = new OwnershipEntity
            {
                Name = "Kore Holdings",
                ExecutesSettlement = false,
                Functions = new List<string> { "ownership", "capital_governance" }
            },
            RegulatoryVehicle = new RegulatoryVehicle
            {
                Name = "Mudzimrema Group",
                TradingAs = new List<string>
                {
                    "African Central Bank (ACB)",
                    "African Finance Regulatory Authority (AFRA)"
                },
                ExecutesSettlement = false,
                Signatories = new List<string> { "BW Maiden", "Dr Agrippa Damba" },
                Quorum = new QuorumRequirement { Mode = QuorumMode.Dual, Required = 2 }
            },
            SovereignPrincipal = new SovereignPrincipal
            {
                Name = "Kingdom of the Philippine Islands",
                SovereignHead = "Julius Divinagracia",
                Signatories = new List<string> { "Manny Portes", "BW Maiden", "TM Mokoena" },
                Quorum = new QuorumRequirement
                {
                    Mode = QuorumMode.AnyTwoWithAnchor,
                    Required = 2,
                    AnchorRequiredOneOf = new List<string> { "BW Maiden", "TM Mokoena" }
                }
            }
        };
    }

    public AuthorityModel GetAuthorityModel() => _authorityModel;

    public Task<bool> ValidateQuorumAsync(string entity, List<string> signatories, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Validating quorum for entity {Entity} with signatories: {Signatories}", 
            entity, string.Join(", ", signatories));

        var quorumRequirement = GetQuorumRequirement(entity);
        if (quorumRequirement == null)
        {
            _logger.LogWarning("No quorum requirement found for entity {Entity}", entity);
            return Task.FromResult(false); // Production: sync result wrapped
        }

        if (signatories.Count < quorumRequirement.Required)
        {
            _logger.LogWarning("Insufficient signatories: {Count} < {Required}", 
                signatories.Count, quorumRequirement.Required);
            return Task.FromResult(false); // Production: sync result wrapped
        }

        if (quorumRequirement.Mode == QuorumMode.AnyTwoWithAnchor && 
            quorumRequirement.AnchorRequiredOneOf != null)
        {
            var hasAnchor = signatories.Any(s => quorumRequirement.AnchorRequiredOneOf.Contains(s));
            if (!hasAnchor)
            {
                _logger.LogWarning("No anchor signatory present. Required one of: {Anchors}", 
                    string.Join(", ", quorumRequirement.AnchorRequiredOneOf));
                return Task.FromResult(false); // Production: sync result wrapped
            }
        }

        _logger.LogInformation("Quorum validated successfully for entity {Entity}", entity);
        return Task.FromResult(true); // Production: sync result wrapped
    }

    public Task<List<string>> GetRequiredSignatoriesAsync(string entity, CancellationToken cancellationToken = default)
    {
        var signatories = entity switch
        {
            "Kore Collective Pty Ltd" => _authorityModel.RegulatoryVehicle.Signatories,
            "Kore Nation Sovereign DAO Cooperative" => _authorityModel.RegulatoryVehicle.Signatories,
            "Kore Holdings" => _authorityModel.RegulatoryVehicle.Signatories,
            "Mudzimrema Group" => _authorityModel.RegulatoryVehicle.Signatories,
            "African Central Bank (ACB)" => _authorityModel.RegulatoryVehicle.Signatories,
            "African Finance Regulatory Authority (AFRA)" => _authorityModel.RegulatoryVehicle.Signatories,
            "Kingdom of the Philippine Islands" => _authorityModel.SovereignPrincipal.Signatories,
            _ => new List<string>()
        };

        return Task.FromResult(signatories); // Production: sync result wrapped
    }

    public Task<bool> IsOperatingEntityAsync(string entityName, CancellationToken cancellationToken = default)
    {
        var isOperating = entityName == _authorityModel.OperatingEntity.Name;
        return Task.FromResult(isOperating); // Production: sync result wrapped
    }

    public Task<bool> CanHoldBankAccountsAsync(string entityName, CancellationToken cancellationToken = default)
    {
        if (entityName == _authorityModel.OperatingEntity.Name)
            return Task.FromResult(_authorityModel.OperatingEntity.HoldsBankAccounts); // Production: sync result wrapped

        if (entityName == _authorityModel.SovereignGovernance.Name)
            return Task.FromResult(_authorityModel.SovereignGovernance.HoldsBankAccounts); // Production: sync result wrapped

        return Task.FromResult(false); // Production: sync result wrapped
    }

    private QuorumRequirement? GetQuorumRequirement(string entity)
    {
        return entity switch
        {
            "Mudzimrema Group" => _authorityModel.RegulatoryVehicle.Quorum,
            "African Central Bank (ACB)" => _authorityModel.RegulatoryVehicle.Quorum,
            "African Finance Regulatory Authority (AFRA)" => _authorityModel.RegulatoryVehicle.Quorum,
            "Kingdom of the Philippine Islands" => _authorityModel.SovereignPrincipal.Quorum,
            _ => _authorityModel.RegulatoryVehicle.Quorum
        };
    }
}

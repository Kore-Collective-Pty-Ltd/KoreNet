using KoreNet.AccountsOrchestrator.Module.Interfaces;
using KoreNet.AccountsOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreNet.AccountsOrchestrator.Module.Services;

public class KycGatingService : IKycGatingService
{
    private readonly ILogger<KycGatingService> _logger;
    private readonly IAuthorityModelService _authorityModelService;
    private readonly KycRegistry _kycRegistry;

    public KycGatingService(
        ILogger<KycGatingService> logger,
        IAuthorityModelService authorityModelService)
    {
        _logger = logger;
        _authorityModelService = authorityModelService;
        _kycRegistry = InitializeKycRegistry();
    }

    private static KycRegistry InitializeKycRegistry()
    {
        return new KycRegistry
        {
            Entities = new Dictionary<string, KycStatus>
            {
                { "Kore Collective Pty Ltd", KycStatus.KYC_COMPLETE },
                { "Mudzimrema Group", KycStatus.KYC_REFERENCE_LOADED }
            },
            Persons = new Dictionary<string, KycStatus>
            {
                { "BW Maiden", KycStatus.KYC_COMPLETE },
                { "Dr Agrippa Damba", KycStatus.KYC_COMPLETE },
                { "TM Mokoena", KycStatus.KYC_PENDING },
                { "Manny Portes", KycStatus.KYC_PENDING },
                { "Julius Divinagracia", KycStatus.KYC_PENDING }
            }
        };
    }

    public async Task<bool> ValidateKycForSubmissionAsync(BankCase bankCase, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Validating KYC for bank case {BankCaseId}", bankCase.Id);

        if (!_kycRegistry.IsEntityKycComplete("Kore Collective Pty Ltd"))
        {
            _logger.LogWarning("Operating entity KYC not complete");
            return false;
        }

        var requiredSignatories = await _authorityModelService.GetRequiredSignatoriesAsync(
            "Kore Collective Pty Ltd", cancellationToken);

        var pendingKyc = _kycRegistry.GetPendingKycSignatories(requiredSignatories);
        if (pendingKyc.Count > 0)
        {
            _logger.LogWarning("KYC pending for signatories: {Signatories}", string.Join(", ", pendingKyc));
            return false;
        }

        _logger.LogInformation("KYC validation passed for bank case {BankCaseId}", bankCase.Id);
        return true;
    }

    public Task<List<string>> GetPendingKycSignatoriesAsync(BankCase bankCase, CancellationToken cancellationToken = default)
    {
        var authorityModel = _authorityModelService.GetAuthorityModel();
        var allSignatories = new List<string>();
        
        allSignatories.AddRange(authorityModel.RegulatoryVehicle.Signatories);
        allSignatories.AddRange(authorityModel.SovereignPrincipal.Signatories);
        
        var distinctSignatories = allSignatories.Distinct();
        var pendingKyc = _kycRegistry.GetPendingKycSignatories(distinctSignatories);
        
        return Task.FromResult(pendingKyc); // Production: result returned
    }

    public Task<bool> CanProceedWithPhaseAsync(BankCase bankCase, BankCasePhase phase, CancellationToken cancellationToken = default)
    {
        var phasesRequiringKyc = new[]
        {
            BankCasePhase.Phase4_LickHumanAck,
            BankCasePhase.Phase5_Submission,
            BankCasePhase.Phase8_CourtesyDepositCommitments,
            BankCasePhase.Phase9_CreditFacilities
        };

        if (!phasesRequiringKyc.Contains(phase))
        {
            return Task.FromResult(true); // Production: result returned
        }

        if (!_kycRegistry.IsEntityKycComplete("Kore Collective Pty Ltd"))
        {
            _logger.LogWarning("Cannot proceed with phase {Phase} - entity KYC incomplete", phase);
            return Task.FromResult(false); // Production: result returned
        }

        var requiredSignatories = phase switch
        {
            BankCasePhase.Phase4_LickHumanAck => new[] { "BW Maiden", "Dr Agrippa Damba" },
            BankCasePhase.Phase5_Submission => new[] { "BW Maiden", "Dr Agrippa Damba" },
            BankCasePhase.Phase8_CourtesyDepositCommitments => new[] { "BW Maiden" },
            BankCasePhase.Phase9_CreditFacilities => new[] { "BW Maiden", "Dr Agrippa Damba" },
            _ => Array.Empty<string>()
        };

        var allKycComplete = _kycRegistry.AreAllSignatoriesKycComplete(requiredSignatories);
        if (!allKycComplete)
        {
            var pending = _kycRegistry.GetPendingKycSignatories(requiredSignatories);
            _logger.LogWarning("Cannot proceed with phase {Phase} - KYC pending for: {Signatories}", 
                phase, string.Join(", ", pending));
        }

        return Task.FromResult(allKycComplete); // Production: result returned
    }

    public Task UpdateKycStatusAsync(string personOrEntity, KycStatus status, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Updating KYC status for {PersonOrEntity} to {Status}", personOrEntity, status);

        if (_kycRegistry.Entities.ContainsKey(personOrEntity))
        {
            _kycRegistry.UpdateEntityKycStatus(personOrEntity, status);
        }
        else
        {
            _kycRegistry.UpdatePersonKycStatus(personOrEntity, status);
        }

        return Task.CompletedTask; // Production: sync completion
    }

    public Task UpdatePersonKycStatusAsync(string person, KycStatus status, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Updating KYC status for person {Person} to {Status}", person, status);
        _kycRegistry.UpdatePersonKycStatus(person, status);
        return Task.CompletedTask; // Production: sync completion
    }

    public Task<KycStatus> GetPersonKycStatusAsync(string person, CancellationToken cancellationToken = default)
    {
        if (_kycRegistry.Persons.TryGetValue(person, out var status))
        {
            return Task.FromResult(status); // Production: result returned
        }
        return Task.FromResult(KycStatus.KYC_PENDING); // Production: result returned
    }
}

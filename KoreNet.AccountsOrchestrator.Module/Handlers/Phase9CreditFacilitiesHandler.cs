using KoreNet.AccountsOrchestrator.Module.Interfaces;
using KoreNet.AccountsOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreNet.AccountsOrchestrator.Module.Handlers;

public class Phase9CreditFacilitiesHandler : IPhase9CreditFacilitiesHandler
{
    private readonly ILogger<Phase9CreditFacilitiesHandler> _logger;
    private readonly IBankCaseRepository _bankCaseRepository;
    private readonly IUVEventService _uvEventService;
    private readonly IFacilityRequestService _facilityRequestService;
    private readonly ILickSigningService _lickSigningService;
    private readonly IHumanAckService _humanAckService;

    public BankCasePhase Phase => BankCasePhase.Phase9_CreditFacilities;

    public Phase9CreditFacilitiesHandler(
        ILogger<Phase9CreditFacilitiesHandler> logger,
        IBankCaseRepository bankCaseRepository,
        IUVEventService uvEventService,
        IFacilityRequestService facilityRequestService,
        ILickSigningService lickSigningService,
        IHumanAckService humanAckService)
    {
        _logger = logger;
        _bankCaseRepository = bankCaseRepository;
        _uvEventService = uvEventService;
        _facilityRequestService = facilityRequestService;
        _lickSigningService = lickSigningService;
        _humanAckService = humanAckService;
    }

    public Task<bool> CanExecuteAsync(BankCase bankCase, CancellationToken cancellationToken = default)
    {
        var canExecute = bankCase.State == BankCaseState.COURTESY_COMMITMENT_COMPLETE ||
                         bankCase.State == BankCaseState.FACILITY_REQUEST_IN_PROGRESS;
        return Task.FromResult(canExecute); // Production: sync result wrapped
    }

    public async Task<BankCase> ExecuteAsync(BankCase bankCase, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Phase 9: Starting credit facilities for bank {BankName}", bankCase.BankName);

        bankCase.State = BankCaseState.FACILITY_REQUEST_IN_PROGRESS;
        bankCase.CurrentPhase = BankCasePhase.Phase9_CreditFacilities;
        await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);

        try
        {
            var supportsFacilities = bankCase.CapabilityProof?.Introspection.SupportsFacilities == true;

            if (!supportsFacilities)
            {
                _logger.LogInformation("Phase 9: Bank {BankName} does not support facilities via API, skipping", 
                    bankCase.BankName);
                
                bankCase.State = BankCaseState.FACILITY_REQUEST_COMPLETE;
                bankCase.CurrentPhase = BankCasePhase.Phase10_LiquidityPools;
                await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);
                return bankCase;
            }

            var activeAccounts = bankCase.VerifiedAccounts
                .Where(a => a.State == AccountState.ACTIVE_CUSTOMER_FACING)
                .ToList();

            if (activeAccounts.Count == 0)
            {
                _logger.LogInformation("Phase 9: No active accounts for bank {BankName}, skipping facility requests", 
                    bankCase.BankName);
                
                bankCase.State = BankCaseState.FACILITY_REQUEST_COMPLETE;
                bankCase.CurrentPhase = BankCasePhase.Phase10_LiquidityPools;
                await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);
                return bankCase;
            }

            var pendingFacilities = bankCase.CreditFacilities
                .Where(f => f.State == FacilityState.FACILITY_REQUESTED && !f.HumanAckReceived)
                .ToList();

            if (pendingFacilities.Count > 0)
            {
                foreach (var facility in pendingFacilities)
                {
                    var ackRequired = await _humanAckService.IsAckRequiredAsync(
                        bankCase, BankCasePhase.Phase9_CreditFacilities, cancellationToken);

                    if (ackRequired && !facility.HumanAckReceived)
                    {
                        await _humanAckService.RequestAckAsync(
                            bankCase,
                            $"HUMAN_ACK required for facility request: {facility.FacilityType} {facility.RequestedLimit} {facility.Currency}",
                            cancellationToken);
                        
                        return bankCase;
                    }
                }
            }

            foreach (var facility in bankCase.CreditFacilities.Where(f => f.State == FacilityState.FACILITY_REQUESTED))
            {
                if (string.IsNullOrEmpty(facility.LickSignature))
                {
                    facility.LickSignature = await _lickSigningService.SignFacilityRequestAsync(facility, cancellationToken);
                    _logger.LogInformation("Phase 9: LICK signed facility request {FacilityId}", facility.Id);
                }

                if (!string.IsNullOrEmpty(facility.FacilityId))
                {
                    facility.State = FacilityState.FACILITY_VERIFIED;
                    _logger.LogInformation("Phase 9: Facility {FacilityId} verified with bank facility ID", facility.Id);
                }
            }

            var allFacilitiesProcessed = bankCase.CreditFacilities.All(f => 
                f.State == FacilityState.FACILITY_VERIFIED || 
                (f.State == FacilityState.FACILITY_REQUESTED && !string.IsNullOrEmpty(f.LickSignature)));

            if (allFacilitiesProcessed || bankCase.CreditFacilities.Count == 0)
            {
                bankCase.State = BankCaseState.FACILITY_REQUEST_COMPLETE;
                bankCase.CurrentPhase = BankCasePhase.Phase10_LiquidityPools;
            }

            await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);

            _logger.LogInformation("Phase 9: Credit facilities processing complete for bank {BankName}. Facilities: {Count}", 
                bankCase.BankName, bankCase.CreditFacilities.Count);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Phase 9: Error during credit facilities for bank {BankName}", bankCase.BankName);
            bankCase.State = BankCaseState.ERROR;
            bankCase.ErrorMessage = ex.Message;
            await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);
            await _uvEventService.EmitErrorAsync(bankCase, ex.Message, cancellationToken);
        }

        return bankCase;
    }
}

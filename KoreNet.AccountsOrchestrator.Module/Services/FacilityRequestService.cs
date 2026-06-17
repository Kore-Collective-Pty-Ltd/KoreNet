using KoreNet.AccountsOrchestrator.Module.Interfaces;
using KoreNet.AccountsOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreNet.AccountsOrchestrator.Module.Services;

public class FacilityRequestService : IFacilityRequestService
{
    private readonly ILogger<FacilityRequestService> _logger;

    public FacilityRequestService(ILogger<FacilityRequestService> logger)
    {
        _logger = logger;
    }

    public Task<CreditFacilityRequest> CreateFacilityRequestAsync(
        BankCase bankCase,
        string facilityType,
        decimal requestedLimit,
        string currency,
        string linkedAccountId,
        CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Creating facility request for {Type} {Limit} {Currency} linked to {Account}",
            facilityType, requestedLimit, currency, linkedAccountId);

        var request = new CreditFacilityRequest
        {
            BankCaseId = bankCase.Id,
            FacilityType = facilityType,
            RequestedLimit = requestedLimit,
            Currency = currency,
            LinkedAccountId = linkedAccountId,
            State = FacilityState.FACILITY_REQUESTED,
            RequestedAt = DateTime.UtcNow
        };

        return Task.FromResult(request); // Production: sync result wrapped
    }

    public Task<CreditFacilityRequest> UpdateFacilityStateAsync(
        CreditFacilityRequest facility,
        FacilityState newState,
        CancellationToken cancellationToken = default)
    {
        var oldState = facility.State;

        if (!IsValidStateTransition(oldState, newState))
        {
            throw new InvalidOperationException(
                $"Invalid facility state transition from {oldState} to {newState}");
        }

        facility.State = newState;
        facility.UpdatedAt = DateTime.UtcNow;

        if (newState == FacilityState.FACILITY_VERIFIED)
        {
            facility.VerifiedAt = DateTime.UtcNow;
        }

        _logger.LogInformation("Updated facility {FacilityId} state from {OldState} to {NewState}",
            facility.Id, oldState, newState);

        return Task.FromResult(facility); // Production: sync result wrapped
    }

    public Task<CreditFacilityRequest> MarkAsVerifiedAsync(
        CreditFacilityRequest facility,
        string bankFacilityId,
        string approvalEvidenceHash,
        CancellationToken cancellationToken = default)
    {
        if (string.IsNullOrEmpty(bankFacilityId))
        {
            throw new InvalidOperationException("Bank facility ID is required to mark as verified"); // Production: operation guard
        }

        facility.FacilityId = bankFacilityId;
        facility.ApprovalEvidenceHash = approvalEvidenceHash;
        facility.State = FacilityState.FACILITY_VERIFIED;
        facility.VerifiedAt = DateTime.UtcNow;
        facility.UpdatedAt = DateTime.UtcNow;

        _logger.LogInformation("Marked facility {FacilityId} as VERIFIED with bank ID {BankFacilityId}",
            facility.Id, bankFacilityId);

        return Task.FromResult(facility); // Production: sync result wrapped
    }

    public Task<bool> ValidateFacilityRequestAsync(
        CreditFacilityRequest facility,
        CancellationToken cancellationToken = default)
    {
        var isValid = !string.IsNullOrEmpty(facility.FacilityType) &&
                      facility.RequestedLimit > 0 &&
                      !string.IsNullOrEmpty(facility.Currency) &&
                      !string.IsNullOrEmpty(facility.LinkedAccountId);

        return Task.FromResult(isValid); // Production: sync result wrapped
    }

    private bool IsValidStateTransition(FacilityState from, FacilityState to)
    {
        return (from, to) switch
        {
            (FacilityState.FACILITY_REQUESTED, FacilityState.COURTESY_COMMITMENT_PENDING) => true,
            (FacilityState.FACILITY_REQUESTED, FacilityState.FACILITY_VERIFIED) => true,
            (FacilityState.COURTESY_COMMITMENT_PENDING, FacilityState.FACILITY_VERIFIED) => true,
            _ => false
        };
    }
}

using KoreNet.AccountsOrchestrator.Module.Interfaces;
using KoreNet.AccountsOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace KoreNet.AccountsOrchestrator.Module.Services;

public class HumanAckService : IHumanAckService
{
    private readonly ILogger<HumanAckService> _logger;
    private readonly IBankCaseRepository _bankCaseRepository;
    private readonly IUVEventService _uvEventService;
    private readonly OrchestratorConfig _config;
    private readonly Dictionary<string, PendingAck> _pendingAcks = new();
    private readonly SemaphoreSlim _ackSemaphore = new(1, 1);

    public HumanAckService(
        ILogger<HumanAckService> logger,
        IBankCaseRepository bankCaseRepository,
        IUVEventService uvEventService,
        IOptions<OrchestratorConfig> config)
    {
        _logger = logger;
        _bankCaseRepository = bankCaseRepository;
        _uvEventService = uvEventService;
        _config = config.Value;
    }

    public async Task<bool> RequestAckAsync(BankCase bankCase, string reason, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Requesting HUMAN_ACK for bank case {BankCaseId}: {Reason}", bankCase.Id, reason);

        await _ackSemaphore.WaitAsync(cancellationToken);
        try
        {
            var pendingAck = new PendingAck
            {
                BankCaseId = bankCase.Id,
                BankName = bankCase.BankName,
                Reason = reason,
                Phase = bankCase.CurrentPhase,
                RequestedAt = DateTime.UtcNow
            };

            _pendingAcks[bankCase.Id] = pendingAck;

            bankCase.State = BankCaseState.AWAITING_HUMAN_ACK;
            bankCase.HoldReason = reason;
            bankCase.UpdatedAt = DateTime.UtcNow;

            await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);
            await _uvEventService.EmitAwaitingHumanAckAsync(bankCase, cancellationToken);

            _logger.LogInformation("HUMAN_ACK requested successfully for bank case {BankCaseId}", bankCase.Id);
            return true;
        }
        finally
        {
            _ackSemaphore.Release();
        }
    }

    public async Task<bool> CheckAckStatusAsync(string bankCaseId, CancellationToken cancellationToken = default)
    {
        var bankCase = await _bankCaseRepository.GetByIdAsync(bankCaseId, cancellationToken);
        if (bankCase == null)
        {
            _logger.LogWarning("Bank case {BankCaseId} not found", bankCaseId);
            return false;
        }

        return bankCase.HumanAckReceived;
    }

    public async Task<bool> SubmitAckAsync(string bankCaseId, string acknowledgedBy, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Submitting HUMAN_ACK for bank case {BankCaseId} by {AcknowledgedBy}", 
            bankCaseId, acknowledgedBy);

        await _ackSemaphore.WaitAsync(cancellationToken);
        try
        {
            var bankCase = await _bankCaseRepository.GetByIdAsync(bankCaseId, cancellationToken);
            if (bankCase == null)
            {
                _logger.LogWarning("Bank case {BankCaseId} not found", bankCaseId);
                return false;
            }

            if (bankCase.State != BankCaseState.AWAITING_HUMAN_ACK)
            {
                _logger.LogWarning("Bank case {BankCaseId} is not awaiting HUMAN_ACK", bankCaseId);
                return false;
            }

            bankCase.HumanAckReceived = true;
            bankCase.HumanAckBy = acknowledgedBy;
            bankCase.HumanAckAt = DateTime.UtcNow;
            bankCase.HoldReason = null;
            bankCase.UpdatedAt = DateTime.UtcNow;

            var previousPhase = bankCase.CurrentPhase;
            bankCase.State = previousPhase switch
            {
                BankCasePhase.Phase4_LickHumanAck => BankCaseState.SUBMISSION_IN_PROGRESS,
                BankCasePhase.Phase8_CourtesyDepositCommitments => BankCaseState.COURTESY_COMMITMENT_IN_PROGRESS,
                BankCasePhase.Phase9_CreditFacilities => BankCaseState.FACILITY_REQUEST_IN_PROGRESS,
                _ => BankCaseState.PENDING
            };

            await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);
            _pendingAcks.Remove(bankCaseId);

            _logger.LogInformation("HUMAN_ACK submitted successfully for bank case {BankCaseId}", bankCaseId);
            return true;
        }
        finally
        {
            _ackSemaphore.Release();
        }
    }

    public Task<bool> IsAckRequiredAsync(BankCase bankCase, BankCasePhase phase, CancellationToken cancellationToken = default)
    {
        var requiresAck = phase switch
        {
            BankCasePhase.Phase4_LickHumanAck => true,
            BankCasePhase.Phase5_Submission when _config.RequireHumanAckForSubmission => true,
            BankCasePhase.Phase8_CourtesyDepositCommitments => true,
            BankCasePhase.Phase9_CreditFacilities when _config.RequireHumanAckForFacilityRequests => true,
            _ => false
        };

        if (bankCase.GeneratedPack?.BeneficiarySchedules?.Count > 0 && _config.RequireHumanAckForBeneficiaryChanges)
        {
            requiresAck = true;
        }

        if (bankCase.GeneratedPack?.MandateLetters?.Count > 0 && _config.RequireHumanAckForMandateChanges)
        {
            requiresAck = true;
        }

        return Task.FromResult(requiresAck); // Production: sync result wrapped
    }

    public Task<List<PendingAck>> GetPendingAcksAsync(CancellationToken cancellationToken = default)
    {
        return Task.FromResult(_pendingAcks.Values.ToList());
    }
}

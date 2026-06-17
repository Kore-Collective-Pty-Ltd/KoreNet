using KoreNet.AccountsOrchestrator.Module.Interfaces;
using KoreNet.AccountsOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreNet.AccountsOrchestrator.Module.Orchestrator;

public class DeltaProcessor : IDeltaProcessor
{
    private readonly ILogger<DeltaProcessor> _logger;
    private readonly IBankCaseRepository _bankCaseRepository;
    private readonly IUVEventService _uvEventService;
    private readonly IKycGatingService _kycGatingService;
    private readonly IBankConnectorService _bankConnectorService;

    public DeltaProcessor(
        ILogger<DeltaProcessor> logger,
        IBankCaseRepository bankCaseRepository,
        IUVEventService uvEventService,
        IKycGatingService kycGatingService,
        IBankConnectorService bankConnectorService)
    {
        _logger = logger;
        _bankCaseRepository = bankCaseRepository;
        _uvEventService = uvEventService;
        _kycGatingService = kycGatingService;
        _bankConnectorService = bankConnectorService;
    }

    public async Task<DeltaImpactReport> ProcessDeltaAsync(Delta delta, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Processing delta {DeltaId} of type {DeltaType}", delta.Id, delta.Type);

        var report = new DeltaImpactReport
        {
            DeltaId = delta.Id,
            DeltaType = delta.Type,
            ProcessedAt = DateTime.UtcNow
        };

        try
        {
            var impactedCases = await GetImpactedBankCasesAsync(delta, cancellationToken);
            report.ImpactedBankCaseIds = impactedCases.Select(c => c.Id).ToList();

            foreach (var bankCase in impactedCases)
            {
                var action = await ApplyDeltaToCaseAsync(delta, bankCase, cancellationToken);
                report.Actions.Add(action);
            }

            await _uvEventService.EmitDeltaAppliedAsync(delta, report, cancellationToken);

            _logger.LogInformation("Delta {DeltaId} processed. Impacted cases: {Count}", 
                delta.Id, report.ImpactedBankCaseIds.Count);
        }
        catch (Exception ex)
        {
            report.ErrorMessage = ex.Message;
            _logger.LogError(ex, "Error processing delta {DeltaId}", delta.Id);
        }

        return report;
    }

    public async Task<List<BankCase>> GetImpactedBankCasesAsync(Delta delta, CancellationToken cancellationToken = default)
    {
        var allCases = await _bankCaseRepository.GetAllAsync(cancellationToken);

        return delta.Type switch
        {
            DeltaType.KYC_STATUS_UPDATE => allCases.Where(c => 
                c.State == BankCaseState.KYC_PENDING_HOLD).ToList(),
            
            DeltaType.ADD_BANK => new List<BankCase>(),
            
            DeltaType.REMOVE_BANK => allCases.Where(c => 
                c.BankName.Equals(delta.Target.Bank, StringComparison.OrdinalIgnoreCase)).ToList(),
            
            DeltaType.SIGNATORY_ADD or DeltaType.SIGNATORY_REMOVE => allCases.Where(c =>
                c.GeneratedPack?.MandateLetters.Any(m => 
                    m.IssuingEntity.Equals(delta.Target.Entity, StringComparison.OrdinalIgnoreCase)) == true).ToList(),
            
            DeltaType.BENEFICIARY_ADD or DeltaType.BENEFICIARY_REMOVE => allCases.Where(c =>
                c.BankName.Equals(delta.Target.Bank, StringComparison.OrdinalIgnoreCase)).ToList(),
            
            DeltaType.MANDATE_SCOPE_UPDATE => allCases.Where(c =>
                c.GeneratedPack?.MandateLetters.Any(m => 
                    m.IssuingEntity.Equals(delta.Target.Entity, StringComparison.OrdinalIgnoreCase)) == true).ToList(),
            
            DeltaType.CONNECTOR_CREDENTIAL_ROTATION => allCases.Where(c =>
                c.BankName.Equals(delta.Target.Bank, StringComparison.OrdinalIgnoreCase)).ToList(),
            
            DeltaType.EVIDENCE_INGESTED => allCases.Where(c =>
                c.BankName.Equals(delta.Target.Bank, StringComparison.OrdinalIgnoreCase) &&
                c.State == BankCaseState.AWAITING_BANK_CONFIRMATION).ToList(),
            
            DeltaType.RESUBMIT_CASE => allCases.Where(c =>
                c.Id == delta.Target.BankCaseId).ToList(),
            
            DeltaType.CAPABILITY_RESTRICT => allCases.Where(c =>
                c.BankName.Equals(delta.Target.Bank, StringComparison.OrdinalIgnoreCase)).ToList(),
            
            DeltaType.SET_MANUAL_ONLY => allCases.Where(c =>
                c.BankName.Equals(delta.Target.Bank, StringComparison.OrdinalIgnoreCase)).ToList(),
            
            _ => new List<BankCase>()
        };
    }

    public async Task<bool> ValidateDeltaAsync(Delta delta, CancellationToken cancellationToken = default)
    {
        if (string.IsNullOrEmpty(delta.BaselineVersion) || string.IsNullOrEmpty(delta.BaselineHash))
        {
            _logger.LogWarning("Delta {DeltaId} missing baseline reference", delta.Id);
            return false;
        }

        if (delta.RequiresHumanAck && !delta.HumanAckReceived)
        {
            _logger.LogWarning("Delta {DeltaId} requires HUMAN_ACK", delta.Id);
            return false;
        }

        return true;
    }

    private async Task<DeltaImpactAction> ApplyDeltaToCaseAsync(Delta delta, BankCase bankCase, CancellationToken cancellationToken)
    {
        var action = new DeltaImpactAction
        {
            BankCaseId = bankCase.Id,
            ResumeFromPhase = bankCase.CurrentPhase
        };

        try
        {
            switch (delta.Type)
            {
                case DeltaType.KYC_STATUS_UPDATE:
                    await ApplyKycStatusUpdateAsync(delta, bankCase, cancellationToken);
                    action.ActionDescription = "KYC status updated, case unblocked";
                    break;

                case DeltaType.EVIDENCE_INGESTED:
                    await ApplyEvidenceIngestedAsync(delta, bankCase, cancellationToken);
                    action.ActionDescription = "Evidence ingested, identifiers extracted";
                    break;

                case DeltaType.CONNECTOR_CREDENTIAL_ROTATION:
                    await ApplyCredentialRotationAsync(delta, bankCase, cancellationToken);
                    action.ActionDescription = "Credentials rotated, capability proof re-run";
                    action.ResumeFromPhase = BankCasePhase.Phase0_CapabilityProof;
                    break;

                case DeltaType.SET_MANUAL_ONLY:
                    bankCase.State = BankCaseState.MANUAL_ONLY;
                    bankCase.HoldReason = delta.Payload.TryGetValue("reason", out var reason) 
                        ? reason 
                        : "Set to manual only via delta";
                    await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);
                    action.ActionDescription = "Bank case set to MANUAL_ONLY";
                    break;

                case DeltaType.CAPABILITY_RESTRICT:
                    await ApplyCapabilityRestrictAsync(delta, bankCase, cancellationToken);
                    action.ActionDescription = "Capabilities restricted";
                    break;

                case DeltaType.RESUBMIT_CASE:
                    bankCase.State = BankCaseState.PACK_READY_FOR_SIGNATURE;
                    bankCase.CurrentPhase = BankCasePhase.Phase4_LickHumanAck;
                    bankCase.HumanAckReceived = false;
                    await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);
                    action.ActionDescription = "Case reset for resubmission";
                    action.ResumeFromPhase = BankCasePhase.Phase4_LickHumanAck;
                    break;

                default:
                    action.ActionDescription = $"Delta type {delta.Type} applied";
                    break;
            }

            action.Completed = true;
        }
        catch (Exception ex)
        {
            action.Completed = false;
            action.ErrorMessage = ex.Message;
            _logger.LogError(ex, "Error applying delta to bank case {BankCaseId}", bankCase.Id);
        }

        return action;
    }

    private async Task ApplyKycStatusUpdateAsync(Delta delta, BankCase bankCase, CancellationToken cancellationToken)
    {
        if (delta.Payload.TryGetValue("person", out var person) &&
            delta.Payload.TryGetValue("status", out var status))
        {
            await _kycGatingService.UpdatePersonKycStatusAsync(
                person, 
                Enum.Parse<KycStatus>(status), 
                cancellationToken);
        }

        var canProceed = await _kycGatingService.CanProceedWithPhaseAsync(
            bankCase, bankCase.CurrentPhase, cancellationToken);

        if (canProceed && bankCase.State == BankCaseState.KYC_PENDING_HOLD)
        {
            bankCase.State = BankCaseState.PACK_READY_FOR_SIGNATURE;
            bankCase.HoldReason = null;
            await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);
        }
    }

    private async Task ApplyEvidenceIngestedAsync(Delta delta, BankCase bankCase, CancellationToken cancellationToken)
    {
        if (delta.Payload.TryGetValue("evidenceHash", out var hash))
        {
            var confirmation = bankCase.BankConfirmation ?? new BankConfirmation();
            confirmation.RawEvidenceHash = hash;
            confirmation.ReceivedAt = DateTime.UtcNow;

            if (delta.Payload.TryGetValue("cif", out var cif))
            {
                confirmation.CIF = cif;
            }

            if (delta.Payload.TryGetValue("accountNumbers", out var accountNumbers))
            {
                foreach (var accNum in accountNumbers.Split(','))
                {
                    confirmation.ConfirmedAccounts.Add(new ConfirmedAccount
                    {
                        AccountNumber = accNum.Trim(),
                        Status = "CONFIRMED"
                    });
                }
            }

            bankCase.BankConfirmation = confirmation;
            bankCase.State = BankCaseState.BANK_CONFIRMATION_RECEIVED;
            await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);
        }
    }

    private async Task ApplyCredentialRotationAsync(Delta delta, BankCase bankCase, CancellationToken cancellationToken)
    {
        var newProof = await _bankConnectorService.ProbeCapabilitiesAsync(bankCase.BankName, cancellationToken);
        bankCase.CapabilityProof = newProof;
        await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);
    }

    private async Task ApplyCapabilityRestrictAsync(Delta delta, BankCase bankCase, CancellationToken cancellationToken)
    {
        if (bankCase.CapabilityProof?.Introspection != null)
        {
            if (delta.Payload.TryGetValue("restrictAccountOpening", out var restrictAcct) && 
                restrictAcct == "true")
            {
                bankCase.CapabilityProof.Introspection.SupportsAccountOpening = false;
            }

            if (delta.Payload.TryGetValue("restrictStatements", out var restrictStmt) && 
                restrictStmt == "true")
            {
                bankCase.CapabilityProof.Introspection.SupportsStatements = false;
            }

            await _bankCaseRepository.UpdateAsync(bankCase, cancellationToken);
        }
    }
}

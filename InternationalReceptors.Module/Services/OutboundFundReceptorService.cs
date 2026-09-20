using System;
using System.Threading.Tasks;
using InternationalReceptors.Module.Config;
using InternationalReceptors.Module.Models;
using Microsoft.Extensions.Logging;

namespace InternationalReceptors.Module.Services;

public interface IOutboundFundReceptorService
{
    Task<ReceptorProcessingResult> ProcessOutboundSignalAsync(InternationalFundSignal signal);
    Task<ReceptorProcessingResult> DispatchSwiftOutboundAsync(InternationalFundSignal signal);
    Task<ReceptorProcessingResult> DispatchSepaOutboundAsync(InternationalFundSignal signal);
    Task<ReceptorProcessingResult> DispatchFedwireOutboundAsync(InternationalFundSignal signal);
    Task<ReceptorProcessingResult> DispatchBlockchainOutboundAsync(InternationalFundSignal signal);
    bool EvaluateOutboundArmingCondition(InternationalFundSignal signal);
}

public class OutboundFundReceptorService : IOutboundFundReceptorService
{
    private readonly ILogger<OutboundFundReceptorService> _logger;
    private readonly IDebitedDeliveryService _debitDelivery;
    private readonly IComplianceGateService _complianceGate;
    private readonly InternationalReceptorsConfig _config;

    public OutboundFundReceptorService(
        ILogger<OutboundFundReceptorService> logger,
        IDebitedDeliveryService debitDelivery,
        IComplianceGateService complianceGate,
        InternationalReceptorsConfig config)
    {
        _logger = logger;
        _debitDelivery = debitDelivery;
        _complianceGate = complianceGate;
        _config = config;
    }

    public async Task<ReceptorProcessingResult> ProcessOutboundSignalAsync(InternationalFundSignal signal)
    {
        _logger.LogInformation(
            "Processing OUTBOUND international signal: SignalId={SignalId}, KoreId={KoreId}, Rail={Rail}, Amount={Amount} {Currency}",
            signal.SignalId, signal.KoreId, signal.Rail, signal.Amount, signal.Currency);

        var result = new ReceptorProcessingResult
        {
            ReceptorId = signal.SignalId,
            KoreId = signal.KoreId,
            Direction = ReceptorDirection.OUTBOUND,
            Amount = signal.Amount,
            Currency = signal.Currency,
            Rail = signal.Rail.ToString(),
            TriggerType = signal.TriggerType.ToString()
        };

        var complianceResult = await _complianceGate.ValidateOutboundAsync(signal);
        result.Compliance = complianceResult;

        if (!complianceResult.Passed)
        {
            _logger.LogWarning(
                "OUTBOUND compliance gate FAILED: KoreId={KoreId}, Flags={Flags}",
                signal.KoreId, string.Join(",", complianceResult.Flags));

            result.Success = false;
            result.DeliveryStatus = FundDeliveryStatus.REJECTED;
            result.ErrorMessage = $"Compliance gate failed: {string.Join(", ", complianceResult.Flags)}";
            return result;
        }

        var isArmed = EvaluateOutboundArmingCondition(signal);
        if (!isArmed)
        {
            _logger.LogInformation(
                "OUTBOUND signal NOT armed: KoreId={KoreId}, awaiting debit authorization",
                signal.KoreId);

            result.Success = true;
            result.DeliveryStatus = FundDeliveryStatus.PENDING;
            result.ProcessedAtUtc = DateTime.UtcNow;
            return result;
        }

        if (_config.DebitDelivery.AutoDebitOnOutbound && signal.Flags.DebitAuthorized)
        {
            var deliveryResult = await _debitDelivery.ExecuteDebitDeliveryAsync(new DebitDeliveryRequest
            {
                KoreId = signal.KoreId,
                Uetr = signal.Uetr,
                DebitAccount = signal.Originator.Account ?? string.Empty,
                CreditAccount = signal.Beneficiary.Account ?? signal.Beneficiary.Iban ?? string.Empty,
                Amount = signal.Amount,
                Currency = signal.Currency,
                Rail = signal.Rail.ToString(),
                Narrative = $"OUTBOUND/{signal.Rail}/{signal.KoreId}",
                RemittanceInfo = $"/KORE/{signal.KoreId}/UETR/{signal.Uetr ?? "AUTO"}",
                Beneficiary = signal.Beneficiary
            });

            result.DebitDelivery = deliveryResult;
            // A delivery that did not execute is not a debit that happened.
            result.DeliveryStatus = deliveryResult.Executed
                ? FundDeliveryStatus.DELIVERED
                : FundDeliveryStatus.FAILED;
            result.DeliveryAccount = deliveryResult.CreditAccount;
        }
        else
        {
            result.DeliveryStatus = FundDeliveryStatus.VALIDATED;
        }

        result.Success = true;
        result.ProcessedAtUtc = DateTime.UtcNow;

        _logger.LogInformation(
            "OUTBOUND signal processed: KoreId={KoreId}, Status={Status}, DeliveryAccount={Account}",
            signal.KoreId, result.DeliveryStatus, result.DeliveryAccount);

        return result;
    }

    public async Task<ReceptorProcessingResult> DispatchSwiftOutboundAsync(InternationalFundSignal signal)
    {
        signal.TriggerType = TriggerType.MT103_RECEIVED;
        signal.Rail = ReceptorRail.SWIFT;
        signal.Direction = ReceptorDirection.OUTBOUND;
        return await ProcessOutboundSignalAsync(signal);
    }

    public async Task<ReceptorProcessingResult> DispatchSepaOutboundAsync(InternationalFundSignal signal)
    {
        signal.TriggerType = TriggerType.PACS008_PAYMENT;
        signal.Rail = ReceptorRail.SEPA;
        signal.Direction = ReceptorDirection.OUTBOUND;
        return await ProcessOutboundSignalAsync(signal);
    }

    public async Task<ReceptorProcessingResult> DispatchFedwireOutboundAsync(InternationalFundSignal signal)
    {
        signal.TriggerType = TriggerType.FEDWIRE_IMAD;
        signal.Rail = ReceptorRail.Fedwire;
        signal.Direction = ReceptorDirection.OUTBOUND;
        return await ProcessOutboundSignalAsync(signal);
    }

    public async Task<ReceptorProcessingResult> DispatchBlockchainOutboundAsync(InternationalFundSignal signal)
    {
        signal.TriggerType = TriggerType.BLOCKCHAIN_CONFIRMATION;
        signal.Rail = ReceptorRail.Blockchain;
        signal.Direction = ReceptorDirection.OUTBOUND;
        return await ProcessOutboundSignalAsync(signal);
    }

    public bool EvaluateOutboundArmingCondition(InternationalFundSignal signal)
    {
        var hasDebitAuth = signal.Flags.DebitAuthorized;
        var hasBeneficiary = !string.IsNullOrEmpty(signal.Beneficiary.Account) ||
                             !string.IsNullOrEmpty(signal.Beneficiary.Iban);
        var hasAmount = signal.Amount > 0;
        var complianceCleared = signal.Flags.ComplianceCleared;
        var hasOriginator = !string.IsNullOrEmpty(signal.Originator.Account) ||
                            !string.IsNullOrEmpty(signal.Originator.Iban);

        var isArmed = hasDebitAuth && hasBeneficiary && hasAmount && complianceCleared && hasOriginator;

        _logger.LogDebug(
            "Outbound arming evaluation: DebitAuth={DebitAuth}, Beneficiary={Beneficiary}, Amount={Amount}, Compliance={Compliance}, Originator={Originator} => Armed={Armed}",
            hasDebitAuth, hasBeneficiary, hasAmount, complianceCleared, hasOriginator, isArmed);

        return isArmed;
    }
}

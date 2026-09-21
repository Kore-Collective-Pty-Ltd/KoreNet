using System;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using InternationalReceptors.Module.Config;
using InternationalReceptors.Module.Models;
using Microsoft.Extensions.Logging;

namespace InternationalReceptors.Module.Services;

public interface IInboundFundReceptorService
{
    Task<ReceptorProcessingResult> ProcessInboundSignalAsync(InternationalFundSignal signal);
    Task<ReceptorProcessingResult> ProcessMT103ReceivedAsync(InternationalFundSignal signal);
    Task<ReceptorProcessingResult> ProcessSepaInboundAsync(InternationalFundSignal signal);
    Task<ReceptorProcessingResult> ProcessFedwireInboundAsync(InternationalFundSignal signal);
    Task<ReceptorProcessingResult> ProcessBlockchainInboundAsync(InternationalFundSignal signal);
    bool EvaluateInboundArmingCondition(InternationalFundSignal signal);
}

public class InboundFundReceptorService : IInboundFundReceptorService
{
    private readonly ILogger<InboundFundReceptorService> _logger;
    private readonly IDebitedDeliveryService _debitDelivery;
    private readonly IComplianceGateService _complianceGate;
    private readonly InternationalReceptorsConfig _config;

    public InboundFundReceptorService(
        ILogger<InboundFundReceptorService> logger,
        IDebitedDeliveryService debitDelivery,
        IComplianceGateService complianceGate,
        InternationalReceptorsConfig config)
    {
        _logger = logger;
        _debitDelivery = debitDelivery;
        _complianceGate = complianceGate;
        _config = config;
    }

    public async Task<ReceptorProcessingResult> ProcessInboundSignalAsync(InternationalFundSignal signal)
    {
        _logger.LogInformation(
            "Processing INBOUND international signal: SignalId={SignalId}, KoreId={KoreId}, Rail={Rail}, Trigger={Trigger}, Amount={Amount} {Currency}",
            signal.SignalId, signal.KoreId, signal.Rail, signal.TriggerType, signal.Amount, signal.Currency);

        var result = new ReceptorProcessingResult
        {
            ReceptorId = signal.SignalId,
            KoreId = signal.KoreId,
            Direction = ReceptorDirection.INBOUND,
            Amount = signal.Amount,
            Currency = signal.Currency,
            Rail = signal.Rail.ToString(),
            TriggerType = signal.TriggerType.ToString()
        };

        var complianceResult = await _complianceGate.ValidateInboundAsync(signal);
        result.Compliance = complianceResult;

        if (!complianceResult.Passed)
        {
            _logger.LogWarning(
                "INBOUND compliance gate FAILED: KoreId={KoreId}, Flags={Flags}",
                signal.KoreId, string.Join(",", complianceResult.Flags));

            result.Success = false;
            result.DeliveryStatus = FundDeliveryStatus.REJECTED;
            result.ErrorMessage = $"Compliance gate failed: {string.Join(", ", complianceResult.Flags)}";
            return result;
        }

        var isArmed = EvaluateInboundArmingCondition(signal);
        if (!isArmed)
        {
            _logger.LogInformation(
                "INBOUND signal NOT armed yet: KoreId={KoreId}, awaiting settlement confirmation",
                signal.KoreId);

            result.Success = true;
            result.DeliveryStatus = FundDeliveryStatus.PENDING;
            result.ProcessedAtUtc = DateTime.UtcNow;
            return result;
        }

        result.DeliveryStatus = FundDeliveryStatus.VALIDATED;

        if (_config.DebitDelivery.AutoDebitOnInbound && signal.Flags.DebitAuthorized)
        {
            var deliveryResult = await _debitDelivery.ExecuteDebitDeliveryAsync(new DebitDeliveryRequest
            {
                KoreId = signal.KoreId,
                Uetr = signal.Uetr,
                DebitAccount = signal.Originator.Account ?? string.Empty,
                CreditAccount = signal.Beneficiary.Account ?? signal.Beneficiary.VaultId ?? string.Empty,
                Amount = signal.Amount,
                Currency = signal.Currency,
                Rail = signal.Rail.ToString(),
                Narrative = $"INBOUND/{signal.Rail}/{signal.KoreId}",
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

        result.Success = true;
        result.ProcessedAtUtc = DateTime.UtcNow;

        _logger.LogInformation(
            "INBOUND signal processed: KoreId={KoreId}, Status={Status}, DeliveryAccount={Account}",
            signal.KoreId, result.DeliveryStatus, result.DeliveryAccount);

        return result;
    }

    public async Task<ReceptorProcessingResult> ProcessMT103ReceivedAsync(InternationalFundSignal signal)
    {
        signal.TriggerType = TriggerType.MT103_RECEIVED;
        signal.Rail = ReceptorRail.SWIFT;
        signal.Direction = ReceptorDirection.INBOUND;
        return await ProcessInboundSignalAsync(signal);
    }

    public async Task<ReceptorProcessingResult> ProcessSepaInboundAsync(InternationalFundSignal signal)
    {
        signal.TriggerType = TriggerType.PACS008_PAYMENT;
        signal.Rail = ReceptorRail.SEPA;
        signal.Direction = ReceptorDirection.INBOUND;
        return await ProcessInboundSignalAsync(signal);
    }

    public async Task<ReceptorProcessingResult> ProcessFedwireInboundAsync(InternationalFundSignal signal)
    {
        signal.TriggerType = TriggerType.FEDWIRE_IMAD;
        signal.Rail = ReceptorRail.Fedwire;
        signal.Direction = ReceptorDirection.INBOUND;
        return await ProcessInboundSignalAsync(signal);
    }

    public async Task<ReceptorProcessingResult> ProcessBlockchainInboundAsync(InternationalFundSignal signal)
    {
        signal.TriggerType = TriggerType.BLOCKCHAIN_CONFIRMATION;
        signal.Rail = ReceptorRail.Blockchain;
        signal.Direction = ReceptorDirection.INBOUND;
        return await ProcessInboundSignalAsync(signal);
    }

    public bool EvaluateInboundArmingCondition(InternationalFundSignal signal)
    {
        var hasSettlement = signal.Flags.SettlementConfirmed;
        var hasBeneficiary = !string.IsNullOrEmpty(signal.Beneficiary.Account) ||
                             !string.IsNullOrEmpty(signal.Beneficiary.Iban) ||
                             !string.IsNullOrEmpty(signal.Beneficiary.VaultId);
        var hasAmount = signal.Amount > 0;
        var complianceCleared = signal.Flags.ComplianceCleared;

        var isArmed = hasSettlement && hasBeneficiary && hasAmount && complianceCleared;

        _logger.LogDebug(
            "Inbound arming evaluation: Settlement={Settlement}, Beneficiary={Beneficiary}, Amount={Amount}, Compliance={Compliance} => Armed={Armed}",
            hasSettlement, hasBeneficiary, hasAmount, complianceCleared, isArmed);

        return isArmed;
    }
}

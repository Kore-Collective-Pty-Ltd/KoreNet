using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using InternationalReceptors.Module.Config;
using InternationalReceptors.Module.Models;
using Microsoft.Extensions.Logging;

namespace InternationalReceptors.Module.Services;

public interface IComplianceGateService
{
    Task<ComplianceResult> ValidateInboundAsync(InternationalFundSignal signal);
    Task<ComplianceResult> ValidateOutboundAsync(InternationalFundSignal signal);
}

public class ComplianceGateService : IComplianceGateService
{
    private readonly ILogger<ComplianceGateService> _logger;
    private readonly ComplianceGateConfig _config;

    public ComplianceGateService(
        ILogger<ComplianceGateService> logger,
        ComplianceGateConfig config)
    {
        _logger = logger;
        _config = config;
    }

    public async Task<ComplianceResult> ValidateInboundAsync(InternationalFundSignal signal)
    {
        _logger.LogInformation(
            "Running INBOUND compliance gate: KoreId={KoreId}, Amount={Amount} {Currency}, Originator={Originator}, BeneficiaryCountry={Country}",
            signal.KoreId, signal.Amount, signal.Currency, signal.Originator.Name, signal.Beneficiary.Country);

        var result = new ComplianceResult { Passed = true };
        var flags = new List<string>();

        if (_config.SanctionsScreening)
        {
            var sanctionsCleared = await ScreenSanctionsAsync(signal);
            result.SanctionsCleared = sanctionsCleared;
            if (!sanctionsCleared)
            {
                flags.Add("SANCTIONS_HIT");
                result.Passed = false;
            }
        }
        else
        {
            result.SanctionsCleared = true;
        }

        if (_config.AmlCheck)
        {
            var amlCleared = await ScreenAmlAsync(signal);
            result.AmlCleared = amlCleared;
            if (!amlCleared)
            {
                flags.Add("AML_FLAG");
                result.Passed = false;
            }
        }
        else
        {
            result.AmlCleared = true;
        }

        if (_config.TravelRule && signal.Amount >= _config.TravelRuleThresholdUsd)
        {
            var travelRuleCompliant = signal.Flags.TravelRuleCompliant ||
                                      HasRequiredOriginatorInfo(signal);
            result.TravelRuleCompliant = travelRuleCompliant;
            if (!travelRuleCompliant)
            {
                flags.Add("TRAVEL_RULE_MISSING_INFO");
                result.Passed = false;
            }
        }
        else
        {
            result.TravelRuleCompliant = true;
        }

        if (_config.FatfValidation)
        {
            var fatfCompliant = signal.Flags.FatfCompliant || !IsHighRiskJurisdiction(signal.Originator.Country);
            result.FatfCompliant = fatfCompliant;
            if (!fatfCompliant)
            {
                flags.Add("FATF_HIGH_RISK_JURISDICTION");
            }
        }
        else
        {
            result.FatfCompliant = true;
        }

        result.Flags = flags;
        result.RiskClassification = DetermineRiskClassification(signal, flags);

        _logger.LogInformation(
            "INBOUND compliance gate result: KoreId={KoreId}, Passed={Passed}, Risk={Risk}, Flags={Flags}",
            signal.KoreId, result.Passed, result.RiskClassification, string.Join(",", flags));

        return result;
    }

    public async Task<ComplianceResult> ValidateOutboundAsync(InternationalFundSignal signal)
    {
        _logger.LogInformation(
            "Running OUTBOUND compliance gate: KoreId={KoreId}, Amount={Amount} {Currency}, BeneficiaryCountry={Country}",
            signal.KoreId, signal.Amount, signal.Currency, signal.Beneficiary.Country);

        var result = new ComplianceResult { Passed = true };
        var flags = new List<string>();

        if (_config.SanctionsScreening)
        {
            var sanctionsCleared = await ScreenSanctionsAsync(signal);
            result.SanctionsCleared = sanctionsCleared;
            if (!sanctionsCleared)
            {
                flags.Add("SANCTIONS_HIT");
                result.Passed = false;
            }
        }
        else
        {
            result.SanctionsCleared = true;
        }

        if (_config.AmlCheck)
        {
            var amlCleared = await ScreenAmlAsync(signal);
            result.AmlCleared = amlCleared;
            if (!amlCleared)
            {
                flags.Add("AML_FLAG");
                result.Passed = false;
            }
        }
        else
        {
            result.AmlCleared = true;
        }

        if (_config.OfacScreening)
        {
            var ofacCleared = await ScreenOfacAsync(signal);
            if (!ofacCleared)
            {
                flags.Add("OFAC_HIT");
                result.Passed = false;
            }
        }

        if (_config.TravelRule && signal.Amount >= _config.TravelRuleThresholdUsd)
        {
            var travelRuleCompliant = signal.Flags.TravelRuleCompliant ||
                                      (HasRequiredOriginatorInfo(signal) && HasRequiredBeneficiaryInfo(signal));
            result.TravelRuleCompliant = travelRuleCompliant;
            if (!travelRuleCompliant)
            {
                flags.Add("TRAVEL_RULE_MISSING_INFO");
                result.Passed = false;
            }
        }
        else
        {
            result.TravelRuleCompliant = true;
        }

        if (_config.FatfValidation)
        {
            var fatfCompliant = signal.Flags.FatfCompliant || !IsHighRiskJurisdiction(signal.Beneficiary.Country);
            result.FatfCompliant = fatfCompliant;
            if (!fatfCompliant)
            {
                flags.Add("FATF_HIGH_RISK_JURISDICTION");
            }
        }
        else
        {
            result.FatfCompliant = true;
        }

        result.Flags = flags;
        result.RiskClassification = DetermineRiskClassification(signal, flags);

        _logger.LogInformation(
            "OUTBOUND compliance gate result: KoreId={KoreId}, Passed={Passed}, Risk={Risk}, Flags={Flags}",
            signal.KoreId, result.Passed, result.RiskClassification, string.Join(",", flags));

        return result;
    }

    private Task<bool> ScreenSanctionsAsync(InternationalFundSignal signal)
    {
        _logger.LogDebug("Sanctions screening: KoreId={KoreId}", signal.KoreId);
        return Task.FromResult(signal.Flags.SanctionsScreened);
    }

    private Task<bool> ScreenAmlAsync(InternationalFundSignal signal)
    {
        _logger.LogDebug("AML screening: KoreId={KoreId}", signal.KoreId);
        return Task.FromResult(signal.Flags.AmlCleared);
    }

    private Task<bool> ScreenOfacAsync(InternationalFundSignal signal)
    {
        _logger.LogDebug("OFAC screening: KoreId={KoreId}", signal.KoreId);
        return Task.FromResult(signal.Flags.SanctionsScreened);
    }

    private static bool HasRequiredOriginatorInfo(InternationalFundSignal signal)
    {
        return !string.IsNullOrEmpty(signal.Originator.Name) &&
               (!string.IsNullOrEmpty(signal.Originator.Account) || !string.IsNullOrEmpty(signal.Originator.Iban));
    }

    private static bool HasRequiredBeneficiaryInfo(InternationalFundSignal signal)
    {
        return !string.IsNullOrEmpty(signal.Beneficiary.Name) &&
               (!string.IsNullOrEmpty(signal.Beneficiary.Account) || !string.IsNullOrEmpty(signal.Beneficiary.Iban));
    }

    private static bool IsHighRiskJurisdiction(string? country)
    {
        if (string.IsNullOrEmpty(country)) return false;
        var highRisk = new HashSet<string>(StringComparer.OrdinalIgnoreCase)
        {
            "KP", "IR", "SY", "MM", "YE", "LY", "SO", "SD", "AF"
        };
        return highRisk.Contains(country);
    }

    private static string DetermineRiskClassification(InternationalFundSignal signal, List<string> flags)
    {
        if (flags.Count > 0) return "HIGH";
        if (signal.Amount >= 10_000_000) return "ELEVATED";
        if (signal.Amount >= 1_000_000) return "MEDIUM";
        return "LOW";
    }
}

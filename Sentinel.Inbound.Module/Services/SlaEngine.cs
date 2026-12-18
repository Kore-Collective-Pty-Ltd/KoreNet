using System;
using Microsoft.Extensions.Logging;
using Sentinel.Inbound.Module.Config;
using Sentinel.Inbound.Module.Models;

namespace Sentinel.Inbound.Module.Services;

/// <summary>
/// SLA Engine for determining SLA deadlines based on classification hints.
/// SLA Rules:
/// - Treasury / Large Value: 60 minutes
/// - Same Bank Treasury: 15 minutes
/// - Default: 2 hours
/// </summary>
public interface ISlaEngine
{
    int DetermineSlaMinutes(ClassificationHints hints);
    int DetermineSlaMinutes(ClassificationHints hints, string? bankCode);
    DateTime CalculateSlaDueTime(DateTime armedAtUtc, ClassificationHints hints);
    DateTime CalculateSlaDueTime(DateTime armedAtUtc, ClassificationHints hints, string? bankCode);
    bool IsSlaBreached(DateTime armedAtUtc, DateTime slaDueAtUtc);
    TimeSpan GetTimeRemaining(DateTime slaDueAtUtc);
    string GetSlaCategory(ClassificationHints hints);
}

public class SlaEngine : ISlaEngine
{
    private readonly ILogger<SlaEngine> _logger;
    private readonly SlaConfig _slaConfig;

    public SlaEngine(ILogger<SlaEngine> logger, ISentinelConfigService configService)
    {
        _logger = logger;
        _slaConfig = configService.CurrentConfig.Sla;
    }

    public SlaEngine(ILogger<SlaEngine> logger, SlaConfig slaConfig)
    {
        _logger = logger;
        _slaConfig = slaConfig;
    }

    private static readonly Dictionary<string, int> _perBankSlaOverrideMinutes = new(StringComparer.OrdinalIgnoreCase)
    {
        ["FNB"] = 360,
        ["ABSA"] = 1440,
        ["CAPITEC"] = 120,
        ["DEUTSCHE"] = 1440,
        ["ABN_AMRO"] = 2160,
        ["JPM"] = 360,
        ["CITI"] = 1440,
        ["STANDARD_BANK"] = 720,
        ["NEDBANK"] = 720,
        ["INVESTEC"] = 480,
        ["HSBC"] = 720,
        ["BARCLAYS"] = 720,
        ["WELLS_FARGO"] = 360,
        ["BOA"] = 480,
        ["BNP_PARIBAS"] = 1440,
        ["UBS"] = 720,
        ["ING"] = 1440
    };

    public int DetermineSlaMinutes(ClassificationHints hints)
    {
        return DetermineSlaMinutes(hints, null);
    }

    public int DetermineSlaMinutes(ClassificationHints hints, string? bankCode)
    {
        if (!string.IsNullOrEmpty(bankCode) && _perBankSlaOverrideMinutes.TryGetValue(bankCode, out var bankSlaMinutes))
        {
            _logger.LogDebug(
                "SLA determined: Per-bank override for {BankCode} - {Minutes} minutes",
                bankCode, bankSlaMinutes);
            return bankSlaMinutes;
        }

        if (hints.IsSameBankTreasury)
        {
            _logger.LogDebug("SLA determined: Same Bank Treasury - {Minutes} minutes", _slaConfig.SameBankTreasuryMinutes);
            return _slaConfig.SameBankTreasuryMinutes;
        }

        if (hints.IsTreasuryOrLargeValue)
        {
            _logger.LogDebug("SLA determined: Treasury/Large Value - {Minutes} minutes", _slaConfig.TreasuryLargeValueMinutes);
            return _slaConfig.TreasuryLargeValueMinutes;
        }

        _logger.LogDebug("SLA determined: Default - {Minutes} minutes", _slaConfig.DefaultMinutes);
        return _slaConfig.DefaultMinutes;
    }

    public DateTime CalculateSlaDueTime(DateTime armedAtUtc, ClassificationHints hints)
    {
        return CalculateSlaDueTime(armedAtUtc, hints, null);
    }

    public DateTime CalculateSlaDueTime(DateTime armedAtUtc, ClassificationHints hints, string? bankCode)
    {
        var slaMinutes = DetermineSlaMinutes(hints, bankCode);
        var slaDueAtUtc = armedAtUtc.AddMinutes(slaMinutes);

        _logger.LogInformation(
            "SLA due time calculated: Armed at {ArmedAt}, Due at {DueAt} ({Minutes} minutes){BankOverride}",
            armedAtUtc.ToString("O"),
            slaDueAtUtc.ToString("O"),
            slaMinutes,
            string.IsNullOrEmpty(bankCode) ? "" : $" [Bank: {bankCode}]");

        return slaDueAtUtc;
    }

    public bool IsSlaBreached(DateTime armedAtUtc, DateTime slaDueAtUtc)
    {
        var now = DateTime.UtcNow;
        var breached = now >= slaDueAtUtc;

        if (breached)
        {
            var breachDuration = now - slaDueAtUtc;
            _logger.LogWarning(
                "SLA BREACHED: Due at {DueAt}, Current time {Now}, Breach duration {Duration}",
                slaDueAtUtc.ToString("O"),
                now.ToString("O"),
                breachDuration);
        }

        return breached;
    }

    public TimeSpan GetTimeRemaining(DateTime slaDueAtUtc)
    {
        var now = DateTime.UtcNow;
        var remaining = slaDueAtUtc - now;
        return remaining > TimeSpan.Zero ? remaining : TimeSpan.Zero;
    }

    public string GetSlaCategory(ClassificationHints hints)
    {
        if (hints.IsSameBankTreasury)
            return "SAME_BANK_TREASURY";
        if (hints.IsTreasuryOrLargeValue)
            return "TREASURY_LARGE_VALUE";
        return "DEFAULT";
    }
}

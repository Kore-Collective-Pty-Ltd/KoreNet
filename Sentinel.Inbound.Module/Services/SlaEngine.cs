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
    DateTime CalculateSlaDueTime(DateTime armedAtUtc, ClassificationHints hints);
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

    public int DetermineSlaMinutes(ClassificationHints hints)
    {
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
        var slaMinutes = DetermineSlaMinutes(hints);
        var slaDueAtUtc = armedAtUtc.AddMinutes(slaMinutes);
        
        _logger.LogInformation(
            "SLA due time calculated: Armed at {ArmedAt}, Due at {DueAt} ({Minutes} minutes)",
            armedAtUtc.ToString("O"),
            slaDueAtUtc.ToString("O"),
            slaMinutes);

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

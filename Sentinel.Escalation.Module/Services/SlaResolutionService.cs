using Microsoft.Extensions.Logging;
using Sentinel.Escalation.Module.Config;

namespace Sentinel.Escalation.Module.Services;

/// <summary>
/// Service for resolving SLA profiles and computing deadlines.
/// Resolution order: swift_bic exact match → swift_bic_prefix → country + bank name → default
/// </summary>
public sealed class SlaResolutionService
{
    private readonly ILogger<SlaResolutionService> _logger;
    private readonly SentinelConfigBundle _config;

    public SlaResolutionService(ILogger<SlaResolutionService> logger, SentinelConfigBundle config)
    {
        _logger = logger;
        _config = config;
    }

    /// <summary>
    /// Resolve SLA profile for a case based on bank details.
    /// </summary>
    public SlaProfile ResolveSlaProfile(string? swiftBic, string? country, string bank)
    {
        // 1) Try swift_bic exact match
        if (!string.IsNullOrEmpty(swiftBic))
        {
            var exactMatch = _config.SlaOverrides.Banks
                .FirstOrDefault(b => string.Equals(b.SwiftBic, swiftBic, StringComparison.OrdinalIgnoreCase));
            
            if (exactMatch != null)
            {
                _logger.LogDebug("SLA profile resolved by swift_bic exact match: {SwiftBic}", swiftBic);
                return CreateProfile(exactMatch, $"swift_bic:{swiftBic}");
            }
        }

        // 2) Try swift_bic_prefix match
        if (!string.IsNullOrEmpty(swiftBic) && swiftBic.Length >= 4)
        {
            var prefix = swiftBic[..4];
            var prefixMatch = _config.SlaOverrides.Banks
                .FirstOrDefault(b => !string.IsNullOrEmpty(b.SwiftBicPrefix) && 
                                     swiftBic.StartsWith(b.SwiftBicPrefix, StringComparison.OrdinalIgnoreCase));
            
            if (prefixMatch != null)
            {
                _logger.LogDebug("SLA profile resolved by swift_bic_prefix: {Prefix}", prefixMatch.SwiftBicPrefix);
                return CreateProfile(prefixMatch, $"swift_bic_prefix:{prefixMatch.SwiftBicPrefix}");
            }
        }

        // 3) Try country + bank name match
        if (!string.IsNullOrEmpty(country) && !string.IsNullOrEmpty(bank))
        {
            var countryBankMatch = _config.SlaOverrides.Banks
                .FirstOrDefault(b => string.Equals(b.Country, country, StringComparison.OrdinalIgnoreCase) &&
                                     string.Equals(b.BankName, bank, StringComparison.OrdinalIgnoreCase));
            
            if (countryBankMatch != null)
            {
                _logger.LogDebug("SLA profile resolved by country+bank: {Country}/{Bank}", country, bank);
                return CreateProfile(countryBankMatch, $"country_bank:{country}/{bank}");
            }
        }

        // 4) Use default
        _logger.LogDebug("SLA profile resolved to default");
        return CreateDefaultProfile();
    }

    /// <summary>
    /// Compute SLA deadline for a specific tier.
    /// </summary>
    public DateTimeOffset ComputeDeadline(SlaProfile profile, int tier, DateTimeOffset tierEnteredAt)
    {
        var hours = tier switch
        {
            0 => profile.Tier0Hours,
            1 => profile.Tier1Hours,
            2 => profile.Tier2Hours,
            3 => profile.Tier3Hours,
            4 => profile.Tier4Hours,
            _ => profile.Tier4Hours // Tier 5 uses Tier 4 SLA as base
        };

        return tierEnteredAt.AddHours(hours);
    }

    private SlaProfile CreateProfile(BankSlaOverride bankOverride, string profileName)
    {
        return new SlaProfile
        {
            ProfileName = profileName,
            Tier0Hours = bankOverride.Tier0Hours,
            Tier1Hours = bankOverride.Tier1Hours,
            Tier2Hours = bankOverride.Tier2Hours,
            Tier3Hours = bankOverride.Tier3Hours,
            Tier4Hours = bankOverride.Tier4Hours
        };
    }

    private SlaProfile CreateDefaultProfile()
    {
        return new SlaProfile
        {
            ProfileName = "default",
            Tier0Hours = _config.SlaOverrides.Default.Tier0Hours,
            Tier1Hours = _config.SlaOverrides.Default.Tier1Hours,
            Tier2Hours = _config.SlaOverrides.Default.Tier2Hours,
            Tier3Hours = _config.SlaOverrides.Default.Tier3Hours,
            Tier4Hours = _config.SlaOverrides.Default.Tier4Hours
        };
    }
}

/// <summary>
/// SLA profile with tier-specific hours.
/// </summary>
public sealed class SlaProfile
{
    public string ProfileName { get; set; } = string.Empty;
    public int Tier0Hours { get; set; }
    public int Tier1Hours { get; set; }
    public int Tier2Hours { get; set; }
    public int Tier3Hours { get; set; }
    public int Tier4Hours { get; set; }
}

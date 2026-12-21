namespace KoreGlobal.Module.Services;

public interface IGlobalService
{
    Task<GlobalConfiguration> GetGlobalConfigurationAsync();
    Task<bool> UpdateGlobalConfigurationAsync(GlobalConfigurationUpdate update);
    Task<IEnumerable<RegionConfig>> GetRegionConfigurationsAsync();
    Task<bool> UpdateRegionConfigurationAsync(string regionId, RegionConfigUpdate update);
    Task<IEnumerable<CurrencyConfig>> GetSupportedCurrenciesAsync();
    Task<bool> AddSupportedCurrencyAsync(CurrencyConfig currency);
    Task<bool> RemoveSupportedCurrencyAsync(string currencyCode);
    Task<IEnumerable<CountryConfig>> GetCountryConfigurationsAsync();
    Task<bool> UpdateCountryConfigurationAsync(string countryCode, CountryConfigUpdate update);
    Task<GlobalHealthStatus> GetGlobalHealthStatusAsync();
    Task<IEnumerable<TimeZoneInfo>> GetSupportedTimeZonesAsync();
    Task<LocalizationConfig> GetLocalizationConfigAsync(string locale);
    Task<bool> UpdateLocalizationConfigAsync(string locale, LocalizationConfig config);
    Task<FeatureFlagStatus> GetFeatureFlagsAsync();
    Task<bool> SetFeatureFlagAsync(string flagName, bool enabled);
}

public record GlobalConfiguration(
    string Version, string Environment, string DefaultCurrency,
    string DefaultLocale, string DefaultTimeZone,
    Dictionary<string, object> Settings, DateTime LastUpdated);

public record GlobalConfigurationUpdate(
    string? DefaultCurrency, string? DefaultLocale,
    string? DefaultTimeZone, Dictionary<string, object>? Settings);

public record RegionConfig(
    string RegionId, string Name, string[] Countries,
    string DefaultCurrency, string TimeZone,
    bool IsEnabled, Dictionary<string, object> Settings);

public record RegionConfigUpdate(
    string? Name, string[]? Countries, string? DefaultCurrency,
    string? TimeZone, bool? IsEnabled, Dictionary<string, object>? Settings);

public record CurrencyConfig(
    string Code, string Name, string Symbol,
    int DecimalPlaces, bool IsEnabled, bool IsCrypto,
    string? BlockchainNetwork, decimal? MinAmount, decimal? MaxAmount);

public record CountryConfig(
    string CountryCode, string Name, string RegionId,
    string DefaultCurrency, string[] SupportedCurrencies,
    bool IsEnabled, bool IsHighRisk, bool IsSanctioned,
    Dictionary<string, object> ComplianceSettings);

public record CountryConfigUpdate(
    string? RegionId, string? DefaultCurrency,
    string[]? SupportedCurrencies, bool? IsEnabled,
    bool? IsHighRisk, Dictionary<string, object>? ComplianceSettings);

public record GlobalHealthStatus(
    string Status, int TotalRegions, int HealthyRegions,
    int TotalCountries, int EnabledCountries,
    int TotalCurrencies, int EnabledCurrencies,
    DateTime LastCheck, Dictionary<string, string> RegionStatuses);

public record LocalizationConfig(
    string Locale, string Language, string Country,
    Dictionary<string, string> Translations,
    string DateFormat, string TimeFormat,
    string NumberFormat, string CurrencyFormat);

public record FeatureFlagStatus(
    Dictionary<string, bool> Flags, DateTime LastUpdated);

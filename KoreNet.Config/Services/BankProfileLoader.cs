using System.Text.RegularExpressions;
using Microsoft.Extensions.Logging;
using YamlDotNet.Serialization;
using YamlDotNet.Serialization.NamingConventions;

namespace KoreNet.Config.Services;

/// <summary>
/// Service for loading and managing bank profiles from YAML configuration files.
/// Supports the config-only architecture - adding a new bank requires only a new YAML file.
/// </summary>
public interface IBankProfileLoader
{
    /// <summary>
    /// Loads all bank profiles from the configuration directory.
    /// </summary>
    Task<BankProfileRegistry> LoadAllProfilesAsync(CancellationToken ct = default);

    /// <summary>
    /// Gets a specific bank profile by code.
    /// </summary>
    BankProfile? GetProfile(string bankCode);

    /// <summary>
    /// Gets all loaded bank profiles.
    /// </summary>
    IReadOnlyDictionary<string, BankProfile> GetAllProfiles();

    /// <summary>
    /// Validates a bank profile against the schema.
    /// </summary>
    BankProfileValidationResult ValidateProfile(BankProfile profile);

    /// <summary>
    /// Reloads all profiles (for hot-reload scenarios).
    /// </summary>
    Task ReloadAsync(CancellationToken ct = default);
}

/// <summary>
/// Registry containing all loaded bank profiles.
/// </summary>
public class BankProfileRegistry
{
    public Dictionary<string, BankProfile> Profiles { get; set; } = new();
    public DateTime LoadedAtUtc { get; set; } = DateTime.UtcNow;
    public string ConfigPath { get; set; } = string.Empty;
    public List<string> LoadErrors { get; set; } = new();
}

/// <summary>
/// Result of bank profile validation.
/// </summary>
public class BankProfileValidationResult
{
    public bool IsValid { get; set; }
    public List<string> Errors { get; set; } = new();
    public List<string> Warnings { get; set; } = new();
}

/// <summary>
/// Bank profile model matching the YAML schema.
/// </summary>
public class BankProfile
{
    public string BankCode { get; set; } = string.Empty;
    public string BankName { get; set; } = string.Empty;
    public string SwiftCode { get; set; } = string.Empty;
    public JurisdictionConfig Jurisdiction { get; set; } = new();
    public LedgerModelConfig LedgerModel { get; set; } = new();
    public DebitSourceConfig DebitSource { get; set; } = new();
    public CreditGLGuidanceConfig CreditGLGuidance { get; set; } = new();
    public ProhibitedRoutesConfig ProhibitedRoutes { get; set; } = new();
    public PostingSLAConfig PostingSLA { get; set; } = new();
    public SentinelThresholdsConfig SentinelThresholds { get; set; } = new();
    public ArtefactWordingConfig ArtefactWording { get; set; } = new();
    public List<PaymentRailConfig> PaymentRails { get; set; } = new();
    public IntegrationConfig Integration { get; set; } = new();
}

public class JurisdictionConfig
{
    public string Country { get; set; } = string.Empty;
    public string Regulator { get; set; } = string.Empty;
    public string Region { get; set; } = string.Empty;
    public string Timezone { get; set; } = string.Empty;
    public List<string> ComplianceFrameworks { get; set; } = new();
}

public class LedgerModelConfig
{
    public string Type { get; set; } = string.Empty;
    public string AccountingStandard { get; set; } = string.Empty;
    public string BaseCurrency { get; set; } = string.Empty;
    public List<string> SupportedCurrencies { get; set; } = new();
    public string ReconciliationMode { get; set; } = string.Empty;
    public List<string> LedgerSyncTargets { get; set; } = new();
}

public class DebitSourceConfig
{
    public string PrimarySource { get; set; } = string.Empty;
    public string? FallbackSource { get; set; }
    public bool PrefundingRequired { get; set; }
    public decimal MinimumBalance { get; set; }
    public bool OverdraftAllowed { get; set; }
    public decimal? OverdraftLimit { get; set; }
}

public class CreditGLGuidanceConfig
{
    public string DefaultCreditGL { get; set; } = string.Empty;
    public Dictionary<string, string> GlMappings { get; set; } = new();
    public List<PostingRuleConfig> PostingRules { get; set; } = new();
}

public class PostingRuleConfig
{
    public string TransactionType { get; set; } = string.Empty;
    public string GlCode { get; set; } = string.Empty;
    public bool RequiresApproval { get; set; }
    public decimal ApprovalThreshold { get; set; }
}

public class ProhibitedRoutesConfig
{
    public List<string> BlockedCountries { get; set; } = new();
    public List<string> BlockedBanks { get; set; } = new();
    public List<string> BlockedTransactionTypes { get; set; } = new();
    public List<string> SanctionsLists { get; set; } = new();
    public List<string> HighRiskJurisdictions { get; set; } = new();
}

public class PostingSLAConfig
{
    public PaymentSLAConfig DomesticPayments { get; set; } = new();
    public PaymentSLAConfig InternationalPayments { get; set; } = new();
    public List<SettlementWindowConfig> SettlementWindows { get; set; } = new();
}

public class PaymentSLAConfig
{
    public string StandardSLA { get; set; } = string.Empty;
    public string ExpressSLA { get; set; } = string.Empty;
    public string CutoffTime { get; set; } = string.Empty;
}

public class SettlementWindowConfig
{
    public string Name { get; set; } = string.Empty;
    public string StartTime { get; set; } = string.Empty;
    public string EndTime { get; set; } = string.Empty;
    public List<int> DaysOfWeek { get; set; } = new();
}

public class SentinelThresholdsConfig
{
    public TransactionLimitsConfig TransactionLimits { get; set; } = new();
    public AlertThresholdsConfig AlertThresholds { get; set; } = new();
    public VelocityLimitsConfig VelocityLimits { get; set; } = new();

    /// <summary>
    /// Declarative compliance annotations only. Deserialised and read by nothing; these are
    /// not the KRPT escalation triggers, which live in config/krpt/triggers.yaml.
    /// </summary>
    public List<string> KrptTriggers { get; set; } = new();
}

public class TransactionLimitsConfig
{
    public decimal SingleTransaction { get; set; }
    public decimal DailyAggregate { get; set; }
    public decimal WeeklyAggregate { get; set; }
    public decimal MonthlyAggregate { get; set; }
}

public class AlertThresholdsConfig
{
    public decimal Tier1 { get; set; }
    public decimal Tier2 { get; set; }
    public decimal Tier3 { get; set; }
    public decimal Tier4 { get; set; }
}

public class VelocityLimitsConfig
{
    public int MaxTransactionsPerHour { get; set; }
    public int MaxTransactionsPerDay { get; set; }
    public int MaxUniqueRecipients { get; set; }
}

public class ArtefactWordingConfig
{
    public string BankLetterhead { get; set; } = string.Empty;
    public string LegalDisclaimer { get; set; } = string.Empty;
    public string PaymentConfirmationTemplate { get; set; } = string.Empty;
    public string Mt103Template { get; set; } = string.Empty;
    public string ComplianceCertificateTemplate { get; set; } = string.Empty;
    public BrandingGuidelinesConfig BrandingGuidelines { get; set; } = new();
}

public class BrandingGuidelinesConfig
{
    public string PrimaryColor { get; set; } = string.Empty;
    public string SecondaryColor { get; set; } = string.Empty;
    public string LogoPath { get; set; } = string.Empty;
    public string FontFamily { get; set; } = string.Empty;
}

public class PaymentRailConfig
{
    public string Type { get; set; } = string.Empty;
    public bool Enabled { get; set; }
    public int Priority { get; set; }
    public decimal MaxAmount { get; set; }
    public PaymentRailFeesConfig Fees { get; set; } = new();
}

public class PaymentRailFeesConfig
{
    public decimal Fixed { get; set; }
    public decimal Percentage { get; set; }
}

public class IntegrationConfig
{
    public string ApiEndpoint { get; set; } = string.Empty;
    public string VaultType { get; set; } = string.Empty;
    public string ComplianceLevel { get; set; } = string.Empty;
    public int MultiSigThreshold { get; set; }
    public string LickVariant { get; set; } = string.Empty;
}

/// <summary>
/// Implementation of the bank profile loader.
/// </summary>
public class BankProfileLoader : IBankProfileLoader
{
    private readonly ILogger<BankProfileLoader>? _logger;
    private readonly string _configPath;
    private readonly IDeserializer _yamlDeserializer;
    private BankProfileRegistry _registry = new();
    private readonly object _lock = new();

    public BankProfileLoader(string? configPath = null, ILogger<BankProfileLoader>? logger = null)
    {
        _logger = logger;
        _configPath = configPath ?? GetDefaultConfigPath();
        _yamlDeserializer = new DeserializerBuilder()
            .WithNamingConvention(CamelCaseNamingConvention.Instance)
            .IgnoreUnmatchedProperties()
            .Build();
    }

    private static string GetDefaultConfigPath()
    {
        var envPath = Environment.GetEnvironmentVariable("BANK_CONFIG_PATH");
        if (!string.IsNullOrEmpty(envPath) && Directory.Exists(envPath))
            return envPath;

        var possiblePaths = new[]
        {
            "/config/banks",
            "./config/banks",
            "../config/banks",
            "../../config/banks",
            Path.Combine(AppContext.BaseDirectory, "config", "banks")
        };

        foreach (var path in possiblePaths)
        {
            if (Directory.Exists(path))
                return Path.GetFullPath(path);
        }

        return "/config/banks";
    }

    public async Task<BankProfileRegistry> LoadAllProfilesAsync(CancellationToken ct = default)
    {
        var registry = new BankProfileRegistry
        {
            ConfigPath = _configPath,
            LoadedAtUtc = DateTime.UtcNow
        };

        var selectedProfile = Environment.GetEnvironmentVariable("BANK_PROFILE");

        if (!Directory.Exists(_configPath))
        {
            _logger?.LogWarning("Bank config directory not found: {Path}", _configPath);
            registry.LoadErrors.Add($"Config directory not found: {_configPath}");
            lock (_lock) { _registry = registry; }
            return registry;
        }

        var yamlFiles = Directory.GetFiles(_configPath, "*.yaml")
            .Where(f => !Path.GetFileName(f).StartsWith("_"))
            .ToList();

        _logger?.LogInformation("Loading {Count} bank profiles from {Path}", yamlFiles.Count, _configPath);

        foreach (var file in yamlFiles)
        {
            ct.ThrowIfCancellationRequested();

            try
            {
                var content = await File.ReadAllTextAsync(file, ct);
                var profile = _yamlDeserializer.Deserialize<BankProfile>(content);

                if (profile == null)
                {
                    registry.LoadErrors.Add($"Failed to parse: {file}");
                    continue;
                }

                if (string.IsNullOrEmpty(profile.BankCode))
                {
                    profile.BankCode = Path.GetFileNameWithoutExtension(file).ToUpperInvariant().Replace("-", "_");
                }

                if (!string.IsNullOrEmpty(selectedProfile) && 
                    !profile.BankCode.Equals(selectedProfile, StringComparison.OrdinalIgnoreCase))
                {
                    _logger?.LogDebug("Skipping profile {BankCode} (BANK_PROFILE={Selected})", 
                        profile.BankCode, selectedProfile);
                    continue;
                }

                var validation = ValidateProfile(profile);
                if (!validation.IsValid)
                {
                    _logger?.LogWarning("Profile {BankCode} has validation errors: {Errors}", 
                        profile.BankCode, string.Join(", ", validation.Errors));
                    registry.LoadErrors.AddRange(validation.Errors.Select(e => $"{profile.BankCode}: {e}"));
                }

                registry.Profiles[profile.BankCode] = profile;
                _logger?.LogInformation("Loaded bank profile: {BankCode} ({BankName})", 
                    profile.BankCode, profile.BankName);
            }
            catch (Exception ex)
            {
                _logger?.LogError(ex, "Error loading bank profile from {File}", file);
                registry.LoadErrors.Add($"Error loading {file}: {ex.Message}");
            }
        }

        lock (_lock) { _registry = registry; }
        
        _logger?.LogInformation("Loaded {Count} bank profiles with {ErrorCount} errors", 
            registry.Profiles.Count, registry.LoadErrors.Count);

        return registry;
    }

    public BankProfile? GetProfile(string bankCode)
    {
        lock (_lock)
        {
            return _registry.Profiles.TryGetValue(bankCode.ToUpperInvariant(), out var profile) 
                ? profile 
                : _registry.Profiles.TryGetValue(bankCode, out profile) ? profile : null;
        }
    }

    public IReadOnlyDictionary<string, BankProfile> GetAllProfiles()
    {
        lock (_lock)
        {
            return _registry.Profiles;
        }
    }

    public BankProfileValidationResult ValidateProfile(BankProfile profile)
    {
        var result = new BankProfileValidationResult { IsValid = true };

        if (string.IsNullOrWhiteSpace(profile.BankCode))
        {
            result.Errors.Add("BankCode is required");
            result.IsValid = false;
        }
        else if (!Regex.IsMatch(profile.BankCode, @"^[A-Z0-9_]{2,20}$"))
        {
            result.Errors.Add("BankCode must be 2-20 uppercase alphanumeric characters or underscores");
            result.IsValid = false;
        }

        if (string.IsNullOrWhiteSpace(profile.BankName))
        {
            result.Errors.Add("BankName is required");
            result.IsValid = false;
        }

        if (string.IsNullOrWhiteSpace(profile.SwiftCode))
        {
            result.Errors.Add("SwiftCode is required");
            result.IsValid = false;
        }
        else if (!Regex.IsMatch(profile.SwiftCode, @"^[A-Z]{6}[A-Z0-9]{2}([A-Z0-9]{3})?$"))
        {
            result.Warnings.Add("SwiftCode may not be in valid SWIFT/BIC format");
        }

        if (string.IsNullOrWhiteSpace(profile.Jurisdiction?.Country))
        {
            result.Errors.Add("Jurisdiction.Country is required");
            result.IsValid = false;
        }

        if (string.IsNullOrWhiteSpace(profile.LedgerModel?.BaseCurrency))
        {
            result.Errors.Add("LedgerModel.BaseCurrency is required");
            result.IsValid = false;
        }

        if (profile.SentinelThresholds?.AlertThresholds == null)
        {
            result.Warnings.Add("SentinelThresholds.AlertThresholds not configured");
        }

        return result;
    }

    public async Task ReloadAsync(CancellationToken ct = default)
    {
        _logger?.LogInformation("Reloading bank profiles...");
        await LoadAllProfilesAsync(ct);
    }
}

using System.Collections.Concurrent;
using KoreNet.Shared.Contracts.Models;
using Microsoft.Extensions.Logging;
using YamlDotNet.Serialization;
using YamlDotNet.Serialization.NamingConventions;

namespace KoreNet.Config.Services;

/// <summary>
/// Implementation of IBankAccountRegistry that loads bank account profiles from YAML files.
/// </summary>
public class BankAccountRegistry : IBankAccountRegistry
{
    private readonly ILogger<BankAccountRegistry>? _logger;
    private readonly string _configPath;
    private readonly ConcurrentDictionary<string, BankAccountProfile> _profilesByCode = new(StringComparer.OrdinalIgnoreCase);
    private readonly ConcurrentDictionary<string, BankAccountProfile> _profilesBySwift = new(StringComparer.OrdinalIgnoreCase);
    private readonly ConcurrentDictionary<string, LedgerAccountConfig> _accountsById = new(StringComparer.OrdinalIgnoreCase);
    private readonly IDeserializer _yamlDeserializer;

    public BankAccountRegistry(string? configPath = null, ILogger<BankAccountRegistry>? logger = null)
    {
        _logger = logger;
        _configPath = configPath ?? GetDefaultConfigPath();

        _yamlDeserializer = new DeserializerBuilder()
            .WithNamingConvention(CamelCaseNamingConvention.Instance)
            .IgnoreUnmatchedProperties()
            .Build();

        LoadProfilesSync();
    }

    private static string GetDefaultConfigPath()
    {
        var envPath = Environment.GetEnvironmentVariable("ACCOUNT_CONFIG_PATH");
        if (!string.IsNullOrEmpty(envPath) && Directory.Exists(envPath))
            return envPath;

        var possiblePaths = new[]
        {
            "/config/accounts",
            "./config/accounts",
            "../config/accounts",
            "../../config/accounts",
            Path.Combine(AppContext.BaseDirectory, "config", "accounts"),
            Path.Combine(Directory.GetCurrentDirectory(), "config", "accounts")
        };

        foreach (var path in possiblePaths)
        {
            if (Directory.Exists(path))
                return Path.GetFullPath(path);
        }

        return "/config/accounts";
    }

    private void LoadProfilesSync()
    {
        _profilesByCode.Clear();
        _profilesBySwift.Clear();
        _accountsById.Clear();

        if (!Directory.Exists(_configPath))
        {
            _logger?.LogWarning("Account config directory not found: {Path}", _configPath);
            return;
        }

        var yamlFiles = Directory.GetFiles(_configPath, "*.yaml")
            .Where(f => !Path.GetFileName(f).StartsWith("_"))
            .ToList();

        _logger?.LogInformation("Loading {Count} bank account profiles from {Path}", yamlFiles.Count, _configPath);

        foreach (var file in yamlFiles)
        {
            try
            {
                var yaml = File.ReadAllText(file);
                var profile = _yamlDeserializer.Deserialize<BankAccountProfile>(yaml);

                if (profile != null && !string.IsNullOrEmpty(profile.BankCode))
                {
                    _profilesByCode[profile.BankCode] = profile;

                    if (!string.IsNullOrEmpty(profile.SwiftCode))
                    {
                        _profilesBySwift[profile.SwiftCode] = profile;
                    }

                    foreach (var account in profile.Accounts)
                    {
                        if (!string.IsNullOrEmpty(account.AccountId))
                        {
                            _accountsById[account.AccountId] = account;
                        }
                    }

                    _logger?.LogDebug("Loaded bank account profile: {BankCode} ({BankName}) with {Count} accounts",
                        profile.BankCode, profile.BankName, profile.Accounts.Count);
                }
            }
            catch (Exception ex)
            {
                _logger?.LogError(ex, "Failed to load bank account profile from {File}", file);
            }
        }

        _logger?.LogInformation("Loaded {ProfileCount} bank account profiles with {AccountCount} total accounts",
            _profilesByCode.Count, _accountsById.Count);
    }

    public IReadOnlyList<BankAccountProfile> GetAllProfiles()
    {
        return _profilesByCode.Values.ToList().AsReadOnly();
    }

    public BankAccountProfile? GetByBankCode(string bankCode)
    {
        if (string.IsNullOrEmpty(bankCode))
            return null;

        _profilesByCode.TryGetValue(bankCode, out var profile);
        return profile;
    }

    public BankAccountProfile? GetBySwiftCode(string swiftCode)
    {
        if (string.IsNullOrEmpty(swiftCode))
            return null;

        _profilesBySwift.TryGetValue(swiftCode, out var profile);
        return profile;
    }

    public IReadOnlyList<BankAccountProfile> GetByCurrency(string currency)
    {
        if (string.IsNullOrEmpty(currency))
            return Array.Empty<BankAccountProfile>();

        return _profilesByCode.Values
            .Where(p => string.Equals(p.BaseCurrency, currency, StringComparison.OrdinalIgnoreCase))
            .ToList()
            .AsReadOnly();
    }

    public IReadOnlyList<BankAccountProfile> GetByLedgerModelType(string ledgerModelType)
    {
        if (string.IsNullOrEmpty(ledgerModelType))
            return Array.Empty<BankAccountProfile>();

        return _profilesByCode.Values
            .Where(p => string.Equals(p.LedgerModelType, ledgerModelType, StringComparison.OrdinalIgnoreCase))
            .ToList()
            .AsReadOnly();
    }

    public LedgerAccountConfig? GetAccountById(string accountId)
    {
        if (string.IsNullOrEmpty(accountId))
            return null;

        _accountsById.TryGetValue(accountId, out var account);
        return account;
    }

    public IReadOnlyList<LedgerAccountConfig> GetAccountsByClass(string accountClass)
    {
        if (string.IsNullOrEmpty(accountClass))
            return Array.Empty<LedgerAccountConfig>();

        return _accountsById.Values
            .Where(a => string.Equals(a.AccountClass, accountClass, StringComparison.OrdinalIgnoreCase))
            .ToList()
            .AsReadOnly();
    }

    public IReadOnlyList<LedgerAccountConfig> GetAccountsByType(string accountType)
    {
        if (string.IsNullOrEmpty(accountType))
            return Array.Empty<LedgerAccountConfig>();

        return _accountsById.Values
            .Where(a => string.Equals(a.AccountType, accountType, StringComparison.OrdinalIgnoreCase))
            .ToList()
            .AsReadOnly();
    }

    public bool Exists(string bankCode)
    {
        return !string.IsNullOrEmpty(bankCode) && _profilesByCode.ContainsKey(bankCode);
    }

    public Task ReloadAsync(CancellationToken ct = default)
    {
        LoadProfilesSync();
        return Task.CompletedTask;
    }
}

using System.Collections.Concurrent;
using KoreNet.Shared.Contracts.Models;
using Microsoft.Extensions.Logging;
using YamlDotNet.Serialization;
using YamlDotNet.Serialization.NamingConventions;

namespace KoreNet.Config.Services;

/// <summary>
/// Implementation of IBankProfileRegistry that loads bank profiles from YAML files.
/// </summary>
public class BankProfileRegistry : IBankProfileRegistry
{
    private readonly ILogger<BankProfileRegistry>? _logger;
    private readonly string _configPath;
    private readonly ConcurrentDictionary<string, BankProfile> _profilesByCode = new(StringComparer.OrdinalIgnoreCase);
    private readonly ConcurrentDictionary<string, BankProfile> _profilesBySwift = new(StringComparer.OrdinalIgnoreCase);
    private readonly string? _selectedProfileCode;
    private readonly IDeserializer _yamlDeserializer;

    public BankProfileRegistry(string? configPath = null, ILogger<BankProfileRegistry>? logger = null)
    {
        _logger = logger;
        _configPath = configPath ?? GetDefaultConfigPath();
        _selectedProfileCode = Environment.GetEnvironmentVariable("BANK_PROFILE");
        
        _yamlDeserializer = new DeserializerBuilder()
            .WithNamingConvention(CamelCaseNamingConvention.Instance)
            .IgnoreUnmatchedProperties()
            .Build();

        LoadProfilesSync();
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
            Path.Combine(AppContext.BaseDirectory, "config", "banks"),
            Path.Combine(Directory.GetCurrentDirectory(), "config", "banks")
        };

        foreach (var path in possiblePaths)
        {
            if (Directory.Exists(path))
                return Path.GetFullPath(path);
        }

        return "/config/banks";
    }

    private void LoadProfilesSync()
    {
        _profilesByCode.Clear();
        _profilesBySwift.Clear();

        if (!Directory.Exists(_configPath))
        {
            _logger?.LogWarning("Bank config directory not found: {Path}", _configPath);
            return;
        }

        var yamlFiles = Directory.GetFiles(_configPath, "*.yaml")
            .Where(f => !Path.GetFileName(f).StartsWith("_"))
            .ToList();

        _logger?.LogInformation("Loading {Count} bank profiles from {Path}", yamlFiles.Count, _configPath);

        foreach (var file in yamlFiles)
        {
            try
            {
                var yaml = File.ReadAllText(file);
                var profile = _yamlDeserializer.Deserialize<BankProfile>(yaml);

                if (profile != null && !string.IsNullOrEmpty(profile.BankCode))
                {
                    _profilesByCode[profile.BankCode] = profile;
                    
                    if (!string.IsNullOrEmpty(profile.SwiftCode))
                    {
                        _profilesBySwift[profile.SwiftCode] = profile;
                    }

                    _logger?.LogDebug("Loaded bank profile: {BankCode} ({BankName})", 
                        profile.BankCode, profile.BankName);
                }
            }
            catch (Exception ex)
            {
                _logger?.LogError(ex, "Failed to load bank profile from {File}", file);
            }
        }

        _logger?.LogInformation("Loaded {Count} bank profiles successfully", _profilesByCode.Count);
    }

    public IReadOnlyList<BankProfile> GetAllProfiles()
    {
        return _profilesByCode.Values.ToList().AsReadOnly();
    }

    public BankProfile? GetByCode(string bankCode)
    {
        if (string.IsNullOrEmpty(bankCode))
            return null;

        _profilesByCode.TryGetValue(bankCode, out var profile);
        return profile;
    }

    public BankProfile? GetBySwiftCode(string swiftCode)
    {
        if (string.IsNullOrEmpty(swiftCode))
            return null;

        _profilesBySwift.TryGetValue(swiftCode, out var profile);
        return profile;
    }

    public IReadOnlyList<BankProfile> GetByRegion(string region)
    {
        if (string.IsNullOrEmpty(region))
            return Array.Empty<BankProfile>(); // Production: empty array return

        return _profilesByCode.Values
            .Where(p => string.Equals(p.Jurisdiction.Region, region, StringComparison.OrdinalIgnoreCase))
            .ToList()
            .AsReadOnly();
    }

    public IReadOnlyList<BankProfile> GetByCountry(string countryCode)
    {
        if (string.IsNullOrEmpty(countryCode))
            return Array.Empty<BankProfile>(); // Production: empty array return

        return _profilesByCode.Values
            .Where(p => string.Equals(p.Jurisdiction.Country, countryCode, StringComparison.OrdinalIgnoreCase))
            .ToList()
            .AsReadOnly();
    }

    public bool Exists(string bankCode)
    {
        return !string.IsNullOrEmpty(bankCode) && _profilesByCode.ContainsKey(bankCode);
    }

    public BankProfile? GetSelectedProfile()
    {
        if (string.IsNullOrEmpty(_selectedProfileCode))
            return null;

        return GetByCode(_selectedProfileCode);
    }

    public Task ReloadAsync(CancellationToken ct = default)
    {
        LoadProfilesSync();
        return Task.CompletedTask;
    }
}

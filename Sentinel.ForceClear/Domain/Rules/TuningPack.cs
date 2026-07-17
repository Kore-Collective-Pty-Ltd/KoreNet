using System;
using System.Collections.Generic;
using System.IO;
using System.Text.Json;
using System.Text.Json.Serialization;
using YamlDotNet.Serialization;
using YamlDotNet.Serialization.NamingConventions;

namespace Sentinel.ForceClear.Domain.Rules;

/// <summary>
/// Tuning pack configuration for bank-specific thresholds
/// </summary>
public class TuningPack
{
    [JsonPropertyName("bankName")]
    [YamlMember(Alias = "bankName")]
    public string BankName { get; set; } = string.Empty;

    [JsonPropertyName("packId")]
    [YamlMember(Alias = "packId")]
    public string PackId { get; set; } = string.Empty;

    [JsonPropertyName("version")]
    [YamlMember(Alias = "version")]
    public string Version { get; set; } = "1.0.0";

    [JsonPropertyName("description")]
    [YamlMember(Alias = "description")]
    public string Description { get; set; } = string.Empty;

    /// <summary>
    /// Grace period in minutes for internal receipt without posting
    /// </summary>
    [JsonPropertyName("postRunGraceMinutes")]
    [YamlMember(Alias = "postRunGraceMinutes")]
    public int PostRunGraceMinutes { get; set; } = 60;

    /// <summary>
    /// Threshold in minutes for visibility mismatch
    /// </summary>
    [JsonPropertyName("visibilityMismatchMinutes")]
    [YamlMember(Alias = "visibilityMismatchMinutes")]
    public int VisibilityMismatchMinutes { get; set; } = 30;

    /// <summary>
    /// Maximum minutes for trust account impairment
    /// </summary>
    [JsonPropertyName("trustImpairmentMaxMinutes")]
    [YamlMember(Alias = "trustImpairmentMaxMinutes")]
    public int TrustImpairmentMaxMinutes { get; set; } = 15;

    /// <summary>
    /// Maximum minutes for compliance hold without legal basis
    /// </summary>
    [JsonPropertyName("complianceHoldMaxMinutes")]
    [YamlMember(Alias = "complianceHoldMaxMinutes")]
    public int ComplianceHoldMaxMinutes { get; set; } = 1440; // 24 hours

    /// <summary>
    /// Whether to auto-clear when rules are triggered
    /// </summary>
    [JsonPropertyName("autoClearEnabled")]
    [YamlMember(Alias = "autoClearEnabled")]
    public bool AutoClearEnabled { get; set; } = false;

    /// <summary>
    /// Require LICK signature for clearance
    /// </summary>
    [JsonPropertyName("requireLickSignature")]
    [YamlMember(Alias = "requireLickSignature")]
    public bool RequireLickSignature { get; set; } = true;

    /// <summary>
    /// Require user approval for clearance
    /// </summary>
    [JsonPropertyName("requireUserApproval")]
    [YamlMember(Alias = "requireUserApproval")]
    public bool RequireUserApproval { get; set; } = true;

    /// <summary>
    /// Bank-specific adapter configuration
    /// </summary>
    [JsonPropertyName("adapterConfig")]
    [YamlMember(Alias = "adapterConfig")]
    public Dictionary<string, string> AdapterConfig { get; set; } = new();

    /// <summary>
    /// Last updated timestamp
    /// </summary>
    [JsonPropertyName("lastUpdated")]
    [YamlMember(Alias = "lastUpdated")]
    public DateTime LastUpdated { get; set; } = DateTime.UtcNow;

    /// <summary>
    /// Validate the tuning pack configuration
    /// </summary>
    public ValidationResult Validate()
    {
        var errors = new List<string>();

        if (string.IsNullOrWhiteSpace(BankName))
            errors.Add("BankName is required");

        if (string.IsNullOrWhiteSpace(PackId))
            errors.Add("PackId is required");

        if (PostRunGraceMinutes < 0)
            errors.Add("PostRunGraceMinutes must be non-negative");

        if (VisibilityMismatchMinutes < 0)
            errors.Add("VisibilityMismatchMinutes must be non-negative");

        if (TrustImpairmentMaxMinutes < 0)
            errors.Add("TrustImpairmentMaxMinutes must be non-negative");

        if (ComplianceHoldMaxMinutes < 0)
            errors.Add("ComplianceHoldMaxMinutes must be non-negative");

        return new ValidationResult
        {
            IsValid = errors.Count == 0,
            Errors = errors
        };
    }
}

/// <summary>
/// Validation result
/// </summary>
public class ValidationResult
{
    public bool IsValid { get; set; }
    public List<string> Errors { get; set; } = new();
}

/// <summary>
/// Tuning pack loader with hot-reload support
/// </summary>
public class TuningPackLoader
{
    private readonly Dictionary<string, TuningPack> _packs = new();
    private readonly object _lock = new();
    private FileSystemWatcher? _watcher;
    private string? _packDirectory;

    /// <summary>
    /// Load all tuning packs from a directory
    /// </summary>
    public void LoadFromDirectory(string directory)
    {
        _packDirectory = directory;

        if (!Directory.Exists(directory))
        {
            throw new DirectoryNotFoundException($"Tuning pack directory not found: {directory}");
        }

        var yamlFiles = Directory.GetFiles(directory, "*.yaml");
        var ymlFiles = Directory.GetFiles(directory, "*.yml");

        foreach (var file in yamlFiles.Concat(ymlFiles))
        {
            LoadPack(file);
        }
    }

    /// <summary>
    /// Load a single tuning pack from file
    /// </summary>
    public TuningPack LoadPack(string filePath)
    {
        var yaml = File.ReadAllText(filePath);
        var deserializer = new DeserializerBuilder()
            .WithNamingConvention(CamelCaseNamingConvention.Instance)
            .Build();

        var pack = deserializer.Deserialize<TuningPack>(yaml);
        
        var validation = pack.Validate();
        if (!validation.IsValid)
        {
            throw new InvalidOperationException(
                $"Invalid tuning pack {filePath}: {string.Join(", ", validation.Errors)}");
        }

        lock (_lock)
        {
            _packs[pack.BankName.ToLowerInvariant()] = pack;
        }

        return pack;
    }

    /// <summary>
    /// Get tuning pack for a bank (falls back to default if not found)
    /// </summary>
    public TuningPack GetPack(string bankName)
    {
        lock (_lock)
        {
            var key = bankName.ToLowerInvariant();
            if (_packs.TryGetValue(key, out var pack))
            {
                return pack;
            }

            // Fall back to default
            if (_packs.TryGetValue("south-africa-default", out var defaultPack))
            {
                return defaultPack;
            }

            // Return a new default pack if nothing found
            return new TuningPack
            {
                BankName = bankName,
                PackId = "default",
                Description = "Default tuning pack"
            };
        }
    }

    /// <summary>
    /// Enable hot-reload watching
    /// </summary>
    public void EnableHotReload()
    {
        if (string.IsNullOrEmpty(_packDirectory))
        {
            throw new InvalidOperationException("Must call LoadFromDirectory first"); // Production: operation guard
        }

        _watcher = new FileSystemWatcher(_packDirectory)
        {
            NotifyFilter = NotifyFilters.LastWrite | NotifyFilters.FileName,
            Filter = "*.yaml",
            EnableRaisingEvents = true
        };

        _watcher.Changed += OnPackFileChanged;
        _watcher.Created += OnPackFileChanged;
    }

    private void OnPackFileChanged(object sender, FileSystemEventArgs e)
    {
        try
        {
            // Small delay to ensure file is fully written
            Thread.Sleep(100);
            LoadPack(e.FullPath);
        }
        catch (Exception)
        {
            // Log error but don't crash
        }
    }

    /// <summary>
    /// Get all loaded packs
    /// </summary>
    public IReadOnlyDictionary<string, TuningPack> GetAllPacks()
    {
        lock (_lock)
        {
            return new Dictionary<string, TuningPack>(_packs);
        }
    }

    /// <summary>
    /// Dispose resources
    /// </summary>
    public void Dispose()
    {
        _watcher?.Dispose();
    }
}

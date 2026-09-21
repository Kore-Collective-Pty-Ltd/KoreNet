using Microsoft.Extensions.Configuration;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace CardManagementPortal.Module.Services;

public interface IKcmProjectInventoryCatalog
{
    KcmProjectInventorySnapshot GetSnapshot();
}

public sealed class KcmProjectInventoryCatalog : IKcmProjectInventoryCatalog
{
    private readonly IConfiguration _configuration;
    private readonly IWebHostEnvironment _environment;

    private readonly IReadOnlyList<DataSourceDefinition> _dataSources;

    private static readonly SoftwareInventoryItem[] CoreSoftware =
    [
        new("kcm2", "KCM2 Card Operations Platform", "portal", "CardManagementPortal.Module", "IMPLEMENTED"),
        new("kcm1", "KCM1 Monetary Operations Platform", "portal", "frontend", "IMPLEMENTED"),
        new("tier-one", "Tier One Trading Platform", "trading", "services/tier-one-trading", "IMPLEMENTED"),
        new("postgresql", "PostgreSQL persistence", "data", "CardManagementPortalDbContext", "IMPLEMENTED"),
        new("eventbus", "KoreNet EventBus", "messaging", "Common.Fabric", "IMPLEMENTED")
    ];

    public KcmProjectInventoryCatalog(
        IConfiguration configuration,
        IWebHostEnvironment environment)
    {
        _configuration = configuration;
        _environment = environment;
        _dataSources = LoadDataSources(configuration, environment);
    }

    public KcmProjectInventorySnapshot GetSnapshot()
    {
        var panels = Directory.Exists(_environment.WebRootPath)
            ? Directory.EnumerateFiles(_environment.WebRootPath, "*.html", SearchOption.TopDirectoryOnly)
                .Select(path => Path.GetFileNameWithoutExtension(path))
                .OrderBy(name => name, StringComparer.Ordinal)
                .Select(name => new PanelInventoryItem(
                    name,
                    PanelLabel(name),
                    name == "index" ? "/" : $"/{name}",
                    "IMPLEMENTED",
                    "packaged-html"))
                .ToArray()
            : [];

        var dataSources = _dataSources.Select(definition =>
        {
            var configuredValue = string.IsNullOrWhiteSpace(definition.ConfigurationKey)
                ? null
                : _configuration[definition.ConfigurationKey];
            var effectiveUrl = configuredValue ?? definition.DefaultUrl;
            var validConfiguration = IsAbsoluteHttpUrl(effectiveUrl);
            var screenUrl = validConfiguration
                ? NormalizeUrl(definition.ScreenUrl ?? effectiveUrl)
                : null;
            return new DataSourceInventoryItem(
                definition.Key,
                definition.Name,
                definition.Domain,
                definition.ClientName,
                definition.ConfigurationKey,
                validConfiguration ? effectiveUrl : null,
                screenUrl,
                validConfiguration ? BuildSignals(definition, effectiveUrl) : [],
                string.IsNullOrWhiteSpace(configuredValue) ? "REVIEWED_DEFAULT" : "EXPLICIT_CONFIGURATION",
                validConfiguration ? "CONFIGURED" : "CONFIGURATION_INVALID",
                "AddHttpClient registration; availability not inferred");
        }).ToArray();

        var software = CoreSoftware
            .Concat(dataSources.Select(source => new SoftwareInventoryItem(
                source.Key,
                source.Name,
                "integration-client",
                source.ClientName,
                source.State)))
            .DistinctBy(item => item.Key)
            .OrderBy(item => item.Name, StringComparer.Ordinal)
            .ToArray();

        return new KcmProjectInventorySnapshot(
            panels,
            dataSources,
            software,
            [],
            new InventoryCounts(panels.Length, dataSources.Length, software.Length, 0),
            "NO_APPROVED_EQUIPMENT_RECORDS",
            "Equipment remains empty until an approved source record identifies physical hardware belonging to this project.");
    }

    private static IReadOnlyList<DataSourceDefinition> LoadDataSources(
        IConfiguration configuration,
        IWebHostEnvironment environment)
    {
        var configuredPath = configuration["KCM_UPSTREAM_SOURCES_MANIFEST"];
        var candidates = string.IsNullOrWhiteSpace(configuredPath)
            ? new[]
            {
                Path.Combine(environment.ContentRootPath, "config", "fleet", "kcm-upstream-sources.v1.json"),
                Path.GetFullPath(Path.Combine(environment.ContentRootPath, "..", "config", "fleet", "kcm-upstream-sources.v1.json"))
            }
            : new[] { configuredPath };
        var manifestPath = candidates.FirstOrDefault(File.Exists)
            ?? throw new InvalidOperationException("KCM_UPSTREAM_SOURCES_MANIFEST_MISSING");

        UpstreamSourceManifest manifest;
        try
        {
            manifest = JsonSerializer.Deserialize<UpstreamSourceManifest>(
                File.ReadAllText(manifestPath),
                new JsonSerializerOptions { PropertyNameCaseInsensitive = true })
                ?? throw new InvalidOperationException("KCM_UPSTREAM_SOURCES_MANIFEST_INVALID");
        }
        catch (JsonException error)
        {
            throw new InvalidOperationException("KCM_UPSTREAM_SOURCES_MANIFEST_INVALID", error);
        }

        var sources = manifest.Sources
            ?? throw new InvalidOperationException("KCM_UPSTREAM_SOURCES_SCHEMA_INVALID");
        if (manifest.Version != 1
            || manifest.Contract != "korenet.kcm.upstream-sources.v1"
            || manifest.EvidencePolicy != "configuration-is-not-availability"
            || sources.Count == 0)
        {
            throw new InvalidOperationException("KCM_UPSTREAM_SOURCES_SCHEMA_INVALID");
        }

        var keys = new HashSet<string>(StringComparer.Ordinal);
        var clients = new HashSet<string>(StringComparer.Ordinal);
        foreach (var source in sources)
        {
            if (source is null
                || string.IsNullOrWhiteSpace(source.Key)
                || source.Key.Length > 100
                || !Regex.IsMatch(source.Key, "^[a-z0-9]+(?:-[a-z0-9]+)*$")
                || !keys.Add(source.Key)
                || string.IsNullOrWhiteSpace(source.Name)
                || string.IsNullOrWhiteSpace(source.Domain)
                || string.IsNullOrWhiteSpace(source.ClientName)
                || !clients.Add(source.ClientName)
                || string.IsNullOrWhiteSpace(source.ConfigurationKey)
                || !IsAbsoluteHttpUrl(source.DefaultUrl)
                || !IsAbsoluteHttpUrl(source.ScreenUrl)
                || source.Signals is null
                || source.Signals.Count == 0
                || source.Signals.Any(signal =>
                    string.IsNullOrWhiteSpace(signal.Type) || !IsAbsoluteHttpUrl(signal.Url)))
            {
                throw new InvalidOperationException("KCM_UPSTREAM_SOURCE_INVALID");
            }
        }

        return sources;
    }

    private static IReadOnlyList<DataSourceSignal> BuildSignals(
        DataSourceDefinition definition,
        string configuredUrl)
    {
        if (configuredUrl == definition.DefaultUrl)
        {
            return definition.Signals;
        }

        return definition.Signals.Select(signal =>
        {
            if (!Uri.TryCreate(definition.DefaultUrl, UriKind.Absolute, out var defaultBase)
                || !Uri.TryCreate(configuredUrl, UriKind.Absolute, out var configuredBase)
                || !Uri.TryCreate(signal.Url, UriKind.Absolute, out var signalUri)
                || signalUri.Host != defaultBase.Host)
            {
                return signal;
            }

            var replacement = new UriBuilder(signalUri)
            {
                Scheme = configuredBase.Scheme,
                Host = configuredBase.Host,
                Port = configuredBase.IsDefaultPort ? -1 : configuredBase.Port
            };
            return new DataSourceSignal(signal.Type, replacement.Uri.ToString());
        }).ToArray();
    }

    private static bool IsAbsoluteHttpUrl(string value) =>
        Uri.TryCreate(value, UriKind.Absolute, out var uri)
        && uri.Scheme is "http" or "https"
        && !string.IsNullOrWhiteSpace(uri.Host);

    private static string? NormalizeUrl(string value) =>
        IsAbsoluteHttpUrl(value) ? new Uri(value).ToString() : null;

    private static string PanelLabel(string key) => key switch
    {
        "index" => "Overview",
        "control-center" => "Control Center",
        "mycards" => "Card Portfolio",
        "opshub" => "Operations Hub",
        "settlementhub" => "Settlement Hub",
        "treasuryhub" => "Treasury Hub",
        "onekore" => "OneKore",
        "korechain" => "KoreChain",
        "korenation" => "KoreNation",
        "korenow" => "KoreNow",
        "korepay" => "KorePay",
        "kesf" => "KESF",
        "kma" => "KMA",
        _ => string.Join(' ', key.Split('-', StringSplitOptions.RemoveEmptyEntries)
            .Select(word => char.ToUpperInvariant(word[0]) + word[1..]))
    };
}

public sealed record DataSourceDefinition(
    string Key,
    string Name,
    string Domain,
    string ClientName,
    string ConfigurationKey,
    string DefaultUrl,
    string ScreenUrl,
    IReadOnlyList<DataSourceSignal> Signals);

public sealed record UpstreamSourceManifest(
    int Version,
    string Contract,
    string EvidencePolicy,
    IReadOnlyList<DataSourceDefinition>? Sources);

public sealed record DataSourceSignal(string Type, string Url);

public sealed record PanelInventoryItem(
    string Key,
    string Name,
    string Route,
    string State,
    string Evidence);

public sealed record DataSourceInventoryItem(
    string Key,
    string Name,
    string Domain,
    string ClientName,
    string ConfigurationKey,
    string? Url,
    string? ScreenUrl,
    IReadOnlyList<DataSourceSignal> Signals,
    string ConfigurationSource,
    string State,
    string Evidence);

public sealed record SoftwareInventoryItem(
    string Key,
    string Name,
    string Category,
    string Source,
    string State);

public sealed record EquipmentInventoryItem(
    string Key,
    string Name,
    string Category,
    string Source,
    string State);

public sealed record InventoryCounts(
    int Panels,
    int DataSources,
    int Software,
    int Equipment);

public sealed record KcmProjectInventorySnapshot(
    IReadOnlyList<PanelInventoryItem> Panels,
    IReadOnlyList<DataSourceInventoryItem> DataSources,
    IReadOnlyList<SoftwareInventoryItem> Software,
    IReadOnlyList<EquipmentInventoryItem> Equipment,
    InventoryCounts Counts,
    string EquipmentState,
    string EquipmentEvidence);

using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using YamlDotNet.Serialization;
using YamlDotNet.Serialization.NamingConventions;

namespace KoreNet.API.Services.Institution;

public sealed class InstitutionRegistryService : IInstitutionRegistryService
{
    private readonly ILogger<InstitutionRegistryService> _logger;
    private readonly string? _registryPath;
    private IReadOnlyList<InstitutionRecord>? _cache;

    public InstitutionRegistryService(IConfiguration configuration, ILogger<InstitutionRegistryService> logger)
    {
        _logger = logger;
        _registryPath = configuration["InstitutionMesh:RegistryPath"]
            ?? Path.Combine(Directory.GetCurrentDirectory(), "infra", "institution-registry", "institutions.yaml");
    }

    public IReadOnlyList<InstitutionRecord> GetAll()
    {
        _cache ??= Load();
        return _cache;
    }

    public InstitutionRecord? GetById(string institutionId) =>
        GetAll().FirstOrDefault(i => string.Equals(i.Id, institutionId, StringComparison.OrdinalIgnoreCase));

    public IReadOnlyList<InstitutionRecord> GetByType(string institutionType) =>
        GetAll().Where(i => string.Equals(i.Type, institutionType, StringComparison.OrdinalIgnoreCase)).ToList();

    public InstitutionRegistrySummary GetSummary()
    {
        var all = GetAll();
        var byType = all.GroupBy(i => i.Type).ToDictionary(g => g.Key, g => g.Count());
        return new InstitutionRegistrySummary
        {
            TotalCount = all.Count,
            ByType = byType,
            TwoWayCommsEnabled = all.Count(i => i.TwoWayComms),
        };
    }

    private IReadOnlyList<InstitutionRecord> Load()
    {
        var items = new List<InstitutionRecord>();
        if (!File.Exists(_registryPath))
        {
            _logger.LogWarning("Institution registry YAML not found at {Path}", _registryPath);
            return items;
        }

        try
        {
            var yaml = File.ReadAllText(_registryPath);
            var deserializer = new DeserializerBuilder()
                .WithNamingConvention(UnderscoredNamingConvention.Instance)
                .IgnoreUnmatchedProperties()
                .Build();
            var doc = deserializer.Deserialize<RegistryYamlDocument>(yaml) ?? new RegistryYamlDocument();
            items.AddRange((doc.ControlPlanes ?? []).Select(e => MapYamlEntry(e, "control_plane")));
            items.AddRange((doc.Countries ?? []).Select(e => MapYamlEntry(e, "country")));
            items.AddRange((doc.Kingdoms ?? []).Select(e => MapYamlEntry(e, "kingdom")));
            items.AddRange(LoadGenesisJson());
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to load institution registry from {Path}", _registryPath);
        }

        return items;
    }

    private IReadOnlyList<InstitutionRecord> LoadGenesisJson()
    {
        var genesisPath = Path.Combine(
            Path.GetDirectoryName(_registryPath ?? "") ?? Directory.GetCurrentDirectory(),
            "genesis-institutions.json");
        if (!File.Exists(genesisPath))
            return [];

        try
        {
            using var doc = System.Text.Json.JsonDocument.Parse(File.ReadAllText(genesisPath));
            if (!doc.RootElement.TryGetProperty("institutions", out var arr))
                return [];
            var list = new List<InstitutionRecord>();
            foreach (var el in arr.EnumerateArray())
            {
                list.Add(new InstitutionRecord
                {
                    Id = el.GetProperty("id").GetString() ?? "",
                    Type = el.TryGetProperty("type", out var t) ? t.GetString() ?? "institution" : "institution",
                    Name = el.TryGetProperty("name", out var n) ? n.GetString() ?? "" : "",
                    Jurisdiction = el.TryGetProperty("jurisdiction", out var j) ? j.GetString() : null,
                    Bic = el.TryGetProperty("bic", out var b) ? b.GetString() : null,
                    TeamsChannel = el.TryGetProperty("teams_channel", out var tc) ? tc.GetString() : null,
                    BpmProcessKey = el.TryGetProperty("bpm_process_key", out var bk) ? bk.GetString() : null,
                    InboundTopics = ReadStringArray(el, "inbound_topics"),
                    OutboundTopics = ReadStringArray(el, "outbound_topics"),
                    TwoWayComms = !el.TryGetProperty("two_way_comms", out var tw) || tw.GetBoolean(),
                    Source = el.TryGetProperty("source", out var s) ? s.GetString() ?? "genesis" : "genesis",
                });
            }
            return list;
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Failed to load genesis institutions JSON from {Path}", genesisPath);
            return [];
        }
    }

    private static IReadOnlyList<string> ReadStringArray(System.Text.Json.JsonElement parent, string name)
    {
        if (!parent.TryGetProperty(name, out var arr) || arr.ValueKind != System.Text.Json.JsonValueKind.Array)
            return [];
        return arr.EnumerateArray().Select(x => x.GetString() ?? "").Where(x => x.Length > 0).ToList();
    }

    private static InstitutionRecord MapYamlEntry(RegistryYamlEntry entry, string defaultSource)
    {
        return new InstitutionRecord
        {
            Id = entry.Id ?? "",
            Type = entry.Type ?? defaultSource,
            Name = entry.Name ?? entry.Id ?? "",
            Jurisdiction = entry.Jurisdiction,
            Bic = entry.Bic,
            TeamsChannel = entry.TeamsChannel,
            BpmProcessKey = entry.BpmProcessKey,
            InboundTopics = entry.InboundTopics ?? [],
            OutboundTopics = entry.OutboundTopics ?? [],
            TwoWayComms = entry.TwoWayComms ?? true,
            Source = defaultSource,
        };
    }

    private sealed class RegistryYamlDocument
    {
        public List<RegistryYamlEntry>? ControlPlanes { get; set; }
        public List<RegistryYamlEntry>? Countries { get; set; }
        public List<RegistryYamlEntry>? Kingdoms { get; set; }
    }

    private sealed class RegistryYamlEntry
    {
        public string? Id { get; set; }
        public string? Type { get; set; }
        public string? Name { get; set; }
        public string? Jurisdiction { get; set; }
        public string? Bic { get; set; }
        public string? TeamsChannel { get; set; }
        public string? BpmProcessKey { get; set; }
        public List<string>? InboundTopics { get; set; }
        public List<string>? OutboundTopics { get; set; }
        public bool? TwoWayComms { get; set; }
    }
}

public sealed class InstitutionRecord
{
    public string Id { get; init; } = "";
    public string Type { get; init; } = "";
    public string Name { get; init; } = "";
    public string? Jurisdiction { get; init; }
    public string? Bic { get; init; }
    public string? TeamsChannel { get; init; }
    public string? BpmProcessKey { get; init; }
    public IReadOnlyList<string> InboundTopics { get; init; } = Array.Empty<string>();
    public IReadOnlyList<string> OutboundTopics { get; init; } = Array.Empty<string>();
    public bool TwoWayComms { get; init; }
    public string Source { get; init; } = "";
}

public sealed class InstitutionRegistrySummary
{
    public int TotalCount { get; init; }
    public IReadOnlyDictionary<string, int> ByType { get; init; } = new Dictionary<string, int>();
    public int TwoWayCommsEnabled { get; init; }
}

public interface IInstitutionRegistryService
{
    IReadOnlyList<InstitutionRecord> GetAll();
    InstitutionRecord? GetById(string institutionId);
    IReadOnlyList<InstitutionRecord> GetByType(string institutionType);
    InstitutionRegistrySummary GetSummary();
}

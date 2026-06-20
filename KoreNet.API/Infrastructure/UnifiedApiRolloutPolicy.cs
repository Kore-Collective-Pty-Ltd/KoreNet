using System.Text.Json;
using YamlDotNet.Serialization;
using YamlDotNet.Serialization.NamingConventions;

namespace KoreNet.API.Infrastructure;

/// <summary>
/// Loads <c>config/api/unified-api-rollout.yaml</c> and decides when KoreNet.API
/// must forward a request to the FastAPI upstream before .NET controller routing.
/// </summary>
public sealed class UnifiedApiRolloutPolicy
{
    private readonly IReadOnlyList<UnifiedApiWave> _waves;

    public UnifiedApiRolloutPolicy(IConfiguration configuration, IWebHostEnvironment environment)
    {
        var configuredPath = configuration["UnifiedApi:RolloutConfigPath"];
        var candidates = new[]
        {
            configuredPath,
            Path.Combine(environment.ContentRootPath, "config", "api", "unified-api-rollout.yaml"),
            Path.GetFullPath(Path.Combine(environment.ContentRootPath, "..", "config", "api", "unified-api-rollout.yaml")),
        };

        var path = candidates.FirstOrDefault(p => !string.IsNullOrWhiteSpace(p) && File.Exists(p));
        if (path is null)
        {
            _waves = Array.Empty<UnifiedApiWave>();
            FastApiUpstreamEnabled = ResolveFastApiUpstreamEnabled(configuration, null);
            return;
        }

        var document = LoadDocument(path);
        _waves = document?.Waves ?? new List<UnifiedApiWave>();
        FastApiUpstreamEnabled = ResolveFastApiUpstreamEnabled(configuration, document);
    }

    /// <summary>
    /// When false, KoreNet.API serves all traffic natively; YARP FastAPI catch-all is disabled.
    /// </summary>
    public bool FastApiUpstreamEnabled { get; }

    public IReadOnlyList<UnifiedApiWave> Waves => _waves;

    public bool ShouldForwardToFastApi(string path, string method, JsonElement? body = null)
    {
        if (!FastApiUpstreamEnabled || string.IsNullOrWhiteSpace(path))
        {
            return false;
        }

        foreach (var wave in _waves.Where(w => w.Armed))
        {
            if (IsDotnetPrimary(wave, path))
            {
                continue;
            }

            foreach (var route in wave.FastapiPrimary)
            {
                if (!PathMatches(route.Prefix, path))
                {
                    continue;
                }

                if (route.Methods.Count > 0 &&
                    !route.Methods.Contains(method, StringComparer.OrdinalIgnoreCase))
                {
                    continue;
                }

                if (route.BodyMatch is not null && body is not null)
                {
                    if (!BodyMatches(route.BodyMatch, body.Value))
                    {
                        continue;
                    }
                }
                else if (route.BodyMatch is not null && body is null)
                {
                    continue;
                }

                return true;
            }
        }

        return false;
    }

    private static bool IsDotnetPrimary(UnifiedApiWave wave, string path)
    {
        foreach (var route in wave.DotnetPrimary)
        {
            if (PathMatches(route.Prefix, path))
            {
                return true;
            }
        }

        return false;
    }

    public bool MayNeedBodyMatch(string path)
    {
        if (string.IsNullOrWhiteSpace(path))
        {
            return false;
        }

        return _waves
            .Where(w => w.Armed)
            .SelectMany(w => w.FastapiPrimary)
            .Any(route => route.BodyMatch is not null && PathMatches(route.Prefix, path));
    }

    private static bool PathMatches(string prefix, string path) =>
        path.StartsWith(prefix, StringComparison.OrdinalIgnoreCase);

    private static bool BodyMatches(UnifiedApiBodyMatch match, JsonElement body)
    {
        foreach (var rule in match.AnyOf)
        {
            if (!body.TryGetProperty(rule.Field, out var value))
            {
                continue;
            }

            var text = value.ValueKind == JsonValueKind.String
                ? value.GetString()
                : value.ToString();

            if (string.IsNullOrWhiteSpace(text))
            {
                continue;
            }

            if (rule.Values.Any(v => string.Equals(v, text, StringComparison.OrdinalIgnoreCase)))
            {
                return true;
            }
        }

        return false;
    }

    /// <summary>
    /// Helm/appsettings <c>UnifiedApi:FastApiUpstreamEnabled</c> wins over rollout YAML so deploy
    /// can arm or disable FastAPI upstream without editing the checked-in wave manifest.
    /// </summary>
    private static bool ResolveFastApiUpstreamEnabled(
        IConfiguration configuration,
        UnifiedApiRolloutDocument? document)
    {
        var configured = configuration["UnifiedApi:FastApiUpstreamEnabled"];
        if (!string.IsNullOrWhiteSpace(configured) && bool.TryParse(configured, out var explicitFlag))
        {
            return explicitFlag;
        }

        return document?.Gateway?.FastApiUpstreamEnabled ?? false;
    }

    private static UnifiedApiRolloutDocument? LoadDocument(string path)
    {
        var yaml = File.ReadAllText(path);
        var deserializer = new DeserializerBuilder()
            .WithNamingConvention(CamelCaseNamingConvention.Instance)
            .IgnoreUnmatchedProperties()
            .Build();

        return deserializer.Deserialize<UnifiedApiRolloutDocument>(yaml);
    }
}

public sealed class UnifiedApiRolloutDocument
{
    public UnifiedApiRolloutGateway Gateway { get; set; } = new();
    public List<UnifiedApiWave> Waves { get; set; } = new();
}

public sealed class UnifiedApiRolloutGateway
{
    public string DotnetHost { get; set; } = "KoreNet.API";
    public bool FastApiUpstreamEnabled { get; set; } = false;
    public string FastApiUpstreamEnv { get; set; } = "KORENET_FASTAPI_UPSTREAM";
    public string YarpCatchall { get; set; } = "/api/{**catch-all}";
}

public sealed class UnifiedApiWave
{
    public string Id { get; set; } = string.Empty;
    public string Status { get; set; } = "pending";
    public bool Armed { get; set; }
    public string Notes { get; set; } = string.Empty;
    public List<UnifiedApiRouteRule> FastapiPrimary { get; set; } = new();
    public List<UnifiedApiRouteRule> DotnetPrimary { get; set; } = new();
    public List<UnifiedApiDotnetShadow> DotnetShadows { get; set; } = new();
}

public sealed class UnifiedApiRouteRule
{
    public string Prefix { get; set; } = string.Empty;
    public List<string> Methods { get; set; } = new();
    public UnifiedApiBodyMatch? BodyMatch { get; set; }
    public string Source { get; set; } = string.Empty;
}

public sealed class UnifiedApiBodyMatch
{
    public List<UnifiedApiBodyRule> AnyOf { get; set; } = new();
}

public sealed class UnifiedApiBodyRule
{
    public string Field { get; set; } = string.Empty;
    public List<string> Values { get; set; } = new();
}

public sealed class UnifiedApiDotnetShadow
{
    public string Controller { get; set; } = string.Empty;
    public string Route { get; set; } = string.Empty;
    public string Risk { get; set; } = "medium";
    public string Action { get; set; } = "forward_when_wave_armed";
}

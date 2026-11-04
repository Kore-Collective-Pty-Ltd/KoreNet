using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;
using System.Text.Json.Nodes;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using YamlDotNet.Serialization;

namespace KoreNow.Module.Services;

/// <summary>
/// Loads the KoreNow v8.0.0-omniverse declared-spec YAML configs at startup.
/// Specs ship inside the publish output under Specs/config (csproj content
/// links to ../../config/*). Path overridable via KoreNow:SpecPath.
/// Fail-closed: a missing or unparseable spec is recorded in Errors and
/// GetSpec returns null — the provider never fabricates spec data.
/// </summary>
public sealed class KoreNowSpecProvider : IKoreNowSpecProvider
{
    /// <summary>Spec files the v8 surface depends on (path relative to spec root, name without .yaml).</summary>
    private static readonly string[] RequiredSpecs =
    {
        "korenow/korenow-system.v8",
        "korenow/banking-gateway-infrastructure.v8",
        "korenow/node-execution-map.v8",
        "korenow/codex-dashboard.v8",
        "korenow/koreid-test-wallet.v8",
        "korenow/simulation-graphs.v8",
        "korenow/gateway-onboardings.v8",
        "settlement/settlement-authority.v1",
        "vaults/sovereign-vault-asset-allocation.v1",
        "vaults/sovereign-vault-wallets.v1",
        "koreos/koreos-platform-spec.v1",
        "koresphere/project-koresphere-spec.v1",
    };

    private readonly ILogger<KoreNowSpecProvider> _logger;
    private readonly Dictionary<string, JsonNode> _specs = new(StringComparer.OrdinalIgnoreCase);
    private readonly List<string> _errors = new();

    public KoreNowSpecProvider(
        IConfiguration configuration,
        IHostEnvironment environment,
        ILogger<KoreNowSpecProvider> logger)
    {
        _logger = logger;

        var specRoot = configuration["KoreNow:SpecPath"];
        if (string.IsNullOrWhiteSpace(specRoot))
            specRoot = Path.Combine(environment.ContentRootPath, "Specs", "config");

        foreach (var name in RequiredSpecs)
        {
            var file = Path.Combine(specRoot, name + ".yaml");
            try
            {
                if (!File.Exists(file))
                {
                    _errors.Add($"spec not found: {file}");
                    continue;
                }

                var yaml = File.ReadAllText(file);
                var raw = new DeserializerBuilder().Build().Deserialize<object>(yaml);
                var normalized = Normalize(raw);
                var node = JsonNode.Parse(JsonSerializer.Serialize(normalized));
                if (node == null)
                {
                    _errors.Add($"spec parsed to null: {name}");
                    continue;
                }
                _specs[name] = node;
            }
            catch (Exception ex)
            {
                _errors.Add($"spec load failed: {name}: {ex.Message}");
            }
        }

        if (_errors.Count > 0)
        {
            _logger.LogError(
                "KoreNowSpecProvider loaded {Loaded}/{Total} specs with {ErrorCount} errors: {Errors}",
                _specs.Count, RequiredSpecs.Length, _errors.Count, string.Join("; ", _errors));
        }
        else
        {
            _logger.LogInformation(
                "KoreNowSpecProvider loaded {Loaded} v8 spec files from {SpecRoot}",
                _specs.Count, specRoot);
        }
    }

    public bool IsAvailable => _errors.Count == 0;

    public IReadOnlyList<string> Errors => _errors;

    public IReadOnlyList<string> LoadedSpecs => _specs.Keys.ToList();

    public JsonNode? GetSpec(string specName) =>
        _specs.TryGetValue(specName, out var node) ? node : null;

    public JsonNode? GetSection(string specName, string dottedPath)
    {
        var node = GetSpec(specName);
        foreach (var segment in dottedPath.Split('.', StringSplitOptions.RemoveEmptyEntries))
        {
            if (node is not JsonObject obj || !obj.TryGetPropertyValue(segment, out var next))
                return null;
            node = next;
        }
        return node;
    }

    /// <summary>
    /// YamlDotNet deserializes mappings to Dictionary&lt;object,object&gt; and
    /// sequences to List&lt;object&gt;. Normalize to string-keyed structures so
    /// System.Text.Json can serialize them faithfully (keys preserved verbatim).
    /// </summary>
    private static object? Normalize(object? node)
    {
        switch (node)
        {
            case Dictionary<object, object> dict:
                var result = new Dictionary<string, object?>();
                foreach (var kv in dict)
                    result[kv.Key?.ToString() ?? string.Empty] = Normalize(kv.Value);
                return result;
            case List<object> list:
                return list.Select(Normalize).ToList();
            default:
                return node;
        }
    }
}

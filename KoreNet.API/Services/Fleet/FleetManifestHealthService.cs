using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Hosting;

namespace KoreNet.API.Services.Fleet
{
    public interface IFleetManifestHealthService
    {
        Task<IReadOnlyList<AgentManifestHealth>> EvaluateAsync(CancellationToken ct = default);
    }

    public sealed class AgentManifestHealth
    {
        public string AgentId { get; init; } = string.Empty;
        public string ShortName { get; init; } = string.Empty;
        public bool ManifestPresent { get; init; }
        public bool DeclarativeAgentPresent { get; init; }
        public bool PluginPresent { get; init; }
        public bool OpenApiPresent { get; init; }
        public bool SchemaValid { get; init; }
        public bool GitHubDeclared { get; init; }
        public bool EventHubDeclared { get; init; }
        public bool GraphApiDeclared { get; init; }
        public bool EntraDeclared { get; init; }
        public bool IntegrationDomainsDeclared { get; init; }
        public string OverallHealth { get; init; } = "unhealthy";
    }

    public sealed class FleetManifestHealthService : IFleetManifestHealthService
    {
        private readonly IConfiguration _configuration;
        private readonly IHostEnvironment _environment;

        public FleetManifestHealthService(IConfiguration configuration, IHostEnvironment environment)
        {
            _configuration = configuration;
            _environment = environment;
        }

        public Task<IReadOnlyList<AgentManifestHealth>> EvaluateAsync(CancellationToken ct = default)
        {
            var root = ResolveManifestsRoot();
            var results = new List<AgentManifestHealth>();

            if (!Directory.Exists(root))
            {
                return Task.FromResult<IReadOnlyList<AgentManifestHealth>>(results);
            }

            foreach (var agentDir in Directory.GetDirectories(root).OrderBy(d => d))
            {
                var folder = Path.GetFileName(agentDir);
                if (string.Equals(folder, "production_zips", StringComparison.OrdinalIgnoreCase))
                    continue;

                var manifestPath = Path.Combine(agentDir, "manifest.json");
                var daPath = Path.Combine(agentDir, "declarative-agent-manifest.json");
                var pluginPath = Path.Combine(agentDir, "korenet-tools-plugin.json");
                var openApiPath = Path.Combine(agentDir, "korenet-tools-openapi.json");

                var manifestPresent = File.Exists(manifestPath);
                var daPresent = File.Exists(daPath);
                var pluginPresent = File.Exists(pluginPath);
                var openApiPresent = File.Exists(openApiPath);
                var schemaValid = manifestPresent && ValidateManifestSchema(manifestPath);

                var githubDeclared = pluginPresent && openApiPresent &&
                    FileContains(pluginPath, "getGitHubRepositoryAccess") &&
                    FileContains(openApiPath, "/api/v1/github/repository-access");

                var eventHubDeclared = pluginPresent && openApiPresent &&
                    FileContains(pluginPath, "handleEventCallback") &&
                    FileContains(openApiPath, "/api/v1/callbacks/events");

                var graphApiDeclared = pluginPresent && openApiPresent &&
                    FileContains(pluginPath, "sendTeamsMessage") &&
                    FileContains(openApiPath, "sendTeamsMessage");

                var entraDeclared = pluginPresent && openApiPresent &&
                    FileContains(pluginPath, "getEntraAgents365Access") &&
                    FileContains(openApiPath, "/api/v1/entra/agents365-access");

                var integrationDomainsDeclared = manifestPresent &&
                    ManifestDeclaresIntegrationDomains(manifestPath);

                var eventGridDeclared = pluginPresent && openApiPresent &&
                    FileContains(pluginPath, "publishEventGridEvent") &&
                    FileContains(openApiPath, "/api/v1/eventgrid/publish");

                var grandmasterDeclared = daPresent &&
                    FileContains(daPath, "Grandmaster Omega Ultra");

                string? botId = null;
                if (manifestPresent)
                {
                    try
                    {
                        using var doc = JsonDocument.Parse(File.ReadAllText(manifestPath));
                        if (doc.RootElement.TryGetProperty("bots", out var bots) &&
                            bots.ValueKind == JsonValueKind.Array &&
                            bots.GetArrayLength() > 0)
                        {
                            botId = bots[0].GetProperty("botId").GetString();
                        }
                    }
                    catch
                    {
                        schemaValid = false;
                    }
                }

                var healthy = manifestPresent && daPresent && pluginPresent && openApiPresent &&
                              schemaValid && githubDeclared && eventHubDeclared &&
                              graphApiDeclared && entraDeclared && integrationDomainsDeclared &&
                              eventGridDeclared;

                results.Add(new AgentManifestHealth
                {
                    AgentId = botId ?? string.Empty,
                    ShortName = folder,
                    ManifestPresent = manifestPresent,
                    DeclarativeAgentPresent = daPresent,
                    PluginPresent = pluginPresent,
                    OpenApiPresent = openApiPresent,
                    SchemaValid = schemaValid,
                    GitHubDeclared = githubDeclared,
                    EventHubDeclared = eventHubDeclared,
                    GraphApiDeclared = graphApiDeclared,
                    EntraDeclared = entraDeclared,
                    IntegrationDomainsDeclared = integrationDomainsDeclared,
                    OverallHealth = healthy ? "healthy" : "unhealthy"
                });
            }

            return Task.FromResult<IReadOnlyList<AgentManifestHealth>>(results);
        }

        private string ResolveManifestsRoot()
        {
            var configured = _configuration["Fleet:ManifestsRoot"];
            if (!string.IsNullOrWhiteSpace(configured))
                return Path.GetFullPath(configured);

            var contentRoot = _environment.ContentRootPath;
            var candidate = Path.GetFullPath(Path.Combine(contentRoot, "..", "MSTeamsNotification.Module", "TeamsAgentManifests"));
            return candidate;
        }

        private static bool FileContains(string path, string needle) =>
            File.ReadAllText(path).Contains(needle, StringComparison.OrdinalIgnoreCase);

        private static bool ManifestDeclaresIntegrationDomains(string manifestPath)
        {
            try
            {
                using var doc = JsonDocument.Parse(File.ReadAllText(manifestPath));
                if (!doc.RootElement.TryGetProperty("validDomains", out var domains) ||
                    domains.ValueKind != JsonValueKind.Array)
                {
                    return false;
                }

                var set = domains.EnumerateArray()
                    .Select(e => e.GetString())
                    .Where(s => !string.IsNullOrWhiteSpace(s))
                    .ToHashSet(StringComparer.OrdinalIgnoreCase);

                static bool CoversHost(HashSet<string> declared, string host)
                {
                    if (declared.Contains(host))
                        return true;

                    var parts = host.Split('.', 2);
                    if (parts.Length == 2 && declared.Contains("*." + parts[1]))
                        return true;

                    return false;
                }

                return set.Contains("github.com") &&
                       CoversHost(set, "eventhubs.azure.net") &&
                       CoversHost(set, "eventgrid.korenet.cloud") &&
                       CoversHost(set, "devin.korenet.cloud") &&
                       (CoversHost(set, "mcp-sql.korenet.cloud") || CoversHost(set, "mcp-postgres.korenet.cloud")) &&
                       CoversHost(set, "mcp-fabric-proxy.korenet.cloud") &&
                       set.Contains("login.microsoftonline.com") &&
                       set.Contains("graph.microsoft.com");
            }
            catch
            {
                return false;
            }
        }

        private static bool ValidateManifestSchema(string manifestPath)
        {
            try
            {
                using var doc = JsonDocument.Parse(File.ReadAllText(manifestPath));
                var root = doc.RootElement;
                if (!root.TryGetProperty("manifestVersion", out var mv))
                    return false;

                var version = mv.GetString();
                if (version is not ("1.19" or "1.26" or "1.28"))
                    return false;

                return root.TryGetProperty("bots", out _);
            }
            catch
            {
                return false;
            }
        }
    }
}

using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services.Fleet
{
    public sealed class JsonFleetRegistry : IFleetRegistry
    {
        private sealed record RegistryAgentJson(
            string? folder,
            string? botId,
            string? shortName,
            string[]? errorTopics,
            string[]? domainTopics);

        private sealed record RegistryJsonRoot(RegistryAgentJson[]? agents);

        public IReadOnlyList<FleetAgentEntry> Agents { get; }

        public JsonFleetRegistry(IConfiguration configuration, ILogger<JsonFleetRegistry> logger)
        {
            Agents = TryLoadFromJson(configuration, logger) ?? new FleetRegistry().Agents;
        }

        private static IReadOnlyList<FleetAgentEntry>? TryLoadFromJson(
            IConfiguration configuration,
            ILogger logger)
        {
            foreach (var path in ResolveCandidatePaths(configuration))
            {
                if (string.IsNullOrWhiteSpace(path) || !File.Exists(path))
                    continue;

                try
                {
                    var json = File.ReadAllText(path);
                    var root = JsonSerializer.Deserialize<RegistryJsonRoot>(
                        json,
                        new JsonSerializerOptions { PropertyNameCaseInsensitive = true });
                    if (root?.agents is null || root.agents.Length == 0)
                        continue;

                    var entries = root.agents
                        .Where(a => !string.IsNullOrWhiteSpace(a.botId))
                        .Select(a => new FleetAgentEntry(
                            a.botId!.Trim(),
                            (a.folder ?? a.shortName ?? a.botId!).Trim(),
                            (a.shortName ?? a.folder ?? a.botId!).Trim(),
                            a.errorTopics ?? Array.Empty<string>(),
                            a.domainTopics ?? Array.Empty<string>()))
                        .ToList();

                    if (entries.Count == 0)
                        continue;

                    logger.LogInformation("Loaded {Count} fleet agents from {Path}", entries.Count, path);
                    return entries;
                }
                catch (Exception ex)
                {
                    logger.LogWarning(ex, "Failed to load fleet registry JSON from {Path}", path);
                }
            }

            logger.LogWarning("Using compiled FleetRegistry fallback (no fleet-registry.json found)");
            return null;
        }

        private static IEnumerable<string> ResolveCandidatePaths(IConfiguration configuration)
        {
            var configured = configuration["Fleet:RegistryJsonPath"];
            if (!string.IsNullOrWhiteSpace(configured))
                yield return configured;

            yield return Path.Combine(AppContext.BaseDirectory, "fleet-liveness-registry.json");
            yield return Path.Combine(AppContext.BaseDirectory, "fleet-registry.json");
            yield return Path.Combine(AppContext.BaseDirectory, "..", "MSTeamsNotification.Module", "fleet-registry.json");
            yield return Path.GetFullPath(Path.Combine(AppContext.BaseDirectory, "..", "..", "..", "MSTeamsNotification.Module", "fleet-registry.json"));
        }
    }
}

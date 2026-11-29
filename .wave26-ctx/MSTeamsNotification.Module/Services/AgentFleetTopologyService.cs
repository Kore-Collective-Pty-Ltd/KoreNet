using Microsoft.Extensions.Configuration;

namespace MSTeamsNotification.Module.Services;

public interface IAgentFleetTopologyService
{
    AgentFleetTopologySnapshot GetSnapshot();
    IReadOnlyList<AgentFleetTopologyEntry> GetFleet();
    AgentFleetTopologyEntry? GetByAppId(string? appId);
}

public sealed class AgentFleetTopologyService : IAgentFleetTopologyService
{
    private readonly IReadOnlyList<AgentFleetTopologyEntry> _fleet;
    private readonly AgentFleetTopologySnapshot _snapshot;

    public AgentFleetTopologyService(PersonaRouter personaRouter, IConfiguration configuration)
    {
        var serviceBusConfigured = HasValue(configuration,
            "ServiceBus__ConnectionString",
            "ConnectionStrings:ServiceBus",
            "Messaging:ServiceBus:ConnectionString",
            "AzureServiceBus:ConnectionString");

        var eventHubEnabled = HasEnabledValue(configuration,
            "KoreNet:EventHub:Enabled",
            "KoreNet__EventHub__Enabled",
            "Events:EventHub:Enabled");

        var graphApiConfigured = HasValue(configuration,
            "Teams__Graph__ClientId",
            "Teams:Graph:ClientId",
            "MicrosoftGraph:ClientId",
            "MicrosoftGraph__ClientId");

        var webhookConfigured = HasValue(configuration,
            "Teams:WebhookUrl",
            "Teams__WebhookUrl",
            "MSTEAMS_WEBHOOK_URL");

        var environment = configuration["ASPNETCORE_ENVIRONMENT"] ?? "Production";

        var fleet = new List<AgentFleetTopologyEntry>
        {
            CreateEntry(
                appId: configuration["MicrosoftAppId"] ?? configuration["MicrosoftAppId:0"] ?? string.Empty,
                slug: "main",
                persona: personaRouter.DefaultPersona,
                teamsManifestPath: "MSTeamsNotification.Module/TeamsAppManifest/manifest.json",
                copilotManifestPath: null,
                environment: environment,
                serviceBusConfigured: serviceBusConfigured,
                eventHubEnabled: eventHubEnabled,
                graphApiConfigured: graphApiConfigured,
                webhookConfigured: webhookConfigured)
        };

        fleet.AddRange(personaRouter.GetFleet().Select(registration =>
            CreateEntry(
                registration.AppId,
                registration.Slug,
                registration.Persona,
                $"MSTeamsNotification.Module/TeamsAgentManifests/{registration.Slug}/manifest.json",
                $"MSTeamsNotification.Module/TeamsAgentManifests/{registration.Slug}/declarative-agent-manifest.json",
                environment,
                serviceBusConfigured,
                eventHubEnabled,
                graphApiConfigured,
                webhookConfigured)));

        _fleet = fleet
            .OrderBy(entry => entry.Name, StringComparer.OrdinalIgnoreCase)
            .ToArray();

        _snapshot = new AgentFleetTopologySnapshot(
            Environment: environment,
            TotalAgents: _fleet.Count,
            TeamsEnabled: _fleet.Count(entry => entry.TeamsEnabled),
            CopilotEnabled: _fleet.Count(entry => entry.CopilotEnabled),
            GraphApiConfigured: graphApiConfigured,
            ServiceBusConfigured: serviceBusConfigured,
            EventHubEnabled: eventHubEnabled,
            DashboardLinked: _fleet.Count(entry => entry.DashboardLinked),
            Fleet: _fleet);
    }

    public AgentFleetTopologySnapshot GetSnapshot() => _snapshot;

    public IReadOnlyList<AgentFleetTopologyEntry> GetFleet() => _fleet;

    public AgentFleetTopologyEntry? GetByAppId(string? appId)
    {
        if (string.IsNullOrWhiteSpace(appId))
            return null;

        return _fleet.FirstOrDefault(entry => string.Equals(entry.AppId, appId, StringComparison.OrdinalIgnoreCase));
    }

    private static AgentFleetTopologyEntry CreateEntry(
        string appId,
        string slug,
        AgentPersona persona,
        string teamsManifestPath,
        string? copilotManifestPath,
        string environment,
        bool serviceBusConfigured,
        bool eventHubEnabled,
        bool graphApiConfigured,
        bool webhookConfigured)
    {
        return new AgentFleetTopologyEntry(
            AppId: appId,
            Name: persona.Name,
            Title: persona.Title,
            Slug: slug,
            TeamsManifestPath: teamsManifestPath,
            CopilotManifestPath: copilotManifestPath,
            TeamsEnabled: true,
            CopilotEnabled: !string.IsNullOrWhiteSpace(copilotManifestPath),
            GraphApiConfigured: graphApiConfigured,
            ServiceBusConfigured: serviceBusConfigured,
            EventHubEnabled: eventHubEnabled,
            DashboardLinked: true,
            TopologyLinked: true,
            WebhookConfigured: webhookConfigured,
            CommandCount: persona.Commands.Length,
            Environment: environment,
            ControlPlanes: new[]
            {
                "teams",
                "copilot",
                "dashboard",
                "servicebus",
                "eventhub",
                "graphapi",
                "topology"
            });
    }

    private static bool HasValue(IConfiguration configuration, params string[] keys)
        => keys.Any(key => !string.IsNullOrWhiteSpace(configuration[key]));

    private static bool HasEnabledValue(IConfiguration configuration, params string[] keys)
        => keys.Any(key => bool.TryParse(configuration[key], out var enabled) && enabled);
}

public sealed record AgentFleetTopologySnapshot(
    string Environment,
    int TotalAgents,
    int TeamsEnabled,
    int CopilotEnabled,
    bool GraphApiConfigured,
    bool ServiceBusConfigured,
    bool EventHubEnabled,
    int DashboardLinked,
    IReadOnlyList<AgentFleetTopologyEntry> Fleet);

public sealed record AgentFleetTopologyEntry(
    string AppId,
    string Name,
    string Title,
    string Slug,
    string TeamsManifestPath,
    string? CopilotManifestPath,
    bool TeamsEnabled,
    bool CopilotEnabled,
    bool GraphApiConfigured,
    bool ServiceBusConfigured,
    bool EventHubEnabled,
    bool DashboardLinked,
    bool TopologyLinked,
    bool WebhookConfigured,
    int CommandCount,
    string Environment,
    IReadOnlyList<string> ControlPlanes);
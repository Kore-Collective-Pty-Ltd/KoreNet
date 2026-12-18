using FleetToolsClient.Models;

namespace FleetToolsClient;

/// <summary>
/// Client for KoreNet Tools OpenAPI (korenet-tools-openapi.json).
/// Rule: publishError MUST be called before returning from any error path.
/// agentId and senderAgentId MUST be set consistently per plugin persona contract.
/// </summary>
public interface IFleetToolsClient
{
    /// <summary>List all registered fleet agents.</summary>
    Task<FleetAgentList> ListAgentsAsync(CancellationToken ct = default);

    /// <summary>Get status of a specific agent.</summary>
    Task<FleetAgent?> GetAgentStatusAsync(string agentId, CancellationToken ct = default);

    /// <summary>
    /// Select the best available agent for a given topic.
    /// Returns null if no healthy agent found.
    /// </summary>
    Task<FleetAgent?> SelectAgentForTopicAsync(string topic, CancellationToken ct = default);

    /// <summary>
    /// Route a task to an agent. Internally resolves the agent by topic.
    /// MUST call publishError before returning on failure.
    /// </summary>
    Task RouteTaskAsync(RouteTaskRequest request, CancellationToken ct = default);

    /// <summary>
    /// Publish an error event via the Fleet Tools error bus.
    /// This MUST be called before returning from any error path per OpenAPI contract rule.
    /// </summary>
    Task PublishErrorAsync(PublishErrorRequest request, CancellationToken ct = default);

    /// <summary>Convenience: publish error then re-throw exception.</summary>
    Task PublishErrorAndRethrowAsync(
        Exception ex,
        string correlationId,
        string source,
        string category,
        string severity = "HIGH",
        CancellationToken ct = default);
}

using System.Text.Json.Serialization;

namespace FleetToolsClient.Models;

public sealed record FleetAgent
{
    [JsonPropertyName("agentId")]
    public required string AgentId { get; init; }

    [JsonPropertyName("name")]
    public required string Name { get; init; }

    [JsonPropertyName("topic")]
    public required string Topic { get; init; }

    [JsonPropertyName("status")]
    public string Status { get; init; } = "unknown";

    [JsonPropertyName("endpoint")]
    public string? Endpoint { get; init; }
}

public sealed record FleetAgentList
{
    [JsonPropertyName("agents")]
    public IReadOnlyList<FleetAgent> Agents { get; init; } = [];
}

public sealed record PublishErrorRequest
{
    [JsonPropertyName("correlationId")]
    public required string CorrelationId { get; init; }

    [JsonPropertyName("severity")]
    public required string Severity { get; init; }

    [JsonPropertyName("topic")]
    public required string Topic { get; init; }

    [JsonPropertyName("source")]
    public required string Source { get; init; }

    [JsonPropertyName("agentId")]
    public required string AgentId { get; init; }

    [JsonPropertyName("senderAgentId")]
    public string SenderAgentId { get; init; } = "korenet-platform";

    [JsonPropertyName("error")]
    public required ErrorPayload Error { get; init; }

    [JsonPropertyName("context")]
    public object? Context { get; init; }
}

public sealed record ErrorPayload
{
    [JsonPropertyName("code")]
    public required string Code { get; init; }

    [JsonPropertyName("message")]
    public required string Message { get; init; }

    [JsonPropertyName("category")]
    public required string Category { get; init; }
}

public sealed record RouteTaskRequest
{
    [JsonPropertyName("agentId")]
    public required string AgentId { get; init; }

    [JsonPropertyName("senderAgentId")]
    public string SenderAgentId { get; init; } = "korenet-platform";

    [JsonPropertyName("correlationId")]
    public required string CorrelationId { get; init; }

    [JsonPropertyName("taskType")]
    public required string TaskType { get; init; }

    [JsonPropertyName("payload")]
    public object? Payload { get; init; }
}

/// <summary>Canonical topic → agent mapping per KoreNet Tools OpenAPI spec.</summary>
public static class FleetAgentTopics
{
    public const string SettlementCommander = "settlement";
    public const string VaultAgent = "vault";
    public const string ComplianceAgent = "compliance";
    public const string OrchestrationAgent = "orchestration";
    public const string InfrastructureAgent = "infrastructure";
}

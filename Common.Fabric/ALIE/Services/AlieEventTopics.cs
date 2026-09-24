namespace Common.Fabric.ALIE.Services;

/// <summary>
/// Routes an ALIE CloudEvent type to its topic, per alie-spec/kafka/topics.yaml.
///
/// Topics are carried on Azure Event Hubs, which speaks the Kafka protocol, so a topic name is an
/// Event Hub name. Partition key is objective_id for every topic that the spec orders per objective.
/// </summary>
public static class AlieEventTopics
{
    public const string Decisions = "alie.decisions";
    public const string Pep = "alie.pep";
    public const string Executions = "alie.executions";
    public const string Governance = "alie.governance";
    public const string System = "alie.system";
    public const string DeadLetter = "alie.dlq";

    /// <summary>
    /// Returns null for an unrecognised event type so the caller can dead-letter it rather than
    /// publish it somewhere arbitrary.
    /// </summary>
    public static string? ForEventType(string eventType)
    {
        if (string.IsNullOrWhiteSpace(eventType)) return null;

        return eventType switch
        {
            "alie.decision.made.v1" => Decisions,
            "alie.pep.authorization.v1" => Pep,
            "alie.execution.updated.v1" => Executions,
            "alie.schema.deprecation.v1" => System,
            _ => ForEventPrefix(eventType)
        };
    }

    // The governance topic is compacted and holds the latest governance state per key: policy
    // versions, approval records and objective config versions.
    private static string? ForEventPrefix(string eventType) =>
        eventType.StartsWith("alie.policy.", StringComparison.Ordinal) ||
        eventType.StartsWith("alie.approval.", StringComparison.Ordinal) ||
        eventType.StartsWith("alie.objective.", StringComparison.Ordinal) ||
        eventType.StartsWith("alie.config.", StringComparison.Ordinal)
            ? Governance
            : eventType.StartsWith("alie.system.", StringComparison.Ordinal)
                ? System
                : null;
}

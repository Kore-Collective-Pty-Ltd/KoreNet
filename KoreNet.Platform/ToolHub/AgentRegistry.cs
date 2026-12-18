using System.Collections.Concurrent;
using KoreNet.Platform.Contracts;

namespace KoreNet.Platform.ToolHub;

/// <summary>
/// Registry of agents participating in the platform. Agents register here and then discover
/// capabilities through the Tool Hub; they never hold hardcoded tool URLs.
/// </summary>
public interface IAgentRegistry
{
    AgentDescriptor Register(AgentDescriptor agent);
    AgentDescriptor? Get(string agentId);
    IReadOnlyList<AgentDescriptor> List();
    bool Remove(string agentId);
}

/// <summary>In-memory agent registry.</summary>
public sealed class InMemoryAgentRegistry : IAgentRegistry
{
    private readonly ConcurrentDictionary<string, AgentDescriptor> _agents = new(StringComparer.OrdinalIgnoreCase);

    /// <inheritdoc />
    public AgentDescriptor Register(AgentDescriptor agent)
    {
        ArgumentNullException.ThrowIfNull(agent);
        _agents[agent.AgentId] = agent;
        return agent;
    }

    /// <inheritdoc />
    public AgentDescriptor? Get(string agentId) => _agents.GetValueOrDefault(agentId);

    /// <inheritdoc />
    public IReadOnlyList<AgentDescriptor> List() =>
        _agents.Values.OrderBy(a => a.AgentId, StringComparer.OrdinalIgnoreCase).ToList();

    /// <inheritdoc />
    public bool Remove(string agentId) => _agents.TryRemove(agentId, out _);
}

using KoreNet.GenesisFinalization.Core.Enums;
using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.GenesisFinalization.Core.Entities;

/// <summary>
/// Global topology graph registration entry.
/// Persisted in genesis_topology schema.
/// </summary>
public sealed class TopologyGraphEntry : BaseEntity
{
    public Guid RunId { get; private set; }
    public TopologyGraphType GraphType { get; private set; }
    public string NodeName { get; private set; } = string.Empty;
    public string NodeType { get; private set; } = string.Empty;
    public Guid? NodeEntityId { get; private set; }
    public string? ParentNodeName { get; private set; }
    public Guid? ParentEntityId { get; private set; }
    public bool IsRegistered { get; private set; }
    public string? MetadataJson { get; private set; }

    private TopologyGraphEntry() { }

    public static TopologyGraphEntry Create(
        Guid tenantId,
        Guid runId,
        TopologyGraphType graphType,
        string nodeName,
        string nodeType,
        Guid? nodeEntityId,
        string? parentNodeName = null,
        Guid? parentEntityId = null,
        string actor = "genesis-engine")
    {
        var entry = new TopologyGraphEntry
        {
            RunId = runId,
            GraphType = graphType,
            NodeName = nodeName,
            NodeType = nodeType,
            NodeEntityId = nodeEntityId,
            ParentNodeName = parentNodeName,
            ParentEntityId = parentEntityId,
            IsRegistered = true
        };
        entry.SetTenant(tenantId);
        entry.SetAudit(actor);
        return entry;
    }

    public void SetMetadata(string metadataJson, string actor = "genesis-engine")
    {
        MetadataJson = metadataJson;
        SetAudit(actor);
    }
}

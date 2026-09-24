namespace NodeManagement.Module.Services;

public interface INodeManagementService
{
    Task<NodeResult> RegisterNodeAsync(RegisterNodeRequest request, CancellationToken ct = default);
    Task<NodeResult> UpdateNodeAsync(string nodeId, UpdateNodeRequest request, CancellationToken ct = default);
    Task<NodeResult> DecommissionNodeAsync(string nodeId, string reason, string lickSignature, CancellationToken ct = default);
    Task<NodeEntity?> GetNodeAsync(string nodeId, CancellationToken ct = default);
    Task<List<NodeEntity>> QueryNodesAsync(NodeQuery query, CancellationToken ct = default);
    Task<TopologyResult> GetTopologyAsync(string meshId, CancellationToken ct = default);
    Task<TopologyResult> GetGlobalMeshAsync(CancellationToken ct = default);
    Task<TopologyResult> GetInfinityMeshAsync(CancellationToken ct = default);
    Task<HydrationResult> GetHydrationStatusAsync(string nodeId, CancellationToken ct = default);
    Task<HydrationResult> TriggerHydrationAsync(string nodeId, string lickSignature, CancellationToken ct = default);
    Task<NodeHealthResult> GetNodeHealthAsync(string nodeId, CancellationToken ct = default);
    Task<bool> GetHealthAsync();
}

public record RegisterNodeRequest(string Name, string NodeType, string Region, string MeshId, string Endpoint, Dictionary<string, object>? Config, Dictionary<string, object>? Metadata, string LickSignature);
public record UpdateNodeRequest(string? Name, string? Status, string? Endpoint, Dictionary<string, object>? Config, Dictionary<string, object>? Metadata);
public record NodeQuery(string? MeshId, string? NodeType, string? Status, int Limit = 100);
public record NodeResult(bool Success, string NodeId, string Status, string? LickSignature, DateTime Timestamp, string? Error);
public record NodeEntity(string NodeId, string Name, string NodeType, string Region, string MeshId, string Endpoint, string Status, Dictionary<string, object>? Config, DateTime CreatedAt, Dictionary<string, object>? Metadata);
public record TopologyResult(bool Success, string MeshId, List<Dictionary<string, object>> Nodes, List<Dictionary<string, object>> Edges, int NodeCount, int EdgeCount, string? Error);
public record HydrationResult(bool Success, string NodeId, string HydrationStatus, decimal SyncPercentage, DateTime LastSync, Dictionary<string, object>? Metrics, string? Error);
public record NodeHealthResult(bool Success, string NodeId, string HealthStatus, decimal CpuUsage, decimal MemoryUsage, decimal DiskUsage, int ActiveConnections, decimal Latency, DateTime Timestamp, string? Error);

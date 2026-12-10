namespace GlobalMesh.Module.Services;

public interface IGlobalMeshService
{
    // Mesh Topology Operations
    Task<MeshTopologyResult> GetMeshTopologyAsync(CancellationToken cancellationToken = default);
    Task<MeshTopologyResult> GetRegionalTopologyAsync(string region, CancellationToken cancellationToken = default);
    Task<NodeOperationResult> RegisterNodeAsync(NodeRegistrationRequest request, CancellationToken cancellationToken = default);
    Task<NodeOperationResult> DeregisterNodeAsync(string nodeId, CancellationToken cancellationToken = default);
    
    // Node Operations
    Task<NodeStatusResult> GetNodeStatusAsync(string nodeId, CancellationToken cancellationToken = default);
    Task<NodeStatusResult> GetAllNodesStatusAsync(CancellationToken cancellationToken = default);
    Task<NodeOperationResult> UpdateNodeConfigAsync(string nodeId, Dictionary<string, string> config, CancellationToken cancellationToken = default);
    
    // Routing Operations
    Task<RoutingResult> GetOptimalRouteAsync(string sourceNodeId, string destinationNodeId, CancellationToken cancellationToken = default);
    Task<RoutingResult> GetMultiPathRoutesAsync(string sourceNodeId, string destinationNodeId, int maxPaths, CancellationToken cancellationToken = default);
    Task<RoutingResult> UpdateRoutingTableAsync(RoutingTableUpdate update, CancellationToken cancellationToken = default);
    
    // Broadcast Operations
    Task<BroadcastResult> BroadcastAsync(string message, string[]? targetRegions, CancellationToken cancellationToken = default);

    // Synchronization Operations
    Task<SyncResult> SynchronizeMeshAsync(CancellationToken cancellationToken = default);
    Task<SyncResult> SynchronizeRegionAsync(string region, CancellationToken cancellationToken = default);
    Task<SyncResult> GetSyncStatusAsync(CancellationToken cancellationToken = default);
    
    // Health & Monitoring
    Task<MeshHealthResult> GetMeshHealthAsync(CancellationToken cancellationToken = default);
    Task<HealthCheckResult> GetHealthAsync();
}

// Request Models
public record NodeRegistrationRequest(
    string NodeName,
    string NodeType,
    string Region,
    string Endpoint,
    int Port,
    string[] Capabilities,
    Dictionary<string, string> Metadata
);

public record RoutingTableUpdate(
    string NodeId,
    string[] AddRoutes,
    string[] RemoveRoutes,
    Dictionary<string, int> RoutePriorities
);

// Response Models
public record MeshTopologyResult(
    bool Success,
    int TotalNodes,
    int ActiveNodes,
    int InactiveNodes,
    MeshNode[] Nodes,
    MeshConnection[] Connections,
    Dictionary<string, int> NodesByRegion,
    DateTime AsOf
);

public record MeshNode(
    string NodeId,
    string NodeName,
    string NodeType,
    string Region,
    string Endpoint,
    int Port,
    string Status,
    string[] Capabilities,
    DateTime LastSeen
);

public record MeshConnection(
    string SourceNodeId,
    string DestinationNodeId,
    int Latency,
    double Bandwidth,
    string Status,
    DateTime LastChecked
);

public record NodeOperationResult(
    bool Success,
    string NodeId,
    string Operation,
    string Message,
    DateTime ProcessedAt,
    Dictionary<string, object> Details
);

public record NodeStatusResult(
    bool Success,
    string NodeId,
    string Status,
    double CpuUsage,
    double MemoryUsage,
    double DiskUsage,
    int ActiveConnections,
    long RequestsProcessed,
    DateTime LastHeartbeat,
    Dictionary<string, object> Metrics
);

public record RoutingResult(
    bool Success,
    string SourceNodeId,
    string DestinationNodeId,
    RouteInfo[] Routes,
    int TotalLatency,
    string Message,
    DateTime CalculatedAt
);

public record RouteInfo(
    string[] Hops,
    int TotalLatency,
    double Reliability,
    int Priority
);

public record BroadcastResult(
    bool Success,
    string BroadcastId,
    int TargetNodes,
    int DeliveredNodes,
    string[] FailedNodes,
    string Message,
    string[] TargetRegions,
    DateTime BroadcastAt
);

public record SyncResult(
    bool Success,
    string SyncId,
    string Status,
    int NodesSync,
    int NodesFailed,
    string[] FailedNodes,
    DateTime StartedAt,
    DateTime? CompletedAt,
    Dictionary<string, object> Details
);

public record MeshHealthResult(
    bool Success,
    string OverallStatus,
    double HealthScore,
    int HealthyNodes,
    int UnhealthyNodes,
    int DegradedNodes,
    string[] Alerts,
    Dictionary<string, string> RegionStatus,
    DateTime CheckedAt
);

public record HealthCheckResult(bool IsHealthy, string Version, DateTime Timestamp);

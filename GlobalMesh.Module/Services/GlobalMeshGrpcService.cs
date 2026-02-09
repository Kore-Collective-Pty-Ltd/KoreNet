using Grpc.Core;
using GlobalMesh.Module;

namespace GlobalMesh.Module.Services;

public class GlobalMeshGrpcService : GlobalMesh.Module.GlobalMeshService.GlobalMeshServiceBase
{
    private readonly IGlobalMeshService _service;

    public GlobalMeshGrpcService(IGlobalMeshService service)
    {
        _service = service;
    }

    public override async Task<MeshTopologyResponse> GetMeshTopology(GetMeshTopologyRequest request, ServerCallContext context)
    {
        var result = await _service.GetMeshTopologyAsync();
        var response = new MeshTopologyResponse
        {
            Success = result.Success,
            TotalNodes = result.TotalNodes,
            ActiveNodes = result.ActiveNodes,
            InactiveNodes = result.InactiveNodes,
            AsOf = result.AsOf.ToString("O")
        };
        foreach (var node in result.Nodes) response.Nodes.Add(new MeshNodeMessage { NodeId = node.NodeId, NodeName = node.NodeName, NodeType = node.NodeType, Region = node.Region, Endpoint = node.Endpoint, Port = node.Port, Status = node.Status, LastSeen = node.LastSeen.ToString("O") });
        foreach (var kvp in result.NodesByRegion) response.NodesByRegion[kvp.Key] = kvp.Value;
        return response;
    }

    public override async Task<MeshTopologyResponse> GetRegionalTopology(GetRegionalTopologyRequest request, ServerCallContext context)
    {
        var result = await _service.GetRegionalTopologyAsync(request.Region);
        var response = new MeshTopologyResponse
        {
            Success = result.Success,
            TotalNodes = result.TotalNodes,
            ActiveNodes = result.ActiveNodes,
            InactiveNodes = result.InactiveNodes,
            AsOf = result.AsOf.ToString("O")
        };
        foreach (var node in result.Nodes) response.Nodes.Add(new MeshNodeMessage { NodeId = node.NodeId, NodeName = node.NodeName, NodeType = node.NodeType, Region = node.Region, Endpoint = node.Endpoint, Port = node.Port, Status = node.Status, LastSeen = node.LastSeen.ToString("O") });
        return response;
    }

    public override async Task<NodeOperationResponse> RegisterNode(RegisterNodeRequest request, ServerCallContext context)
    {
        var result = await _service.RegisterNodeAsync(new NodeRegistrationRequest(request.NodeName, request.NodeType, request.Region, request.Endpoint, request.Port, request.Capabilities.ToArray(), request.Metadata.ToDictionary(k => k.Key, v => v.Value)));
        return new NodeOperationResponse { Success = result.Success, NodeId = result.NodeId, Operation = result.Operation, Message = result.Message, ProcessedAt = result.ProcessedAt.ToString("O") };
    }

    public override async Task<NodeOperationResponse> DeregisterNode(DeregisterNodeRequest request, ServerCallContext context)
    {
        var result = await _service.DeregisterNodeAsync(request.NodeId);
        return new NodeOperationResponse { Success = result.Success, NodeId = result.NodeId, Operation = result.Operation, Message = result.Message, ProcessedAt = result.ProcessedAt.ToString("O") };
    }

    public override async Task<NodeStatusResponse> GetNodeStatus(GetNodeStatusRequest request, ServerCallContext context)
    {
        var result = await _service.GetNodeStatusAsync(request.NodeId);
        var response = new NodeStatusResponse { Success = result.Success, NodeId = result.NodeId, Status = result.Status, CpuUsage = result.CpuUsage, MemoryUsage = result.MemoryUsage, DiskUsage = result.DiskUsage, ActiveConnections = result.ActiveConnections, RequestsProcessed = result.RequestsProcessed, LastHeartbeat = result.LastHeartbeat.ToString("O") };
        foreach (var kvp in result.Metrics) response.Metrics[kvp.Key] = kvp.Value?.ToString() ?? "";
        return response;
    }

    public override async Task<NodeStatusResponse> GetAllNodesStatus(GetAllNodesStatusRequest request, ServerCallContext context)
    {
        var result = await _service.GetAllNodesStatusAsync();
        var response = new NodeStatusResponse { Success = result.Success, NodeId = result.NodeId, Status = result.Status, CpuUsage = result.CpuUsage, MemoryUsage = result.MemoryUsage, DiskUsage = result.DiskUsage, ActiveConnections = result.ActiveConnections, RequestsProcessed = result.RequestsProcessed, LastHeartbeat = result.LastHeartbeat.ToString("O") };
        foreach (var kvp in result.Metrics) response.Metrics[kvp.Key] = kvp.Value?.ToString() ?? "";
        return response;
    }

    public override async Task<RoutingResponse> GetOptimalRoute(GetOptimalRouteRequest request, ServerCallContext context)
    {
        var result = await _service.GetOptimalRouteAsync(request.SourceNodeId, request.DestinationNodeId);
        var response = new RoutingResponse { Success = result.Success, SourceNodeId = result.SourceNodeId, DestinationNodeId = result.DestinationNodeId, TotalLatency = result.TotalLatency, Message = result.Message, CalculatedAt = result.CalculatedAt.ToString("O") };
        foreach (var route in result.Routes) { var r = new RouteInfoMessage { TotalLatency = route.TotalLatency, Reliability = route.Reliability, Priority = route.Priority }; r.Hops.AddRange(route.Hops); response.Routes.Add(r); }
        return response;
    }

    public override async Task<RoutingResponse> GetMultiPathRoutes(GetMultiPathRoutesRequest request, ServerCallContext context)
    {
        var result = await _service.GetMultiPathRoutesAsync(request.SourceNodeId, request.DestinationNodeId, request.MaxPaths);
        var response = new RoutingResponse { Success = result.Success, SourceNodeId = result.SourceNodeId, DestinationNodeId = result.DestinationNodeId, TotalLatency = result.TotalLatency, Message = result.Message, CalculatedAt = result.CalculatedAt.ToString("O") };
        foreach (var route in result.Routes) { var r = new RouteInfoMessage { TotalLatency = route.TotalLatency, Reliability = route.Reliability, Priority = route.Priority }; r.Hops.AddRange(route.Hops); response.Routes.Add(r); }
        return response;
    }

    public override async Task<SyncResponse> SynchronizeMesh(SynchronizeMeshRequest request, ServerCallContext context)
    {
        var result = await _service.SynchronizeMeshAsync();
        return new SyncResponse { Success = result.Success, SyncId = result.SyncId, Status = result.Status, NodesSync = result.NodesSync, NodesFailed = result.NodesFailed, StartedAt = result.StartedAt.ToString("O"), CompletedAt = result.CompletedAt?.ToString("O") ?? "" };
    }

    public override async Task<SyncResponse> SynchronizeRegion(SynchronizeRegionRequest request, ServerCallContext context)
    {
        var result = await _service.SynchronizeRegionAsync(request.Region);
        return new SyncResponse { Success = result.Success, SyncId = result.SyncId, Status = result.Status, NodesSync = result.NodesSync, NodesFailed = result.NodesFailed, StartedAt = result.StartedAt.ToString("O"), CompletedAt = result.CompletedAt?.ToString("O") ?? "" };
    }

    public override async Task<SyncResponse> GetSyncStatus(GetSyncStatusRequest request, ServerCallContext context)
    {
        var result = await _service.GetSyncStatusAsync();
        return new SyncResponse { Success = result.Success, SyncId = result.SyncId, Status = result.Status, NodesSync = result.NodesSync, NodesFailed = result.NodesFailed, StartedAt = result.StartedAt.ToString("O"), CompletedAt = result.CompletedAt?.ToString("O") ?? "" };
    }

    public override async Task<MeshHealthResponse> GetMeshHealth(GetMeshHealthRequest request, ServerCallContext context)
    {
        var result = await _service.GetMeshHealthAsync();
        var response = new MeshHealthResponse { Success = result.Success, OverallStatus = result.OverallStatus, HealthScore = result.HealthScore, HealthyNodes = result.HealthyNodes, UnhealthyNodes = result.UnhealthyNodes, DegradedNodes = result.DegradedNodes, CheckedAt = result.CheckedAt.ToString("O") };
        response.Alerts.AddRange(result.Alerts);
        foreach (var kvp in result.RegionStatus) response.RegionStatus[kvp.Key] = kvp.Value;
        return response;
    }

    public override async Task<HealthResponse> GetHealth(HealthRequest request, ServerCallContext context)
    {
        var health = await _service.GetHealthAsync();
        return new HealthResponse { IsHealthy = health.IsHealthy, Version = health.Version, Timestamp = health.Timestamp.ToString("O") };
    }
}

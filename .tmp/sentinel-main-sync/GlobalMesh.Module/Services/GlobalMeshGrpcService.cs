using Grpc.Core;
using Microsoft.Extensions.Logging;
using GlobalMesh.Module;

namespace GlobalMesh.Module.Services;

public class GlobalMeshGrpcService : GlobalMesh.Module.GlobalMeshService.GlobalMeshServiceBase
{
    private readonly IGlobalMeshService _service;
    private readonly ILogger<GlobalMeshGrpcService> _logger;

    public GlobalMeshGrpcService(IGlobalMeshService service, ILogger<GlobalMeshGrpcService> logger)
    {
        _service = service;
        _logger = logger;
    }

    public override async Task<MeshTopologyResponse> GetMeshTopology(GetMeshTopologyRequest request, ServerCallContext context)
    {
        try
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
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetMeshTopology failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetMeshTopology failed: {ex.Message}"));
        }
    }

    public override async Task<MeshTopologyResponse> GetRegionalTopology(GetRegionalTopologyRequest request, ServerCallContext context)
    {
        try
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
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetRegionalTopology failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetRegionalTopology failed: {ex.Message}"));
        }
    }

    public override async Task<NodeOperationResponse> RegisterNode(RegisterNodeRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.RegisterNodeAsync(new NodeRegistrationRequest(request.NodeName, request.NodeType, request.Region, request.Endpoint, request.Port, request.Capabilities.ToArray(), request.Metadata.ToDictionary(k => k.Key, v => v.Value)));
            return new NodeOperationResponse { Success = result.Success, NodeId = result.NodeId, Operation = result.Operation, Message = result.Message, ProcessedAt = result.ProcessedAt.ToString("O") };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "RegisterNode failed");
            throw new RpcException(new Status(StatusCode.Internal, $"RegisterNode failed: {ex.Message}"));
        }
    }

    public override async Task<NodeOperationResponse> DeregisterNode(DeregisterNodeRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.DeregisterNodeAsync(request.NodeId);
            return new NodeOperationResponse { Success = result.Success, NodeId = result.NodeId, Operation = result.Operation, Message = result.Message, ProcessedAt = result.ProcessedAt.ToString("O") };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "DeregisterNode failed");
            throw new RpcException(new Status(StatusCode.Internal, $"DeregisterNode failed: {ex.Message}"));
        }
    }

    public override async Task<NodeStatusResponse> GetNodeStatus(GetNodeStatusRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.GetNodeStatusAsync(request.NodeId);
            var response = new NodeStatusResponse { Success = result.Success, NodeId = result.NodeId, Status = result.Status, CpuUsage = result.CpuUsage, MemoryUsage = result.MemoryUsage, DiskUsage = result.DiskUsage, ActiveConnections = result.ActiveConnections, RequestsProcessed = result.RequestsProcessed, LastHeartbeat = result.LastHeartbeat.ToString("O") };
            foreach (var kvp in result.Metrics) response.Metrics[kvp.Key] = kvp.Value?.ToString() ?? "";
            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetNodeStatus failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetNodeStatus failed: {ex.Message}"));
        }
    }

    public override async Task<NodeStatusResponse> GetAllNodesStatus(GetAllNodesStatusRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.GetAllNodesStatusAsync();
            var response = new NodeStatusResponse { Success = result.Success, NodeId = result.NodeId, Status = result.Status, CpuUsage = result.CpuUsage, MemoryUsage = result.MemoryUsage, DiskUsage = result.DiskUsage, ActiveConnections = result.ActiveConnections, RequestsProcessed = result.RequestsProcessed, LastHeartbeat = result.LastHeartbeat.ToString("O") };
            foreach (var kvp in result.Metrics) response.Metrics[kvp.Key] = kvp.Value?.ToString() ?? "";
            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetAllNodesStatus failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetAllNodesStatus failed: {ex.Message}"));
        }
    }

    public override async Task<RoutingResponse> GetOptimalRoute(GetOptimalRouteRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.GetOptimalRouteAsync(request.SourceNodeId, request.DestinationNodeId);
            var response = new RoutingResponse { Success = result.Success, SourceNodeId = result.SourceNodeId, DestinationNodeId = result.DestinationNodeId, TotalLatency = result.TotalLatency, Message = result.Message, CalculatedAt = result.CalculatedAt.ToString("O") };
            foreach (var route in result.Routes) { var r = new RouteInfoMessage { TotalLatency = route.TotalLatency, Reliability = route.Reliability, Priority = route.Priority }; r.Hops.AddRange(route.Hops); response.Routes.Add(r); }
            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetOptimalRoute failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetOptimalRoute failed: {ex.Message}"));
        }
    }

    public override async Task<RoutingResponse> GetMultiPathRoutes(GetMultiPathRoutesRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.GetMultiPathRoutesAsync(request.SourceNodeId, request.DestinationNodeId, request.MaxPaths);
            var response = new RoutingResponse { Success = result.Success, SourceNodeId = result.SourceNodeId, DestinationNodeId = result.DestinationNodeId, TotalLatency = result.TotalLatency, Message = result.Message, CalculatedAt = result.CalculatedAt.ToString("O") };
            foreach (var route in result.Routes) { var r = new RouteInfoMessage { TotalLatency = route.TotalLatency, Reliability = route.Reliability, Priority = route.Priority }; r.Hops.AddRange(route.Hops); response.Routes.Add(r); }
            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetMultiPathRoutes failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetMultiPathRoutes failed: {ex.Message}"));
        }
    }

    public override async Task<SyncResponse> SynchronizeMesh(SynchronizeMeshRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.SynchronizeMeshAsync();
            return new SyncResponse { Success = result.Success, SyncId = result.SyncId, Status = result.Status, NodesSync = result.NodesSync, NodesFailed = result.NodesFailed, StartedAt = result.StartedAt.ToString("O"), CompletedAt = result.CompletedAt?.ToString("O") ?? "" };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "SynchronizeMesh failed");
            throw new RpcException(new Status(StatusCode.Internal, $"SynchronizeMesh failed: {ex.Message}"));
        }
    }

    public override async Task<SyncResponse> SynchronizeRegion(SynchronizeRegionRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.SynchronizeRegionAsync(request.Region);
            return new SyncResponse { Success = result.Success, SyncId = result.SyncId, Status = result.Status, NodesSync = result.NodesSync, NodesFailed = result.NodesFailed, StartedAt = result.StartedAt.ToString("O"), CompletedAt = result.CompletedAt?.ToString("O") ?? "" };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "SynchronizeRegion failed");
            throw new RpcException(new Status(StatusCode.Internal, $"SynchronizeRegion failed: {ex.Message}"));
        }
    }

    public override async Task<SyncResponse> GetSyncStatus(GetSyncStatusRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.GetSyncStatusAsync();
            return new SyncResponse { Success = result.Success, SyncId = result.SyncId, Status = result.Status, NodesSync = result.NodesSync, NodesFailed = result.NodesFailed, StartedAt = result.StartedAt.ToString("O"), CompletedAt = result.CompletedAt?.ToString("O") ?? "" };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetSyncStatus failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetSyncStatus failed: {ex.Message}"));
        }
    }

    public override async Task<MeshHealthResponse> GetMeshHealth(GetMeshHealthRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.GetMeshHealthAsync();
            var response = new MeshHealthResponse { Success = result.Success, OverallStatus = result.OverallStatus, HealthScore = result.HealthScore, HealthyNodes = result.HealthyNodes, UnhealthyNodes = result.UnhealthyNodes, DegradedNodes = result.DegradedNodes, CheckedAt = result.CheckedAt.ToString("O") };
            response.Alerts.AddRange(result.Alerts);
            foreach (var kvp in result.RegionStatus) response.RegionStatus[kvp.Key] = kvp.Value;
            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetMeshHealth failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetMeshHealth failed: {ex.Message}"));
        }
    }

    public override async Task<HealthResponse> GetHealth(HealthRequest request, ServerCallContext context)
    {
        try
        {

            var health = await _service.GetHealthAsync();
            return new HealthResponse { IsHealthy = health.IsHealthy, Version = health.Version, Timestamp = health.Timestamp.ToString("O") };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetHealth failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetHealth failed: {ex.Message}"));
        }
    }
}

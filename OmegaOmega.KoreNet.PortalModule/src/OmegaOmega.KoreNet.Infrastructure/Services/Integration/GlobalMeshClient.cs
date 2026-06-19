using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using KoreNet.Config.Options;

namespace OmegaOmega.KoreNet.Infrastructure.Services.Integration
{
    public class GlobalMeshClient : BaseKoreNetClient, IGlobalMeshClient
    {
        public GlobalMeshClient(
            HttpClient httpClient,
            ILogger<GlobalMeshClient> logger,
            IOptions<KoreNetOptions> options) : base(httpClient, logger, options)
        {
        }

        public async Task<GlobalMeshDashboard> GetDashboardAsync(CancellationToken ct = default)
        {
            Logger.LogInformation("Getting GlobalMesh dashboard");
            var result = await GetAsync<GlobalMeshDashboard>("/globalmesh/dashboard", ct);
            return result ?? new GlobalMeshDashboard { LastSyncAt = DateTime.UtcNow };
        }

        public async Task<List<MeshNode>> GetNodesAsync(CancellationToken ct = default)
        {
            Logger.LogInformation("Getting GlobalMesh nodes");
            var result = await GetAsync<List<MeshNode>>("/globalmesh/nodes", ct);
            return result ?? new List<MeshNode>();
        }

        public async Task<MeshNode> GetNodeAsync(string nodeId, CancellationToken ct = default)
        {
            Logger.LogInformation("Getting GlobalMesh node {NodeId}", nodeId);
            var result = await GetAsync<MeshNode>($"/globalmesh/nodes/{nodeId}", ct);
            return result ?? new MeshNode { NodeId = nodeId, Status = "UNKNOWN" };
        }

        public async Task<MeshNodeResult> RegisterNodeAsync(RegisterNodeRequest request, CancellationToken ct = default)
        {
            Logger.LogInformation("Registering GlobalMesh node {Name}", request.Name);
            var result = await PostAsync<RegisterNodeRequest, MeshNodeResult>("/globalmesh/nodes", request, ct);
            return result ?? new MeshNodeResult { Success = false, ErrorMessage = "Failed to register node" };
        }

        public async Task<MeshNodeResult> UpdateNodeStatusAsync(string nodeId, NodeStatusUpdate update, CancellationToken ct = default)
        {
            Logger.LogInformation("Updating GlobalMesh node {NodeId} status", nodeId);
            var result = await PutAsync<NodeStatusUpdate, MeshNodeResult>($"/globalmesh/nodes/{nodeId}/status", update, ct);
            return result ?? new MeshNodeResult { Success = false, NodeId = nodeId, ErrorMessage = "Failed to update node status" };
        }

        public async Task<List<MeshConnection>> GetConnectionsAsync(CancellationToken ct = default)
        {
            Logger.LogInformation("Getting GlobalMesh connections");
            var result = await GetAsync<List<MeshConnection>>("/globalmesh/connections", ct);
            return result ?? new List<MeshConnection>();
        }

        public async Task<MeshConnectionResult> CreateConnectionAsync(CreateConnectionRequest request, CancellationToken ct = default)
        {
            Logger.LogInformation("Creating GlobalMesh connection from {Source} to {Target}", request.SourceNodeId, request.TargetNodeId);
            var result = await PostAsync<CreateConnectionRequest, MeshConnectionResult>("/globalmesh/connections", request, ct);
            return result ?? new MeshConnectionResult { Success = false, ErrorMessage = "Failed to create connection" };
        }

        public async Task<MeshConnectionResult> RemoveConnectionAsync(string connectionId, CancellationToken ct = default)
        {
            Logger.LogInformation("Removing GlobalMesh connection {ConnectionId}", connectionId);
            var result = await DeleteAsync<MeshConnectionResult>($"/globalmesh/connections/{connectionId}", ct);
            return result ?? new MeshConnectionResult { Success = false, ConnectionId = connectionId, ErrorMessage = "Failed to remove connection" };
        }

        public async Task<MeshSyncResult> SyncMeshAsync(CancellationToken ct = default)
        {
            Logger.LogInformation("Syncing GlobalMesh");
            var result = await PostAsync<object, MeshSyncResult>("/globalmesh/sync", new { }, ct);
            return result ?? new MeshSyncResult { Success = false, ErrorMessage = "Failed to sync mesh" };
        }

        public async Task<List<MeshBalance>> GetMeshBalancesAsync(CancellationToken ct = default)
        {
            Logger.LogInformation("Getting GlobalMesh balances");
            var result = await GetAsync<List<MeshBalance>>("/globalmesh/balances", ct);
            return result ?? new List<MeshBalance>();
        }

        public async Task<LiquidityBridgeStatus> GetLiquidityBridgeStatusAsync(CancellationToken ct = default)
        {
            Logger.LogInformation("Getting liquidity bridge status");
            var result = await GetAsync<LiquidityBridgeStatus>("/globalmesh/liquidity-bridge", ct);
            return result ?? new LiquidityBridgeStatus { IsActive = false, LastSyncAt = DateTime.UtcNow };
        }

        public async Task<List<PairingRecommendation>> GetPairingRecommendationsAsync(CancellationToken ct = default)
        {
            Logger.LogInformation("Getting pairing recommendations");
            var result = await GetAsync<List<PairingRecommendation>>("/globalmesh/recommendations", ct);
            return result ?? new List<PairingRecommendation>();
        }
    }
}

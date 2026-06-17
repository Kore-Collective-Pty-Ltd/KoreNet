using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace OmegaOmega.KoreNet.Infrastructure.Services.Integration
{
    public interface IGlobalMeshClient
    {
        Task<GlobalMeshDashboard> GetDashboardAsync(CancellationToken ct = default);
        Task<List<MeshNode>> GetNodesAsync(CancellationToken ct = default);
        Task<MeshNode> GetNodeAsync(string nodeId, CancellationToken ct = default);
        Task<MeshNodeResult> RegisterNodeAsync(RegisterNodeRequest request, CancellationToken ct = default);
        Task<MeshNodeResult> UpdateNodeStatusAsync(string nodeId, NodeStatusUpdate update, CancellationToken ct = default);
        Task<List<MeshConnection>> GetConnectionsAsync(CancellationToken ct = default);
        Task<MeshConnectionResult> CreateConnectionAsync(CreateConnectionRequest request, CancellationToken ct = default);
        Task<MeshConnectionResult> RemoveConnectionAsync(string connectionId, CancellationToken ct = default);
        Task<MeshSyncResult> SyncMeshAsync(CancellationToken ct = default);
        Task<List<MeshBalance>> GetMeshBalancesAsync(CancellationToken ct = default);
        Task<LiquidityBridgeStatus> GetLiquidityBridgeStatusAsync(CancellationToken ct = default);
        Task<List<PairingRecommendation>> GetPairingRecommendationsAsync(CancellationToken ct = default);
    }

    public class GlobalMeshDashboard
    {
        public int TotalNodes { get; set; }
        public int ActiveNodes { get; set; }
        public int PrimaryNodes { get; set; }
        public int SecondaryNodes { get; set; }
        public string CentralHub { get; set; } = string.Empty;
        public decimal TotalLiquidity { get; set; }
        public string LiquidityCurrency { get; set; } = "USD";
        public List<MeshNode> Nodes { get; set; } = new();
        public List<MeshConnection> Connections { get; set; } = new();
        public List<MeshAlert> Alerts { get; set; } = new();
        public DateTime LastSyncAt { get; set; }
        public MeshHealthStatus HealthStatus { get; set; } = new();
    }

    public class MeshNode
    {
        public string NodeId { get; set; } = string.Empty;
        public string Name { get; set; } = string.Empty;
        public string NodeType { get; set; } = string.Empty;
        public string Region { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Institution { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public decimal Balance { get; set; }
        public string Currency { get; set; } = string.Empty;
        public double Latency { get; set; }
        public DateTime LastHeartbeat { get; set; }
        public List<string> ConnectedNodes { get; set; } = new();
        public Dictionary<string, decimal> CurrencyBalances { get; set; } = new();
        public NodeCapabilities Capabilities { get; set; } = new();
    }

    public class NodeCapabilities
    {
        public bool SupportsSwift { get; set; }
        public bool SupportsRtgs { get; set; }
        public bool SupportsCrypto { get; set; }
        public bool SupportsEscrow { get; set; }
        public List<string> SupportedCurrencies { get; set; } = new();
        public List<string> SupportedChains { get; set; } = new();
    }

    public class MeshConnection
    {
        public string ConnectionId { get; set; } = string.Empty;
        public string SourceNodeId { get; set; } = string.Empty;
        public string TargetNodeId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public double Latency { get; set; }
        public double Bandwidth { get; set; }
        public string ConnectionType { get; set; } = string.Empty;
        public DateTime EstablishedAt { get; set; }
        public DateTime LastActivityAt { get; set; }
    }

    public class MeshAlert
    {
        public string AlertId { get; set; } = string.Empty;
        public string Severity { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public string NodeId { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public bool IsResolved { get; set; }
    }

    public class MeshHealthStatus
    {
        public string OverallHealth { get; set; } = string.Empty;
        public double Uptime { get; set; }
        public int ActiveConnections { get; set; }
        public double AverageLatency { get; set; }
        public DateTime LastChecked { get; set; }
    }

    public class RegisterNodeRequest
    {
        public string Name { get; set; } = string.Empty;
        public string NodeType { get; set; } = string.Empty;
        public string Region { get; set; } = string.Empty;
        public string Institution { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public NodeCapabilities Capabilities { get; set; } = new();
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class MeshNodeResult
    {
        public bool Success { get; set; }
        public string NodeId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class NodeStatusUpdate
    {
        public string Status { get; set; } = string.Empty;
        public decimal? Balance { get; set; }
        public Dictionary<string, decimal>? CurrencyBalances { get; set; }
    }

    public class CreateConnectionRequest
    {
        public string SourceNodeId { get; set; } = string.Empty;
        public string TargetNodeId { get; set; } = string.Empty;
        public string ConnectionType { get; set; } = string.Empty;
    }

    public class MeshConnectionResult
    {
        public bool Success { get; set; }
        public string ConnectionId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class MeshSyncResult
    {
        public bool Success { get; set; }
        public int NodesUpdated { get; set; }
        public int ConnectionsUpdated { get; set; }
        public DateTime SyncedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class MeshBalance
    {
        public string NodeId { get; set; } = string.Empty;
        public string NodeName { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public decimal Balance { get; set; }
        public decimal AvailableBalance { get; set; }
        public decimal PendingBalance { get; set; }
        public DateTime LastUpdated { get; set; }
    }

    public class LiquidityBridgeStatus
    {
        public bool IsActive { get; set; }
        public string BridgeId { get; set; } = string.Empty;
        public decimal TotalLiquidity { get; set; }
        public string Currency { get; set; } = string.Empty;
        public List<BridgePairing> Pairings { get; set; } = new();
        public DateTime LastSyncAt { get; set; }
    }

    public class BridgePairing
    {
        public string PairingId { get; set; } = string.Empty;
        public string SourceNode { get; set; } = string.Empty;
        public string TargetNode { get; set; } = string.Empty;
        public decimal Liquidity { get; set; }
        public string Status { get; set; } = string.Empty;
    }

    public class PairingRecommendation
    {
        public string SourceNodeId { get; set; } = string.Empty;
        public string TargetNodeId { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
        public double Score { get; set; }
        public decimal EstimatedLiquidityGain { get; set; }
    }
}

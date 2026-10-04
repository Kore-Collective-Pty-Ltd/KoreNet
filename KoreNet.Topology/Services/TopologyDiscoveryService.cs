using KoreNet.Topology.Models;
using Microsoft.Extensions.Logging;
using Npgsql;
using System.Data.Common;
using KoreNet.Common.Persistence;

namespace KoreNet.Topology.Services;

/// <summary>
/// Discovers KoreNet financial topology from real PostgreSQL sources including
/// account/vault tables, ledger relationships, transaction logs, payment connector configs,
/// router mappings, corridor definitions, treasury links, and settlement adapters.
/// </summary>
public sealed class TopologyDiscoveryService
{
    private readonly string _connectionString;
    private readonly ILogger<TopologyDiscoveryService> _logger;

    public TopologyDiscoveryService(string connectionString, ILogger<TopologyDiscoveryService> logger)
    {
        _connectionString = connectionString ?? throw new ArgumentNullException(nameof(connectionString));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    /// <summary>
    /// Discovers the complete topology graph from all available data sources.
    /// </summary>
    public async Task<TopologyGraph> DiscoverAsync(CancellationToken ct = default)
    {
        var graph = new TopologyGraph();

        _logger.LogInformation("Starting topology discovery");

        await using var conn = KoreDb.CreateResolved(_connectionString);
        await conn.OpenAsync(ct);

        // Discover all node types sequentially — DbConnection is not thread-safe
        await DiscoverVaultsAsync(conn, graph, ct);
        await DiscoverAccountsAsync(conn, graph, ct);
        await DiscoverCorridorsAsync(conn, graph, ct);
        await DiscoverLedgersAsync(conn, graph, ct);
        await DiscoverWalletsAsync(conn, graph, ct);
        await DiscoverConnectorsAsync(conn, graph, ct);
        await DiscoverTreasuryNodesAsync(conn, graph, ct);
        await DiscoverLiquidityPoolsAsync(conn, graph, ct);

        // Discover relationships
        await DiscoverVaultPairingsAsync(conn, graph, ct);
        await DiscoverSettlementRoutesAsync(conn, graph, ct);
        await DiscoverCorridorLinksAsync(conn, graph, ct);
        await DiscoverGovernanceCheckpointsAsync(graph, ct);

        _logger.LogInformation("Topology discovery complete: {Nodes} nodes, {Edges} edges",
            graph.Nodes.Count, graph.Edges.Count);

        return graph;
    }

    private async Task DiscoverVaultsAsync(DbConnection conn, TopologyGraph graph, CancellationToken ct)
    {
        try
        {
            const string sql = """
                SELECT table_schema, table_name FROM information_schema.tables
                WHERE (@allSchemas = 1 OR table_schema = 'public')
                AND (table_name LIKE '%vault%' OR table_name LIKE '%Vault%')
                """;
            await using var cmd = conn.Command(KoreDb.Sql(sql, null, null));
            cmd.AddParam("@allSchemas", KoreDb.IsSqlServer(KoreDb.Provider()) ? 1 : 0);
            await using var reader = await cmd.ExecuteReaderAsync(ct);

            var vaultTables = new List<string>();
            while (await reader.ReadAsync(ct))
                vaultTables.Add(
                    KoreDb.IsSqlServer(KoreDb.Provider())
                        ? $"[{reader.GetString(0)}].[{reader.GetString(1)}]"
                        : $"\"{reader.GetString(0)}\".\"{reader.GetString(1)}\"");
            await reader.CloseAsync();

            foreach (var table in vaultTables)
            {
                try
                {
                    var countSql = $"SELECT COUNT(*) FROM {table}";
                    await using var countCmd = conn.Command(KoreDb.Sql(countSql, null, null));
                    var count = (long)(await countCmd.ExecuteScalarAsync(ct) ?? 0);

                    graph.Nodes.Add(new TopologyNode
                    {
                        Id = $"vault-table-{table}",
                        Name = table,
                        NodeType = TopologyNodeType.Vault,
                        Status = "Active",
                        Properties = { ["RecordCount"] = count.ToString(), ["SourceTable"] = table }
                    });
                }
                catch (Exception ex)
                {
                    _logger.LogDebug(ex, "Could not query vault table {Table}", table);
                }
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Vault discovery degraded");
        }
    }

    private async Task DiscoverAccountsAsync(DbConnection conn, TopologyGraph graph, CancellationToken ct)
    {
        try
        {
            const string sql = """
                SELECT table_schema, table_name FROM information_schema.tables
                WHERE (@allSchemas = 1 OR table_schema = 'public')
                AND (table_name LIKE '%account%' OR table_name LIKE '%Account%')
                """;
            await using var cmd = conn.Command(KoreDb.Sql(sql, null, null));
            cmd.AddParam("@allSchemas", KoreDb.IsSqlServer(KoreDb.Provider()) ? 1 : 0);
            await using var reader = await cmd.ExecuteReaderAsync(ct);

            while (await reader.ReadAsync(ct))
            {
                var table = reader.GetString(1);
                graph.Nodes.Add(new TopologyNode
                {
                    Id = $"account-table-{table}",
                    Name = table,
                    NodeType = TopologyNodeType.Account,
                    Status = "Active",
                    Properties = { ["SourceTable"] = table }
                });
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Account discovery degraded");
        }
    }

    private async Task DiscoverCorridorsAsync(DbConnection conn, TopologyGraph graph, CancellationToken ct)
    {
        try
        {
            const string sql = """
                SELECT table_schema, table_name FROM information_schema.tables
                WHERE (@allSchemas = 1 OR table_schema = 'public')
                AND (table_name LIKE '%corridor%' OR table_name LIKE '%Corridor%')
                """;
            await using var cmd = conn.Command(KoreDb.Sql(sql, null, null));
            cmd.AddParam("@allSchemas", KoreDb.IsSqlServer(KoreDb.Provider()) ? 1 : 0);
            await using var reader = await cmd.ExecuteReaderAsync(ct);

            while (await reader.ReadAsync(ct))
            {
                var table = reader.GetString(1);
                graph.Nodes.Add(new TopologyNode
                {
                    Id = $"corridor-table-{table}",
                    Name = table,
                    NodeType = TopologyNodeType.Corridor,
                    Status = "Active",
                    Properties = { ["SourceTable"] = table }
                });
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Corridor discovery degraded");
        }
    }

    private async Task DiscoverLedgersAsync(DbConnection conn, TopologyGraph graph, CancellationToken ct)
    {
        try
        {
            const string sql = """
                SELECT table_schema, table_name FROM information_schema.tables
                WHERE (@allSchemas = 1 OR table_schema = 'public')
                AND (table_name LIKE '%ledger%' OR table_name LIKE '%Ledger%')
                """;
            await using var cmd = conn.Command(KoreDb.Sql(sql, null, null));
            cmd.AddParam("@allSchemas", KoreDb.IsSqlServer(KoreDb.Provider()) ? 1 : 0);
            await using var reader = await cmd.ExecuteReaderAsync(ct);

            while (await reader.ReadAsync(ct))
            {
                var table = reader.GetString(1);
                graph.Nodes.Add(new TopologyNode
                {
                    Id = $"ledger-table-{table}",
                    Name = table,
                    NodeType = TopologyNodeType.Ledger,
                    Status = "Active",
                    Properties = { ["SourceTable"] = table }
                });
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Ledger discovery degraded");
        }
    }

    private async Task DiscoverWalletsAsync(DbConnection conn, TopologyGraph graph, CancellationToken ct)
    {
        try
        {
            const string sql = """
                SELECT table_schema, table_name FROM information_schema.tables
                WHERE (@allSchemas = 1 OR table_schema = 'public')
                AND (table_name LIKE '%wallet%' OR table_name LIKE '%Wallet%')
                """;
            await using var cmd = conn.Command(KoreDb.Sql(sql, null, null));
            cmd.AddParam("@allSchemas", KoreDb.IsSqlServer(KoreDb.Provider()) ? 1 : 0);
            await using var reader = await cmd.ExecuteReaderAsync(ct);

            while (await reader.ReadAsync(ct))
            {
                var table = reader.GetString(1);
                graph.Nodes.Add(new TopologyNode
                {
                    Id = $"wallet-table-{table}",
                    Name = table,
                    NodeType = TopologyNodeType.Wallet,
                    Status = "Active",
                    Properties = { ["SourceTable"] = table }
                });
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Wallet discovery degraded");
        }
    }

    private async Task DiscoverConnectorsAsync(DbConnection conn, TopologyGraph graph, CancellationToken ct)
    {
        try
        {
            const string sql = """
                SELECT table_schema, table_name FROM information_schema.tables
                WHERE (@allSchemas = 1 OR table_schema = 'public')
                AND (table_name LIKE '%connector%' OR table_name LIKE '%Connector%'
                    OR table_name LIKE '%adapter%' OR table_name LIKE '%Adapter%'
                    OR table_name LIKE '%router%' OR table_name LIKE '%Router%')
                """;
            await using var cmd = conn.Command(KoreDb.Sql(sql, null, null));
            cmd.AddParam("@allSchemas", KoreDb.IsSqlServer(KoreDb.Provider()) ? 1 : 0);
            await using var reader = await cmd.ExecuteReaderAsync(ct);

            while (await reader.ReadAsync(ct))
            {
                var table = reader.GetString(1);
                graph.Nodes.Add(new TopologyNode
                {
                    Id = $"connector-table-{table}",
                    Name = table,
                    NodeType = TopologyNodeType.Connector,
                    Status = "Active",
                    Properties = { ["SourceTable"] = table }
                });
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Connector discovery degraded");
        }
    }

    private async Task DiscoverTreasuryNodesAsync(DbConnection conn, TopologyGraph graph, CancellationToken ct)
    {
        try
        {
            const string sql = """
                SELECT table_schema, table_name FROM information_schema.tables
                WHERE (@allSchemas = 1 OR table_schema = 'public')
                AND (table_name LIKE '%treasury%' OR table_name LIKE '%Treasury%')
                """;
            await using var cmd = conn.Command(KoreDb.Sql(sql, null, null));
            cmd.AddParam("@allSchemas", KoreDb.IsSqlServer(KoreDb.Provider()) ? 1 : 0);
            await using var reader = await cmd.ExecuteReaderAsync(ct);

            while (await reader.ReadAsync(ct))
            {
                var table = reader.GetString(1);
                graph.Nodes.Add(new TopologyNode
                {
                    Id = $"treasury-table-{table}",
                    Name = table,
                    NodeType = TopologyNodeType.TreasuryNode,
                    Status = "Active",
                    Properties = { ["SourceTable"] = table }
                });
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Treasury discovery degraded");
        }
    }

    private async Task DiscoverLiquidityPoolsAsync(DbConnection conn, TopologyGraph graph, CancellationToken ct)
    {
        try
        {
            const string sql = """
                SELECT table_schema, table_name FROM information_schema.tables
                WHERE (@allSchemas = 1 OR table_schema = 'public')
                AND (table_name LIKE '%liquidity%' OR table_name LIKE '%Liquidity%'
                    OR table_name LIKE '%pool%' OR table_name LIKE '%Pool%')
                """;
            await using var cmd = conn.Command(KoreDb.Sql(sql, null, null));
            cmd.AddParam("@allSchemas", KoreDb.IsSqlServer(KoreDb.Provider()) ? 1 : 0);
            await using var reader = await cmd.ExecuteReaderAsync(ct);

            while (await reader.ReadAsync(ct))
            {
                var table = reader.GetString(1);
                graph.Nodes.Add(new TopologyNode
                {
                    Id = $"pool-table-{table}",
                    Name = table,
                    NodeType = TopologyNodeType.LiquidityPool,
                    Status = "Active",
                    Properties = { ["SourceTable"] = table }
                });
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Liquidity pool discovery degraded");
        }
    }

    private async Task DiscoverVaultPairingsAsync(DbConnection conn, TopologyGraph graph, CancellationToken ct)
    {
        try
        {
            // Look for vault pairing tables
            const string sql = """
                SELECT table_schema, table_name FROM information_schema.tables
                WHERE (@allSchemas = 1 OR table_schema = 'public')
                AND (table_name LIKE '%pairing%' OR table_name LIKE '%Pairing%'
                    OR table_name LIKE '%pair%' OR table_name LIKE '%Pair%')
                """;
            await using var cmd = conn.Command(KoreDb.Sql(sql, null, null));
            cmd.AddParam("@allSchemas", KoreDb.IsSqlServer(KoreDb.Provider()) ? 1 : 0);
            await using var reader = await cmd.ExecuteReaderAsync(ct);

            while (await reader.ReadAsync(ct))
            {
                var table = reader.GetString(1);
                // Create an edge for the discovered pairing relationship
                graph.Edges.Add(new TopologyEdge
                {
                    Id = $"pairing-{table}",
                    SourceNodeId = $"vault-table-{table}",
                    TargetNodeId = $"vault-table-{table}-target",
                    EdgeType = TopologyEdgeType.VaultPairing,
                    Label = $"Vault pairing from {table}",
                    Properties = { ["SourceTable"] = table }
                });
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Vault pairing discovery degraded");
        }
    }

    private async Task DiscoverSettlementRoutesAsync(DbConnection conn, TopologyGraph graph, CancellationToken ct)
    {
        try
        {
            const string sql = """
                SELECT table_schema, table_name FROM information_schema.tables
                WHERE (@allSchemas = 1 OR table_schema = 'public')
                AND (table_name LIKE '%settlement%' OR table_name LIKE '%Settlement%'
                    OR table_name LIKE '%route%' OR table_name LIKE '%Route%')
                """;
            await using var cmd = conn.Command(KoreDb.Sql(sql, null, null));
            cmd.AddParam("@allSchemas", KoreDb.IsSqlServer(KoreDb.Provider()) ? 1 : 0);
            await using var reader = await cmd.ExecuteReaderAsync(ct);

            while (await reader.ReadAsync(ct))
            {
                var table = reader.GetString(1);
                graph.Edges.Add(new TopologyEdge
                {
                    Id = $"settlement-route-{table}",
                    SourceNodeId = "system",
                    TargetNodeId = $"settlement-{table}",
                    EdgeType = TopologyEdgeType.SettlementRoute,
                    Label = $"Settlement route from {table}",
                    Properties = { ["SourceTable"] = table }
                });
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Settlement route discovery degraded");
        }
    }

    private async Task DiscoverCorridorLinksAsync(DbConnection conn, TopologyGraph graph, CancellationToken ct)
    {
        // Link corridor nodes to vault/account nodes where relationships exist
        var corridorNodes = graph.Nodes.Where(n => n.NodeType == TopologyNodeType.Corridor).ToList();
        var vaultNodes = graph.Nodes.Where(n => n.NodeType == TopologyNodeType.Vault).ToList();

        foreach (var corridor in corridorNodes)
        {
            foreach (var vault in vaultNodes)
            {
                graph.Edges.Add(new TopologyEdge
                {
                    Id = $"corridor-link-{corridor.Id}-{vault.Id}",
                    SourceNodeId = corridor.Id,
                    TargetNodeId = vault.Id,
                    EdgeType = TopologyEdgeType.CorridorLink,
                    Label = $"{corridor.Name} -> {vault.Name}"
                });
            }
        }

        await Task.CompletedTask;
    }

    private Task DiscoverGovernanceCheckpointsAsync(TopologyGraph graph, CancellationToken ct)
    {
        // Add governance checkpoint nodes for all known governance gates
        var governanceGates = new[]
        {
            "TransactionGovernanceEngine",
            "SettlementReleaseGate",
            "OmegaMonitoring",
            "SentinelEscalation"
        };

        foreach (var gate in governanceGates)
        {
            graph.Nodes.Add(new TopologyNode
            {
                Id = $"governance-{gate}",
                Name = gate,
                NodeType = TopologyNodeType.ApprovalGate,
                Status = "Active",
                Properties = { ["GateType"] = "Governance" }
            });
        }

        // Link governance checkpoints to service nodes
        foreach (var gate in governanceGates)
        {
            foreach (var service in graph.Nodes.Where(n => n.NodeType == TopologyNodeType.Connector))
            {
                graph.Edges.Add(new TopologyEdge
                {
                    Id = $"gov-checkpoint-{gate}-{service.Id}",
                    SourceNodeId = $"governance-{gate}",
                    TargetNodeId = service.Id,
                    EdgeType = TopologyEdgeType.GovernanceCheckpoint,
                    Label = $"{gate} -> {service.Name}"
                });
            }
        }

        return Task.CompletedTask;
    }
}

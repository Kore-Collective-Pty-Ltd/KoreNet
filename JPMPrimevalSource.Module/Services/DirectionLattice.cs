using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using JPMPrimevalSource.Module.Models;
using Common.Fabric.Audit;

namespace JPMPrimevalSource.Module.Services
{
    public interface IDirectionLattice
    {
        Task<PrimevalLatticeNode> CreateNodeAsync(int x, int y, int z, string nodeType, CancellationToken ct = default);
        Task<bool> ConnectNodesAsync(string nodeId1, string nodeId2, decimal weight, CancellationToken ct = default);
        Task<List<string>> FindPathAsync(string startNodeId, string endNodeId, CancellationToken ct = default);
        Task<decimal> CalculatePathPotentialAsync(List<string> path, CancellationToken ct = default);
        Task<List<PrimevalLatticeNode>> GetLatticeNodesAsync(CancellationToken ct = default);
        Task<PrimevalLatticeNode> GetOptimalNodeAsync(string direction, CancellationToken ct = default);
        Task<bool> PropagateDirectionAsync(string sourceNodeId, string direction, decimal strength, CancellationToken ct = default);
        Task<Dictionary<string, decimal>> GetDirectionMapAsync(CancellationToken ct = default);
    }

    public class DirectionLattice : IDirectionLattice
    {
        private readonly ILogger<DirectionLattice> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly ConcurrentDictionary<string, PrimevalLatticeNode> _nodes = new();

        private static readonly string[] NodeTypes = new[]
        {
            "SOURCE", "SINK", "RELAY", "AMPLIFIER", "FILTER",
            "SPLITTER", "MERGER", "TRANSFORMER", "VALIDATOR", "GATEWAY"
        };

        private static readonly string[] Directions = new[]
        {
            "NORTH", "SOUTH", "EAST", "WEST", "UP", "DOWN",
            "NORTHEAST", "NORTHWEST", "SOUTHEAST", "SOUTHWEST",
            "ZENITH", "NADIR", "INWARD", "OUTWARD"
        };

        public DirectionLattice(
            ILogger<DirectionLattice> logger,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _auditTrail = auditTrail;
        }

        public async Task<PrimevalLatticeNode> CreateNodeAsync(
            int x, int y, int z,
            string nodeType,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Creating lattice node at ({X}, {Y}, {Z}) of type {Type}", x, y, z, nodeType);

            var node = new PrimevalLatticeNode
            {
                NodeId = Guid.Empty.ToString("N").ToUpper(),
                X = x,
                Y = y,
                Z = z,
                NodeType = nodeType,
                Potential = CalculateBasePotential(x, y, z, nodeType),
                ConnectedNodes = new List<string>(),
                DirectionWeights = InitializeDirectionWeights()
            };

            _nodes[node.NodeId] = node;

            await _auditTrail.LogAsync("PrimevalLatticeNodeCreated", new
            {
                node.NodeId,
                node.X,
                node.Y,
                node.Z,
                node.NodeType,
                node.Potential
            });

            return node;
        }

        public async Task<bool> ConnectNodesAsync(
            string nodeId1,
            string nodeId2,
            decimal weight,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Connecting nodes {Node1} and {Node2} with weight {Weight}",
                nodeId1, nodeId2, weight);

            if (!_nodes.TryGetValue(nodeId1, out var node1) ||
                !_nodes.TryGetValue(nodeId2, out var node2))
            {
                return false;
            }

            if (!node1.ConnectedNodes.Contains(nodeId2))
            {
                node1.ConnectedNodes.Add(nodeId2);
            }
            if (!node2.ConnectedNodes.Contains(nodeId1))
            {
                node2.ConnectedNodes.Add(nodeId1);
            }

            var direction = CalculateDirection(node1, node2);
            node1.DirectionWeights[direction] = weight;
            node2.DirectionWeights[GetOppositeDirection(direction)] = weight;

            await _auditTrail.LogAsync("PrimevalLatticeNodesConnected", new
            {
                nodeId1,
                nodeId2,
                weight,
                direction
            });

            return true;
        }

        public async Task<List<string>> FindPathAsync(
            string startNodeId,
            string endNodeId,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Finding path from {Start} to {End}", startNodeId, endNodeId);

            if (!_nodes.ContainsKey(startNodeId) || !_nodes.ContainsKey(endNodeId))
            {
                return new List<string>(); // Production: empty list return
            }

            var visited = new HashSet<string>();
            var queue = new Queue<List<string>>();
            queue.Enqueue(new List<string> { startNodeId });

            while (queue.Count > 0)
            {
                var path = queue.Dequeue();
                var currentNodeId = path.Last();

                if (currentNodeId == endNodeId)
                {
                    await _auditTrail.LogAsync("PrimevalLatticePathFound", new
                    {
                        startNodeId,
                        endNodeId,
                        pathLength = path.Count,
                        path
                    });
                    return path;
                }

                if (visited.Contains(currentNodeId))
                {
                    continue;
                }

                visited.Add(currentNodeId);

                if (_nodes.TryGetValue(currentNodeId, out var currentNode))
                {
                    foreach (var neighborId in currentNode.ConnectedNodes)
                    {
                        if (!visited.Contains(neighborId))
                        {
                            var newPath = new List<string>(path) { neighborId };
                            queue.Enqueue(newPath);
                        }
                    }
                }
            }

            return new List<string>(); // Production: empty list return
        }

        public async Task<decimal> CalculatePathPotentialAsync(
            List<string> path,
            CancellationToken ct = default)
        {
            if (path.Count == 0)
            {
                return 0m;
            }

            decimal totalPotential = 0m;

            for (int i = 0; i < path.Count; i++)
            {
                if (_nodes.TryGetValue(path[i], out var node))
                {
                    totalPotential += node.Potential;

                    if (i < path.Count - 1 && _nodes.TryGetValue(path[i + 1], out var nextNode))
                    {
                        var direction = CalculateDirection(node, nextNode);
                        var weight = node.DirectionWeights.GetValueOrDefault(direction, 1m);
                        totalPotential *= weight;
                    }
                }
            }

            await _auditTrail.LogAsync("PrimevalPathPotentialCalculated", new
            {
                pathLength = path.Count,
                totalPotential,
                timestamp = DateTime.UtcNow
            });

            return totalPotential;
        }

        public async Task<List<PrimevalLatticeNode>> GetLatticeNodesAsync(CancellationToken ct = default)
        {
            return _nodes.Values.OrderBy(n => n.X).ThenBy(n => n.Y).ThenBy(n => n.Z).ToList();
        }

        public async Task<PrimevalLatticeNode> GetOptimalNodeAsync(
            string direction,
            CancellationToken ct = default)
        {
            var optimalNode = _nodes.Values
                .OrderByDescending(n => n.DirectionWeights.GetValueOrDefault(direction, 0m) * n.Potential)
                .FirstOrDefault();

            if (optimalNode != null)
            {
                await _auditTrail.LogAsync("PrimevalOptimalNodeFound", new
                {
                    direction,
                    optimalNode.NodeId,
                    optimalNode.Potential,
                    directionWeight = optimalNode.DirectionWeights.GetValueOrDefault(direction, 0m)
                });
            }

            return optimalNode ?? throw new InvalidOperationException("No nodes in lattice"); // Production: operation guard
        }

        public async Task<bool> PropagateDirectionAsync(
            string sourceNodeId,
            string direction,
            decimal strength,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Propagating direction {Direction} from {Node} with strength {Strength}",
                direction, sourceNodeId, strength);

            if (!_nodes.TryGetValue(sourceNodeId, out var sourceNode))
            {
                return false;
            }

            var visited = new HashSet<string> { sourceNodeId };
            var queue = new Queue<(string nodeId, decimal currentStrength)>();

            foreach (var connectedId in sourceNode.ConnectedNodes)
            {
                queue.Enqueue((connectedId, strength));
            }

            while (queue.Count > 0 && strength > 0.01m)
            {
                var (currentNodeId, currentStrength) = queue.Dequeue();

                if (visited.Contains(currentNodeId))
                {
                    continue;
                }

                visited.Add(currentNodeId);

                if (_nodes.TryGetValue(currentNodeId, out var currentNode))
                {
                    var existingWeight = currentNode.DirectionWeights.GetValueOrDefault(direction, 0m);
                    currentNode.DirectionWeights[direction] = Math.Max(existingWeight, currentStrength);

                    var propagatedStrength = currentStrength * 0.8m;
                    foreach (var neighborId in currentNode.ConnectedNodes)
                    {
                        if (!visited.Contains(neighborId))
                        {
                            queue.Enqueue((neighborId, propagatedStrength));
                        }
                    }
                }
            }

            await _auditTrail.LogAsync("PrimevalDirectionPropagated", new
            {
                sourceNodeId,
                direction,
                strength,
                nodesAffected = visited.Count
            });

            return true;
        }

        public async Task<Dictionary<string, decimal>> GetDirectionMapAsync(CancellationToken ct = default)
        {
            var directionMap = new Dictionary<string, decimal>();

            foreach (var direction in Directions)
            {
                var totalWeight = _nodes.Values.Sum(n => n.DirectionWeights.GetValueOrDefault(direction, 0m));
                directionMap[direction] = totalWeight;
            }

            return directionMap;
        }

        private decimal CalculateBasePotential(int x, int y, int z, string nodeType)
        {
            var distanceFromOrigin = (decimal)Math.Sqrt(x * x + y * y + z * z);
            var basePotential = 1m / (1m + distanceFromOrigin * 0.1m);

            var typeMultiplier = nodeType.ToUpper() switch
            {
                "SOURCE" => 2.0m,
                "SINK" => 0.5m,
                "RELAY" => 1.0m,
                "AMPLIFIER" => 1.5m,
                "FILTER" => 0.8m,
                "SPLITTER" => 1.2m,
                "MERGER" => 1.3m,
                "TRANSFORMER" => 1.4m,
                "VALIDATOR" => 1.1m,
                "GATEWAY" => 1.8m,
                _ => 1.0m
            };

            return basePotential * typeMultiplier;
        }

        private Dictionary<string, decimal> InitializeDirectionWeights()
        {
            var weights = new Dictionary<string, decimal>();
            foreach (var direction in Directions)
            {
                weights[direction] = 0m;
            }
            return weights;
        }

        private string CalculateDirection(PrimevalLatticeNode from, PrimevalLatticeNode to)
        {
            var dx = to.X - from.X;
            var dy = to.Y - from.Y;
            var dz = to.Z - from.Z;

            if (dz > 0) return "UP";
            if (dz < 0) return "DOWN";

            if (dx > 0 && dy > 0) return "NORTHEAST";
            if (dx > 0 && dy < 0) return "SOUTHEAST";
            if (dx < 0 && dy > 0) return "NORTHWEST";
            if (dx < 0 && dy < 0) return "SOUTHWEST";

            if (dx > 0) return "EAST";
            if (dx < 0) return "WEST";
            if (dy > 0) return "NORTH";
            if (dy < 0) return "SOUTH";

            return "INWARD";
        }

        private string GetOppositeDirection(string direction)
        {
            return direction.ToUpper() switch
            {
                "NORTH" => "SOUTH",
                "SOUTH" => "NORTH",
                "EAST" => "WEST",
                "WEST" => "EAST",
                "UP" => "DOWN",
                "DOWN" => "UP",
                "NORTHEAST" => "SOUTHWEST",
                "SOUTHWEST" => "NORTHEAST",
                "NORTHWEST" => "SOUTHEAST",
                "SOUTHEAST" => "NORTHWEST",
                "ZENITH" => "NADIR",
                "NADIR" => "ZENITH",
                "INWARD" => "OUTWARD",
                "OUTWARD" => "INWARD",
                _ => direction
            };
        }
    }
}

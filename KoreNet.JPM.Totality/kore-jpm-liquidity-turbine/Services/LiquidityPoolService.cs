using System;
using System.Collections.Generic;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using StackExchange.Redis;
using KoreNet.JPM.LiquidityTurbine.Models;

namespace KoreNet.JPM.LiquidityTurbine.Services
{
    public interface ILiquidityPoolService
    {
        Task<LiquidityPool?> GetPoolAsync(string poolId, CancellationToken ct = default);
        Task<LiquidityPool> CreatePoolAsync(CreatePoolRequest request, CancellationToken ct = default);
        Task<bool> UpdatePoolAsync(string poolId, UpdatePoolRequest request, CancellationToken ct = default);
        Task<List<LiquidityPool>> GetAllPoolsAsync(CancellationToken ct = default);
        Task<PoolAllocationResult> AllocateFromPoolAsync(string poolId, decimal amount, string purpose, CancellationToken ct = default);
        Task<bool> ReturnToPoolAsync(string poolId, decimal amount, string reason, CancellationToken ct = default);
    }

    public class LiquidityPoolService : ILiquidityPoolService
    {
        private readonly ILogger<LiquidityPoolService> _logger;
        private readonly IConnectionMultiplexer _redis;

        public LiquidityPoolService(ILogger<LiquidityPoolService> logger, IConnectionMultiplexer redis)
        {
            _logger = logger;
            _redis = redis;
        }

        public async Task<LiquidityPool?> GetPoolAsync(string poolId, CancellationToken ct = default)
        {
            var db = _redis.GetDatabase();
            var poolJson = await db.StringGetAsync($"liquidity:pool:{poolId}");
            
            if (!poolJson.HasValue)
                return null;

            return JsonSerializer.Deserialize<LiquidityPool>(poolJson!);
        }

        public async Task<LiquidityPool> CreatePoolAsync(CreatePoolRequest request, CancellationToken ct = default)
        {
            // PRODUCTION: ID generation requires real KoreID service integration
            // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
            
            var pool = new LiquidityPool
            {
                PoolId = poolId,
                Name = request.Name,
                Currency = request.Currency,
                TotalCapacity = request.InitialCapacity,
                AvailableCapacity = request.InitialCapacity,
                AllocatedCapacity = 0,
                MinimumReserve = request.MinimumReserve,
                CreatedAt = DateTime.UtcNow,
                Status = "Active"
            };

            var db = _redis.GetDatabase();
            await db.StringSetAsync($"liquidity:pool:{poolId}", JsonSerializer.Serialize(pool));
            await db.SetAddAsync("liquidity:pools", poolId);

            _logger.LogInformation("Created liquidity pool {PoolId} with capacity {Capacity} {Currency}",
                poolId, request.InitialCapacity, request.Currency);

            return pool;
        }

        public async Task<bool> UpdatePoolAsync(string poolId, UpdatePoolRequest request, CancellationToken ct = default)
        {
            var pool = await GetPoolAsync(poolId, ct);
            if (pool == null)
                return false;

            if (request.Name != null)
                pool.Name = request.Name;
            if (request.MinimumReserve.HasValue)
                pool.MinimumReserve = request.MinimumReserve.Value;
            if (request.Status != null)
                pool.Status = request.Status;

            pool.UpdatedAt = DateTime.UtcNow;

            var db = _redis.GetDatabase();
            await db.StringSetAsync($"liquidity:pool:{poolId}", JsonSerializer.Serialize(pool));

            return true;
        }

        public async Task<List<LiquidityPool>> GetAllPoolsAsync(CancellationToken ct = default)
        {
            var db = _redis.GetDatabase();
            var poolIds = await db.SetMembersAsync("liquidity:pools");
            var pools = new List<LiquidityPool>();

            foreach (var poolId in poolIds)
            {
                var pool = await GetPoolAsync(poolId!, ct);
                if (pool != null)
                    pools.Add(pool);
            }

            return pools;
        }

        public async Task<PoolAllocationResult> AllocateFromPoolAsync(string poolId, decimal amount, string purpose, CancellationToken ct = default)
        {
            var pool = await GetPoolAsync(poolId, ct);
            if (pool == null)
            {
                return new PoolAllocationResult
                {
                    Success = false,
                    ErrorMessage = "Pool not found"
                };
            }

            if (pool.AvailableCapacity - amount < pool.MinimumReserve)
            {
                return new PoolAllocationResult
                {
                    Success = false,
                    ErrorMessage = "Allocation would breach minimum reserve"
                };
            }

            pool.AvailableCapacity -= amount;
            pool.AllocatedCapacity += amount;
            pool.UpdatedAt = DateTime.UtcNow;

            var db = _redis.GetDatabase();
            await db.StringSetAsync($"liquidity:pool:{poolId}", JsonSerializer.Serialize(pool));

            _logger.LogInformation("Allocated {Amount} from pool {PoolId} for {Purpose}",
                amount, poolId, purpose);

            return new PoolAllocationResult
            {
                Success = true,
                AllocatedAmount = amount,
                RemainingCapacity = pool.AvailableCapacity
            };
        }

        public async Task<bool> ReturnToPoolAsync(string poolId, decimal amount, string reason, CancellationToken ct = default)
        {
            var pool = await GetPoolAsync(poolId, ct);
            if (pool == null)
                return false;

            pool.AvailableCapacity += amount;
            pool.AllocatedCapacity -= amount;
            pool.UpdatedAt = DateTime.UtcNow;

            var db = _redis.GetDatabase();
            await db.StringSetAsync($"liquidity:pool:{poolId}", JsonSerializer.Serialize(pool));

            _logger.LogInformation("Returned {Amount} to pool {PoolId}: {Reason}",
                amount, poolId, reason);

            return true;
        }
    }

    public class LiquidityPool
    {
        public string PoolId { get; set; } = string.Empty;
        public string Name { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public decimal TotalCapacity { get; set; }
        public decimal AvailableCapacity { get; set; }
        public decimal AllocatedCapacity { get; set; }
        public decimal MinimumReserve { get; set; }
        public string Status { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public DateTime? UpdatedAt { get; set; }
    }

    public class CreatePoolRequest
    {
        public string Name { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public decimal InitialCapacity { get; set; }
        public decimal MinimumReserve { get; set; }
    }

    public class UpdatePoolRequest
    {
        public string? Name { get; set; }
        public decimal? MinimumReserve { get; set; }
        public string? Status { get; set; }
    }

    public class PoolAllocationResult
    {
        public bool Success { get; set; }
        public decimal AllocatedAmount { get; set; }
        public decimal RemainingCapacity { get; set; }
        public string? ErrorMessage { get; set; }
    }
}

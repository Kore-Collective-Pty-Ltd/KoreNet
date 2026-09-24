using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities.AssetLifecycle;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services.AssetLifecycle
{
    public static class LiquidityStates
    {
        public const string PRE_LIQUID = "PRE_LIQUID";
        public const string SEEDING = "SEEDING";
        public const string LIMITED_LIQUID = "LIMITED_LIQUID";
        public const string FULL_LIQUID = "FULL_LIQUID";
        public const string RESTRICTED = "RESTRICTED";
        public const string DRAINING = "DRAINING";
        public const string DISSOLVED = "DISSOLVED";

        public static readonly HashSet<string> All = new()
        {
            PRE_LIQUID, SEEDING, LIMITED_LIQUID, FULL_LIQUID, RESTRICTED, DRAINING, DISSOLVED
        };

        private static readonly Dictionary<string, HashSet<string>> ValidTransitions = new()
        {
            { PRE_LIQUID, new() { SEEDING } },
            { SEEDING, new() { LIMITED_LIQUID, RESTRICTED } },
            { LIMITED_LIQUID, new() { FULL_LIQUID, RESTRICTED, DRAINING } },
            { FULL_LIQUID, new() { RESTRICTED, DRAINING } },
            { RESTRICTED, new() { LIMITED_LIQUID, FULL_LIQUID, DRAINING } },
            { DRAINING, new() { DISSOLVED } },
        };

        public static bool IsValidTransition(string from, string to) =>
            ValidTransitions.TryGetValue(from, out var targets) && targets.Contains(to);
    }

    public static class LiquiditySources
    {
        public const string TREASURY_SEED = "TREASURY_SEED";
        public const string COLLATERAL_MINT = "COLLATERAL_MINT";
        public const string MARKET_MAKING = "MARKET_MAKING";
        public const string SOVEREIGN_ALLOCATION = "SOVEREIGN_ALLOCATION";
        public const string CLEARING_USAGE = "CLEARING_USAGE";
        public const string SETTLEMENT_FLOW = "SETTLEMENT_FLOW";
        public const string LIQUIDITY_POOLS = "LIQUIDITY_POOLS";
        public const string AUTOMATED_ROUTING = "AUTOMATED_ROUTING";
        public const string MONETISATION = "MONETISATION";

        public static readonly HashSet<string> All = new()
        {
            TREASURY_SEED, COLLATERAL_MINT, MARKET_MAKING, SOVEREIGN_ALLOCATION,
            CLEARING_USAGE, SETTLEMENT_FLOW, LIQUIDITY_POOLS, AUTOMATED_ROUTING, MONETISATION
        };
    }

    public static class LiquidityOperations
    {
        public const string MINT = "MINT";
        public const string BURN = "BURN";
        public const string TRANSFER = "TRANSFER";
        public const string FREEZE = "FREEZE";
        public const string THROTTLE = "THROTTLE";
        public const string UNLOCK = "UNLOCK";
        public const string REBALANCE = "REBALANCE";
    }

    public class LiquidityOperationRequest
    {
        public string AssetId { get; set; } = string.Empty;
        public string Operation { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Source { get; set; } = string.Empty;
        public string Actor { get; set; } = string.Empty;
        public string ActorRole { get; set; } = string.Empty;
        public string SignatureHash { get; set; } = string.Empty;
        public string IpAddress { get; set; } = string.Empty;
        public string CorrelationId { get; set; } = string.Empty;
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public interface ILiquidityLifecycleService
    {
        Task<AssetLiquidityProfileEntity> InitializeLiquidityProfileAsync(string assetId, string actor, string ipAddress, string correlationId);
        Task<AssetLiquidityEventEntity> ExecuteOperationAsync(LiquidityOperationRequest request);
        Task<AssetLiquidityProfileEntity> TransitionLiquidityStateAsync(string assetId, string targetState, string actor, string ipAddress, string correlationId);
    }

    public class ThrottlePolicyConfig
    {
        public decimal MaxMintPerHour { get; set; } = 1000000m;
        public decimal MaxBurnPerHour { get; set; } = 500000m;
        public int CooldownMinutes { get; set; } = 15;
    }

    public class RebalancePolicyConfig
    {
        public bool AutoRebalance { get; set; } = true;
        public decimal RebalanceThreshold { get; set; } = 0.1m;
        public string RebalanceFrequency { get; set; } = "HOURLY";
    }

    public class LiquidityLifecycleService : ILiquidityLifecycleService
    {
        private readonly FabricDbContext _db;
        private readonly IAssetPermissionsService _permissions;
        private readonly ILogger<LiquidityLifecycleService> _logger;

        public LiquidityLifecycleService(FabricDbContext db, IAssetPermissionsService permissions, ILogger<LiquidityLifecycleService> logger)
        {
            _db = db;
            _permissions = permissions;
            _logger = logger;
        }

        public async Task<AssetLiquidityProfileEntity> InitializeLiquidityProfileAsync(string assetId, string actor, string ipAddress, string correlationId)
        {
            var asset = await _db.Assets.FirstOrDefaultAsync(a => a.AssetId == assetId);
            if (asset == null)
                throw new InvalidOperationException($"Asset {assetId} not found");

            var existing = await _db.AssetLiquidityProfiles.FirstOrDefaultAsync(p => p.AssetId == assetId);
            if (existing != null)
                throw new InvalidOperationException($"Liquidity profile already exists for asset {assetId}");

            var profileId = $"KORE-LIQ-{Guid.NewGuid():N}".Substring(0, 34);
            var profile = new AssetLiquidityProfileEntity
            {
                ProfileId = profileId,
                AssetId = assetId,
                LiquidityState = LiquidityStates.PRE_LIQUID,
                TotalLiquidity = 0m,
                AvailableLiquidity = 0m,
                FrozenLiquidity = 0m,
                ThrottledLiquidity = 0m,
                ActiveSources = "[]",
                ThrottlePolicy = JsonSerializer.Serialize(new { maxMintPerHour = 1000000m, maxBurnPerHour = 500000m, cooldownMinutes = 15 }),
                RebalancePolicy = JsonSerializer.Serialize(new { autoRebalance = true, rebalanceThreshold = 0.1, rebalanceFrequency = "HOURLY" }),
                CreatedAt = DateTime.UtcNow,
                UpdatedAt = DateTime.UtcNow
            };

            _db.AssetLiquidityProfiles.Add(profile);

            asset.LiquidityProfileId = profileId;
            asset.UpdatedAt = DateTime.UtcNow;

            await _db.SaveChangesAsync();

            _logger.LogInformation("Liquidity profile {ProfileId} initialized for asset {AssetId}", profileId, assetId);
            return profile;
        }

        public async Task<AssetLiquidityEventEntity> ExecuteOperationAsync(LiquidityOperationRequest request)
        {
            var asset = await _db.Assets.FirstOrDefaultAsync(a => a.AssetId == request.AssetId);
            if (asset == null)
                throw new InvalidOperationException($"Asset {request.AssetId} not found");

            var profile = await _db.AssetLiquidityProfiles.FirstOrDefaultAsync(p => p.AssetId == request.AssetId);
            if (profile == null)
                throw new InvalidOperationException($"No liquidity profile for asset {request.AssetId}");

            if (profile.LiquidityState == LiquidityStates.DISSOLVED)
                throw new InvalidOperationException($"Asset {request.AssetId} liquidity is dissolved");

            var permCheck = await _permissions.CheckPermissionAsync(request.AssetId, request.Operation, request.Actor, request.ActorRole);
            if (!permCheck.Allowed)
                throw new InvalidOperationException($"Permission denied: {permCheck.Reason}");

            ValidateSignature(request);

            var throttlePolicy = ParseThrottlePolicy(profile.ThrottlePolicy);
            var rebalancePolicy = ParseRebalancePolicy(profile.RebalancePolicy);

            await EnforceCooldown(request.AssetId, throttlePolicy.CooldownMinutes);

            if (request.Operation == LiquidityOperations.MINT)
                await EnforceRateLimit(request.AssetId, LiquidityOperations.MINT, request.Amount, throttlePolicy.MaxMintPerHour);
            else if (request.Operation == LiquidityOperations.BURN)
                await EnforceRateLimit(request.AssetId, LiquidityOperations.BURN, request.Amount, throttlePolicy.MaxBurnPerHour);

            var eventId = $"KORE-LEV-{Guid.NewGuid():N}".Substring(0, 34);
            decimal previousBalance = profile.TotalLiquidity;
            decimal newBalance = previousBalance;

            switch (request.Operation)
            {
                case LiquidityOperations.MINT:
                    if (request.Amount <= 0) throw new InvalidOperationException("Mint amount must be positive");
                    profile.TotalLiquidity += request.Amount;
                    profile.AvailableLiquidity += request.Amount;
                    asset.TotalSupply += request.Amount;
                    asset.CirculatingSupply += request.Amount;
                    newBalance = profile.TotalLiquidity;
                    break;

                case LiquidityOperations.BURN:
                    if (request.Amount <= 0) throw new InvalidOperationException("Burn amount must be positive");
                    if (profile.AvailableLiquidity < request.Amount)
                        throw new InvalidOperationException($"Insufficient available liquidity: {profile.AvailableLiquidity} < {request.Amount}");
                    profile.TotalLiquidity -= request.Amount;
                    profile.AvailableLiquidity -= request.Amount;
                    asset.TotalSupply -= request.Amount;
                    asset.CirculatingSupply -= request.Amount;
                    newBalance = profile.TotalLiquidity;
                    break;

                case LiquidityOperations.TRANSFER:
                    if (request.Amount <= 0) throw new InvalidOperationException("Transfer amount must be positive");
                    if (profile.AvailableLiquidity < request.Amount)
                        throw new InvalidOperationException($"Insufficient available liquidity for transfer");
                    newBalance = profile.TotalLiquidity;
                    break;

                case LiquidityOperations.FREEZE:
                    if (request.Amount <= 0) throw new InvalidOperationException("Freeze amount must be positive");
                    if (profile.AvailableLiquidity < request.Amount)
                        throw new InvalidOperationException($"Insufficient available liquidity to freeze");
                    profile.AvailableLiquidity -= request.Amount;
                    profile.FrozenLiquidity += request.Amount;
                    profile.IsFrozen = profile.FrozenLiquidity > 0;
                    asset.FrozenSupply += request.Amount;
                    newBalance = profile.TotalLiquidity;
                    break;

                case LiquidityOperations.THROTTLE:
                    if (request.Amount <= 0) throw new InvalidOperationException("Throttle amount must be positive");
                    if (profile.AvailableLiquidity < request.Amount)
                        throw new InvalidOperationException($"Insufficient available liquidity to throttle");
                    profile.AvailableLiquidity -= request.Amount;
                    profile.ThrottledLiquidity += request.Amount;
                    profile.IsThrottled = profile.ThrottledLiquidity > 0;
                    newBalance = profile.TotalLiquidity;
                    break;

                case LiquidityOperations.UNLOCK:
                    var unlockFromFrozen = Math.Min(request.Amount, profile.FrozenLiquidity);
                    var unlockFromThrottled = Math.Min(request.Amount - unlockFromFrozen, profile.ThrottledLiquidity);
                    profile.FrozenLiquidity -= unlockFromFrozen;
                    profile.ThrottledLiquidity -= unlockFromThrottled;
                    profile.AvailableLiquidity += unlockFromFrozen + unlockFromThrottled;
                    profile.IsFrozen = profile.FrozenLiquidity > 0;
                    profile.IsThrottled = profile.ThrottledLiquidity > 0;
                    asset.FrozenSupply -= unlockFromFrozen;
                    newBalance = profile.TotalLiquidity;
                    break;

                case LiquidityOperations.REBALANCE:
                    profile.AvailableLiquidity = profile.TotalLiquidity - profile.FrozenLiquidity - profile.ThrottledLiquidity;
                    profile.LastRebalanceAt = DateTime.UtcNow;
                    newBalance = profile.TotalLiquidity;
                    break;

                default:
                    throw new InvalidOperationException($"Unknown operation: {request.Operation}");
            }

            profile.UpdatedAt = DateTime.UtcNow;
            asset.UpdatedAt = DateTime.UtcNow;

            bool isReversible = request.Operation switch
            {
                LiquidityOperations.MINT => false,
                LiquidityOperations.BURN => false,
                LiquidityOperations.TRANSFER => true,
                LiquidityOperations.FREEZE => true,
                LiquidityOperations.THROTTLE => true,
                _ => false
            };

            var evidencePayload = $"{eventId}|{request.AssetId}|{request.Operation}|{request.Amount}|{previousBalance}|{newBalance}|{DateTime.UtcNow:O}";
            var liquidityEvent = new AssetLiquidityEventEntity
            {
                AssetId = request.AssetId,
                ProfileId = profile.ProfileId,
                Operation = request.Operation,
                Amount = request.Amount,
                SourceType = request.Source,
                PreviousBalance = previousBalance,
                NewBalance = newBalance,
                InitiatedBy = request.Actor,
                Signature = request.SignatureHash,
                PolicyCheck = JsonSerializer.Serialize(permCheck),
                IsReversible = isReversible,
                OperationData = JsonSerializer.Serialize(request.Metadata),
                AuditHash = ComputeSha256(evidencePayload),
                OccurredAt = DateTime.UtcNow
            };

            _db.AssetLiquidityEvents.Add(liquidityEvent);
            await _db.SaveChangesAsync();

            if (rebalancePolicy.AutoRebalance && request.Operation is LiquidityOperations.FREEZE or LiquidityOperations.THROTTLE or LiquidityOperations.UNLOCK)
            {
                await CheckAutoRebalance(profile, rebalancePolicy);
            }

            _logger.LogInformation("Liquidity operation {Op} of {Amount} executed for asset {AssetId} by {Actor}", request.Operation, request.Amount, request.AssetId, request.Actor);
            return liquidityEvent;
        }

        public async Task<AssetLiquidityProfileEntity> TransitionLiquidityStateAsync(string assetId, string targetState, string actor, string ipAddress, string correlationId)
        {
            var profile = await _db.AssetLiquidityProfiles.FirstOrDefaultAsync(p => p.AssetId == assetId);
            if (profile == null)
                throw new InvalidOperationException($"No liquidity profile for asset {assetId}");

            if (!LiquidityStates.IsValidTransition(profile.LiquidityState, targetState))
                throw new InvalidOperationException($"Invalid liquidity transition from {profile.LiquidityState} to {targetState}");

            profile.LiquidityState = targetState;
            profile.UpdatedAt = DateTime.UtcNow;

            await _db.SaveChangesAsync();

            _logger.LogInformation("Liquidity state for {AssetId} transitioned to {State} by {Actor}", assetId, targetState, actor);
            return profile;
        }

        private async Task EnforceRateLimit(string assetId, string operation, decimal requestedAmount, decimal maxPerHour)
        {
            var oneHourAgo = DateTime.UtcNow.AddHours(-1);
            var recentTotal = await _db.AssetLiquidityEvents
                .Where(e => e.AssetId == assetId && e.Operation == operation && e.OccurredAt >= oneHourAgo)
                .SumAsync(e => e.Amount);

            if (recentTotal + requestedAmount > maxPerHour)
            {
                throw new InvalidOperationException(
                    $"Rate limit exceeded: {operation} volume {recentTotal + requestedAmount} would exceed max {maxPerHour}/hour");
            }
        }

        private async Task EnforceCooldown(string assetId, int cooldownMinutes)
        {
            if (cooldownMinutes <= 0) return;

            var cooldownThreshold = DateTime.UtcNow.AddMinutes(-cooldownMinutes);
            var lastEvent = await _db.AssetLiquidityEvents
                .Where(e => e.AssetId == assetId)
                .OrderByDescending(e => e.OccurredAt)
                .FirstOrDefaultAsync();

            if (lastEvent != null && lastEvent.OccurredAt > cooldownThreshold)
            {
                var remaining = lastEvent.OccurredAt.AddMinutes(cooldownMinutes) - DateTime.UtcNow;
                throw new InvalidOperationException(
                    $"Cooldown active: {remaining.TotalMinutes:F1} minutes remaining before next operation");
            }
        }

        private async Task CheckAutoRebalance(AssetLiquidityProfileEntity profile, RebalancePolicyConfig policy)
        {
            if (profile.TotalLiquidity <= 0) return;

            var expectedAvailable = profile.TotalLiquidity - profile.FrozenLiquidity - profile.ThrottledLiquidity;
            var deviation = Math.Abs(profile.AvailableLiquidity - expectedAvailable) / profile.TotalLiquidity;

            if (deviation > policy.RebalanceThreshold)
            {
                profile.AvailableLiquidity = expectedAvailable;
                profile.LastRebalanceAt = DateTime.UtcNow;
                profile.UpdatedAt = DateTime.UtcNow;
                await _db.SaveChangesAsync();

                _logger.LogInformation(
                    "Auto-rebalance triggered for profile {ProfileId}: deviation {Deviation:P2} exceeded threshold {Threshold:P2}",
                    profile.ProfileId, deviation, policy.RebalanceThreshold);
            }
        }

        private static ThrottlePolicyConfig ParseThrottlePolicy(string json)
        {
            try
            {
                var doc = JsonDocument.Parse(json);
                var root = doc.RootElement;
                return new ThrottlePolicyConfig
                {
                    MaxMintPerHour = root.TryGetProperty("maxMintPerHour", out var mint) ? mint.GetDecimal() : 1000000m,
                    MaxBurnPerHour = root.TryGetProperty("maxBurnPerHour", out var burn) ? burn.GetDecimal() : 500000m,
                    CooldownMinutes = root.TryGetProperty("cooldownMinutes", out var cd) ? cd.GetInt32() : 15
                };
            }
            catch
            {
                return new ThrottlePolicyConfig();
            }
        }

        private static RebalancePolicyConfig ParseRebalancePolicy(string json)
        {
            try
            {
                var doc = JsonDocument.Parse(json);
                var root = doc.RootElement;
                return new RebalancePolicyConfig
                {
                    AutoRebalance = root.TryGetProperty("autoRebalance", out var ar) && ar.GetBoolean(),
                    RebalanceThreshold = root.TryGetProperty("rebalanceThreshold", out var rt) ? rt.GetDecimal() : 0.1m,
                    RebalanceFrequency = root.TryGetProperty("rebalanceFrequency", out var rf) ? rf.GetString() ?? "HOURLY" : "HOURLY"
                };
            }
            catch
            {
                return new RebalancePolicyConfig();
            }
        }

        private void ValidateSignature(LiquidityOperationRequest request)
        {
            if (string.IsNullOrWhiteSpace(request.SignatureHash))
                throw new InvalidOperationException("All liquidity operations must be signed");
        }

        private static string ComputeSha256(string input)
        {
            using var sha = SHA256.Create();
            var bytes = sha.ComputeHash(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(bytes).ToLowerInvariant();
        }
    }
}

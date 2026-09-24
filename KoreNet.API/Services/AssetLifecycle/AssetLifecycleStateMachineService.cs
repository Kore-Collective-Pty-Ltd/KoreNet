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
    public static class AssetLifecycleStates
    {
        public const string DRAFT = "DRAFT";
        public const string SUBMITTED = "SUBMITTED";
        public const string VALIDATING = "VALIDATING";
        public const string UNDER_REVIEW = "UNDER_REVIEW";
        public const string NEGOTIATING = "NEGOTIATING";
        public const string APPROVED = "APPROVED";
        public const string ISSUANCE_READY = "ISSUANCE_READY";
        public const string INTEGRATING = "INTEGRATING";
        public const string VERIFYING = "VERIFYING";
        public const string ACTIVE = "ACTIVE";
        public const string RESTRICTED = "RESTRICTED";
        public const string DRAINING = "DRAINING";
        public const string DISSOLVED = "DISSOLVED";
        public const string ARCHIVED = "ARCHIVED";
        public const string REJECTED = "REJECTED";
        public const string ON_HOLD = "ON_HOLD";
        public const string ROLLED_BACK = "ROLLED_BACK";
        public const string SUSPENDED = "SUSPENDED";

        public static readonly HashSet<string> AllStates = new()
        {
            DRAFT, SUBMITTED, VALIDATING, UNDER_REVIEW, NEGOTIATING, APPROVED,
            ISSUANCE_READY, INTEGRATING, VERIFYING, ACTIVE, RESTRICTED, DRAINING,
            DISSOLVED, ARCHIVED, REJECTED, ON_HOLD, ROLLED_BACK, SUSPENDED
        };

        public static readonly HashSet<string> FailureStates = new()
        {
            REJECTED, ON_HOLD, ROLLED_BACK, SUSPENDED
        };

        public static readonly HashSet<string> TerminalStates = new()
        {
            DISSOLVED, ARCHIVED
        };

        private static readonly Dictionary<string, HashSet<string>> ValidTransitions = new()
        {
            { DRAFT, new() { SUBMITTED } },
            { SUBMITTED, new() { VALIDATING, REJECTED } },
            { VALIDATING, new() { UNDER_REVIEW, REJECTED } },
            { UNDER_REVIEW, new() { NEGOTIATING, REJECTED, ON_HOLD } },
            { NEGOTIATING, new() { APPROVED, REJECTED, ON_HOLD } },
            { APPROVED, new() { ISSUANCE_READY, ROLLED_BACK } },
            { ISSUANCE_READY, new() { INTEGRATING, ROLLED_BACK } },
            { INTEGRATING, new() { VERIFYING, ROLLED_BACK } },
            { VERIFYING, new() { ACTIVE, ROLLED_BACK } },
            { ACTIVE, new() { RESTRICTED, DRAINING, SUSPENDED } },
            { RESTRICTED, new() { ACTIVE, DRAINING, SUSPENDED } },
            { DRAINING, new() { DISSOLVED } },
            { DISSOLVED, new() { ARCHIVED } },
            { ON_HOLD, new() { UNDER_REVIEW, REJECTED } },
            { SUSPENDED, new() { ACTIVE, DRAINING } },
            { ROLLED_BACK, new() { DRAFT } },
        };

        public static bool IsValidTransition(string from, string to)
        {
            return ValidTransitions.TryGetValue(from, out var targets) && targets.Contains(to);
        }
    }

    public static class AssetTypes
    {
        public const string FIAT = "FIAT";
        public const string TOKENIZED_DEPOSIT = "TOKENIZED_DEPOSIT";
        public const string STABLECOIN = "STABLECOIN";
        public const string SECURITY_TOKEN = "SECURITY_TOKEN";
        public const string COMMODITY_TOKEN = "COMMODITY_TOKEN";
        public const string REAL_WORLD_ASSET = "REAL_WORLD_ASSET";
        public const string NFT = "NFT";
        public const string DERIVATIVE = "DERIVATIVE";
        public const string INTERNAL_CREDIT = "INTERNAL_CREDIT";
        public const string REWARD_POINT = "REWARD_POINT";

        public static readonly HashSet<string> All = new()
        {
            FIAT, TOKENIZED_DEPOSIT, STABLECOIN, SECURITY_TOKEN, COMMODITY_TOKEN,
            REAL_WORLD_ASSET, NFT, DERIVATIVE, INTERNAL_CREDIT, REWARD_POINT
        };
    }

    public static class AssetClasses
    {
        public const string REGULATED = "REGULATED";
        public const string RESTRICTED = "RESTRICTED";
        public const string STANDARD = "STANDARD";
        public const string EXPERIMENTAL = "EXPERIMENTAL";

        public static readonly HashSet<string> All = new() { REGULATED, RESTRICTED, STANDARD, EXPERIMENTAL };
    }

    public interface IAssetLifecycleStateMachineService
    {
        Task<AssetEntity> TransitionStateAsync(string assetId, string targetState, string actor, string actorRole, string ipAddress, string correlationId, Dictionary<string, object> detail = null);
        bool IsValidTransition(string fromState, string toState);
    }

    public class AssetLifecycleStateMachineService : IAssetLifecycleStateMachineService
    {
        private readonly FabricDbContext _db;
        private readonly ILogger<AssetLifecycleStateMachineService> _logger;

        public AssetLifecycleStateMachineService(FabricDbContext db, ILogger<AssetLifecycleStateMachineService> logger)
        {
            _db = db;
            _logger = logger;
        }

        public bool IsValidTransition(string fromState, string toState)
        {
            return AssetLifecycleStates.IsValidTransition(fromState, toState);
        }

        public async Task<AssetEntity> TransitionStateAsync(string assetId, string targetState, string actor, string actorRole, string ipAddress, string correlationId, Dictionary<string, object> detail = null)
        {
            var asset = await _db.Assets.FirstOrDefaultAsync(a => a.AssetId == assetId);
            if (asset == null)
                throw new InvalidOperationException($"Asset {assetId} not found");

            var fromState = asset.LifecycleState;

            if (!AssetLifecycleStates.IsValidTransition(fromState, targetState))
                throw new InvalidOperationException($"Invalid transition from {fromState} to {targetState} for asset {assetId}");

            var policyResult = EvaluateTransitionPolicy(asset, fromState, targetState, actorRole);
            if (!policyResult.Allowed)
                throw new InvalidOperationException($"Policy violation: {policyResult.Reason}");

            asset.LifecycleState = targetState;
            asset.UpdatedAt = DateTime.UtcNow;

            if (targetState == AssetLifecycleStates.ACTIVE && asset.ActivatedAt == null)
                asset.ActivatedAt = DateTime.UtcNow;
            if (targetState == AssetLifecycleStates.DISSOLVED)
                asset.DissolvedAt = DateTime.UtcNow;

            var detailJson = detail != null ? JsonSerializer.Serialize(detail) : "{}";
            var evidencePayload = $"{assetId}|{fromState}|{targetState}|{actor}|{DateTime.UtcNow:O}";
            var evidenceHash = ComputeSha256(evidencePayload);

            var auditLog = new AssetAuditLogEntity
            {
                AssetId = assetId,
                Action = "STATE_TRANSITION",
                Actor = actor,
                ActorRole = actorRole,
                FromState = fromState,
                ToState = targetState,
                Detail = detailJson,
                PolicyEvaluation = JsonSerializer.Serialize(policyResult),
                IpAddress = ipAddress,
                CorrelationId = correlationId,
                EvidenceHash = evidenceHash,
                IsImmutable = true,
                RetentionExpiresAt = DateTime.UtcNow.AddDays(2555),
                OccurredAt = DateTime.UtcNow
            };

            _db.AssetAuditLog.Add(auditLog);
            await _db.SaveChangesAsync();

            _logger.LogInformation("Asset {AssetId} transitioned from {From} to {To} by {Actor}", assetId, fromState, targetState, actor);

            return asset;
        }

        private PolicyEvaluationResult EvaluateTransitionPolicy(AssetEntity asset, string fromState, string toState, string actorRole)
        {
            if (toState == AssetLifecycleStates.ACTIVE)
            {
                if (string.IsNullOrEmpty(asset.CapabilityContractId))
                    return new PolicyEvaluationResult { Allowed = false, Reason = "Capability contract must be signed before activation" };
                if (string.IsNullOrEmpty(asset.LiquidityProfileId))
                    return new PolicyEvaluationResult { Allowed = false, Reason = "Liquidity profile must be established before activation" };
            }

            if (toState == AssetLifecycleStates.DISSOLVED)
            {
                if (actorRole != "Compliance" && actorRole != "Security")
                    return new PolicyEvaluationResult { Allowed = false, Reason = "Dissolution requires Compliance + Security approval" };
            }

            if (AssetLifecycleStates.TerminalStates.Contains(fromState))
                return new PolicyEvaluationResult { Allowed = false, Reason = $"Cannot transition from terminal state {fromState}" };

            return new PolicyEvaluationResult { Allowed = true, Reason = "Policy satisfied" };
        }

        private static string ComputeSha256(string input)
        {
            using var sha = SHA256.Create();
            var bytes = sha.ComputeHash(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(bytes).ToLowerInvariant();
        }
    }

    public class PolicyEvaluationResult
    {
        public bool Allowed { get; set; }
        public string Reason { get; set; } = string.Empty;
    }
}

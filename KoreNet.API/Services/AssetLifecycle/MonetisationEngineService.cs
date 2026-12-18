using System;
using System.Collections.Generic;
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
    public static class MonetisationTypes
    {
        public const string COLLATERALISATION = "COLLATERALISATION";
        public const string REPO_ISSUANCE = "REPO_ISSUANCE";
        public const string LIQUIDITY_LEASING = "LIQUIDITY_LEASING";
        public const string FINANCING_PROGRAM = "FINANCING_PROGRAM";
        public const string DERIVATIVE = "DERIVATIVE";
        public const string YIELD_DISTRIBUTION = "YIELD_DISTRIBUTION";

        public static readonly HashSet<string> All = new()
        {
            COLLATERALISATION, REPO_ISSUANCE, LIQUIDITY_LEASING,
            FINANCING_PROGRAM, DERIVATIVE, YIELD_DISTRIBUTION
        };
    }

    public class MonetisationRequest
    {
        public string AssetId { get; set; } = string.Empty;
        public string MonetisationType { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public decimal YieldRate { get; set; }
        public int DurationDays { get; set; }
        public string CounterpartyId { get; set; } = string.Empty;
        public string Actor { get; set; } = string.Empty;
        public string ActorRole { get; set; } = string.Empty;
        public string IpAddress { get; set; } = string.Empty;
        public string CorrelationId { get; set; } = string.Empty;
    }

    public interface IMonetisationEngineService
    {
        Task<AssetMonetisationRecordEntity> CreateMonetisationAsync(MonetisationRequest request);
        Task<AssetMonetisationRecordEntity> RevokeMonetisationAsync(string monetisationId, string actor, string reason, string ipAddress, string correlationId);
        Task<List<AssetMonetisationRecordEntity>> GetActiveMonetisationsByAssetAsync(string assetId);
    }

    public class MonetisationEngineService : IMonetisationEngineService
    {
        private readonly FabricDbContext _db;
        private readonly IAssetPermissionsService _permissions;
        private readonly ILogger<MonetisationEngineService> _logger;

        public MonetisationEngineService(FabricDbContext db, IAssetPermissionsService permissions, ILogger<MonetisationEngineService> logger)
        {
            _db = db;
            _permissions = permissions;
            _logger = logger;
        }

        public async Task<AssetMonetisationRecordEntity> CreateMonetisationAsync(MonetisationRequest request)
        {
            var asset = await _db.Assets.FirstOrDefaultAsync(a => a.AssetId == request.AssetId);
            if (asset == null)
                throw new InvalidOperationException($"Asset {request.AssetId} not found");

            if (asset.LifecycleState != AssetLifecycleStates.ACTIVE)
                throw new InvalidOperationException($"Asset must be ACTIVE for monetisation, current state: {asset.LifecycleState}");

            if (!MonetisationTypes.All.Contains(request.MonetisationType))
                throw new InvalidOperationException($"Invalid monetisation type: {request.MonetisationType}");

            var permCheck = await _permissions.CheckPermissionAsync(request.AssetId, "ENABLE_MONETISATION", request.Actor, request.ActorRole);
            if (!permCheck.Allowed)
                throw new InvalidOperationException($"Permission denied: {permCheck.Reason}");

            var riskScore = await _db.AssetRiskScores
                .Where(r => r.AssetId == request.AssetId)
                .OrderByDescending(r => r.EvaluatedAt)
                .FirstOrDefaultAsync();

            if (riskScore != null && riskScore.OverallScore < 50)
                throw new InvalidOperationException($"Risk score {riskScore.OverallScore} is too low for monetisation (minimum 50)");

            if (request.Amount <= 0)
                throw new InvalidOperationException("Monetisation amount must be positive");
            if (request.YieldRate < 0)
                throw new InvalidOperationException("Yield rate cannot be negative");
            if (request.DurationDays <= 0)
                throw new InvalidOperationException("Duration must be positive");

            var monetisationId = $"KORE-MON-{Guid.NewGuid():N}".Substring(0, 34);
            var evidencePayload = $"{monetisationId}|{request.AssetId}|{request.MonetisationType}|{request.Amount}|{DateTime.UtcNow:O}";

            var record = new AssetMonetisationRecordEntity
            {
                MonetisationId = monetisationId,
                AssetId = request.AssetId,
                MonetisationType = request.MonetisationType,
                PrincipalAmount = request.Amount,
                YieldRate = request.YieldRate,
                DurationDays = request.DurationDays,
                MonetisationState = "ACTIVE",
                CounterpartyId = request.CounterpartyId,
                PolicyApproval = JsonSerializer.Serialize(permCheck),
                RiskScoreAtCreation = riskScore?.OverallScore ?? 0,
                AccruedYield = 0m,
                InitiatedBy = request.Actor,
                ExpiresAt = DateTime.UtcNow.AddDays(request.DurationDays),
                AuditHash = ComputeSha256(evidencePayload),
                CreatedAt = DateTime.UtcNow,
                UpdatedAt = DateTime.UtcNow
            };

            _db.AssetMonetisationRecords.Add(record);

            var auditLog = new AssetAuditLogEntity
            {
                AssetId = request.AssetId,
                Action = "MONETISATION_CREATED",
                Actor = request.Actor,
                ActorRole = request.ActorRole,
                FromState = asset.LifecycleState,
                ToState = asset.LifecycleState,
                Detail = JsonSerializer.Serialize(new { monetisationId, request.MonetisationType, request.Amount, request.YieldRate }),
                IpAddress = request.IpAddress,
                CorrelationId = request.CorrelationId,
                EvidenceHash = record.AuditHash,
                IsImmutable = true,
                RetentionExpiresAt = DateTime.UtcNow.AddDays(2555),
                OccurredAt = DateTime.UtcNow
            };

            _db.AssetAuditLog.Add(auditLog);
            await _db.SaveChangesAsync();

            _logger.LogInformation("Monetisation {MonetisationId} created: {Type} of {Amount} at {Rate}% for {Days} days on asset {AssetId}",
                monetisationId, request.MonetisationType, request.Amount, request.YieldRate, request.DurationDays, request.AssetId);
            return record;
        }

        public async Task<AssetMonetisationRecordEntity> RevokeMonetisationAsync(string monetisationId, string actor, string reason, string ipAddress, string correlationId)
        {
            var record = await _db.AssetMonetisationRecords.FirstOrDefaultAsync(m => m.MonetisationId == monetisationId);
            if (record == null)
                throw new InvalidOperationException($"Monetisation record {monetisationId} not found");

            if (record.MonetisationState != "ACTIVE")
                throw new InvalidOperationException($"Monetisation {monetisationId} is not active (state: {record.MonetisationState})");

            record.MonetisationState = "REVOKED";
            record.RevokedAt = DateTime.UtcNow;
            record.RevocationReason = reason;
            record.UpdatedAt = DateTime.UtcNow;

            var auditLog = new AssetAuditLogEntity
            {
                AssetId = record.AssetId,
                Action = "MONETISATION_REVOKED",
                Actor = actor,
                ActorRole = "Compliance",
                FromState = "ACTIVE",
                ToState = "REVOKED",
                Detail = JsonSerializer.Serialize(new { monetisationId, reason }),
                IpAddress = ipAddress,
                CorrelationId = correlationId,
                EvidenceHash = ComputeSha256($"{monetisationId}|REVOKED|{reason}|{DateTime.UtcNow:O}"),
                IsImmutable = true,
                RetentionExpiresAt = DateTime.UtcNow.AddDays(2555),
                OccurredAt = DateTime.UtcNow
            };

            _db.AssetAuditLog.Add(auditLog);
            await _db.SaveChangesAsync();

            _logger.LogInformation("Monetisation {MonetisationId} revoked by {Actor}: {Reason}", monetisationId, actor, reason);
            return record;
        }

        public async Task<List<AssetMonetisationRecordEntity>> GetActiveMonetisationsByAssetAsync(string assetId)
        {
            return await _db.AssetMonetisationRecords
                .Where(m => m.AssetId == assetId && m.MonetisationState == "ACTIVE")
                .OrderByDescending(m => m.CreatedAt)
                .ToListAsync();
        }

        private static string ComputeSha256(string input)
        {
            using var sha = SHA256.Create();
            var bytes = sha.ComputeHash(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(bytes).ToLowerInvariant();
        }
    }
}

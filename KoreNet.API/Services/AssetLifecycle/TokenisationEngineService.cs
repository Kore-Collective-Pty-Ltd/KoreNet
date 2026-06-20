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
    public static class TokenisationTypes
    {
        public const string DEPOSIT = "DEPOSIT";
        public const string FIAT = "FIAT";
        public const string COMMODITY = "COMMODITY";
        public const string SECURITY = "SECURITY";
        public const string REAL_WORLD_ASSET = "REAL_WORLD_ASSET";
        public const string BASKET = "BASKET";

        public static readonly HashSet<string> All = new()
        {
            DEPOSIT, FIAT, COMMODITY, SECURITY, REAL_WORLD_ASSET, BASKET
        };
    }

    public class TokenisationRequest
    {
        public string AssetId { get; set; } = string.Empty;
        public string TokenisationType { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string LegalAuthority { get; set; } = string.Empty;
        public string CustodyProof { get; set; } = string.Empty;
        public string ReserveProof { get; set; } = string.Empty;
        public string IssuanceRules { get; set; } = string.Empty;
        public string RedemptionRules { get; set; } = string.Empty;
        public string Actor { get; set; } = string.Empty;
        public string ActorRole { get; set; } = string.Empty;
        public string IpAddress { get; set; } = string.Empty;
        public string CorrelationId { get; set; } = string.Empty;
    }

    public interface ITokenisationEngineService
    {
        Task<AssetTokenisationRecordEntity> TokeniseAsync(TokenisationRequest request);
        Task<AssetTokenisationRecordEntity> GetTokenisationRecordAsync(string tokenisationId);
        Task<List<AssetTokenisationRecordEntity>> GetTokenisationsByAssetAsync(string assetId);
    }

    public class TokenisationEngineService : ITokenisationEngineService
    {
        private readonly FabricDbContext _db;
        private readonly IAssetPermissionsService _permissions;
        private readonly ILogger<TokenisationEngineService> _logger;

        public TokenisationEngineService(FabricDbContext db, IAssetPermissionsService permissions, ILogger<TokenisationEngineService> logger)
        {
            _db = db;
            _permissions = permissions;
            _logger = logger;
        }

        public async Task<AssetTokenisationRecordEntity> TokeniseAsync(TokenisationRequest request)
        {
            var asset = await _db.Assets.FirstOrDefaultAsync(a => a.AssetId == request.AssetId);
            if (asset == null)
                throw new InvalidOperationException($"Asset {request.AssetId} not found");

            if (asset.LifecycleState != AssetLifecycleStates.ACTIVE && asset.LifecycleState != AssetLifecycleStates.ISSUANCE_READY)
                throw new InvalidOperationException($"Asset must be ACTIVE or ISSUANCE_READY for tokenisation, current state: {asset.LifecycleState}");

            if (!TokenisationTypes.All.Contains(request.TokenisationType))
                throw new InvalidOperationException($"Invalid tokenisation type: {request.TokenisationType}");

            ValidateTokenisationRequirements(request);

            var permCheck = await _permissions.CheckPermissionAsync(request.AssetId, "MINT", request.Actor, request.ActorRole);
            if (!permCheck.Allowed)
                throw new InvalidOperationException($"Permission denied: {permCheck.Reason}");

            var tokenisationId = $"KORE-TKN-{Guid.NewGuid():N}".Substring(0, 34);
            var evidencePayload = $"{tokenisationId}|{request.AssetId}|{request.TokenisationType}|{request.Amount}|{DateTime.UtcNow:O}";

            var record = new AssetTokenisationRecordEntity
            {
                TokenisationId = tokenisationId,
                AssetId = request.AssetId,
                TokenisationType = request.TokenisationType,
                Amount = request.Amount,
                TokenisationState = "COMPLETED",
                LegalAuthority = request.LegalAuthority,
                CustodyProof = request.CustodyProof,
                ReserveProof = request.ReserveProof,
                IssuanceRules = request.IssuanceRules,
                RedemptionRules = request.RedemptionRules,
                UnderlyingAssetRef = JsonSerializer.Serialize(new { assetId = request.AssetId, type = asset.AssetType }),
                TokenContractAddress = $"0x{Guid.NewGuid():N}",
                MintTransactionHash = ComputeSha256($"{tokenisationId}|MINT|{DateTime.UtcNow:O}"),
                Actor = request.Actor,
                EvidenceHash = ComputeSha256(evidencePayload),
                TokenisedAt = DateTime.UtcNow,
                CreatedAt = DateTime.UtcNow,
                UpdatedAt = DateTime.UtcNow
            };

            _db.AssetTokenisationRecords.Add(record);

            asset.TotalSupply += request.Amount;
            asset.CirculatingSupply += request.Amount;
            asset.UpdatedAt = DateTime.UtcNow;

            var auditLog = new AssetAuditLogEntity
            {
                AssetId = request.AssetId,
                Action = "TOKENISATION",
                Actor = request.Actor,
                ActorRole = request.ActorRole,
                FromState = asset.LifecycleState,
                ToState = asset.LifecycleState,
                Detail = JsonSerializer.Serialize(new { tokenisationId, request.TokenisationType, request.Amount }),
                IpAddress = request.IpAddress,
                CorrelationId = request.CorrelationId,
                EvidenceHash = record.EvidenceHash,
                IsImmutable = true,
                RetentionExpiresAt = DateTime.UtcNow.AddDays(2555),
                OccurredAt = DateTime.UtcNow
            };

            _db.AssetAuditLog.Add(auditLog);
            await _db.SaveChangesAsync();

            _logger.LogInformation("Tokenisation {TokenisationId} of {Amount} {Type} completed for asset {AssetId}", tokenisationId, request.Amount, request.TokenisationType, request.AssetId);
            return record;
        }

        public async Task<AssetTokenisationRecordEntity> GetTokenisationRecordAsync(string tokenisationId)
        {
            var record = await _db.AssetTokenisationRecords.FirstOrDefaultAsync(t => t.TokenisationId == tokenisationId);
            if (record == null)
                throw new InvalidOperationException($"Tokenisation record {tokenisationId} not found");
            return record;
        }

        public async Task<List<AssetTokenisationRecordEntity>> GetTokenisationsByAssetAsync(string assetId)
        {
            return await _db.AssetTokenisationRecords.Where(t => t.AssetId == assetId).OrderByDescending(t => t.TokenisedAt).ToListAsync();
        }

        private void ValidateTokenisationRequirements(TokenisationRequest request)
        {
            if (string.IsNullOrWhiteSpace(request.LegalAuthority))
                throw new InvalidOperationException("Legal authority is required for tokenisation");
            if (string.IsNullOrWhiteSpace(request.CustodyProof))
                throw new InvalidOperationException("Custody proof is required for tokenisation");
            if (string.IsNullOrWhiteSpace(request.IssuanceRules))
                throw new InvalidOperationException("Issuance rules are required for tokenisation");
            if (string.IsNullOrWhiteSpace(request.RedemptionRules))
                throw new InvalidOperationException("Redemption rules are required for tokenisation");
            if (request.Amount <= 0)
                throw new InvalidOperationException("Tokenisation amount must be positive");

            var requiresReserveProof = new HashSet<string>
            {
                TokenisationTypes.DEPOSIT, TokenisationTypes.FIAT,
                TokenisationTypes.COMMODITY, TokenisationTypes.REAL_WORLD_ASSET
            };

            if (requiresReserveProof.Contains(request.TokenisationType) && string.IsNullOrWhiteSpace(request.ReserveProof))
                throw new InvalidOperationException($"Reserve proof is required for {request.TokenisationType} tokenisation");
        }

        private static string ComputeSha256(string input)
        {
            using var sha = SHA256.Create();
            var bytes = sha.ComputeHash(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(bytes).ToLowerInvariant();
        }
    }
}

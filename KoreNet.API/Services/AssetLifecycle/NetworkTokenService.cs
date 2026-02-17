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
    public static class NetworkTokenTypes
    {
        public const string PAYMENT = "PAYMENT";
        public const string SETTLEMENT = "SETTLEMENT";
        public const string CLEARING = "CLEARING";
        public const string IDENTITY = "IDENTITY";
        public const string ACCESS = "ACCESS";
        public const string LIQUIDITY = "LIQUIDITY";

        public static readonly HashSet<string> All = new()
        {
            PAYMENT, SETTLEMENT, CLEARING, IDENTITY, ACCESS, LIQUIDITY
        };
    }

    public static class NetworkTokenStates
    {
        public const string INACTIVE = "INACTIVE";
        public const string ACTIVE = "ACTIVE";
        public const string SUSPENDED = "SUSPENDED";
        public const string DELETED = "DELETED";

        public static readonly HashSet<string> All = new()
        {
            INACTIVE, ACTIVE, SUSPENDED, DELETED
        };

        public static readonly HashSet<string> Terminal = new()
        {
            DELETED
        };
    }

    public static class TokenDomains
    {
        public const string ECOMMERCE = "ECOMMERCE";
        public const string POS = "POS";
        public const string IN_APP = "IN_APP";
        public const string RECURRING = "RECURRING";
        public const string P2P = "P2P";
        public const string CROSS_BORDER = "CROSS_BORDER";
        public const string INSTITUTIONAL = "INSTITUTIONAL";

        public static readonly HashSet<string> All = new()
        {
            ECOMMERCE, POS, IN_APP, RECURRING, P2P, CROSS_BORDER, INSTITUTIONAL
        };
    }

    public class ProvisionNetworkTokenRequest
    {
        public string AssetId { get; set; } = string.Empty;
        public string TokenType { get; set; } = string.Empty;
        public string TokenRequestorId { get; set; } = string.Empty;
        public string TokenRequestorName { get; set; } = string.Empty;
        public List<string> DomainRestrictions { get; set; } = new();
        public string Network { get; set; } = string.Empty;
        public int ExpiryDays { get; set; } = 365;
        public string Actor { get; set; } = string.Empty;
        public string ActorRole { get; set; } = string.Empty;
        public string IpAddress { get; set; } = string.Empty;
        public string CorrelationId { get; set; } = string.Empty;
    }

    public class SuspendNetworkTokenRequest
    {
        public string Reason { get; set; } = string.Empty;
    }

    public class UpdateDomainRestrictionsRequest
    {
        public List<string> DomainRestrictions { get; set; } = new();
    }

    public class CryptogramResult
    {
        public string NetworkTokenId { get; set; } = string.Empty;
        public string Cryptogram { get; set; } = string.Empty;
        public string CryptogramType { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public DateTime ExpiresAt { get; set; }
        public string EvidenceHash { get; set; } = string.Empty;
    }

    public interface INetworkTokenService
    {
        Task<AssetNetworkTokenEntity> ProvisionTokenAsync(ProvisionNetworkTokenRequest request);
        Task<AssetNetworkTokenEntity> ActivateTokenAsync(string networkTokenId, string actor, string actorRole, string ipAddress, string correlationId);
        Task<AssetNetworkTokenEntity> SuspendTokenAsync(string networkTokenId, string reason, string actor, string actorRole, string ipAddress, string correlationId);
        Task<AssetNetworkTokenEntity> ResumeTokenAsync(string networkTokenId, string actor, string actorRole, string ipAddress, string correlationId);
        Task<AssetNetworkTokenEntity> DeleteTokenAsync(string networkTokenId, string reason, string actor, string actorRole, string ipAddress, string correlationId);
        Task<AssetNetworkTokenEntity> UpdateDomainRestrictionsAsync(string networkTokenId, List<string> domains, string actor, string actorRole, string ipAddress, string correlationId);
        Task<CryptogramResult> GenerateCryptogramAsync(string networkTokenId, string transactionId, decimal amount, string currency);
        Task<AssetNetworkTokenEntity> GetTokenAsync(string networkTokenId);
        Task<List<AssetNetworkTokenEntity>> GetTokensByAssetAsync(string assetId);
    }

    public class NetworkTokenService : INetworkTokenService
    {
        private readonly FabricDbContext _db;
        private readonly IAssetPermissionsService _permissions;
        private readonly ILogger<NetworkTokenService> _logger;

        public NetworkTokenService(FabricDbContext db, IAssetPermissionsService permissions, ILogger<NetworkTokenService> logger)
        {
            _db = db;
            _permissions = permissions;
            _logger = logger;
        }

        public async Task<AssetNetworkTokenEntity> ProvisionTokenAsync(ProvisionNetworkTokenRequest request)
        {
            var asset = await _db.Assets.FirstOrDefaultAsync(a => a.AssetId == request.AssetId);
            if (asset == null)
                throw new InvalidOperationException($"Asset {request.AssetId} not found");

            if (asset.LifecycleState != AssetLifecycleStates.ACTIVE && asset.LifecycleState != AssetLifecycleStates.ISSUANCE_READY)
                throw new InvalidOperationException($"Asset must be ACTIVE or ISSUANCE_READY for NTS provisioning, current state: {asset.LifecycleState}");

            if (!NetworkTokenTypes.All.Contains(request.TokenType))
                throw new InvalidOperationException($"Invalid token type: {request.TokenType}. Valid types: {string.Join(", ", NetworkTokenTypes.All)}");

            foreach (var domain in request.DomainRestrictions)
            {
                if (!TokenDomains.All.Contains(domain))
                    throw new InvalidOperationException($"Invalid domain restriction: {domain}. Valid domains: {string.Join(", ", TokenDomains.All)}");
            }

            if (string.IsNullOrWhiteSpace(request.TokenRequestorId))
                throw new InvalidOperationException("Token requestor ID is required");
            if (string.IsNullOrWhiteSpace(request.Network))
                throw new InvalidOperationException("Network is required");

            var permCheck = await _permissions.CheckPermissionAsync(request.AssetId, "NTS_PROVISION", request.Actor, request.ActorRole);
            if (!permCheck.Allowed)
                throw new InvalidOperationException($"Permission denied: {permCheck.Reason}");

            var networkTokenId = $"KORE-NTS-{Guid.NewGuid():N}"[..34];
            var tokenRef = GenerateTokenReference();
            var tokenSuffix = tokenRef[^4..];
            var evidencePayload = $"{networkTokenId}|{request.AssetId}|{request.TokenType}|{request.Network}|{DateTime.UtcNow:O}";

            var cryptogramConfig = new
            {
                algorithm = "HMAC-SHA256",
                keyDerivation = "NIST-SP800-108",
                cryptogramLength = 32,
                transactionDataIncluded = true
            };

            var token = new AssetNetworkTokenEntity
            {
                NetworkTokenId = networkTokenId,
                AssetId = request.AssetId,
                TokenType = request.TokenType,
                TokenState = NetworkTokenStates.INACTIVE,
                TokenReference = tokenRef,
                TokenRequestorId = request.TokenRequestorId,
                TokenRequestorName = request.TokenRequestorName,
                DomainRestrictions = JsonSerializer.Serialize(request.DomainRestrictions.Count > 0 ? request.DomainRestrictions : new List<string> { TokenDomains.INSTITUTIONAL }),
                Network = request.Network,
                NetworkTokenSuffix = tokenSuffix,
                CryptogramConfig = JsonSerializer.Serialize(cryptogramConfig),
                ProvisionedBy = request.Actor,
                CorrelationId = request.CorrelationId,
                EvidenceHash = ComputeSha256(evidencePayload),
                ExpiresAt = DateTime.UtcNow.AddDays(request.ExpiryDays),
                ProvisionedAt = DateTime.UtcNow,
                CreatedAt = DateTime.UtcNow,
                UpdatedAt = DateTime.UtcNow
            };

            _db.AssetNetworkTokens.Add(token);

            var auditLog = new AssetAuditLogEntity
            {
                AssetId = request.AssetId,
                Action = "NTS_PROVISION",
                Actor = request.Actor,
                ActorRole = request.ActorRole,
                FromState = "",
                ToState = NetworkTokenStates.INACTIVE,
                Detail = JsonSerializer.Serialize(new { networkTokenId, request.TokenType, request.Network, request.TokenRequestorId }),
                IpAddress = request.IpAddress,
                CorrelationId = request.CorrelationId,
                EvidenceHash = token.EvidenceHash,
                IsImmutable = true,
                RetentionExpiresAt = DateTime.UtcNow.AddDays(2555),
                OccurredAt = DateTime.UtcNow
            };

            _db.AssetAuditLog.Add(auditLog);
            await _db.SaveChangesAsync();

            _logger.LogInformation("NTS token {NetworkTokenId} provisioned for asset {AssetId} on network {Network} by {Actor}",
                networkTokenId, request.AssetId, request.Network, request.Actor);
            return token;
        }

        public async Task<AssetNetworkTokenEntity> ActivateTokenAsync(string networkTokenId, string actor, string actorRole, string ipAddress, string correlationId)
        {
            var token = await GetTokenOrThrowAsync(networkTokenId);

            if (token.TokenState != NetworkTokenStates.INACTIVE)
                throw new InvalidOperationException($"Token must be INACTIVE to activate, current state: {token.TokenState}");

            if (token.ExpiresAt.HasValue && token.ExpiresAt.Value < DateTime.UtcNow)
                throw new InvalidOperationException("Cannot activate an expired token");

            token.TokenState = NetworkTokenStates.ACTIVE;
            token.UpdatedAt = DateTime.UtcNow;

            await LogAuditAsync(token.AssetId, "NTS_ACTIVATE", actor, actorRole, NetworkTokenStates.INACTIVE, NetworkTokenStates.ACTIVE,
                new { networkTokenId }, ipAddress, correlationId);

            await _db.SaveChangesAsync();

            _logger.LogInformation("NTS token {NetworkTokenId} activated by {Actor}", networkTokenId, actor);
            return token;
        }

        public async Task<AssetNetworkTokenEntity> SuspendTokenAsync(string networkTokenId, string reason, string actor, string actorRole, string ipAddress, string correlationId)
        {
            var token = await GetTokenOrThrowAsync(networkTokenId);

            if (token.TokenState != NetworkTokenStates.ACTIVE)
                throw new InvalidOperationException($"Token must be ACTIVE to suspend, current state: {token.TokenState}");

            if (string.IsNullOrWhiteSpace(reason))
                throw new InvalidOperationException("Suspension reason is required");

            var suspendPerm = await _permissions.CheckPermissionAsync(token.AssetId, "NTS_SUSPEND", actor, actorRole);
            if (!suspendPerm.Allowed)
                throw new InvalidOperationException($"Permission denied: {suspendPerm.Reason}");

            var previousState = token.TokenState;
            token.TokenState = NetworkTokenStates.SUSPENDED;
            token.SuspendedAt = DateTime.UtcNow;
            token.SuspensionReason = reason;
            token.UpdatedAt = DateTime.UtcNow;

            await LogAuditAsync(token.AssetId, "NTS_SUSPEND", actor, actorRole, previousState, NetworkTokenStates.SUSPENDED,
                new { networkTokenId, reason }, ipAddress, correlationId);

            await _db.SaveChangesAsync();

            _logger.LogInformation("NTS token {NetworkTokenId} suspended by {Actor}: {Reason}", networkTokenId, actor, reason);
            return token;
        }

        public async Task<AssetNetworkTokenEntity> ResumeTokenAsync(string networkTokenId, string actor, string actorRole, string ipAddress, string correlationId)
        {
            var token = await GetTokenOrThrowAsync(networkTokenId);

            if (token.TokenState != NetworkTokenStates.SUSPENDED)
                throw new InvalidOperationException($"Token must be SUSPENDED to resume, current state: {token.TokenState}");

            if (token.ExpiresAt.HasValue && token.ExpiresAt.Value < DateTime.UtcNow)
                throw new InvalidOperationException("Cannot resume an expired token");

            token.TokenState = NetworkTokenStates.ACTIVE;
            token.ResumedAt = DateTime.UtcNow;
            token.SuspensionReason = string.Empty;
            token.UpdatedAt = DateTime.UtcNow;

            await LogAuditAsync(token.AssetId, "NTS_RESUME", actor, actorRole, NetworkTokenStates.SUSPENDED, NetworkTokenStates.ACTIVE,
                new { networkTokenId }, ipAddress, correlationId);

            await _db.SaveChangesAsync();

            _logger.LogInformation("NTS token {NetworkTokenId} resumed by {Actor}", networkTokenId, actor);
            return token;
        }

        public async Task<AssetNetworkTokenEntity> DeleteTokenAsync(string networkTokenId, string reason, string actor, string actorRole, string ipAddress, string correlationId)
        {
            var token = await GetTokenOrThrowAsync(networkTokenId);

            if (token.TokenState == NetworkTokenStates.DELETED)
                throw new InvalidOperationException("Token is already deleted");

            if (string.IsNullOrWhiteSpace(reason))
                throw new InvalidOperationException("Deletion reason is required");

            var deletePerm = await _permissions.CheckPermissionAsync(token.AssetId, "NTS_DELETE", actor, actorRole);
            if (!deletePerm.Allowed)
                throw new InvalidOperationException($"Permission denied: {deletePerm.Reason}");

            var previousState = token.TokenState;
            token.TokenState = NetworkTokenStates.DELETED;
            token.DeletedAt = DateTime.UtcNow;
            token.DeletionReason = reason;
            token.UpdatedAt = DateTime.UtcNow;

            await LogAuditAsync(token.AssetId, "NTS_DELETE", actor, actorRole, previousState, NetworkTokenStates.DELETED,
                new { networkTokenId, reason }, ipAddress, correlationId);

            await _db.SaveChangesAsync();

            _logger.LogInformation("NTS token {NetworkTokenId} deleted by {Actor}: {Reason}", networkTokenId, actor, reason);
            return token;
        }

        public async Task<AssetNetworkTokenEntity> UpdateDomainRestrictionsAsync(string networkTokenId, List<string> domains, string actor, string actorRole, string ipAddress, string correlationId)
        {
            var token = await GetTokenOrThrowAsync(networkTokenId);

            if (token.TokenState == NetworkTokenStates.DELETED)
                throw new InvalidOperationException("Cannot update domain restrictions on a deleted token");

            foreach (var domain in domains)
            {
                if (!TokenDomains.All.Contains(domain))
                    throw new InvalidOperationException($"Invalid domain restriction: {domain}. Valid domains: {string.Join(", ", TokenDomains.All)}");
            }

            var previousDomains = token.DomainRestrictions;
            token.DomainRestrictions = JsonSerializer.Serialize(domains);
            token.UpdatedAt = DateTime.UtcNow;

            await LogAuditAsync(token.AssetId, "NTS_DOMAIN_UPDATE", actor, actorRole, token.TokenState, token.TokenState,
                new { networkTokenId, previousDomains, newDomains = domains }, ipAddress, correlationId);

            await _db.SaveChangesAsync();

            _logger.LogInformation("NTS token {NetworkTokenId} domain restrictions updated by {Actor}: {Domains}",
                networkTokenId, actor, string.Join(", ", domains));
            return token;
        }

        public async Task<CryptogramResult> GenerateCryptogramAsync(string networkTokenId, string transactionId, decimal amount, string currency)
        {
            var token = await GetTokenOrThrowAsync(networkTokenId);

            if (token.TokenState != NetworkTokenStates.ACTIVE)
                throw new InvalidOperationException($"Token must be ACTIVE to generate cryptogram, current state: {token.TokenState}");

            if (token.ExpiresAt.HasValue && token.ExpiresAt.Value < DateTime.UtcNow)
                throw new InvalidOperationException("Cannot generate cryptogram for an expired token");

            if (string.IsNullOrWhiteSpace(transactionId))
                throw new InvalidOperationException("Transaction ID is required for cryptogram generation");
            if (amount <= 0)
                throw new InvalidOperationException("Transaction amount must be positive");

            var now = DateTime.UtcNow;
            var cryptogramPayload = $"{networkTokenId}|{token.TokenReference}|{transactionId}|{amount}|{currency}|{now:O}";
            var cryptogram = ComputeHmacSha256(cryptogramPayload, token.EvidenceHash);
            var evidenceHash = ComputeSha256($"{cryptogram}|{transactionId}|{now:O}");

            token.LastCryptogramAt = now;
            token.CryptogramCount++;
            token.UpdatedAt = now;
            await _db.SaveChangesAsync();

            _logger.LogInformation("NTS cryptogram generated for token {NetworkTokenId}, transaction {TransactionId}, amount {Amount} {Currency}",
                networkTokenId, transactionId, amount, currency);

            return new CryptogramResult
            {
                NetworkTokenId = networkTokenId,
                Cryptogram = cryptogram,
                CryptogramType = "HMAC-SHA256",
                GeneratedAt = now,
                ExpiresAt = now.AddMinutes(5),
                EvidenceHash = evidenceHash
            };
        }

        public async Task<AssetNetworkTokenEntity> GetTokenAsync(string networkTokenId)
        {
            return await GetTokenOrThrowAsync(networkTokenId);
        }

        public async Task<List<AssetNetworkTokenEntity>> GetTokensByAssetAsync(string assetId)
        {
            return await _db.AssetNetworkTokens
                .Where(t => t.AssetId == assetId && t.TokenState != NetworkTokenStates.DELETED)
                .OrderByDescending(t => t.CreatedAt)
                .ToListAsync();
        }

        private async Task<AssetNetworkTokenEntity> GetTokenOrThrowAsync(string networkTokenId)
        {
            var token = await _db.AssetNetworkTokens.FirstOrDefaultAsync(t => t.NetworkTokenId == networkTokenId);
            if (token == null)
                throw new InvalidOperationException($"Network token {networkTokenId} not found");
            return token;
        }

        private async Task LogAuditAsync(string assetId, string action, string actor, string actorRole, string fromState, string toState, object detail, string ipAddress, string correlationId)
        {
            var evidencePayload = $"{assetId}|{action}|{actor}|{fromState}|{toState}|{DateTime.UtcNow:O}";
            var auditLog = new AssetAuditLogEntity
            {
                AssetId = assetId,
                Action = action,
                Actor = actor,
                ActorRole = actorRole,
                FromState = fromState,
                ToState = toState,
                Detail = JsonSerializer.Serialize(detail),
                IpAddress = ipAddress,
                CorrelationId = correlationId,
                EvidenceHash = ComputeSha256(evidencePayload),
                IsImmutable = true,
                RetentionExpiresAt = DateTime.UtcNow.AddDays(2555),
                OccurredAt = DateTime.UtcNow
            };
            _db.AssetAuditLog.Add(auditLog);
        }

        private static string GenerateTokenReference()
        {
            using var rng = RandomNumberGenerator.Create();
            var bytes = new byte[16];
            rng.GetBytes(bytes);
            return Convert.ToHexString(bytes).ToLowerInvariant();
        }

        private static string ComputeSha256(string input)
        {
            using var sha = SHA256.Create();
            var bytes = sha.ComputeHash(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(bytes).ToLowerInvariant();
        }

        private static string ComputeHmacSha256(string input, string key)
        {
            using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(key));
            var bytes = hmac.ComputeHash(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(bytes).ToLowerInvariant();
        }
    }
}

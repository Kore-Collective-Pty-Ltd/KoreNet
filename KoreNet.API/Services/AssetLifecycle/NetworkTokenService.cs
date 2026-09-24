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
        public const string SOVEREIGN = "SOVEREIGN";
        public const string CBDC = "CBDC";
        public const string RESERVE = "RESERVE";
        public const string DIPLOMATIC = "DIPLOMATIC";
        public const string TREASURY_BOND = "TREASURY_BOND";
        public const string COMMODITY_BACKED = "COMMODITY_BACKED";

        public static readonly HashSet<string> All = new()
        {
            PAYMENT, SETTLEMENT, CLEARING, IDENTITY, ACCESS, LIQUIDITY,
            SOVEREIGN, CBDC, RESERVE, DIPLOMATIC, TREASURY_BOND, COMMODITY_BACKED
        };

        public static readonly HashSet<string> SovereignOnly = new()
        {
            SOVEREIGN, CBDC, RESERVE, DIPLOMATIC, TREASURY_BOND, COMMODITY_BACKED
        };
    }

    public static class NetworkTokenStates
    {
        public const string INACTIVE = "INACTIVE";
        public const string ACTIVE = "ACTIVE";
        public const string SUSPENDED = "SUSPENDED";
        public const string DELETED = "DELETED";
        public const string EXPIRED = "EXPIRED";
        public const string MIGRATING = "MIGRATING";
        public const string EMERGENCY_FROZEN = "EMERGENCY_FROZEN";

        public static readonly HashSet<string> All = new()
        {
            INACTIVE, ACTIVE, SUSPENDED, DELETED, EXPIRED, MIGRATING, EMERGENCY_FROZEN
        };

        public static readonly HashSet<string> Terminal = new() { DELETED };
        public static readonly HashSet<string> Operational = new() { ACTIVE };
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
        public const string SOVEREIGN_SETTLEMENT = "SOVEREIGN_SETTLEMENT";
        public const string DIPLOMATIC_CHANNEL = "DIPLOMATIC_CHANNEL";
        public const string CBDC_RAIL = "CBDC_RAIL";
        public const string RESERVE_MANAGEMENT = "RESERVE_MANAGEMENT";
        public const string INTERBANK = "INTERBANK";

        public static readonly HashSet<string> All = new()
        {
            ECOMMERCE, POS, IN_APP, RECURRING, P2P, CROSS_BORDER, INSTITUTIONAL,
            SOVEREIGN_SETTLEMENT, DIPLOMATIC_CHANNEL, CBDC_RAIL, RESERVE_MANAGEMENT, INTERBANK
        };
    }

    public static class TokenTiers
    {
        public const string STANDARD = "STANDARD";
        public const string PREMIUM = "PREMIUM";
        public const string SOVEREIGN = "SOVEREIGN";
        public const string DIPLOMATIC = "DIPLOMATIC";
        public const string CELESTIAL = "CELESTIAL";

        public static readonly HashSet<string> All = new()
        {
            STANDARD, PREMIUM, SOVEREIGN, DIPLOMATIC, CELESTIAL
        };

        public static int GetCryptogramRateLimit(string tier) => tier switch
        {
            STANDARD => 1000,
            PREMIUM => 5000,
            SOVEREIGN => 25000,
            DIPLOMATIC => 50000,
            CELESTIAL => 100000,
            _ => 1000
        };

        public static int GetMaxExpiryDays(string tier) => tier switch
        {
            STANDARD => 365,
            PREMIUM => 730,
            SOVEREIGN => 1825,
            DIPLOMATIC => 3650,
            CELESTIAL => 7300,
            _ => 365
        };
    }

    public static class TokenNetworks
    {
        public const string VISA = "VISA";
        public const string MASTERCARD = "MASTERCARD";
        public const string SWIFT = "SWIFT";
        public const string RIPPLE = "RIPPLE";
        public const string ETHEREUM = "ETHEREUM";
        public const string STELLAR = "STELLAR";
        public const string KORECHAIN = "KORECHAIN";
        public const string FED_NOW = "FED_NOW";
        public const string SEPA = "SEPA";
        public const string RTGS = "RTGS";

        public static readonly HashSet<string> All = new()
        {
            VISA, MASTERCARD, SWIFT, RIPPLE, ETHEREUM, STELLAR, KORECHAIN, FED_NOW, SEPA, RTGS
        };
    }

    public static class TokenRiskTiers
    {
        public const string LOW = "LOW";
        public const string MEDIUM = "MEDIUM";
        public const string HIGH = "HIGH";
        public const string CRITICAL = "CRITICAL";

        public static string FromScore(decimal score) => score switch
        {
            <= 25 => LOW,
            <= 50 => MEDIUM,
            <= 75 => HIGH,
            _ => CRITICAL
        };
    }

    #region Request/Response DTOs

    public class ProvisionNetworkTokenRequest
    {
        public string AssetId { get; set; } = string.Empty;
        public string TokenType { get; set; } = string.Empty;
        public string TokenRequestorId { get; set; } = string.Empty;
        public string TokenRequestorName { get; set; } = string.Empty;
        public List<string> DomainRestrictions { get; set; } = new();
        public string Network { get; set; } = string.Empty;
        public string FailoverNetwork { get; set; } = string.Empty;
        public int ExpiryDays { get; set; } = 365;
        public string TokenTier { get; set; } = TokenTiers.STANDARD;
        public string SovereignEntityId { get; set; } = string.Empty;
        public string SovereignJurisdiction { get; set; } = string.Empty;
        public List<string> GeographicRestrictions { get; set; } = new();
        public bool MultiSigRequired { get; set; }
        public Dictionary<string, object> Metadata { get; set; } = new();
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
        public string Network { get; set; } = string.Empty;
        public string TokenTier { get; set; } = string.Empty;
        public int CryptogramSequence { get; set; }
    }

    public class BatchCryptogramRequest
    {
        public List<CryptogramTransactionItem> Transactions { get; set; } = new();
    }

    public class CryptogramTransactionItem
    {
        public string NetworkTokenId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
    }

    public class TokenRenewalRequest
    {
        public int AdditionalDays { get; set; } = 365;
    }

    public class TokenCloneRequest
    {
        public string TargetNetwork { get; set; } = string.Empty;
        public string TargetTier { get; set; } = string.Empty;
    }

    public class EmergencyFreezeRequest
    {
        public string Reason { get; set; } = string.Empty;
    }

    public class TokenMigrationRequest
    {
        public string TargetNetwork { get; set; } = string.Empty;
        public bool PreserveState { get; set; } = true;
    }

    public class TokenDelegationRequest
    {
        public string DelegateEntityId { get; set; } = string.Empty;
        public string DelegateEntityName { get; set; } = string.Empty;
        public List<string> AllowedOperations { get; set; } = new();
        public DateTime ExpiresAt { get; set; }
    }

    public class TokenSearchRequest
    {
        public string AssetId { get; set; } = string.Empty;
        public string TokenType { get; set; } = string.Empty;
        public string TokenState { get; set; } = string.Empty;
        public string TokenTier { get; set; } = string.Empty;
        public string Network { get; set; } = string.Empty;
        public string SovereignJurisdiction { get; set; } = string.Empty;
        public int Page { get; set; } = 1;
        public int PageSize { get; set; } = 50;
    }

    public class TokenStatisticsResult
    {
        public int TotalTokens { get; set; }
        public int ActiveTokens { get; set; }
        public int SuspendedTokens { get; set; }
        public int DeletedTokens { get; set; }
        public int ExpiredTokens { get; set; }
        public int EmergencyFrozenTokens { get; set; }
        public long TotalCryptogramsGenerated { get; set; }
        public Dictionary<string, int> ByTokenType { get; set; } = new();
        public Dictionary<string, int> ByNetwork { get; set; } = new();
        public Dictionary<string, int> ByTier { get; set; } = new();
        public Dictionary<string, int> ByState { get; set; } = new();
        public decimal AverageHealthScore { get; set; }
        public decimal AverageRiskScore { get; set; }
    }

    public class TokenComplianceReport
    {
        public string ReportId { get; set; } = string.Empty;
        public string AssetId { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public int TokensAudited { get; set; }
        public int ComplianceGatesPassed { get; set; }
        public int ComplianceGatesFailed { get; set; }
        public List<TokenComplianceItem> Items { get; set; } = new();
        public string EvidenceHash { get; set; } = string.Empty;
    }

    public class TokenComplianceItem
    {
        public string NetworkTokenId { get; set; } = string.Empty;
        public string TokenState { get; set; } = string.Empty;
        public string TokenTier { get; set; } = string.Empty;
        public bool IsCompliant { get; set; }
        public List<string> Violations { get; set; } = new();
    }

    public class CryptogramVerificationRequest
    {
        public string Cryptogram { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
    }

    public class CryptogramVerificationResult
    {
        public bool IsValid { get; set; }
        public string NetworkTokenId { get; set; } = string.Empty;
        public string VerificationStatus { get; set; } = string.Empty;
        public string EvidenceHash { get; set; } = string.Empty;
    }

    public class UpdateGeographicRestrictionsRequest
    {
        public List<string> GeographicRestrictions { get; set; } = new();
    }

    public class UpdateMetadataRequest
    {
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class BatchProvisionRequest
    {
        public List<ProvisionNetworkTokenRequest> Tokens { get; set; } = new();
    }

    public class BatchSuspendRequest
    {
        public List<string> TokenIds { get; set; } = new();
        public string Reason { get; set; } = string.Empty;
    }

    public class BatchOperationResult
    {
        public int Succeeded { get; set; }
        public int Failed { get; set; }
        public List<BatchOperationItem> Results { get; set; } = new();
    }

    public class BatchOperationItem
    {
        public string NetworkTokenId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string Error { get; set; } = string.Empty;
    }

    public class SovereignBridgeRequest
    {
        public string TargetSovereignEntityId { get; set; } = string.Empty;
        public string TargetJurisdiction { get; set; } = string.Empty;
    }

    public class RevokeDelegationRequest
    {
        public string DelegateEntityId { get; set; } = string.Empty;
    }

    #endregion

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
        Task<AssetNetworkTokenEntity> RenewTokenAsync(string networkTokenId, int additionalDays, string actor, string actorRole, string ipAddress, string correlationId);
        Task<AssetNetworkTokenEntity> CloneTokenAsync(string networkTokenId, string targetNetwork, string targetTier, string actor, string actorRole, string ipAddress, string correlationId);
        Task<List<CryptogramResult>> GenerateBatchCryptogramsAsync(List<CryptogramTransactionItem> transactions);
        Task<int> EmergencyFreezeByAssetAsync(string assetId, string reason, string actor, string actorRole, string ipAddress, string correlationId);
        Task<int> EmergencyUnfreezeByAssetAsync(string assetId, string actor, string actorRole, string ipAddress, string correlationId);
        Task<AssetNetworkTokenEntity> MigrateTokenAsync(string networkTokenId, string targetNetwork, bool preserveState, string actor, string actorRole, string ipAddress, string correlationId);
        Task<AssetNetworkTokenEntity> DelegateTokenAsync(string networkTokenId, TokenDelegationRequest delegation, string actor, string actorRole, string ipAddress, string correlationId);
        Task<AssetNetworkTokenEntity> RevokeDelegationAsync(string networkTokenId, string delegateEntityId, string actor, string actorRole, string ipAddress, string correlationId);
        Task<CryptogramVerificationResult> VerifyCryptogramAsync(string networkTokenId, CryptogramVerificationRequest request);
        Task<(List<AssetNetworkTokenEntity> Items, int TotalCount)> SearchTokensAsync(TokenSearchRequest request);
        Task<TokenStatisticsResult> GetTokenStatisticsAsync(string assetId);
        Task<TokenComplianceReport> GenerateComplianceReportAsync(string assetId, string actor, string actorRole);
        Task<List<AssetAuditLogEntity>> ExportTokenAuditTrailAsync(string networkTokenId, DateTime? from, DateTime? to);
        Task<AssetNetworkTokenEntity> EvaluateTokenRiskAsync(string networkTokenId, string actor, string actorRole, string ipAddress, string correlationId);
        Task<AssetNetworkTokenEntity> EvaluateTokenHealthAsync(string networkTokenId);
        Task<AssetNetworkTokenEntity> UpdateGeographicRestrictionsAsync(string networkTokenId, List<string> restrictions, string actor, string actorRole, string ipAddress, string correlationId);
        Task<AssetNetworkTokenEntity> UpdateMetadataAsync(string networkTokenId, Dictionary<string, object> metadata, string actor, string actorRole, string ipAddress, string correlationId);
        Task<BatchOperationResult> BatchProvisionAsync(List<ProvisionNetworkTokenRequest> requests);
        Task<BatchOperationResult> BatchSuspendAsync(List<string> tokenIds, string reason, string actor, string actorRole, string ipAddress, string correlationId);
        Task<List<AssetNetworkTokenEntity>> GetTokenLineageAsync(string networkTokenId);
        Task<List<object>> GetLifecycleEventsAsync(string networkTokenId);
        Task<AssetNetworkTokenEntity> BridgeTokenAsync(string networkTokenId, string targetSovereignEntityId, string targetJurisdiction, string actor, string actorRole, string ipAddress, string correlationId);
        Task<List<AssetNetworkTokenEntity>> GetExpiringTokensAsync(string assetId, int withinDays);
        Task<int> AutoSuspendExpiredTokensAsync(string assetId, string actor, string actorRole, string ipAddress, string correlationId);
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

            if (NetworkTokenTypes.SovereignOnly.Contains(request.TokenType) && string.IsNullOrWhiteSpace(request.SovereignEntityId))
                throw new InvalidOperationException($"Sovereign token type {request.TokenType} requires a sovereign entity ID");

            if (!string.IsNullOrWhiteSpace(request.TokenTier) && !TokenTiers.All.Contains(request.TokenTier))
                throw new InvalidOperationException($"Invalid token tier: {request.TokenTier}. Valid tiers: {string.Join(", ", TokenTiers.All)}");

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

            var tier = string.IsNullOrWhiteSpace(request.TokenTier) ? TokenTiers.STANDARD : request.TokenTier;
            var maxExpiry = TokenTiers.GetMaxExpiryDays(tier);
            var expiryDays = Math.Min(request.ExpiryDays, maxExpiry);
            var rateLimit = TokenTiers.GetCryptogramRateLimit(tier);

            var networkTokenId = $"KORE-NTS-{Guid.NewGuid():N}"[..34];
            var tokenRef = GenerateTokenReference();
            var tokenSuffix = tokenRef[^4..];
            var evidencePayload = $"{networkTokenId}|{request.AssetId}|{request.TokenType}|{request.Network}|{tier}|{DateTime.UtcNow:O}";

            var cryptogramConfig = new
            {
                algorithm = "HMAC-SHA256",
                // Single HMAC-SHA256 over the transaction payload keyed by the token EvidenceHash.
                // No NIST SP800-108 counter-mode KDF is applied, and the key is stored non-secret
                // material rather than card-network key material.
                keyDerivation = "NONE",
                keySource = "TOKEN_EVIDENCE_HASH",
                networkCertificationRef = Environment.GetEnvironmentVariable("NTS_NETWORK_CERTIFICATION_REF"),
                cryptogramLength = 32,
                transactionDataIncluded = true,
                tier,
                rateLimit,
                rateWindowMinutes = 60
            };

            var initialEvent = new
            {
                eventType = "PROVISIONED",
                timestamp = DateTime.UtcNow,
                actor = request.Actor,
                actorRole = request.ActorRole,
                fromState = "",
                toState = NetworkTokenStates.INACTIVE,
                detail = $"{request.TokenType} on {request.Network} tier {tier}"
            };

            // Gate names state exactly what is measured. Supplying a sovereign entity id or a
            // jurisdiction string is evidence that a value was provided, not that KYC was performed
            // or that the jurisdiction was cleared by any screening provider.
            var complianceGates = new
            {
                sovereignEntityProvided = !string.IsNullOrWhiteSpace(request.SovereignEntityId),
                jurisdictionProvided = !string.IsNullOrWhiteSpace(request.SovereignJurisdiction),
                kycVerified = false,
                riskAssessed = false,
                amlScreened = false,
                sanctionsChecked = false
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
                FailoverNetwork = request.FailoverNetwork,
                NetworkTokenSuffix = tokenSuffix,
                CryptogramConfig = JsonSerializer.Serialize(cryptogramConfig),
                ProvisionedBy = request.Actor,
                CorrelationId = request.CorrelationId,
                EvidenceHash = ComputeSha256(evidencePayload),
                ExpiresAt = DateTime.UtcNow.AddDays(expiryDays),
                ProvisionedAt = DateTime.UtcNow,
                CreatedAt = DateTime.UtcNow,
                UpdatedAt = DateTime.UtcNow,
                TokenTier = tier,
                SovereignEntityId = request.SovereignEntityId,
                SovereignJurisdiction = request.SovereignJurisdiction,
                GeographicRestrictions = JsonSerializer.Serialize(request.GeographicRestrictions),
                MultiSigRequired = request.MultiSigRequired,
                MultiSigConfig = request.MultiSigRequired ? JsonSerializer.Serialize(new { requiredApprovals = 2, approverRoles = new[] { "Compliance", "Security" } }) : "{}",
                Metadata = JsonSerializer.Serialize(request.Metadata),
                LifecycleEvents = JsonSerializer.Serialize(new[] { initialEvent }),
                ComplianceGates = JsonSerializer.Serialize(complianceGates),
                CryptogramRateLimit = rateLimit,
                CryptogramRateWindowMinutes = 60,
                HealthScore = 100,
                RiskScore = 0,
                RiskTier = TokenRiskTiers.LOW,
                LickSignature = ComputeHmacSha256($"LICK|{networkTokenId}|{DateTime.UtcNow:O}", evidencePayload)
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
                Detail = JsonSerializer.Serialize(new { networkTokenId, request.TokenType, request.Network, request.TokenRequestorId, tier, request.SovereignEntityId }),
                IpAddress = request.IpAddress,
                CorrelationId = request.CorrelationId,
                EvidenceHash = token.EvidenceHash,
                IsImmutable = true,
                RetentionExpiresAt = DateTime.UtcNow.AddDays(2555),
                OccurredAt = DateTime.UtcNow
            };

            _db.AssetAuditLog.Add(auditLog);
            await _db.SaveChangesAsync();

            _logger.LogInformation("NTS token {NetworkTokenId} provisioned for asset {AssetId} on network {Network} tier {Tier} by {Actor}",
                networkTokenId, request.AssetId, request.Network, tier, request.Actor);
            return token;
        }

        public async Task<AssetNetworkTokenEntity> ActivateTokenAsync(string networkTokenId, string actor, string actorRole, string ipAddress, string correlationId)
        {
            var token = await GetTokenOrThrowAsync(networkTokenId);

            if (token.TokenState != NetworkTokenStates.INACTIVE)
                throw new InvalidOperationException($"Token must be INACTIVE to activate, current state: {token.TokenState}");

            if (token.ExpiresAt.HasValue && token.ExpiresAt.Value < DateTime.UtcNow)
                throw new InvalidOperationException("Cannot activate an expired token");

            if (token.EmergencyFrozen)
                throw new InvalidOperationException("Cannot activate an emergency-frozen token");

            token.TokenState = NetworkTokenStates.ACTIVE;
            token.UpdatedAt = DateTime.UtcNow;
            AppendLifecycleEvent(token, "ACTIVATED", actor, actorRole, NetworkTokenStates.INACTIVE, NetworkTokenStates.ACTIVE);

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
            AppendLifecycleEvent(token, "SUSPENDED", actor, actorRole, previousState, NetworkTokenStates.SUSPENDED, reason);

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

            if (token.EmergencyFrozen)
                throw new InvalidOperationException("Cannot resume an emergency-frozen token");

            token.TokenState = NetworkTokenStates.ACTIVE;
            token.ResumedAt = DateTime.UtcNow;
            token.SuspensionReason = string.Empty;
            token.UpdatedAt = DateTime.UtcNow;
            AppendLifecycleEvent(token, "RESUMED", actor, actorRole, NetworkTokenStates.SUSPENDED, NetworkTokenStates.ACTIVE);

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
            AppendLifecycleEvent(token, "DELETED", actor, actorRole, previousState, NetworkTokenStates.DELETED, reason);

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
            token.Version++;
            AppendLifecycleEvent(token, "DOMAINS_UPDATED", actor, actorRole, token.TokenState, token.TokenState);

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

            if (token.EmergencyFrozen)
                throw new InvalidOperationException("Cannot generate cryptogram for an emergency-frozen token");

            if (string.IsNullOrWhiteSpace(transactionId))
                throw new InvalidOperationException("Transaction ID is required for cryptogram generation");
            if (amount <= 0)
                throw new InvalidOperationException("Transaction amount must be positive");

            if (token.CryptogramCount >= token.CryptogramRateLimit &&
                token.LastCryptogramAt.HasValue &&
                token.LastCryptogramAt.Value > DateTime.UtcNow.AddMinutes(-token.CryptogramRateWindowMinutes))
                throw new InvalidOperationException($"Cryptogram rate limit exceeded ({token.CryptogramRateLimit} per {token.CryptogramRateWindowMinutes} minutes)");

            var now = DateTime.UtcNow;
            var cryptogramPayload = $"{networkTokenId}|{token.TokenReference}|{transactionId}|{amount}|{currency}|{token.Network}|{token.TokenTier}|{now:O}";
            var cryptogram = ComputeHmacSha256(cryptogramPayload, token.EvidenceHash);
            var evidenceHash = ComputeSha256($"{cryptogram}|{transactionId}|{now:O}");

            token.LastCryptogramAt = now;
            token.CryptogramCount++;
            token.UpdatedAt = now;
            UpdateAnalytics(token, "cryptogram_generated", amount, currency);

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
                EvidenceHash = evidenceHash,
                Network = token.Network,
                TokenTier = token.TokenTier,
                CryptogramSequence = token.CryptogramCount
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

        public async Task<AssetNetworkTokenEntity> RenewTokenAsync(string networkTokenId, int additionalDays, string actor, string actorRole, string ipAddress, string correlationId)
        {
            var token = await GetTokenOrThrowAsync(networkTokenId);

            if (token.TokenState == NetworkTokenStates.DELETED)
                throw new InvalidOperationException("Cannot renew a deleted token");

            var maxExpiry = TokenTiers.GetMaxExpiryDays(token.TokenTier);
            additionalDays = Math.Min(additionalDays, maxExpiry);

            var baseDate = token.ExpiresAt ?? DateTime.UtcNow;
            if (baseDate < DateTime.UtcNow) baseDate = DateTime.UtcNow;

            token.ExpiresAt = baseDate.AddDays(additionalDays);
            token.RenewedAt = DateTime.UtcNow;
            token.RenewalCount++;
            token.UpdatedAt = DateTime.UtcNow;
            token.Version++;

            if (token.TokenState == NetworkTokenStates.EXPIRED)
                token.TokenState = NetworkTokenStates.INACTIVE;

            AppendLifecycleEvent(token, "RENEWED", actor, actorRole, token.TokenState, token.TokenState, $"Extended by {additionalDays} days");

            await LogAuditAsync(token.AssetId, "NTS_RENEW", actor, actorRole, token.TokenState, token.TokenState,
                new { networkTokenId, additionalDays, newExpiresAt = token.ExpiresAt, renewalCount = token.RenewalCount }, ipAddress, correlationId);

            await _db.SaveChangesAsync();

            _logger.LogInformation("NTS token {NetworkTokenId} renewed by {Actor}, new expiry {ExpiresAt}", networkTokenId, actor, token.ExpiresAt);
            return token;
        }

        public async Task<AssetNetworkTokenEntity> CloneTokenAsync(string networkTokenId, string targetNetwork, string targetTier, string actor, string actorRole, string ipAddress, string correlationId)
        {
            var source = await GetTokenOrThrowAsync(networkTokenId);

            if (!TokenNetworks.All.Contains(targetNetwork))
                throw new InvalidOperationException($"Invalid target network: {targetNetwork}");

            var permCheck = await _permissions.CheckPermissionAsync(source.AssetId, "NTS_PROVISION", actor, actorRole);
            if (!permCheck.Allowed)
                throw new InvalidOperationException($"Permission denied: {permCheck.Reason}");

            var cloneRequest = new ProvisionNetworkTokenRequest
            {
                AssetId = source.AssetId,
                TokenType = source.TokenType,
                TokenRequestorId = source.TokenRequestorId,
                TokenRequestorName = source.TokenRequestorName,
                DomainRestrictions = JsonSerializer.Deserialize<List<string>>(source.DomainRestrictions) ?? new(),
                Network = targetNetwork,
                TokenTier = string.IsNullOrWhiteSpace(targetTier) ? source.TokenTier : targetTier,
                SovereignEntityId = source.SovereignEntityId,
                SovereignJurisdiction = source.SovereignJurisdiction,
                GeographicRestrictions = JsonSerializer.Deserialize<List<string>>(source.GeographicRestrictions) ?? new(),
                MultiSigRequired = source.MultiSigRequired,
                Actor = actor,
                ActorRole = actorRole,
                IpAddress = ipAddress,
                CorrelationId = correlationId
            };

            var clone = await ProvisionTokenAsync(cloneRequest);
            clone.ParentTokenId = networkTokenId;
            await _db.SaveChangesAsync();

            _logger.LogInformation("NTS token {NetworkTokenId} cloned to {CloneId} on network {Network}", networkTokenId, clone.NetworkTokenId, targetNetwork);
            return clone;
        }

        public async Task<List<CryptogramResult>> GenerateBatchCryptogramsAsync(List<CryptogramTransactionItem> transactions)
        {
            var results = new List<CryptogramResult>();
            foreach (var tx in transactions)
            {
                try
                {
                    var result = await GenerateCryptogramAsync(tx.NetworkTokenId, tx.TransactionId, tx.Amount, tx.Currency);
                    results.Add(result);
                }
                catch (Exception ex)
                {
                    results.Add(new CryptogramResult
                    {
                        NetworkTokenId = tx.NetworkTokenId,
                        CryptogramType = "ERROR",
                        EvidenceHash = ex.Message
                    });
                }
            }
            return results;
        }

        public async Task<int> EmergencyFreezeByAssetAsync(string assetId, string reason, string actor, string actorRole, string ipAddress, string correlationId)
        {
            var permCheck = await _permissions.CheckPermissionAsync(assetId, "NTS_SUSPEND", actor, actorRole);
            if (!permCheck.Allowed)
                throw new InvalidOperationException($"Permission denied: {permCheck.Reason}");

            var tokens = await _db.AssetNetworkTokens
                .Where(t => t.AssetId == assetId && !t.EmergencyFrozen && t.TokenState != NetworkTokenStates.DELETED)
                .ToListAsync();

            foreach (var token in tokens)
            {
                token.EmergencyFrozen = true;
                token.EmergencyFrozenAt = DateTime.UtcNow;
                token.EmergencyFrozenReason = reason;
                token.UpdatedAt = DateTime.UtcNow;
                AppendLifecycleEvent(token, "EMERGENCY_FROZEN", actor, actorRole, token.TokenState, token.TokenState, reason);
            }

            await LogAuditAsync(assetId, "NTS_EMERGENCY_FREEZE", actor, actorRole, "", "", new { tokenCount = tokens.Count, reason }, ipAddress, correlationId);
            await _db.SaveChangesAsync();

            _logger.LogWarning("EMERGENCY FREEZE: {Count} NTS tokens frozen for asset {AssetId} by {Actor}: {Reason}", tokens.Count, assetId, actor, reason);
            return tokens.Count;
        }

        public async Task<int> EmergencyUnfreezeByAssetAsync(string assetId, string actor, string actorRole, string ipAddress, string correlationId)
        {
            var permCheck = await _permissions.CheckPermissionAsync(assetId, "NTS_SUSPEND", actor, actorRole);
            if (!permCheck.Allowed)
                throw new InvalidOperationException($"Permission denied: {permCheck.Reason}");

            var tokens = await _db.AssetNetworkTokens
                .Where(t => t.AssetId == assetId && t.EmergencyFrozen)
                .ToListAsync();

            foreach (var token in tokens)
            {
                token.EmergencyFrozen = false;
                token.EmergencyFrozenReason = string.Empty;
                token.UpdatedAt = DateTime.UtcNow;
                AppendLifecycleEvent(token, "EMERGENCY_UNFROZEN", actor, actorRole, token.TokenState, token.TokenState);
            }

            await LogAuditAsync(assetId, "NTS_EMERGENCY_UNFREEZE", actor, actorRole, "", "", new { tokenCount = tokens.Count }, ipAddress, correlationId);
            await _db.SaveChangesAsync();

            _logger.LogWarning("EMERGENCY UNFREEZE: {Count} NTS tokens unfrozen for asset {AssetId} by {Actor}", tokens.Count, assetId, actor);
            return tokens.Count;
        }

        public async Task<AssetNetworkTokenEntity> MigrateTokenAsync(string networkTokenId, string targetNetwork, bool preserveState, string actor, string actorRole, string ipAddress, string correlationId)
        {
            var token = await GetTokenOrThrowAsync(networkTokenId);

            if (token.TokenState == NetworkTokenStates.DELETED)
                throw new InvalidOperationException("Cannot migrate a deleted token");

            if (!TokenNetworks.All.Contains(targetNetwork))
                throw new InvalidOperationException($"Invalid target network: {targetNetwork}");

            if (token.Network == targetNetwork)
                throw new InvalidOperationException("Token is already on the target network");

            var previousNetwork = token.Network;
            var previousState = token.TokenState;

            var migrationEntry = new
            {
                fromNetwork = previousNetwork,
                toNetwork = targetNetwork,
                migratedAt = DateTime.UtcNow,
                actor,
                preserveState,
                previousState
            };

            var history = JsonSerializer.Deserialize<List<object>>(token.MigrationHistory) ?? new();
            history.Add(migrationEntry);

            token.Network = targetNetwork;
            token.MigrationHistory = JsonSerializer.Serialize(history);
            token.TokenState = preserveState ? token.TokenState : NetworkTokenStates.INACTIVE;
            token.UpdatedAt = DateTime.UtcNow;
            token.Version++;
            AppendLifecycleEvent(token, "MIGRATED", actor, actorRole, previousState, token.TokenState, $"From {previousNetwork} to {targetNetwork}");

            await LogAuditAsync(token.AssetId, "NTS_MIGRATE", actor, actorRole, previousState, token.TokenState,
                new { networkTokenId, previousNetwork, targetNetwork, preserveState }, ipAddress, correlationId);

            await _db.SaveChangesAsync();

            _logger.LogInformation("NTS token {NetworkTokenId} migrated from {PreviousNetwork} to {TargetNetwork} by {Actor}",
                networkTokenId, previousNetwork, targetNetwork, actor);
            return token;
        }

        public async Task<AssetNetworkTokenEntity> DelegateTokenAsync(string networkTokenId, TokenDelegationRequest delegation, string actor, string actorRole, string ipAddress, string correlationId)
        {
            var token = await GetTokenOrThrowAsync(networkTokenId);

            if (token.TokenState == NetworkTokenStates.DELETED)
                throw new InvalidOperationException("Cannot delegate a deleted token");

            var config = JsonSerializer.Deserialize<Dictionary<string, object>>(token.DelegationConfig) ?? new();
            var delegateKey = $"delegate_{delegation.DelegateEntityId}";
            config[delegateKey] = new
            {
                entityId = delegation.DelegateEntityId,
                entityName = delegation.DelegateEntityName,
                allowedOperations = delegation.AllowedOperations,
                expiresAt = delegation.ExpiresAt,
                grantedAt = DateTime.UtcNow,
                grantedBy = actor
            };

            token.DelegationConfig = JsonSerializer.Serialize(config);
            token.UpdatedAt = DateTime.UtcNow;
            token.Version++;
            AppendLifecycleEvent(token, "DELEGATED", actor, actorRole, token.TokenState, token.TokenState, $"To {delegation.DelegateEntityId}");

            await LogAuditAsync(token.AssetId, "NTS_DELEGATE", actor, actorRole, token.TokenState, token.TokenState,
                new { networkTokenId, delegation.DelegateEntityId, delegation.AllowedOperations }, ipAddress, correlationId);

            await _db.SaveChangesAsync();

            _logger.LogInformation("NTS token {NetworkTokenId} delegated to {DelegateEntity} by {Actor}", networkTokenId, delegation.DelegateEntityId, actor);
            return token;
        }

        public async Task<AssetNetworkTokenEntity> RevokeDelegationAsync(string networkTokenId, string delegateEntityId, string actor, string actorRole, string ipAddress, string correlationId)
        {
            var token = await GetTokenOrThrowAsync(networkTokenId);

            var config = JsonSerializer.Deserialize<Dictionary<string, object>>(token.DelegationConfig) ?? new();
            var delegateKey = $"delegate_{delegateEntityId}";
            config.Remove(delegateKey);

            token.DelegationConfig = JsonSerializer.Serialize(config);
            token.UpdatedAt = DateTime.UtcNow;
            token.Version++;
            AppendLifecycleEvent(token, "DELEGATION_REVOKED", actor, actorRole, token.TokenState, token.TokenState, $"Revoked from {delegateEntityId}");

            await LogAuditAsync(token.AssetId, "NTS_REVOKE_DELEGATION", actor, actorRole, token.TokenState, token.TokenState,
                new { networkTokenId, delegateEntityId }, ipAddress, correlationId);

            await _db.SaveChangesAsync();

            _logger.LogInformation("NTS token {NetworkTokenId} delegation revoked from {DelegateEntity} by {Actor}", networkTokenId, delegateEntityId, actor);
            return token;
        }

        public async Task<CryptogramVerificationResult> VerifyCryptogramAsync(string networkTokenId, CryptogramVerificationRequest request)
        {
            var token = await GetTokenOrThrowAsync(networkTokenId);

            var cryptogramPayload = $"{networkTokenId}|{token.TokenReference}|{request.TransactionId}|{request.Amount}|{request.Currency}|{token.Network}|{token.TokenTier}|{request.GeneratedAt:O}";
            var expectedCryptogram = ComputeHmacSha256(cryptogramPayload, token.EvidenceHash);

            var isValid = string.Equals(expectedCryptogram, request.Cryptogram, StringComparison.OrdinalIgnoreCase);
            var isExpired = request.GeneratedAt.AddMinutes(5) < DateTime.UtcNow;

            return new CryptogramVerificationResult
            {
                IsValid = isValid && !isExpired,
                NetworkTokenId = networkTokenId,
                VerificationStatus = isExpired ? "EXPIRED" : (isValid ? "VALID" : "INVALID"),
                EvidenceHash = ComputeSha256($"VERIFY|{networkTokenId}|{request.TransactionId}|{isValid}|{DateTime.UtcNow:O}")
            };
        }

        public async Task<(List<AssetNetworkTokenEntity> Items, int TotalCount)> SearchTokensAsync(TokenSearchRequest request)
        {
            var query = _db.AssetNetworkTokens.AsQueryable();

            if (!string.IsNullOrWhiteSpace(request.AssetId))
                query = query.Where(t => t.AssetId == request.AssetId);
            if (!string.IsNullOrWhiteSpace(request.TokenType))
                query = query.Where(t => t.TokenType == request.TokenType);
            if (!string.IsNullOrWhiteSpace(request.TokenState))
                query = query.Where(t => t.TokenState == request.TokenState);
            if (!string.IsNullOrWhiteSpace(request.TokenTier))
                query = query.Where(t => t.TokenTier == request.TokenTier);
            if (!string.IsNullOrWhiteSpace(request.Network))
                query = query.Where(t => t.Network == request.Network);
            if (!string.IsNullOrWhiteSpace(request.SovereignJurisdiction))
                query = query.Where(t => t.SovereignJurisdiction == request.SovereignJurisdiction);

            var totalCount = await query.CountAsync();
            var items = await query
                .OrderByDescending(t => t.CreatedAt)
                .Skip((request.Page - 1) * request.PageSize)
                .Take(request.PageSize)
                .ToListAsync();

            return (items, totalCount);
        }

        public async Task<TokenStatisticsResult> GetTokenStatisticsAsync(string assetId)
        {
            var tokens = await _db.AssetNetworkTokens
                .Where(t => t.AssetId == assetId)
                .ToListAsync();

            return new TokenStatisticsResult
            {
                TotalTokens = tokens.Count,
                ActiveTokens = tokens.Count(t => t.TokenState == NetworkTokenStates.ACTIVE),
                SuspendedTokens = tokens.Count(t => t.TokenState == NetworkTokenStates.SUSPENDED),
                DeletedTokens = tokens.Count(t => t.TokenState == NetworkTokenStates.DELETED),
                ExpiredTokens = tokens.Count(t => t.TokenState == NetworkTokenStates.EXPIRED),
                EmergencyFrozenTokens = tokens.Count(t => t.EmergencyFrozen),
                TotalCryptogramsGenerated = tokens.Sum(t => (long)t.CryptogramCount),
                ByTokenType = tokens.GroupBy(t => t.TokenType).ToDictionary(g => g.Key, g => g.Count()),
                ByNetwork = tokens.GroupBy(t => t.Network).ToDictionary(g => g.Key, g => g.Count()),
                ByTier = tokens.GroupBy(t => t.TokenTier).ToDictionary(g => g.Key, g => g.Count()),
                ByState = tokens.GroupBy(t => t.TokenState).ToDictionary(g => g.Key, g => g.Count()),
                AverageHealthScore = tokens.Count > 0 ? tokens.Average(t => t.HealthScore) : 0,
                AverageRiskScore = tokens.Count > 0 ? tokens.Average(t => t.RiskScore) : 0
            };
        }

        public async Task<TokenComplianceReport> GenerateComplianceReportAsync(string assetId, string actor, string actorRole)
        {
            var tokens = await _db.AssetNetworkTokens
                .Where(t => t.AssetId == assetId && t.TokenState != NetworkTokenStates.DELETED)
                .ToListAsync();

            var items = new List<TokenComplianceItem>();
            int passed = 0, failed = 0;

            foreach (var token in tokens)
            {
                var violations = new List<string>();
                var gates = JsonSerializer.Deserialize<Dictionary<string, bool>>(token.ComplianceGates) ?? new();

                if (token.ExpiresAt.HasValue && token.ExpiresAt.Value < DateTime.UtcNow)
                    violations.Add("Token expired");
                if (token.EmergencyFrozen)
                    violations.Add("Emergency frozen");
                if (token.HealthScore < 50)
                    violations.Add($"Low health score: {token.HealthScore}");
                if (token.RiskScore > 75)
                    violations.Add($"High risk score: {token.RiskScore}");
                if (string.IsNullOrWhiteSpace(token.LickSignature))
                    violations.Add("Missing LICK signature");

                foreach (var gate in gates)
                {
                    if (!gate.Value)
                        violations.Add($"Compliance gate not passed: {gate.Key}");
                }

                var isCompliant = violations.Count == 0;
                if (isCompliant) passed++; else failed++;

                items.Add(new TokenComplianceItem
                {
                    NetworkTokenId = token.NetworkTokenId,
                    TokenState = token.TokenState,
                    TokenTier = token.TokenTier,
                    IsCompliant = isCompliant,
                    Violations = violations
                });
            }

            var reportId = $"KORE-NTS-RPT-{Guid.NewGuid():N}"[..34];
            return new TokenComplianceReport
            {
                ReportId = reportId,
                AssetId = assetId,
                GeneratedAt = DateTime.UtcNow,
                TokensAudited = tokens.Count,
                ComplianceGatesPassed = passed,
                ComplianceGatesFailed = failed,
                Items = items,
                EvidenceHash = ComputeSha256($"{reportId}|{assetId}|{tokens.Count}|{passed}|{failed}|{DateTime.UtcNow:O}")
            };
        }

        public async Task<List<AssetAuditLogEntity>> ExportTokenAuditTrailAsync(string networkTokenId, DateTime? from, DateTime? to)
        {
            var query = _db.AssetAuditLog
                .Where(a => a.Action.StartsWith("NTS_") && a.Detail.Contains(networkTokenId));

            if (from.HasValue)
                query = query.Where(a => a.OccurredAt >= from.Value);
            if (to.HasValue)
                query = query.Where(a => a.OccurredAt <= to.Value);

            return await query.OrderBy(a => a.OccurredAt).ToListAsync();
        }

        public async Task<AssetNetworkTokenEntity> EvaluateTokenRiskAsync(string networkTokenId, string actor, string actorRole, string ipAddress, string correlationId)
        {
            var token = await GetTokenOrThrowAsync(networkTokenId);
            decimal riskScore = 0;

            if (token.CryptogramCount > token.CryptogramRateLimit * 0.8m) riskScore += 15;
            if (token.EmergencyFrozen) riskScore += 25;
            if (token.ExpiresAt.HasValue && token.ExpiresAt.Value < DateTime.UtcNow.AddDays(30)) riskScore += 10;
            if (token.RenewalCount > 5) riskScore += 10;
            if (string.IsNullOrWhiteSpace(token.SovereignEntityId) && NetworkTokenTypes.SovereignOnly.Contains(token.TokenType)) riskScore += 20;
            if (string.IsNullOrWhiteSpace(token.LickSignature)) riskScore += 15;

            var geoRestrictions = JsonSerializer.Deserialize<List<string>>(token.GeographicRestrictions) ?? new();
            if (geoRestrictions.Count == 0 && token.TokenTier != TokenTiers.CELESTIAL) riskScore += 5;

            token.RiskScore = Math.Min(riskScore, 100);
            token.RiskTier = TokenRiskTiers.FromScore(token.RiskScore);
            token.UpdatedAt = DateTime.UtcNow;
            AppendLifecycleEvent(token, "RISK_EVALUATED", actor, actorRole, token.TokenState, token.TokenState, $"Score: {token.RiskScore}, Tier: {token.RiskTier}");

            await LogAuditAsync(token.AssetId, "NTS_RISK_EVALUATE", actor, actorRole, token.TokenState, token.TokenState,
                new { networkTokenId, riskScore = token.RiskScore, riskTier = token.RiskTier }, ipAddress, correlationId);

            await _db.SaveChangesAsync();

            _logger.LogInformation("NTS token {NetworkTokenId} risk evaluated: score={RiskScore}, tier={RiskTier}", networkTokenId, token.RiskScore, token.RiskTier);
            return token;
        }

        public async Task<AssetNetworkTokenEntity> EvaluateTokenHealthAsync(string networkTokenId)
        {
            var token = await GetTokenOrThrowAsync(networkTokenId);
            decimal healthScore = 100;

            if (token.TokenState == NetworkTokenStates.SUSPENDED) healthScore -= 20;
            if (token.TokenState == NetworkTokenStates.EXPIRED) healthScore -= 40;
            if (token.EmergencyFrozen) healthScore -= 30;
            if (token.ExpiresAt.HasValue && token.ExpiresAt.Value < DateTime.UtcNow.AddDays(7)) healthScore -= 15;
            if (token.RiskScore > 50) healthScore -= 15;
            if (token.RiskScore > 75) healthScore -= 15;
            if (token.CryptogramCount == 0 && token.CreatedAt < DateTime.UtcNow.AddDays(-30)) healthScore -= 10;

            var gates = JsonSerializer.Deserialize<Dictionary<string, bool>>(token.ComplianceGates) ?? new();
            var failedGates = gates.Count(g => !g.Value);
            healthScore -= failedGates * 5;

            token.HealthScore = Math.Max(healthScore, 0);
            token.UpdatedAt = DateTime.UtcNow;

            await _db.SaveChangesAsync();

            _logger.LogInformation("NTS token {NetworkTokenId} health evaluated: {HealthScore}", networkTokenId, token.HealthScore);
            return token;
        }

        public async Task<AssetNetworkTokenEntity> UpdateGeographicRestrictionsAsync(string networkTokenId, List<string> restrictions, string actor, string actorRole, string ipAddress, string correlationId)
        {
            var token = await GetTokenOrThrowAsync(networkTokenId);

            if (token.TokenState == NetworkTokenStates.DELETED)
                throw new InvalidOperationException("Cannot update geographic restrictions on a deleted token");

            var previous = token.GeographicRestrictions;
            token.GeographicRestrictions = JsonSerializer.Serialize(restrictions);
            token.UpdatedAt = DateTime.UtcNow;
            token.Version++;
            AppendLifecycleEvent(token, "GEO_RESTRICTIONS_UPDATED", actor, actorRole, token.TokenState, token.TokenState);

            await LogAuditAsync(token.AssetId, "NTS_GEO_UPDATE", actor, actorRole, token.TokenState, token.TokenState,
                new { networkTokenId, previous, newRestrictions = restrictions }, ipAddress, correlationId);

            await _db.SaveChangesAsync();

            _logger.LogInformation("NTS token {NetworkTokenId} geographic restrictions updated by {Actor}", networkTokenId, actor);
            return token;
        }

        public async Task<AssetNetworkTokenEntity> UpdateMetadataAsync(string networkTokenId, Dictionary<string, object> metadata, string actor, string actorRole, string ipAddress, string correlationId)
        {
            var token = await GetTokenOrThrowAsync(networkTokenId);

            if (token.TokenState == NetworkTokenStates.DELETED)
                throw new InvalidOperationException("Cannot update metadata on a deleted token");

            var existing = JsonSerializer.Deserialize<Dictionary<string, object>>(token.Metadata) ?? new();
            foreach (var kvp in metadata)
                existing[kvp.Key] = kvp.Value;

            token.Metadata = JsonSerializer.Serialize(existing);
            token.UpdatedAt = DateTime.UtcNow;
            token.Version++;

            await LogAuditAsync(token.AssetId, "NTS_METADATA_UPDATE", actor, actorRole, token.TokenState, token.TokenState,
                new { networkTokenId, updatedKeys = metadata.Keys.ToList() }, ipAddress, correlationId);

            await _db.SaveChangesAsync();

            _logger.LogInformation("NTS token {NetworkTokenId} metadata updated by {Actor}", networkTokenId, actor);
            return token;
        }

        public async Task<BatchOperationResult> BatchProvisionAsync(List<ProvisionNetworkTokenRequest> requests)
        {
            var result = new BatchOperationResult();
            foreach (var req in requests)
            {
                try
                {
                    var token = await ProvisionTokenAsync(req);
                    result.Succeeded++;
                    result.Results.Add(new BatchOperationItem { NetworkTokenId = token.NetworkTokenId, Success = true });
                }
                catch (Exception ex)
                {
                    result.Failed++;
                    result.Results.Add(new BatchOperationItem { NetworkTokenId = "", Success = false, Error = ex.Message });
                }
            }
            return result;
        }

        public async Task<BatchOperationResult> BatchSuspendAsync(List<string> tokenIds, string reason, string actor, string actorRole, string ipAddress, string correlationId)
        {
            var result = new BatchOperationResult();
            foreach (var tokenId in tokenIds)
            {
                try
                {
                    await SuspendTokenAsync(tokenId, reason, actor, actorRole, ipAddress, correlationId);
                    result.Succeeded++;
                    result.Results.Add(new BatchOperationItem { NetworkTokenId = tokenId, Success = true });
                }
                catch (Exception ex)
                {
                    result.Failed++;
                    result.Results.Add(new BatchOperationItem { NetworkTokenId = tokenId, Success = false, Error = ex.Message });
                }
            }
            return result;
        }

        public async Task<List<AssetNetworkTokenEntity>> GetTokenLineageAsync(string networkTokenId)
        {
            var lineage = new List<AssetNetworkTokenEntity>();
            var current = await _db.AssetNetworkTokens.FirstOrDefaultAsync(t => t.NetworkTokenId == networkTokenId);
            if (current == null) return lineage;

            lineage.Add(current);

            while (!string.IsNullOrWhiteSpace(current.ParentTokenId))
            {
                current = await _db.AssetNetworkTokens.FirstOrDefaultAsync(t => t.NetworkTokenId == current.ParentTokenId);
                if (current == null) break;
                lineage.Add(current);
            }

            var children = await _db.AssetNetworkTokens
                .Where(t => t.ParentTokenId == networkTokenId)
                .OrderByDescending(t => t.CreatedAt)
                .ToListAsync();
            lineage.AddRange(children);

            return lineage;
        }

        public async Task<List<object>> GetLifecycleEventsAsync(string networkTokenId)
        {
            var token = await GetTokenOrThrowAsync(networkTokenId);
            return JsonSerializer.Deserialize<List<object>>(token.LifecycleEvents) ?? new();
        }

        public async Task<AssetNetworkTokenEntity> BridgeTokenAsync(string networkTokenId, string targetSovereignEntityId, string targetJurisdiction, string actor, string actorRole, string ipAddress, string correlationId)
        {
            var token = await GetTokenOrThrowAsync(networkTokenId);

            if (token.TokenState != NetworkTokenStates.ACTIVE)
                throw new InvalidOperationException("Token must be ACTIVE to bridge");

            if (!NetworkTokenTypes.SovereignOnly.Contains(token.TokenType))
                throw new InvalidOperationException("Only sovereign token types can be bridged");

            var previousSovereign = token.SovereignEntityId;
            var previousJurisdiction = token.SovereignJurisdiction;

            token.SovereignEntityId = targetSovereignEntityId;
            token.SovereignJurisdiction = targetJurisdiction;
            token.UpdatedAt = DateTime.UtcNow;
            token.Version++;
            AppendLifecycleEvent(token, "SOVEREIGN_BRIDGED", actor, actorRole, token.TokenState, token.TokenState,
                $"From {previousSovereign}/{previousJurisdiction} to {targetSovereignEntityId}/{targetJurisdiction}");

            await LogAuditAsync(token.AssetId, "NTS_SOVEREIGN_BRIDGE", actor, actorRole, token.TokenState, token.TokenState,
                new { networkTokenId, previousSovereign, previousJurisdiction, targetSovereignEntityId, targetJurisdiction }, ipAddress, correlationId);

            await _db.SaveChangesAsync();

            _logger.LogInformation("NTS token {NetworkTokenId} sovereign bridged to {SovereignEntity}/{Jurisdiction} by {Actor}",
                networkTokenId, targetSovereignEntityId, targetJurisdiction, actor);
            return token;
        }

        public async Task<List<AssetNetworkTokenEntity>> GetExpiringTokensAsync(string assetId, int withinDays)
        {
            var cutoff = DateTime.UtcNow.AddDays(withinDays);
            return await _db.AssetNetworkTokens
                .Where(t => t.AssetId == assetId && t.TokenState == NetworkTokenStates.ACTIVE && t.ExpiresAt.HasValue && t.ExpiresAt.Value <= cutoff)
                .OrderBy(t => t.ExpiresAt)
                .ToListAsync();
        }

        public async Task<int> AutoSuspendExpiredTokensAsync(string assetId, string actor, string actorRole, string ipAddress, string correlationId)
        {
            var expiredTokens = await _db.AssetNetworkTokens
                .Where(t => t.AssetId == assetId && t.TokenState == NetworkTokenStates.ACTIVE && t.ExpiresAt.HasValue && t.ExpiresAt.Value < DateTime.UtcNow)
                .ToListAsync();

            foreach (var token in expiredTokens)
            {
                token.TokenState = NetworkTokenStates.EXPIRED;
                token.UpdatedAt = DateTime.UtcNow;
                AppendLifecycleEvent(token, "AUTO_EXPIRED", "SYSTEM", "SYSTEM", NetworkTokenStates.ACTIVE, NetworkTokenStates.EXPIRED);
            }

            if (expiredTokens.Count > 0)
            {
                await LogAuditAsync(assetId, "NTS_AUTO_EXPIRE", actor, actorRole, NetworkTokenStates.ACTIVE, NetworkTokenStates.EXPIRED,
                    new { tokenCount = expiredTokens.Count }, ipAddress, correlationId);
                await _db.SaveChangesAsync();
            }

            _logger.LogInformation("NTS auto-expired {Count} tokens for asset {AssetId}", expiredTokens.Count, assetId);
            return expiredTokens.Count;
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

        private static void AppendLifecycleEvent(AssetNetworkTokenEntity token, string eventType, string actor, string actorRole, string fromState, string toState, string detail = "")
        {
            var events = JsonSerializer.Deserialize<List<object>>(token.LifecycleEvents) ?? new();
            events.Add(new
            {
                eventType,
                timestamp = DateTime.UtcNow,
                actor,
                actorRole,
                fromState,
                toState,
                detail
            });
            token.LifecycleEvents = JsonSerializer.Serialize(events);
        }

        private static void UpdateAnalytics(AssetNetworkTokenEntity token, string eventType, decimal amount, string currency)
        {
            var analytics = JsonSerializer.Deserialize<Dictionary<string, object>>(token.Analytics) ?? new();
            analytics["lastEventType"] = eventType;
            analytics["lastEventAt"] = DateTime.UtcNow;
            analytics["totalCryptograms"] = token.CryptogramCount;
            analytics["lastAmount"] = amount;
            analytics["lastCurrency"] = currency;
            token.Analytics = JsonSerializer.Serialize(analytics);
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

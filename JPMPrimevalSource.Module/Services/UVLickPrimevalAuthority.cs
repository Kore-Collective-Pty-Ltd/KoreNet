using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using JPMPrimevalSource.Module.Models;
using Common.Fabric.Audit;
using Common.Fabric.Services;

namespace JPMPrimevalSource.Module.Services
{
    public interface IUVLickPrimevalAuthority
    {
        Task<UVLickPrimevalAuthResult> AuthenticateAsync(string signerId, string payload, string signature, CancellationToken ct = default);
        Task<string> GeneratePrimevalSignatureAsync(string signerId, string payload, CancellationToken ct = default);
        Task<bool> ValidateMultiSignatureAsync(string flowInstanceId, List<string> signerIds, int threshold, CancellationToken ct = default);
        Task<List<string>> GetAuthorizedSignersAsync(CancellationToken ct = default);
        Task<bool> RegisterSignerAsync(string signerId, string role, CancellationToken ct = default);
        Task<Dictionary<string, string>> GetPrimevalKeyDomainsAsync(CancellationToken ct = default);
    }

    public class UVLickPrimevalAuthority : IUVLickPrimevalAuthority
    {
        private readonly ILogger<UVLickPrimevalAuthority> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IUniversalLickService _lickService;

        private readonly ConcurrentDictionary<string, (string Role, DateTime RegisteredAt)> _authorizedSigners = new();
        private readonly ConcurrentDictionary<string, List<string>> _flowSignatures = new();

        private static readonly Dictionary<string, string> PrimevalKeyDomains = new()
        {
            ["primeval-escrow"] = "PRIMEVAL_ESCROW_DOMAIN",
            ["primeval-settlement"] = "PRIMEVAL_SETTLEMENT_DOMAIN",
            ["primeval-governance"] = "PRIMEVAL_GOVERNANCE_DOMAIN",
            ["primeval-compliance"] = "PRIMEVAL_COMPLIANCE_DOMAIN",
            ["primeval-audit"] = "PRIMEVAL_AUDIT_DOMAIN",
            ["primeval-visibility"] = "PRIMEVAL_VISIBILITY_DOMAIN",
            ["primeval-sovereign"] = "PRIMEVAL_SOVEREIGN_DOMAIN"
        };

        public UVLickPrimevalAuthority(
            ILogger<UVLickPrimevalAuthority> logger,
            IAuditTrail auditTrail,
            IUniversalLickService lickService)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _lickService = lickService;

            InitializeDefaultSigners();
        }

        private void InitializeDefaultSigners()
        {
            _authorizedSigners["bryan-maiden"] = ("SOVEREIGN_ADMIN", DateTime.UtcNow);
            _authorizedSigners["general-benjii"] = ("SOVEREIGN_ADMIN", DateTime.UtcNow);
            _authorizedSigners["kore-society-dao"] = ("DAO_COOPERATIVE", DateTime.UtcNow);
            _authorizedSigners["notary-public"] = ("NOTARY", DateTime.UtcNow);
            _authorizedSigners["settlement-executor"] = ("SETTLEMENT_AGENT", DateTime.UtcNow);
            _authorizedSigners["compliance-officer"] = ("COMPLIANCE_OFFICER", DateTime.UtcNow);
            _authorizedSigners["escrow-agent"] = ("ESCROW_AGENT", DateTime.UtcNow);
        }

        public async Task<UVLickPrimevalAuthResult> AuthenticateAsync(
            string signerId,
            string payload,
            string signature,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Authenticating Primeval authority for signer {SignerId}", signerId);

            if (!_authorizedSigners.TryGetValue(signerId, out var signerInfo))
            {
                await _auditTrail.LogAsync("UVLickPrimevalAuthFailed", new
                {
                    signerId,
                    reason = "Signer not authorized",
                    timestamp = DateTime.UtcNow
                });

                return new UVLickPrimevalAuthResult
                {
                    IsValid = false,
                    ErrorMessage = $"Signer {signerId} is not authorized for Primeval operations",
                    SignerId = signerId
                };
            }

            var validationResult = await _lickService.ValidateLickSignatureAsync(
                payload, signature, signerId, ct);

            if (!validationResult.IsValid)
            {
                await _auditTrail.LogAsync("UVLickPrimevalAuthFailed", new
                {
                    signerId,
                    reason = validationResult.ErrorMessage,
                    timestamp = DateTime.UtcNow
                });

                return new UVLickPrimevalAuthResult
                {
                    IsValid = false,
                    ErrorMessage = validationResult.ErrorMessage,
                    SignerId = signerId
                };
            }

            var result = new UVLickPrimevalAuthResult
            {
                IsValid = true,
                SignerId = signerId,
                ValidatedAt = DateTime.UtcNow,
                AuthorityLevel = signerInfo.Role,
                ComplianceLevel = "PRODUCTION",
                GrantedPermissions = GetPermissionsForRole(signerInfo.Role)
            };

            await _auditTrail.LogAsync("UVLickPrimevalAuthSucceeded", new
            {
                signerId,
                role = signerInfo.Role,
                permissionCount = result.GrantedPermissions.Count,
                timestamp = DateTime.UtcNow
            });

            return result;
        }

        public async Task<string> GeneratePrimevalSignatureAsync(
            string signerId,
            string payload,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Generating Primeval signature for signer {SignerId}", signerId);

            if (!_authorizedSigners.ContainsKey(signerId))
            {
                throw new UnauthorizedAccessException($"Signer {signerId} is not authorized");
            }

            var lickSignature = await _lickService.GenerateLickSignatureAsync(
                payload, signerId, ct);

            var primevalPrefix = "PRIMEVAL-";
            var timestamp = DateTime.UtcNow.ToString("yyyyMMddHHmmss");
            var combinedPayload = $"{primevalPrefix}{timestamp}:{lickSignature.Signature}";

            using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes("PRIMEVAL_SOVEREIGN_KEY"));
            var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(combinedPayload));
            var primevalSignature = $"{primevalPrefix}{Convert.ToBase64String(hash)}";

            await _auditTrail.LogAsync("PrimevalSignatureGenerated", new
            {
                signerId,
                timestamp,
                signaturePrefix = primevalSignature.Substring(0, 20)
            });

            return primevalSignature;
        }

        public async Task<bool> ValidateMultiSignatureAsync(
            string flowInstanceId,
            List<string> signerIds,
            int threshold,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Validating multi-signature for flow {FlowInstanceId} with threshold {Threshold}",
                flowInstanceId, threshold);

            var validSigners = signerIds
                .Where(id => _authorizedSigners.ContainsKey(id))
                .ToList();

            if (validSigners.Count < threshold)
            {
                await _auditTrail.LogAsync("PrimevalMultiSigFailed", new
                {
                    flowInstanceId,
                    requiredThreshold = threshold,
                    validSignerCount = validSigners.Count,
                    reason = "Insufficient valid signers",
                    timestamp = DateTime.UtcNow
                });

                return false;
            }

            var sovereignAdmins = validSigners
                .Where(id => _authorizedSigners[id].Role == "SOVEREIGN_ADMIN")
                .ToList();

            if (threshold >= 3 && sovereignAdmins.Count < 1)
            {
                await _auditTrail.LogAsync("PrimevalMultiSigFailed", new
                {
                    flowInstanceId,
                    reason = "High-threshold operations require at least one SOVEREIGN_ADMIN",
                    timestamp = DateTime.UtcNow
                });

                return false;
            }

            _flowSignatures.AddOrUpdate(
                flowInstanceId,
                validSigners,
                (_, existing) => existing.Union(validSigners).ToList());

            await _auditTrail.LogAsync("PrimevalMultiSigValidated", new
            {
                flowInstanceId,
                threshold,
                validSignerCount = validSigners.Count,
                signers = validSigners,
                timestamp = DateTime.UtcNow
            });

            return true;
        }

        public async Task<List<string>> GetAuthorizedSignersAsync(CancellationToken ct = default)
        {
            return _authorizedSigners.Keys.ToList();
        }

        public async Task<bool> RegisterSignerAsync(
            string signerId,
            string role,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Registering new Primeval signer {SignerId} with role {Role}", signerId, role);

            var validRoles = new[] { "SOVEREIGN_ADMIN", "DAO_COOPERATIVE", "NOTARY", 
                "SETTLEMENT_AGENT", "COMPLIANCE_OFFICER", "ESCROW_AGENT", "AUDITOR" };

            if (!validRoles.Contains(role))
            {
                return false;
            }

            _authorizedSigners[signerId] = (role, DateTime.UtcNow);

            await _auditTrail.LogAsync("PrimevalSignerRegistered", new
            {
                signerId,
                role,
                timestamp = DateTime.UtcNow
            });

            return true;
        }

        public async Task<Dictionary<string, string>> GetPrimevalKeyDomainsAsync(CancellationToken ct = default)
        {
            return new Dictionary<string, string>(PrimevalKeyDomains);
        }

        private List<string> GetPermissionsForRole(string role)
        {
            return role switch
            {
                "SOVEREIGN_ADMIN" => new List<string>
                {
                    "PRIMEVAL_FULL_ACCESS", "FLOW_EXECUTE", "FLOW_PAUSE", "FLOW_RESUME",
                    "MULTI_SIG_APPROVE", "GOVERNANCE_EXECUTE", "SETTLEMENT_EXECUTE",
                    "ESCROW_RELEASE", "COMPLIANCE_OVERRIDE", "AUDIT_ACCESS"
                },
                "DAO_COOPERATIVE" => new List<string>
                {
                    "FLOW_EXECUTE", "MULTI_SIG_APPROVE", "GOVERNANCE_VOTE",
                    "SETTLEMENT_VIEW", "AUDIT_VIEW"
                },
                "NOTARY" => new List<string>
                {
                    "DOCUMENT_SIGN", "MULTI_SIG_APPROVE", "AUDIT_VIEW"
                },
                "SETTLEMENT_AGENT" => new List<string>
                {
                    "SETTLEMENT_EXECUTE", "SETTLEMENT_VIEW", "ESCROW_VIEW",
                    "MULTI_SIG_APPROVE", "AUDIT_VIEW"
                },
                "COMPLIANCE_OFFICER" => new List<string>
                {
                    "COMPLIANCE_CHECK", "COMPLIANCE_APPROVE", "AUDIT_ACCESS",
                    "MULTI_SIG_APPROVE", "FLOW_VIEW"
                },
                "ESCROW_AGENT" => new List<string>
                {
                    "ESCROW_CREATE", "ESCROW_FUND", "ESCROW_RELEASE",
                    "MULTI_SIG_APPROVE", "AUDIT_VIEW"
                },
                "AUDITOR" => new List<string>
                {
                    "AUDIT_ACCESS", "AUDIT_REPORT", "FLOW_VIEW", "COMPLIANCE_VIEW"
                },
                _ => new List<string> { "FLOW_VIEW" }
            };
        }
    }
}

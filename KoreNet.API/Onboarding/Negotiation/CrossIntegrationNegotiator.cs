using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities.UnifiedOnboarding;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;

namespace KoreNet.API.Onboarding.Negotiation
{
    public class CrossIntegrationRequest
    {
        public string InitiatorCaseId { get; set; } = string.Empty;
        public string TargetCaseId { get; set; } = string.Empty;
        public string IntegrationType { get; set; } = string.Empty;
        public List<string> RequestedScopes { get; set; } = new();
        public Dictionary<string, object> Parameters { get; set; } = new();
    }

    public class CrossIntegrationContract
    {
        public string ContractId { get; set; } = string.Empty;
        public string InitiatorCaseId { get; set; } = string.Empty;
        public string TargetCaseId { get; set; } = string.Empty;
        public string IntegrationType { get; set; } = string.Empty;
        public List<string> AcceptedScopes { get; set; } = new();
        public List<ScopeDenial> DeniedScopes { get; set; } = new();
        public string InitiatorPlatform { get; set; } = string.Empty;
        public string TargetPlatform { get; set; } = string.Empty;
        public bool MutuallyAccepted { get; set; }
        public string InitiatorSignature { get; set; } = string.Empty;
        public string TargetSignature { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
    }

    public class ScopeDenial
    {
        public string Scope { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
        public string DeniedBy { get; set; } = string.Empty;
    }

    public static class CrossIntegrationTypes
    {
        public const string BankClearingHouse = "bank_clearing_house";
        public const string BankPartner = "bank_partner";
        public const string NationBank = "nation_bank";
        public const string EntityBank = "entity_bank";

        public static readonly Dictionary<string, List<string>> AllowedScopes = new()
        {
            [BankClearingHouse] = new()
            {
                "settlement_routing", "clearing_messages", "liquidity_reporting",
                "reconciliation_feeds", "uetr_tracking"
            },
            [BankPartner] = new()
            {
                "compliance_verification", "kyc_data_sharing", "transaction_monitoring",
                "alert_routing", "evidence_packs"
            },
            [NationBank] = new()
            {
                "regulatory_reporting", "sovereign_routing", "trust_attestation",
                "audit_feeds", "compliance_channels"
            },
            [EntityBank] = new()
            {
                "liquidity_flows", "payment_initiation", "balance_queries",
                "statement_feeds", "webhook_notifications"
            }
        };

        public static readonly Dictionary<string, (OnboardingEntityType Initiator, OnboardingEntityType Target)> TypeConstraints = new()
        {
            [BankClearingHouse] = (OnboardingEntityType.BANK, OnboardingEntityType.PARTNER),
            [BankPartner] = (OnboardingEntityType.BANK, OnboardingEntityType.PARTNER),
            [NationBank] = (OnboardingEntityType.COUNTRY, OnboardingEntityType.BANK),
            [EntityBank] = (OnboardingEntityType.ENTITY, OnboardingEntityType.BANK)
        };
    }

    public interface ICrossIntegrationNegotiator
    {
        Task<CrossIntegrationContract> NegotiateAsync(CrossIntegrationRequest request);
        Task<CrossIntegrationContract> AcceptAsync(string contractId, string acceptorCaseId, string signature);
        Task<List<CrossIntegrationContract>> GetContractsForCaseAsync(string caseId);
    }

    public sealed class CrossIntegrationNegotiator : ICrossIntegrationNegotiator
    {
        private readonly FabricDbContext _db;
        private readonly IKoreIdService _koreIdService;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<CrossIntegrationNegotiator> _logger;

        public CrossIntegrationNegotiator(
            FabricDbContext db,
            IKoreIdService koreIdService,
            IAuditTrail auditTrail,
            ILogger<CrossIntegrationNegotiator> logger)
        {
            _db = db;
            _koreIdService = koreIdService;
            _auditTrail = auditTrail;
            _logger = logger;
        }

        public async Task<CrossIntegrationContract> NegotiateAsync(CrossIntegrationRequest request)
        {
            var initiator = await _db.OnboardingCases.FirstOrDefaultAsync(c => c.CaseId == request.InitiatorCaseId);
            var target = await _db.OnboardingCases.FirstOrDefaultAsync(c => c.CaseId == request.TargetCaseId);

            if (initiator == null || target == null)
                throw new InvalidOperationException("Both initiator and target cases must exist");

            if (!CrossIntegrationTypes.AllowedScopes.TryGetValue(request.IntegrationType, out var allowedScopes))
                throw new InvalidOperationException($"Unknown integration type: {request.IntegrationType}");

            if (CrossIntegrationTypes.TypeConstraints.TryGetValue(request.IntegrationType, out var constraints))
            {
                if (initiator.EntityType != constraints.Initiator && target.EntityType != constraints.Target)
                {
                    if (initiator.EntityType == OnboardingEntityType.KINGDOM && constraints.Initiator == OnboardingEntityType.COUNTRY)
                    { }
                    else
                    {
                        throw new InvalidOperationException(
                            $"Integration type {request.IntegrationType} requires {constraints.Initiator} -> {constraints.Target}");
                    }
                }
            }

            var acceptedScopes = new List<string>();
            var deniedScopes = new List<ScopeDenial>();

            foreach (var scope in request.RequestedScopes)
            {
                if (!allowedScopes.Contains(scope))
                {
                    deniedScopes.Add(new ScopeDenial
                    {
                        Scope = scope,
                        Reason = "Scope not allowed for this integration type",
                        DeniedBy = "policy_engine"
                    });
                    continue;
                }

                var initiatorPlatforms = DeserializePlatforms(initiator.TargetPlatforms);
                var targetPlatforms = DeserializePlatforms(target.TargetPlatforms);
                var hasCommonPlatform = initiatorPlatforms.Intersect(targetPlatforms).Any();

                if (!hasCommonPlatform && !IsCrossPlatformAllowed(request.IntegrationType))
                {
                    deniedScopes.Add(new ScopeDenial
                    {
                        Scope = scope,
                        Reason = "No common platform between entities",
                        DeniedBy = "platform_segmentation"
                    });
                    continue;
                }

                acceptedScopes.Add(scope);
            }

            var contractId = _koreIdService.GenerateEntityKoreId();
            var contract = new CrossIntegrationContract
            {
                ContractId = contractId,
                InitiatorCaseId = request.InitiatorCaseId,
                TargetCaseId = request.TargetCaseId,
                IntegrationType = request.IntegrationType,
                AcceptedScopes = acceptedScopes,
                DeniedScopes = deniedScopes,
                InitiatorPlatform = initiator.TargetPlatforms,
                TargetPlatform = target.TargetPlatforms,
                MutuallyAccepted = false,
                InitiatorSignature = $"sig-initiator-{contractId}",
                CreatedAt = DateTime.UtcNow
            };

            var artifact = new OnboardingArtifactEntity
            {
                ArtifactId = _koreIdService.GenerateEntityKoreId(),
                CaseId = request.InitiatorCaseId,
                ArtifactType = "cross_integration_contract",
                FileName = $"cross_integration_{contractId}.json",
                ContentType = "application/json",
                ContentJson = JsonSerializer.Serialize(contract),
                IsSigned = true,
                Signature = contract.InitiatorSignature,
                CreatedAt = DateTime.UtcNow
            };

            _db.OnboardingArtifacts.Add(artifact);

            var targetArtifact = new OnboardingArtifactEntity
            {
                ArtifactId = _koreIdService.GenerateEntityKoreId(),
                CaseId = request.TargetCaseId,
                ArtifactType = "cross_integration_contract_pending",
                FileName = $"cross_integration_pending_{contractId}.json",
                ContentType = "application/json",
                ContentJson = JsonSerializer.Serialize(contract),
                CreatedAt = DateTime.UtcNow
            };

            _db.OnboardingArtifacts.Add(targetArtifact);
            await _db.SaveChangesAsync();

            await _auditTrail.LogAsync("cross_integration_negotiated", new
            {
                contractId,
                initiatorCaseId = request.InitiatorCaseId,
                targetCaseId = request.TargetCaseId,
                integrationType = request.IntegrationType,
                acceptedScopes = acceptedScopes.Count,
                deniedScopes = deniedScopes.Count
            });

            return contract;
        }

        public async Task<CrossIntegrationContract> AcceptAsync(string contractId, string acceptorCaseId, string signature)
        {
            var artifact = await _db.OnboardingArtifacts
                .FirstOrDefaultAsync(a => a.ArtifactType == "cross_integration_contract"
                    && a.ContentJson.Contains(contractId));

            if (artifact == null)
                throw new InvalidOperationException($"Contract {contractId} not found");

            var contract = JsonSerializer.Deserialize<CrossIntegrationContract>(artifact.ContentJson);
            if (contract == null)
                throw new InvalidOperationException("Failed to deserialize contract");

            if (contract.TargetCaseId != acceptorCaseId)
                throw new InvalidOperationException("Only the target entity can accept this contract");

            contract.MutuallyAccepted = true;
            contract.TargetSignature = signature;

            artifact.ContentJson = JsonSerializer.Serialize(contract);
            artifact.IsSigned = true;

            var pendingArtifacts = await _db.OnboardingArtifacts
                .Where(a => a.CaseId == acceptorCaseId
                    && a.ArtifactType == "cross_integration_contract_pending"
                    && a.ContentJson.Contains(contractId))
                .ToListAsync();

            foreach (var pending in pendingArtifacts)
            {
                pending.ArtifactType = "cross_integration_contract_accepted";
                pending.ContentJson = JsonSerializer.Serialize(contract);
                pending.IsSigned = true;
                pending.Signature = signature;
            }

            await _db.SaveChangesAsync();

            await _auditTrail.LogAsync("cross_integration_accepted", new
            {
                contractId,
                acceptorCaseId,
                integrationType = contract.IntegrationType
            });

            return contract;
        }

        public async Task<List<CrossIntegrationContract>> GetContractsForCaseAsync(string caseId)
        {
            var artifacts = await _db.OnboardingArtifacts
                .Where(a => a.CaseId == caseId
                    && (a.ArtifactType == "cross_integration_contract"
                        || a.ArtifactType == "cross_integration_contract_accepted"
                        || a.ArtifactType == "cross_integration_contract_pending"))
                .ToListAsync();

            var contracts = new List<CrossIntegrationContract>();
            foreach (var artifact in artifacts)
            {
                try
                {
                    var contract = JsonSerializer.Deserialize<CrossIntegrationContract>(artifact.ContentJson);
                    if (contract != null)
                        contracts.Add(contract);
                }
                catch { }
            }

            return contracts;
        }

        private static List<string> DeserializePlatforms(string json)
        {
            try { return JsonSerializer.Deserialize<List<string>>(json) ?? new(); }
            catch { return new(); }
        }

        private static bool IsCrossPlatformAllowed(string integrationType)
        {
            return integrationType == CrossIntegrationTypes.NationBank
                || integrationType == CrossIntegrationTypes.EntityBank;
        }
    }
}

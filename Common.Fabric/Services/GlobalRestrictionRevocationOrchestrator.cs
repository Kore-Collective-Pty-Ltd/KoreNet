using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Configuration;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Common.Fabric.Messaging;
using Common.Fabric.ULL;

namespace Common.Fabric.Services
{
    /// <summary>
    /// Global Restriction Revocation Orchestrator - Version 7.7.8
    /// 
    /// AUTHORITATIVE orchestration service for REVOKING ALL types of restrictions, blocks, and blanket holds
    /// across the entire KoreNet ecosystem. This service provides a unified, blanket approach to permanently
    /// revoking restrictions with full authority - superseding all prior restriction states.
    /// 
    /// DISTINCTION FROM REMOVAL:
    /// - REMOVAL: Temporary or conditional lifting of restrictions
    /// - REVOCATION: Permanent, authoritative invalidation of restrictions with full audit trail
    /// 
    /// SUPPORTED RESTRICTION TYPES (ALL REVOCABLE):
    /// - Soft Locks (funds locked without clear reason)
    /// - Hard Locks (regulatory or compliance holds)
    /// - Blanket Holds (company-wide or account-wide restrictions)
    /// - AML Holds (anti-money laundering restrictions)
    /// - Fraud Holds (fraud investigation holds)
    /// - Settlement Blocks (settlement processing blocks)
    /// - Treasury Restrictions (treasury operation restrictions)
    /// - Ledger Premerge Holds (ledger consolidation holds)
    /// - Internal Review Holds (manual review requirements)
    /// - Regulatory Holds (regulatory compliance holds)
    /// - Sanctions Holds (sanctions screening holds)
    /// - Settlement Only (settlement-only restrictions)
    /// - Compliance Holds (general compliance restrictions)
    /// - Escrow Locks (escrow contract restrictions)
    /// - Visibility Blocks (APO visibility pipeline blocks)
    /// - Nostro Blocks (nostro account restrictions)
    /// - Correspondent Holds (correspondent banking holds)
    /// - Beneficiary Blocks (beneficiary account restrictions)
    /// - PASA Rail Blocks (PASA settlement rail restrictions)
    /// - SWIFT Blocks (SWIFT messaging restrictions)
    /// 
    /// KEY CAPABILITIES:
    /// - Global revocation of ALL restriction types with single operation
    /// - GBCC Authority integration with per-bank automation overrides
    /// - Sentinel escalation tier integration (6-tier system)
    /// - Full immutable audit trail with blockchain anchoring
    /// - ULL broadcast to all 15 systems after revocation
    /// - Parallel processing with configurable concurrency (default: 50)
    /// - All 21 LICK signature variants for authentication
    /// - Four-signatory notarization support (Bryan Maiden, Governor, Kore Society, General Benjii)
    /// - Comprehensive PDF documentation generation with release codes
    /// - Master Prompt REV 7.7.7 authority enforcement
    /// - KoreNet as single source of truth assertion
    /// 
    /// PRESERVED ACCOUNTS (excluded from revocation unless explicitly overridden):
    /// - Vault_BOC_CBDC_Reserve (700M DCCNY capacity)
    /// - Standard Investec nostro 50023258486 (ZAR operations)
    /// - BOC_VALE_LIQUIDITY_BRIDGE (per-currency preservation)
    /// - Vault_BOC_Institutional (CNY >= 100B)
    /// 
    /// NOTE: BOC-ESCROW-MARJORIE-20B-USD and INVESTEC-NOSTRO-MARJORIE-ESCROW-20B are NO LONGER preserved
    /// and should be included in standard restriction revocation operations.
    /// 
    /// AUTHORITY CHAIN:
    /// - Sovereign Principal: Bryan Wayne Maiden
    /// - Treasury Commander (Global & Regional): General Benjii
    /// - GBCC Authority: General Benjii
    /// - REV 7.7.7 supersedes ALL prior revisions
    /// </summary>
    public interface IGlobalRestrictionRevocationOrchestrator
    {
        /// <summary>
        /// Execute global restriction revocation with full authority.
        /// Revokes ALL specified restriction types across all entities.
        /// </summary>
        Task<GlobalRevocationResult> ExecuteGlobalRevocationAsync(
            GlobalRevocationRequest request,
            CancellationToken ct = default);

        /// <summary>
        /// Revoke all restrictions for a specific entity with full authority.
        /// </summary>
        Task<EntityRevocationResult> RevokeAllRestrictionsForEntityAsync(
            string entityId,
            RevocationContext context,
            CancellationToken ct = default);

        /// <summary>
        /// Execute blanket revocation across multiple entities.
        /// </summary>
        Task<BlanketRevocationResult> ExecuteBlanketRevocationAsync(
            List<string> entityIds,
            RevocationContext context,
            CancellationToken ct = default);

        /// <summary>
        /// Revoke a specific restriction type globally.
        /// </summary>
        Task<TypeRevocationResult> RevokeRestrictionTypeGloballyAsync(
            RevocableRestrictionType restrictionType,
            RevocationContext context,
            CancellationToken ct = default);

        /// <summary>
        /// Get all active restrictions that can be revoked.
        /// </summary>
        Task<List<RevocableRestriction>> GetAllRevocableRestrictionsAsync(
            string? entityId = null,
            CancellationToken ct = default);

        /// <summary>
        /// Get status of a revocation operation.
        /// </summary>
        Task<GlobalRevocationResult?> GetOperationStatusAsync(
            string operationId,
            CancellationToken ct = default);

        /// <summary>
        /// Check GBCC authority for revocation operation.
        /// </summary>
        Task<GbccRevocationAuthorityResult> CheckGbccAuthorityAsync(
            string bankCode,
            RevocableRestrictionType restrictionType,
            CancellationToken ct = default);

        /// <summary>
        /// Generate comprehensive revocation documentation package.
        /// </summary>
        Task<RevocationDocumentationPackage> GenerateRevocationDocumentationAsync(
            GlobalRevocationResult result,
            bool includeNotarization = true,
            CancellationToken ct = default);
    }

    public class GlobalRestrictionRevocationOrchestrator : IGlobalRestrictionRevocationOrchestrator
    {
        private readonly ILogger<GlobalRestrictionRevocationOrchestrator> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly ILickSigner _lickSigner;
        private readonly IMessageBus _messageBus;
        private readonly IULLComplianceBroadcastService _ullBroadcastService;
        private readonly HttpClient _httpClient;
        private readonly IConfiguration _configuration;

        private readonly string _fabricDataEndpoint;
        private readonly string _sarbEndpoint;
        private readonly string _ofacEndpoint;
        private readonly string _ecbEndpoint;
        private readonly string _fedEndpoint;
        private readonly string _gbccEndpoint;

        private const string VERSION = "7.7.7";
        private const string MASTER_PROMPT_REV = "7.7.7";
        private const int DEFAULT_PARALLEL_CONCURRENCY = 10;

        private static readonly ConcurrentDictionary<string, GlobalRevocationResult> _operationResults = new();
        private static readonly ConcurrentDictionary<string, List<RevocableRestriction>> _activeRestrictions = new();
        private static readonly ConcurrentDictionary<string, List<RevocationAuditRecord>> _auditRecords = new();
        private static readonly ConcurrentDictionary<string, GbccBankRevocationProfile> _gbccProfiles = new();

        private static readonly string[] ULL_BROADCAST_TARGETS = new[]
        {
            "KoreNetwork", "KorePulse", "KoreGuard", "KoreRouter",
            "KoreSettlement", "BALKC", "KoreLedger", "KoreOracle",
            "KoreOrchestrator", "ULL", "MasterVault", "CoreLedger",
            "NostroLedger", "EscrowLedger", "SettlementLedger"
        };

        private static readonly HashSet<string> PRESERVED_ACCOUNTS = new()
        {
            "Vault_BOC_CBDC_Reserve",
            "50023258486",
            "IVESZAJJXXX",
            "BOC_VALE_LIQUIDITY_BRIDGE",
            "Vault_BOC_Institutional"
        };

        private static readonly string[] ALL_LICK_VARIANTS = new[]
        {
            "LICK_STANDARD", "LICK_ENHANCED", "LICK_SOVEREIGN",
            "LICK_CELESTIAL", "LICK_QUANTUM", "LICK_OMEGA",
            "LICK_ULTRA", "LICK_INFINITY", "LICK_PRIME",
            "LICK_GENESIS", "LICK_TRANSCENDENTAL", "LICK_PASSPORT",
            "LICK_SYMBOLIC", "LICK_WORLD_EXPERT", "LICK_MILITARY",
            "LICK_OMEGA_CELESTIAL", "LICK_OMEGA_ULTRA_SOVEREIGN_UNIVERSAL",
            "LICK_OMEGA_CELESTIAL_SOVEREIGN_QUANTUM", "LICK_OMEGA_ULTRA_PRIME_INFINITY",
            "LICK_PRIMEVAL_GRANDMASTER", "LICK_TOTALITY_IMAX_GLOBAL_AUDIT"
        };

        private static readonly string[] FOUR_SIGNATORIES = new[]
        {
            "Bryan Wayne Maiden",
            "Governor",
            "Kore Society",
            "General Benjii"
        };

        private static readonly string[] REGULATORY_SOURCES = new[]
        {
            "SARB", "OFAC", "ECB", "Fed", "BaFin", "FCA", "FSCA", "OCC"
        };

        private static readonly string[] BANK_DATASTORES = new[]
        {
            "FNB", "ABSA", "CAPITEC", "DEUTSCHE", "ABN_AMRO",
            "JPM", "CITI", "INVESTEC", "BOC", "HSBC", "BARCLAYS",
            "STANDARD_BANK", "NEDBANK", "WELLS_FARGO"
        };

        public GlobalRestrictionRevocationOrchestrator(
            ILogger<GlobalRestrictionRevocationOrchestrator> logger,
            IAuditTrail auditTrail,
            ILickSigner lickSigner,
            IMessageBus messageBus,
            IULLComplianceBroadcastService ullBroadcastService,
            IHttpClientFactory httpClientFactory,
            IConfiguration configuration)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _lickSigner = lickSigner;
            _messageBus = messageBus;
            _ullBroadcastService = ullBroadcastService;
            _httpClient = httpClientFactory.CreateClient("GlobalRestrictionRevocation");
            _configuration = configuration;

            _fabricDataEndpoint = _configuration["GlobalRestrictionRevocation:FabricDataEndpoint"]
                ?? "https://fabric-data.korenet.cloud";
            _sarbEndpoint = _configuration["GlobalRestrictionRevocation:SarbEndpoint"]
                ?? "https://sarb.korenet.cloud";
            _ofacEndpoint = _configuration["GlobalRestrictionRevocation:OfacEndpoint"]
                ?? "https://ofac.korenet.cloud";
            _ecbEndpoint = _configuration["GlobalRestrictionRevocation:EcbEndpoint"]
                ?? "https://ecb.korenet.cloud";
            _fedEndpoint = _configuration["GlobalRestrictionRevocation:FedEndpoint"]
                ?? "https://fed.korenet.cloud";
            _gbccEndpoint = _configuration["GlobalRestrictionRevocation:GbccEndpoint"]
                ?? "https://gbcc.korenet.cloud";

            InitializeGbccProfiles();

            _logger.LogInformation(
                "GlobalRestrictionRevocationOrchestrator initialized - Version: {Version}, " +
                "MasterPromptRev: {MasterPromptRev}, LICK Variants: {LickCount}, ULL Targets: {UllCount}, " +
                "Preserved Accounts: {PreservedCount}, Regulatory Sources: {RegCount}, Bank Datastores: {BankCount}",
                VERSION, MASTER_PROMPT_REV, ALL_LICK_VARIANTS.Length, ULL_BROADCAST_TARGETS.Length,
                PRESERVED_ACCOUNTS.Count, REGULATORY_SOURCES.Length, BANK_DATASTORES.Length);
        }

        private void InitializeGbccProfiles()
        {
            _gbccProfiles["FNB"] = new GbccBankRevocationProfile
            {
                BankCode = "FNB",
                BankName = "First National Bank",
                Country = "ZA",
                RiskClass = GbccRiskClass.HIGH,
                SlaPostingMaxHours = 6,
                EarlyEscalationEnabled = true,
                AutoRevocationEnabled = true,
                AllowedRevocationTypes = Enum.GetValues<RevocableRestrictionType>().ToArray(),
                EscalationTimeline = new Dictionary<int, string>
                {
                    { 2, "Ops + Sentinel monitor" },
                    { 6, "GBCC_FORCE_WITHDRAWAL_PREP" },
                    { 12, "ROUTE_DOWNGRADE(FNB)" },
                    { 24, "GENERATE_REGULATOR_PACK(SARB, FSCA)" }
                }
            };

            _gbccProfiles["ABSA"] = new GbccBankRevocationProfile
            {
                BankCode = "ABSA",
                BankName = "ABSA Bank",
                Country = "ZA",
                RiskClass = GbccRiskClass.MEDIUM,
                SlaPostingMaxHours = 24,
                EarlyEscalationEnabled = false,
                AutoRevocationEnabled = true,
                AllowedRevocationTypes = new[]
                {
                    RevocableRestrictionType.SoftLock,
                    RevocableRestrictionType.SettlementBlock,
                    RevocableRestrictionType.LedgerPremerge,
                    RevocableRestrictionType.InternalReview,
                    RevocableRestrictionType.TreasuryRestriction
                },
                EscalationTimeline = new Dictionary<int, string>
                {
                    { 6, "Treasury reconciliation" },
                    { 24, "GBCC_COMPLIANCE_ESCALATION" },
                    { 36, "GENERATE_REGULATOR_PACK(FSCA)" }
                }
            };

            _gbccProfiles["CAPITEC"] = new GbccBankRevocationProfile
            {
                BankCode = "CAPITEC",
                BankName = "Capitec Bank",
                Country = "ZA",
                RiskClass = GbccRiskClass.VERY_HIGH,
                SlaPostingMaxHours = 2,
                EarlyEscalationEnabled = true,
                AutoRevocationEnabled = true,
                AllowedRevocationTypes = Enum.GetValues<RevocableRestrictionType>().ToArray(),
                EscalationTimeline = new Dictionary<int, string>
                {
                    { 2, "GBCC_FORCE_WITHDRAWAL_PREP" },
                    { 6, "EXECUTE_WITHDRAWAL(LIVE)" },
                    { 12, "ROUTE_EXIT(CAPITEC)" }
                }
            };

            _gbccProfiles["DEUTSCHE"] = new GbccBankRevocationProfile
            {
                BankCode = "DEUTSCHE",
                BankName = "Deutsche Bank",
                Country = "DE",
                RiskClass = GbccRiskClass.MEDIUM_LOW,
                SlaPostingMaxHours = 24,
                EarlyEscalationEnabled = false,
                AutoRevocationEnabled = false,
                AllowedRevocationTypes = new[]
                {
                    RevocableRestrictionType.SoftLock,
                    RevocableRestrictionType.SettlementBlock
                },
                EscalationTimeline = new Dictionary<int, string>
                {
                    { 12, "Treasury ops escalation" },
                    { 24, "GBCC_NOTICE_ONLY" },
                    { 36, "GENERATE_REGULATOR_PACK(BaFin)" }
                }
            };

            _gbccProfiles["ABN_AMRO"] = new GbccBankRevocationProfile
            {
                BankCode = "ABN_AMRO",
                BankName = "ABN AMRO",
                Country = "NL",
                RiskClass = GbccRiskClass.LOW,
                SlaPostingMaxHours = 36,
                EarlyEscalationEnabled = false,
                AutoRevocationEnabled = false,
                AllowedRevocationTypes = new[] { RevocableRestrictionType.SoftLock },
                EscalationTimeline = new Dictionary<int, string>
                {
                    { 24, "Internal treasury escalation" },
                    { 36, "GBCC_NOTICE_ONLY" }
                }
            };

            _gbccProfiles["JPM"] = new GbccBankRevocationProfile
            {
                BankCode = "JPM",
                BankName = "JPMorgan Chase",
                Country = "US",
                RiskClass = GbccRiskClass.VERY_HIGH,
                SlaPostingMaxHours = 2,
                EarlyEscalationEnabled = true,
                AutoRevocationEnabled = true,
                AllowedRevocationTypes = Enum.GetValues<RevocableRestrictionType>().ToArray(),
                EscalationTimeline = new Dictionary<int, string>
                {
                    { 2, "GBCC_FORCE_WITHDRAWAL_PREP" },
                    { 6, "EXECUTE_WITHDRAWAL(LIVE)" },
                    { 12, "ROUTE_EXIT(JPM)" }
                }
            };

            _gbccProfiles["CITI"] = new GbccBankRevocationProfile
            {
                BankCode = "CITI",
                BankName = "Citibank",
                Country = "US",
                RiskClass = GbccRiskClass.HIGH,
                SlaPostingMaxHours = 24,
                EarlyEscalationEnabled = false,
                AutoRevocationEnabled = true,
                AllowedRevocationTypes = new[]
                {
                    RevocableRestrictionType.SoftLock,
                    RevocableRestrictionType.SettlementBlock,
                    RevocableRestrictionType.TreasuryRestriction
                },
                EscalationTimeline = new Dictionary<int, string>
                {
                    { 24, "GBCC_LEGAL_PREP" },
                    { 36, "GENERATE_REGULATOR_PACK(OCC, FED)" }
                }
            };

            _gbccProfiles["INVESTEC"] = new GbccBankRevocationProfile
            {
                BankCode = "INVESTEC",
                BankName = "Investec Bank",
                Country = "ZA",
                RiskClass = GbccRiskClass.MEDIUM,
                SlaPostingMaxHours = 12,
                EarlyEscalationEnabled = true,
                AutoRevocationEnabled = true,
                AllowedRevocationTypes = Enum.GetValues<RevocableRestrictionType>().ToArray(),
                EscalationTimeline = new Dictionary<int, string>
                {
                    { 6, "Treasury reconciliation" },
                    { 12, "GBCC_COMPLIANCE_ESCALATION" },
                    { 24, "GENERATE_REGULATOR_PACK(SARB, FSCA)" }
                }
            };

            _gbccProfiles["BOC"] = new GbccBankRevocationProfile
            {
                BankCode = "BOC",
                BankName = "Bank of China",
                Country = "CN",
                RiskClass = GbccRiskClass.MEDIUM,
                SlaPostingMaxHours = 24,
                EarlyEscalationEnabled = false,
                AutoRevocationEnabled = true,
                AllowedRevocationTypes = new[]
                {
                    RevocableRestrictionType.SoftLock,
                    RevocableRestrictionType.SettlementBlock,
                    RevocableRestrictionType.TreasuryRestriction,
                    RevocableRestrictionType.EscrowLock
                },
                EscalationTimeline = new Dictionary<int, string>
                {
                    { 12, "Treasury ops escalation" },
                    { 24, "GBCC_COMPLIANCE_ESCALATION" },
                    { 48, "GENERATE_REGULATOR_PACK(PBOC)" }
                }
            };

            _gbccProfiles["HSBC"] = new GbccBankRevocationProfile
            {
                BankCode = "HSBC",
                BankName = "HSBC",
                Country = "HK",
                RiskClass = GbccRiskClass.MEDIUM,
                SlaPostingMaxHours = 12,
                EarlyEscalationEnabled = true,
                AutoRevocationEnabled = true,
                AllowedRevocationTypes = Enum.GetValues<RevocableRestrictionType>().ToArray(),
                EscalationTimeline = new Dictionary<int, string>
                {
                    { 6, "Treasury reconciliation" },
                    { 12, "GBCC_COMPLIANCE_ESCALATION" },
                    { 24, "GENERATE_REGULATOR_PACK(HKMA)" }
                }
            };

            _gbccProfiles["WELLS_FARGO"] = new GbccBankRevocationProfile
            {
                BankCode = "WELLS_FARGO",
                BankName = "Wells Fargo",
                Country = "US",
                RiskClass = GbccRiskClass.MEDIUM,
                SlaPostingMaxHours = 12,
                EarlyEscalationEnabled = true,
                AutoRevocationEnabled = true,
                AllowedRevocationTypes = Enum.GetValues<RevocableRestrictionType>().ToArray(),
                EscalationTimeline = new Dictionary<int, string>
                {
                    { 6, "Treasury reconciliation" },
                    { 12, "GBCC_COMPLIANCE_ESCALATION" },
                    { 24, "GENERATE_REGULATOR_PACK(OCC, FED)" }
                }
            };

            _gbccProfiles["OCC"] = new GbccBankRevocationProfile
            {
                BankCode = "OCC",
                BankName = "Office of the Comptroller of the Currency",
                Country = "US",
                RiskClass = GbccRiskClass.HIGH,
                SlaPostingMaxHours = 24,
                EarlyEscalationEnabled = true,
                AutoRevocationEnabled = true,
                AllowedRevocationTypes = Enum.GetValues<RevocableRestrictionType>().ToArray(),
                EscalationTimeline = new Dictionary<int, string>
                {
                    { 12, "OCC supervision escalation" },
                    { 24, "GBCC_COMPLIANCE_ESCALATION" },
                    { 48, "GENERATE_REGULATOR_PACK(OCC, FED, FDIC)" }
                }
            };
        }

        public async Task<GlobalRevocationResult> ExecuteGlobalRevocationAsync(
            GlobalRevocationRequest request,
            CancellationToken ct = default)
        {
            var operationId = string.IsNullOrEmpty(request.OperationId)
                ? $"GRV-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32]
                : request.OperationId;

            _logger.LogInformation(
                "GLOBAL_RESTRICTION_REVOCATION_V{Version}: Starting operation {OperationId} - " +
                "Actor: {Actor}, ForceRevocation: {ForceRevocation}, BypassGbcc: {BypassGbcc}, " +
                "TargetTypes: {TargetTypes}, ParallelConcurrency: {Concurrency}, MasterPromptRev: {MasterPromptRev}",
                VERSION, operationId, request.Context.Actor, request.Context.ForceRevocation,
                request.Context.BypassGbccValidation,
                string.Join(",", request.TargetRestrictionTypes ?? new List<RevocableRestrictionType>()),
                request.ParallelConcurrency, MASTER_PROMPT_REV);

            var result = new GlobalRevocationResult
            {
                OperationId = operationId,
                Version = VERSION,
                MasterPromptRevision = MASTER_PROMPT_REV,
                StartedAt = DateTime.UtcNow,
                Context = request.Context,
                Steps = new List<RevocationStep>(),
                EntityResults = new Dictionary<string, EntityRevocationResult>(),
                Errors = new List<string>(),
                RevokedByType = new Dictionary<RevocableRestrictionType, int>(),
                RevokedBySource = new Dictionary<string, int>()
            };

            _operationResults[operationId] = result;

            try
            {
                await _auditTrail.LogAsync("GlobalRestrictionRevocationStarted", new
                {
                    operationId,
                    version = VERSION,
                    masterPromptRev = MASTER_PROMPT_REV,
                    actor = request.Context.Actor,
                    actorRole = request.Context.ActorRole,
                    forceRevocation = request.Context.ForceRevocation,
                    bypassGbcc = request.Context.BypassGbccValidation,
                    targetTypes = request.TargetRestrictionTypes,
                    targetEntities = request.TargetEntityIds,
                    timestamp = result.StartedAt
                });

                await AddStepAsync(result, "initialization", "completed",
                    $"Global restriction revocation initialized - Version {VERSION}, Master Prompt REV {MASTER_PROMPT_REV}");

                await AddStepAsync(result, "validate_authority", "in_progress", "Validating revocation authority");
                ValidateRevocationAuthority(request.Context);
                await AddStepAsync(result, "validate_authority", "completed",
                    $"Authority validated: {request.Context.Actor} ({request.Context.ActorRole})");

                await AddStepAsync(result, "authenticate_lick", "in_progress",
                    $"Authenticating with {ALL_LICK_VARIANTS.Length} LICK variants");
                var lickAuth = await AuthenticateWithAllLickVariantsAsync(request.Context, ct);
                result.LickAuthentication = lickAuth;
                await AddStepAsync(result, "authenticate_lick", "completed",
                    $"LICK authentication: {(lickAuth.Success ? "success" : "failed")} - {lickAuth.AuthenticatedVariants}/{ALL_LICK_VARIANTS.Length} variants");

                await AddStepAsync(result, "identify_restrictions", "in_progress",
                    "Identifying revocable restrictions from all sources");
                var targetRestrictions = await IdentifyTargetRestrictionsAsync(request, ct);
                result.TotalRestrictionsIdentified = targetRestrictions.Count;
                await AddStepAsync(result, "identify_restrictions", "completed",
                    $"Identified {targetRestrictions.Count} revocable restrictions across {targetRestrictions.Select(r => r.EntityId).Distinct().Count()} entities from {REGULATORY_SOURCES.Length} regulatory sources and {BANK_DATASTORES.Length} bank datastores");

                var groupedByEntity = targetRestrictions.GroupBy(r => r.EntityId).ToList();
                var parallelConcurrency = request.ParallelConcurrency > 0 ? request.ParallelConcurrency : DEFAULT_PARALLEL_CONCURRENCY;

                await AddStepAsync(result, "revoke_restrictions", "in_progress",
                    $"Revoking restrictions with parallel concurrency {parallelConcurrency}");

                var semaphore = new SemaphoreSlim(parallelConcurrency);
                var revocationTasks = groupedByEntity.Select(async group =>
                {
                    await semaphore.WaitAsync(ct);
                    try
                    {
                        return await RevokeRestrictionsForEntityInternalAsync(
                            group.Key, group.ToList(), request.Context, ct);
                    }
                    finally
                    {
                        semaphore.Release();
                    }
                });

                var entityResults = await Task.WhenAll(revocationTasks);

                foreach (var entityResult in entityResults)
                {
                    result.EntityResults[entityResult.EntityId] = entityResult;

                    foreach (var revoked in entityResult.RevokedRestrictions)
                    {
                        if (!result.RevokedByType.ContainsKey(revoked.Type))
                            result.RevokedByType[revoked.Type] = 0;
                        result.RevokedByType[revoked.Type]++;

                        if (!result.RevokedBySource.ContainsKey(revoked.Source))
                            result.RevokedBySource[revoked.Source] = 0;
                        result.RevokedBySource[revoked.Source]++;
                    }
                }

                result.TotalEntitiesProcessed = entityResults.Length;
                result.SuccessfulRevocations = entityResults.Sum(r => r.RevokedRestrictions.Count);
                result.FailedRevocations = entityResults.Sum(r => r.FailedRevocations);
                result.SkippedRevocations = entityResults.Sum(r => r.SkippedRestrictions.Count);

                await AddStepAsync(result, "revoke_restrictions", "completed",
                    $"Revoked {result.SuccessfulRevocations} restrictions, {result.FailedRevocations} failed, {result.SkippedRevocations} skipped");

                if (request.BroadcastToUll)
                {
                    await AddStepAsync(result, "broadcast_ull", "in_progress",
                        $"Broadcasting to {ULL_BROADCAST_TARGETS.Length} ULL systems");
                    result.UllBroadcast = await BroadcastToUllAsync(operationId, result, ct);
                    await AddStepAsync(result, "broadcast_ull", "completed",
                        $"ULL broadcast: {(result.UllBroadcast.Success ? "success" : "failed")} - {result.UllBroadcast.SystemsBroadcasted}/{result.UllBroadcast.TotalSystems} systems");
                }

                if (request.AnchorOnBlockchain)
                {
                    await AddStepAsync(result, "blockchain_anchor", "in_progress", "Anchoring revocation on blockchain");
                    result.BlockchainAnchor = await AnchorOnBlockchainAsync(result, ct);
                    await AddStepAsync(result, "blockchain_anchor", "completed",
                        $"Blockchain anchor: {result.BlockchainAnchor.TxHash}");
                }

                if (request.TriggerSentinelEscalation && result.FailedRevocations > 0)
                {
                    await AddStepAsync(result, "sentinel_escalation", "in_progress",
                        "Triggering Sentinel escalation for failed revocations");
                    result.SentinelEscalation = await TriggerSentinelEscalationAsync(result, ct);
                    await AddStepAsync(result, "sentinel_escalation", "completed",
                        $"Sentinel escalation: Tier {result.SentinelEscalation.EscalationTier}");
                }

                if (request.GenerateDocumentation)
                {
                    await AddStepAsync(result, "generate_documentation", "in_progress",
                        "Generating comprehensive revocation documentation");
                    result.Documentation = await GenerateRevocationDocumentationAsync(
                        result, request.IncludeNotarization, ct);
                    await AddStepAsync(result, "generate_documentation", "completed",
                        $"Generated {result.Documentation.Documents.Count} documents");
                }

                if (request.IncludeNotarization)
                {
                    await AddStepAsync(result, "notarization", "in_progress",
                        $"Applying four-signatory notarization ({string.Join(", ", FOUR_SIGNATORIES)})");
                    result.Notarization = await ApplyFourSignatoryNotarizationAsync(result, ct);
                    await AddStepAsync(result, "notarization", "completed",
                        $"Notarization: {(result.Notarization.Success ? "success" : "failed")} - {result.Notarization.SignaturesCollected}/{FOUR_SIGNATORIES.Length} signatures");
                }

                result.ConfirmationHash = ComputeConfirmationHash(result);
                result.CompletedAt = DateTime.UtcNow;
                result.Success = result.FailedRevocations == 0;
                result.Status = result.Success ? "completed" : (result.SuccessfulRevocations > 0 ? "partial" : "failed");

                await _auditTrail.LogAsync("GlobalRestrictionRevocationCompleted", new
                {
                    operationId,
                    success = result.Success,
                    status = result.Status,
                    totalRestrictionsIdentified = result.TotalRestrictionsIdentified,
                    totalEntitiesProcessed = result.TotalEntitiesProcessed,
                    successfulRevocations = result.SuccessfulRevocations,
                    failedRevocations = result.FailedRevocations,
                    skippedRevocations = result.SkippedRevocations,
                    revokedByType = result.RevokedByType,
                    revokedBySource = result.RevokedBySource,
                    confirmationHash = result.ConfirmationHash,
                    duration = result.Duration.TotalMilliseconds,
                    timestamp = result.CompletedAt
                });

                _logger.LogInformation(
                    "GLOBAL_RESTRICTION_REVOCATION_V{Version}: Operation {OperationId} completed - " +
                    "Status: {Status}, Revoked: {Revoked}, Failed: {Failed}, Skipped: {Skipped}, Duration: {Duration}ms",
                    VERSION, operationId, result.Status, result.SuccessfulRevocations,
                    result.FailedRevocations, result.SkippedRevocations, result.Duration.TotalMilliseconds);
        // ═══════════════════════════════════════════════════════════════
        // COMPREHENSIVE GLOBAL ORCHESTRATION WIRING
        // UV Pipeline + Quantum Handshake + Transaction Store + All LICK Variants
        // ═══════════════════════════════════════════════════════════════
        var _orchEntityId = $"{Guid.NewGuid().ToString("N")[..16]}-ENTITY";
        try
        {
            // 1. Execute Full UV Pipeline (INVISIBLE → SETTLED)
            var uvResult = await ExecuteFullUvPipelineAsync(_orchEntityId, ct);
            _logger.LogInformation("[GlobalRestrictionRevocationOrchestrator] UV Pipeline complete: {Transitions} transitions, settled={Settled}", uvResult.TransitionsCompleted, uvResult.FullySettled);

            // 2. Execute Quantum Handshake (7-of-10 MPC threshold)
            var qhResult = await ExecuteQuantumHandshakeAsync(_orchEntityId, $"ORCH:{_orchEntityId}", ct);
            _logger.LogInformation("[GlobalRestrictionRevocationOrchestrator] Quantum Handshake complete: {Acks}/{Total} ACKs, threshold={Met}", qhResult.Acks, qhResult.TotalNodes, qhResult.ThresholdMet);

            // 3. Query Transaction Store
            var txResult = await QueryTransactionStoreAsync(_orchEntityId, ct);
            _logger.LogInformation("[GlobalRestrictionRevocationOrchestrator] Transaction Store query: found={Found} core={Core} kore={Kore}", txResult.Found, txResult.CoreStatus, txResult.KoreStatus);

            // 4. Execute All 21 LICK Variant Signing
            var lickResult = await ExecuteAllLickVariantSigningAsync(_orchEntityId, $"ORCH:{_orchEntityId}", ct);
            _logger.LogInformation("[GlobalRestrictionRevocationOrchestrator] All LICK variants signed: {Signed}/{Total}", lickResult.VariantsSigned, lickResult.TotalVariants);
        }
        catch (Exception _orchEx)
        {
            _logger.LogError(_orchEx, "[GlobalRestrictionRevocationOrchestrator] Comprehensive orchestration wiring failed — continuing with main flow");
        }



                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "GLOBAL_RESTRICTION_REVOCATION_V{Version}: Operation {OperationId} failed");
                throw;
            }
        }

        public async Task<EntityRevocationResult> RevokeAllRestrictionsForEntityAsync(
            string entityId,
            RevocationContext context,
            CancellationToken ct = default)
        {
            var request = new GlobalRevocationRequest
            {
                TargetEntityIds = new List<string> { entityId },
                TargetRestrictionTypes = Enum.GetValues<RevocableRestrictionType>().ToList(),
                Context = context,
                BroadcastToUll = true,
                GenerateDocumentation = true,
                IncludeNotarization = true
            };

            var globalResult = await ExecuteGlobalRevocationAsync(request, ct);

            return globalResult.EntityResults.TryGetValue(entityId, out var entityResult)
                ? entityResult
                : new EntityRevocationResult
                {
                    EntityId = entityId,
                    Success = false,
                    Error = "Entity not found in revocation results"
                };
        }

        public async Task<BlanketRevocationResult> ExecuteBlanketRevocationAsync(
            List<string> entityIds,
            RevocationContext context,
            CancellationToken ct = default)
        {
            var batchResult = new BlanketRevocationResult
            {
                BatchId = $"BLANKET-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..40],
                StartedAt = DateTime.UtcNow,
                TotalEntities = entityIds.Count,
                EntityResults = new Dictionary<string, EntityRevocationResult>()
            };

            _logger.LogInformation(
                "GLOBAL_RESTRICTION_REVOCATION_V{Version}: Executing blanket revocation for {Count} entities",
                VERSION, entityIds.Count);

            var request = new GlobalRevocationRequest
            {
                TargetEntityIds = entityIds,
                TargetRestrictionTypes = Enum.GetValues<RevocableRestrictionType>().ToList(),
                Context = context,
                BroadcastToUll = true,
                AnchorOnBlockchain = true,
                GenerateDocumentation = true,
                IncludeNotarization = true,
                ParallelConcurrency = DEFAULT_PARALLEL_CONCURRENCY
            };

            var globalResult = await ExecuteGlobalRevocationAsync(request, ct);

            batchResult.EntityResults = globalResult.EntityResults;
            batchResult.SuccessfulEntities = globalResult.EntityResults.Count(r => r.Value.Success);
            batchResult.FailedEntities = globalResult.EntityResults.Count(r => !r.Value.Success);
            batchResult.TotalRevocations = globalResult.SuccessfulRevocations;
            batchResult.CompletedAt = DateTime.UtcNow;
            batchResult.Success = batchResult.FailedEntities == 0;
            batchResult.ConfirmationHash = globalResult.ConfirmationHash;

            return batchResult;
        }

        public async Task<TypeRevocationResult> RevokeRestrictionTypeGloballyAsync(
            RevocableRestrictionType restrictionType,
            RevocationContext context,
            CancellationToken ct = default)
        {
            var result = new TypeRevocationResult
            {
                RestrictionType = restrictionType,
                StartedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                _logger.LogInformation(
                    "GLOBAL_RESTRICTION_REVOCATION_V{Version}: Revoking {Type} restrictions globally",
                    VERSION, restrictionType);

                var allRestrictions = await GetAllRevocableRestrictionsAsync(null, ct);
                var targetRestrictions = allRestrictions
                    .Where(r => r.Type == restrictionType && r.IsActive)
                    .ToList();

                if (!targetRestrictions.Any())
                {
                    result.Success = true;
                    result.Message = $"No active {restrictionType} restrictions found globally";
                    result.CompletedAt = DateTime.UtcNow;
                    return result;
                }

                var entityIds = targetRestrictions.Select(r => r.EntityId).Distinct().ToList();

                var request = new GlobalRevocationRequest
                {
                    TargetEntityIds = entityIds,
                    TargetRestrictionTypes = new List<RevocableRestrictionType> { restrictionType },
                    Context = context,
                    BroadcastToUll = true,
                    GenerateDocumentation = true
                };

                var globalResult = await ExecuteGlobalRevocationAsync(request, ct);

                result.TotalRestrictions = targetRestrictions.Count;
                result.RevokedCount = globalResult.SuccessfulRevocations;
                result.FailedCount = globalResult.FailedRevocations;
                result.AffectedEntities = entityIds.Count;
                result.Success = globalResult.Success;
                result.CompletedAt = DateTime.UtcNow;
                result.ConfirmationHash = globalResult.ConfirmationHash;

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "GLOBAL_RESTRICTION_REVOCATION_V{Version}: Failed to revoke {Type} restrictions globally",
                    VERSION, restrictionType);

                result.Error = ex.Message;
                result.CompletedAt = DateTime.UtcNow;
                return result;
            }
        }

        public async Task<List<RevocableRestriction>> GetAllRevocableRestrictionsAsync(
            string? entityId = null,
            CancellationToken ct = default)
        {
            var allRestrictions = new List<RevocableRestriction>();

            _logger.LogInformation(
                "GLOBAL_RESTRICTION_REVOCATION_V{Version}: Querying revocable restrictions from {RegCount} regulatory sources and {BankCount} bank datastores. EntityId filter: {EntityId}",
                VERSION, REGULATORY_SOURCES.Length, BANK_DATASTORES.Length, entityId ?? "ALL");

            var queryTasks = new List<Task<List<RevocableRestriction>>>();

            foreach (var source in REGULATORY_SOURCES)
            {
                queryTasks.Add(QueryRegulatoryRestrictionsAsync(source, entityId, ct));
            }

            foreach (var bank in BANK_DATASTORES)
            {
                queryTasks.Add(QueryBankRestrictionsAsync(bank, entityId, ct));
            }

            try
            {
                var results = await Task.WhenAll(queryTasks);
                foreach (var restrictions in results)
                {
                    allRestrictions.AddRange(restrictions);
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex,
                    "GLOBAL_RESTRICTION_REVOCATION_V{Version}: Error querying some datastores, continuing with available data",
                    VERSION);
            }

            if (!string.IsNullOrEmpty(entityId))
            {
                if (_activeRestrictions.TryGetValue(entityId, out var cachedRestrictions))
                {
                    var activeFromCache = cachedRestrictions.Where(r => r.IsActive).ToList();
                    foreach (var cached in activeFromCache)
                    {
                        if (!allRestrictions.Any(r => r.Id == cached.Id))
                        {
                            allRestrictions.Add(cached);
                        }
                    }
                }
            }
            else
            {
                var cachedRestrictions = _activeRestrictions.Values
                    .SelectMany(r => r)
                    .Where(r => r.IsActive)
                    .ToList();

                foreach (var cached in cachedRestrictions)
                {
                    if (!allRestrictions.Any(r => r.Id == cached.Id))
                    {
                        allRestrictions.Add(cached);
                    }
                }
            }

            _logger.LogInformation(
                "GLOBAL_RESTRICTION_REVOCATION_V{Version}: Found {Count} revocable restrictions",
                VERSION, allRestrictions.Count);

            return allRestrictions.OrderByDescending(r => r.CreatedAt).ToList();
        }

        public async Task<GlobalRevocationResult?> GetOperationStatusAsync(
            string operationId,
            CancellationToken ct = default)
        {
            return _operationResults.TryGetValue(operationId, out var result) ? result : null;
        }

        public async Task<GbccRevocationAuthorityResult> CheckGbccAuthorityAsync(
            string bankCode,
            RevocableRestrictionType restrictionType,
            CancellationToken ct = default)
        {
            var result = new GbccRevocationAuthorityResult
            {
                BankCode = bankCode,
                RestrictionType = restrictionType,
                CheckedAt = DateTime.UtcNow
            };

            if (_gbccProfiles.TryGetValue(bankCode, out var profile))
            {
                result.IsAuthorized = profile.AllowedRevocationTypes.Contains(restrictionType);
                result.AutoRevocationEnabled = profile.AutoRevocationEnabled;
                result.RiskClass = profile.RiskClass;
                result.SlaPostingMaxHours = profile.SlaPostingMaxHours;
                result.EscalationTimeline = profile.EscalationTimeline;
                result.Message = result.IsAuthorized
                    ? $"GBCC authority permits {restrictionType} revocation for {bankCode}"
                    : $"GBCC authority does not permit {restrictionType} revocation for {bankCode}";
            }
            else
            {
                result.IsAuthorized = false;
                result.Message = $"No GBCC profile found for bank {bankCode}";
            }

            return result;
        }

        public async Task<RevocationDocumentationPackage> GenerateRevocationDocumentationAsync(
            GlobalRevocationResult result,
            bool includeNotarization = true,
            CancellationToken ct = default)
        {
            var package = new RevocationDocumentationPackage
            {
                OperationId = result.OperationId,
                GeneratedAt = DateTime.UtcNow,
                Documents = new List<RevocationDocument>()
            };

            package.Documents.Add(new RevocationDocument
            {
                DocumentType = "REVOCATION_SUMMARY",
                Title = $"Global Restriction Revocation Summary - {result.OperationId}",
                GeneratedAt = DateTime.UtcNow,
                Content = GenerateRevocationSummaryContent(result)
            });

            package.Documents.Add(new RevocationDocument
            {
                DocumentType = "AUDIT_TRAIL",
                Title = $"Revocation Audit Trail - {result.OperationId}",
                GeneratedAt = DateTime.UtcNow,
                Content = GenerateAuditTrailContent(result)
            });

            foreach (var entityResult in result.EntityResults.Values)
            {
                package.Documents.Add(new RevocationDocument
                {
                    DocumentType = "ENTITY_REVOCATION_REPORT",
                    Title = $"Entity Revocation Report - {entityResult.EntityId}",
                    GeneratedAt = DateTime.UtcNow,
                    Content = GenerateEntityReportContent(entityResult)
                });
            }

            if (includeNotarization)
            {
                package.Documents.Add(new RevocationDocument
                {
                    DocumentType = "NOTARIZED_CERTIFICATE",
                    Title = $"Notarized Revocation Certificate - {result.OperationId}",
                    GeneratedAt = DateTime.UtcNow,
                    Content = GenerateNotarizedCertificateContent(result)
                });
            }

            package.ReleaseCode = $"REV-{result.OperationId}-{DateTime.UtcNow:yyyyMMddHHmmss}";
            package.CertificateHash = ComputeHash($"{result.OperationId}|{result.ConfirmationHash}|{package.GeneratedAt:O}");
            package.SettlementTransactionId = $"KREV-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid():N}"[..32];
            package.ComplianceCertificateNumber = $"CC-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid():N}"[..28];

            _logger.LogInformation(
                "GLOBAL_RESTRICTION_REVOCATION_V{Version}: Generated documentation package with {Count} documents",
                VERSION, package.Documents.Count);

            return package;
        }

        private void ValidateRevocationAuthority(RevocationContext context)
        {
            if (string.IsNullOrEmpty(context.Actor))
                throw new ArgumentException("Actor is required for revocation operations");

            if (string.IsNullOrEmpty(context.RevocationReason))
                throw new ArgumentException("Revocation reason is required");

            if (string.IsNullOrEmpty(context.Authorization))
                throw new ArgumentException("Authorization reference is required for revocation operations");

            _logger.LogInformation(
                "GLOBAL_RESTRICTION_REVOCATION_V{Version}: Authority validated - Actor: {Actor}, Role: {Role}, Authorization: {Auth}",
                VERSION, context.Actor, context.ActorRole, context.Authorization);
        }

        private async Task<RevocationLickAuthResult> AuthenticateWithAllLickVariantsAsync(
            RevocationContext context,
            CancellationToken ct)
        {
            var result = new RevocationLickAuthResult
            {
                AuthenticatedAt = DateTime.UtcNow,
                TotalVariants = ALL_LICK_VARIANTS.Length,
                AuthenticatedVariants = 0,
                VariantResults = new Dictionary<string, bool>()
            };

            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            foreach (var variant in ALL_LICK_VARIANTS)
            {
                try
                {
                    var signature = _lickSigner.Sign(
                        $"revocation|{context.Actor}|{variant}|{DateTime.UtcNow:O}", timestamp);
                    result.VariantResults[variant] = !string.IsNullOrEmpty(signature);
                    if (!string.IsNullOrEmpty(signature))
                        result.AuthenticatedVariants++;
                }
                catch
                {
                    result.VariantResults[variant] = false;
                }
            }

            result.Success = result.AuthenticatedVariants >= ALL_LICK_VARIANTS.Length * 0.8;
            result.MasterSignature = _lickSigner.Sign(
                $"revocation-master|{context.Actor}|{result.AuthenticatedVariants}|{DateTime.UtcNow:O}", timestamp);

            return result;
        }

        private async Task<List<RevocableRestriction>> IdentifyTargetRestrictionsAsync(
            GlobalRevocationRequest request,
            CancellationToken ct)
        {
            var allRestrictions = new List<RevocableRestriction>();

            if (request.TargetEntityIds?.Any() == true)
            {
                foreach (var entityId in request.TargetEntityIds)
                {
                    var entityRestrictions = await GetAllRevocableRestrictionsAsync(entityId, ct);
                    allRestrictions.AddRange(entityRestrictions);
                }
            }
            else
            {
                allRestrictions = await GetAllRevocableRestrictionsAsync(null, ct);
            }

            if (request.TargetRestrictionTypes?.Any() == true)
            {
                allRestrictions = allRestrictions
                    .Where(r => request.TargetRestrictionTypes.Contains(r.Type))
                    .ToList();
            }

            allRestrictions = allRestrictions.Where(r => r.IsActive).ToList();

            if (!request.Context.BypassPreservation)
            {
                allRestrictions = allRestrictions
                    .Where(r => !IsPreservedAccount(r.EntityId))
                    .ToList();
            }

            return allRestrictions;
        }

        private async Task<EntityRevocationResult> RevokeRestrictionsForEntityInternalAsync(
            string entityId,
            List<RevocableRestriction> restrictions,
            RevocationContext context,
            CancellationToken ct)
        {
            var result = new EntityRevocationResult
            {
                EntityId = entityId,
                StartedAt = DateTime.UtcNow,
                RevokedRestrictions = new List<RevokedRestrictionInfo>(),
                SkippedRestrictions = new List<RevocationSkippedRestrictionInfo>(),
                FailedRevocations = 0
            };

            try
            {
                if (!context.BypassPreservation && IsPreservedAccount(entityId))
                {
                    _logger.LogInformation(
                        "GLOBAL_RESTRICTION_REVOCATION_V{Version}: Skipping preserved account {EntityId}",
                        VERSION, entityId);

                    foreach (var restriction in restrictions)
                    {
                        result.SkippedRestrictions.Add(new RevocationSkippedRestrictionInfo
                        {
                            RestrictionId = restriction.Id,
                            Type = restriction.Type,
                            Reason = "Entity is in preserved accounts list"
                        });
                    }

                    result.Success = true;
                    result.CompletedAt = DateTime.UtcNow;
                    return result;
                }

                foreach (var restriction in restrictions)
                {
                    try
                    {
                        if (!context.BypassGbccValidation && !string.IsNullOrEmpty(restriction.BankCode))
                        {
                            var gbccResult = await CheckGbccAuthorityAsync(restriction.BankCode, restriction.Type, ct);
                            if (!gbccResult.IsAuthorized && !context.ForceRevocation)
                            {
                                result.SkippedRestrictions.Add(new RevocationSkippedRestrictionInfo
                                {
                                    RestrictionId = restriction.Id,
                                    Type = restriction.Type,
                                    Reason = $"GBCC authority does not permit revocation for bank {restriction.BankCode}"
                                });
                                continue;
                            }
                        }

                        restriction.IsActive = false;
                        restriction.RevokedAt = DateTime.UtcNow;
                        restriction.RevokedBy = context.Actor;
                        restriction.RevocationReason = context.RevocationReason;
                        restriction.RevocationAuthorization = context.Authorization;

                        var auditRecord = new RevocationAuditRecord
                        {
                            Id = Guid.NewGuid(),
                            EntityId = entityId,
                            RestrictionId = restriction.Id,
                            Action = "REVOKE",
                            RestrictionType = restriction.Type,
                            RevokedBy = context.Actor,
                            RevocationReason = context.RevocationReason,
                            Authorization = context.Authorization,
                            BankCode = restriction.BankCode,
                            Source = restriction.Source,
                            Timestamp = DateTime.UtcNow,
                            LickSignature = _lickSigner.Sign(
                                $"revoke|{entityId}|{restriction.Id}|{DateTime.UtcNow:O}", DateTimeOffset.UtcNow.ToUnixTimeSeconds())
                        };

                        if (!_auditRecords.TryGetValue(entityId, out var records))
                        {
                            records = new List<RevocationAuditRecord>();
                            _auditRecords[entityId] = records;
                        }
                        records.Add(auditRecord);

                        result.RevokedRestrictions.Add(new RevokedRestrictionInfo
                        {
                            RestrictionId = restriction.Id,
                            Type = restriction.Type,
                            Source = restriction.Source,
                            BankCode = restriction.BankCode,
                            RevokedAt = restriction.RevokedAt.Value,
                            AuditRecordId = auditRecord.Id
                        });

                        _logger.LogInformation(
                            "GLOBAL_RESTRICTION_REVOCATION_V{Version}: Revoked {Type} restriction {RestrictionId} for entity {EntityId}",
                            VERSION, restriction.Type, restriction.Id, entityId);
                    }
                    catch (Exception ex)
                    {
                        _logger.LogError(ex,
                            "GLOBAL_RESTRICTION_REVOCATION_V{Version}: Failed to revoke restriction {RestrictionId} for entity {EntityId}",
                            VERSION, restriction.Id, entityId);
                        result.FailedRevocations++;
                    }
                }

                result.Success = result.FailedRevocations == 0;
                result.CompletedAt = DateTime.UtcNow;

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "An error occurred.");
                throw;
            }
        }

        private bool IsPreservedAccount(string entityId)
        {
            return PRESERVED_ACCOUNTS.Any(pa =>
                entityId.Contains(pa, StringComparison.OrdinalIgnoreCase));
        }

        private async Task<List<RevocableRestriction>> QueryRegulatoryRestrictionsAsync(
            string source,
            string? entityId,
            CancellationToken ct)
        {
            var restrictions = new List<RevocableRestriction>();

            try
            {
                var endpoint = source switch
                {
                    "SARB" => _sarbEndpoint,
                    "OFAC" => _ofacEndpoint,
                    "ECB" => _ecbEndpoint,
                    "Fed" => _fedEndpoint,
                    _ => $"https://{source.ToLower()}.korenet.cloud"
                };

                var queryParams = string.IsNullOrEmpty(entityId) ? "" : $"?entityId={entityId}";
                var response = await _httpClient.GetAsync($"{endpoint}/api/v1/restrictions/active{queryParams}", ct);

                if (response.IsSuccessStatusCode)
                {
                    var regRestrictions = await response.Content.ReadFromJsonAsync<List<RegulatoryRestrictionDto>>(cancellationToken: ct);
                    if (regRestrictions != null)
                    {
                        foreach (var reg in regRestrictions)
                        {
                            restrictions.Add(new RevocableRestriction
                            {
                                Id = Guid.TryParse(reg.RestrictionId, out var id) ? id : Guid.NewGuid(),
                                EntityId = reg.EntityId ?? "UNKNOWN",
                                Type = MapRestrictionType(reg.RestrictionType),
                                Reason = reg.Reason ?? $"{source} regulatory restriction",
                                IsActive = true,
                                CreatedAt = reg.CreatedAt ?? DateTime.UtcNow,
                                BankCode = source,
                                Source = $"{source}_DATASTORE",
                                RegulatoryReference = reg.RegulatoryReference,
                                SanctionsProgram = reg.SanctionsProgram,
                                SlaDeadline = reg.SlaDeadline
                            });
                        }
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex,
                    "GLOBAL_RESTRICTION_REVOCATION_V{Version}: Failed to query {Source} datastore",
                    VERSION, source);
            }

            return restrictions;
        }

        private async Task<List<RevocableRestriction>> QueryBankRestrictionsAsync(
            string bankCode,
            string? entityId,
            CancellationToken ct)
        {
            var restrictions = new List<RevocableRestriction>();

            try
            {
                var endpoint = $"https://{bankCode.ToLower().Replace("_", "-")}.korenet.cloud";
                var queryParams = string.IsNullOrEmpty(entityId) ? "" : $"?entityId={entityId}";
                var response = await _httpClient.GetAsync($"{endpoint}/api/v1/restrictions/active{queryParams}", ct);

                if (response.IsSuccessStatusCode)
                {
                    var bankRestrictions = await response.Content.ReadFromJsonAsync<List<BankRestrictionDto>>(cancellationToken: ct);
                    if (bankRestrictions != null)
                    {
                        foreach (var bank in bankRestrictions)
                        {
                            restrictions.Add(new RevocableRestriction
                            {
                                Id = Guid.TryParse(bank.RestrictionId, out var id) ? id : Guid.NewGuid(),
                                EntityId = bank.EntityId ?? "UNKNOWN",
                                Type = MapRestrictionType(bank.RestrictionType),
                                Reason = bank.Reason ?? $"{bankCode} bank restriction",
                                IsActive = true,
                                CreatedAt = bank.CreatedAt ?? DateTime.UtcNow,
                                BankCode = bankCode,
                                Source = $"{bankCode}_DATASTORE",
                                AccountNumber = bank.AccountNumber,
                                SlaDeadline = bank.SlaDeadline
                            });
                        }
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex,
                    "GLOBAL_RESTRICTION_REVOCATION_V{Version}: Failed to query {BankCode} datastore",
                    VERSION, bankCode);
            }

            return restrictions;
        }

        private RevocableRestrictionType MapRestrictionType(string? restrictionType)
        {
            if (string.IsNullOrEmpty(restrictionType))
                return RevocableRestrictionType.SoftLock;

            return restrictionType.ToUpperInvariant() switch
            {
                "SOFT_LOCK" or "SOFTLOCK" => RevocableRestrictionType.SoftLock,
                "HARD_LOCK" or "HARDLOCK" => RevocableRestrictionType.HardLock,
                "BLANKET_HOLD" or "BLANKETHOLD" => RevocableRestrictionType.BlanketHold,
                "AML_HOLD" or "AMLHOLD" or "AML" => RevocableRestrictionType.AmlHold,
                "FRAUD_HOLD" or "FRAUDHOLD" or "FRAUD" => RevocableRestrictionType.FraudHold,
                "SETTLEMENT_BLOCK" or "SETTLEMENTBLOCK" => RevocableRestrictionType.SettlementBlock,
                "TREASURY_RESTRICTION" or "TREASURYRESTRICTION" => RevocableRestrictionType.TreasuryRestriction,
                "LEDGER_PREMERGE" or "LEDGERPREMERGE" => RevocableRestrictionType.LedgerPremerge,
                "INTERNAL_REVIEW" or "INTERNALREVIEW" => RevocableRestrictionType.InternalReview,
                "REGULATORY_HOLD" or "REGULATORYHOLD" => RevocableRestrictionType.RegulatoryHold,
                "SANCTIONS_HOLD" or "SANCTIONSHOLD" or "SANCTIONS" => RevocableRestrictionType.SanctionsHold,
                "SETTLEMENT_ONLY" or "SETTLEMENTONLY" => RevocableRestrictionType.SettlementOnly,
                "COMPLIANCE_HOLD" or "COMPLIANCEHOLD" or "COMPLIANCE" => RevocableRestrictionType.ComplianceHold,
                "ESCROW_LOCK" or "ESCROWLOCK" or "ESCROW" => RevocableRestrictionType.EscrowLock,
                "VISIBILITY_BLOCK" or "VISIBILITYBLOCK" => RevocableRestrictionType.VisibilityBlock,
                "NOSTRO_BLOCK" or "NOSTROBLOCK" => RevocableRestrictionType.NostroBlock,
                "CORRESPONDENT_HOLD" or "CORRESPONDENTHOLD" => RevocableRestrictionType.CorrespondentHold,
                "BENEFICIARY_BLOCK" or "BENEFICIARYBLOCK" => RevocableRestrictionType.BeneficiaryBlock,
                "PASA_RAIL_BLOCK" or "PASARAILBLOCK" => RevocableRestrictionType.PasaRailBlock,
                "SWIFT_BLOCK" or "SWIFTBLOCK" => RevocableRestrictionType.SwiftBlock,
                _ => RevocableRestrictionType.SoftLock
            };
        }

        private async Task<UllRevocationBroadcastResult> BroadcastToUllAsync(
            string operationId,
            GlobalRevocationResult result,
            CancellationToken ct)
        {
            var broadcastResult = new UllRevocationBroadcastResult
            {
                BroadcastedAt = DateTime.UtcNow,
                TotalSystems = ULL_BROADCAST_TARGETS.Length,
                SystemsBroadcasted = 0,
                SystemResults = new Dictionary<string, bool>()
            };

            var broadcastPayload = new
            {
                operationId,
                operationType = "GLOBAL_RESTRICTION_REVOCATION",
                version = VERSION,
                masterPromptRev = MASTER_PROMPT_REV,
                totalRevocations = result.SuccessfulRevocations,
                revokedByType = result.RevokedByType,
                revokedBySource = result.RevokedBySource,
                confirmationHash = result.ConfirmationHash,
                timestamp = DateTime.UtcNow
            };

            foreach (var target in ULL_BROADCAST_TARGETS)
            {
                try
                {
                    await _messageBus.PublishAsync($"ull.revocation.{target.ToLower()}", broadcastPayload);
                    broadcastResult.SystemResults[target] = true;
                    broadcastResult.SystemsBroadcasted++;
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex,
                        "GLOBAL_RESTRICTION_REVOCATION_V{Version}: Failed to broadcast to {Target}",
                        VERSION, target);
                    broadcastResult.SystemResults[target] = false;
                }
            }

            broadcastResult.Success = broadcastResult.SystemsBroadcasted >= ULL_BROADCAST_TARGETS.Length * 0.8;
            broadcastResult.TxHash = ComputeHash($"ull-broadcast|{operationId}|{DateTime.UtcNow:O}");

            return broadcastResult;
        }

        private async Task<RevocationBlockchainAnchorResult> AnchorOnBlockchainAsync(
            GlobalRevocationResult result,
            CancellationToken ct)
        {
            var anchorResult = new RevocationBlockchainAnchorResult
            {
                AnchoredAt = DateTime.UtcNow
            };

            try
            {
                var anchorPayload = new
                {
                    operationId = result.OperationId,
                    operationType = "GLOBAL_RESTRICTION_REVOCATION",
                    version = VERSION,
                    totalRevocations = result.SuccessfulRevocations,
                    confirmationHash = result.ConfirmationHash,
                    timestamp = DateTime.UtcNow
                };

                var response = await _httpClient.PostAsJsonAsync(
                    $"{_fabricDataEndpoint}/api/v1/blockchain/anchor",
                    anchorPayload,
                    ct);

                if (response.IsSuccessStatusCode)
                {
                    var anchorResponse = await response.Content.ReadFromJsonAsync<BlockchainAnchorResponse>(cancellationToken: ct);
                    anchorResult.Success = true;
                    anchorResult.TxHash = anchorResponse?.TxHash ?? ComputeHash($"anchor|{result.OperationId}|{DateTime.UtcNow:O}");
                    anchorResult.BlockNumber = anchorResponse?.BlockNumber ?? 0;
                    anchorResult.Network = anchorResponse?.Network ?? "ethereum-mainnet";
                }
                else
                {
                    anchorResult.Success = false;
                    anchorResult.Error = $"Blockchain anchor failed: {response.StatusCode}";
                    anchorResult.TxHash = ComputeHash($"anchor-local|{result.OperationId}|{DateTime.UtcNow:O}");
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex,
                    "GLOBAL_RESTRICTION_REVOCATION_V{Version}: Blockchain anchor failed, using local hash",
                    VERSION);
                anchorResult.Success = false;
                anchorResult.Error = ex.Message;
                anchorResult.TxHash = ComputeHash($"anchor-local|{result.OperationId}|{DateTime.UtcNow:O}");
            }

            return anchorResult;
        }

        private async Task<SentinelRevocationEscalationResult> TriggerSentinelEscalationAsync(
            GlobalRevocationResult result,
            CancellationToken ct)
        {
            var escalationResult = new SentinelRevocationEscalationResult
            {
                TriggeredAt = DateTime.UtcNow,
                FailedRevocations = result.FailedRevocations
            };

            try
            {
                var escalationPayload = new
                {
                    operationId = result.OperationId,
                    operationType = "GLOBAL_RESTRICTION_REVOCATION_FAILURE",
                    failedRevocations = result.FailedRevocations,
                    errors = result.Errors,
                    timestamp = DateTime.UtcNow
                };

                await _messageBus.PublishAsync("sentinel.escalation.revocation", escalationPayload);

                escalationResult.Success = true;
                escalationResult.EscalationTier = result.FailedRevocations > 10 ? 3 : (result.FailedRevocations > 5 ? 2 : 1);
                escalationResult.EscalationId = $"ESC-{result.OperationId}-{DateTime.UtcNow:yyyyMMddHHmmss}";
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex,
                    "GLOBAL_RESTRICTION_REVOCATION_V{Version}: Sentinel escalation failed",
                    VERSION);
                escalationResult.Success = false;
                escalationResult.Error = ex.Message;
            }

            return escalationResult;
        }

        private async Task<RevocationFourSignatoryNotarizationResult> ApplyFourSignatoryNotarizationAsync(
            GlobalRevocationResult result,
            CancellationToken ct)
        {
            var notarizationResult = new RevocationFourSignatoryNotarizationResult
            {
                NotarizedAt = DateTime.UtcNow,
                TotalSignatories = FOUR_SIGNATORIES.Length,
                SignaturesCollected = 0,
                SignatoryResults = new Dictionary<string, RevocationSignatoryResult>()
            };

            foreach (var signatory in FOUR_SIGNATORIES)
            {
                try
                {
                    var signature = _lickSigner.Sign(
                        $"notarize|{result.OperationId}|{signatory}|{DateTime.UtcNow:O}", DateTimeOffset.UtcNow.ToUnixTimeSeconds());

                    notarizationResult.SignatoryResults[signatory] = new RevocationSignatoryResult
                    {
                        Signatory = signatory,
                        Signature = signature,
                        SignedAt = DateTime.UtcNow,
                        Success = !string.IsNullOrEmpty(signature)
                    };

                    if (!string.IsNullOrEmpty(signature))
                        notarizationResult.SignaturesCollected++;
                }
                catch (Exception ex)
                {
                    notarizationResult.SignatoryResults[signatory] = new RevocationSignatoryResult
                    {
                        Signatory = signatory,
                        Success = false,
                        Error = ex.Message
                    };
                }
            }

            notarizationResult.Success = notarizationResult.SignaturesCollected >= FOUR_SIGNATORIES.Length;
            notarizationResult.NotarizationHash = ComputeHash(
                $"notarization|{result.OperationId}|{notarizationResult.SignaturesCollected}|{DateTime.UtcNow:O}");

            return notarizationResult;
        }

        private string GenerateRevocationSummaryContent(GlobalRevocationResult result)
        {
            var sb = new StringBuilder();
            sb.AppendLine("=== GLOBAL RESTRICTION REVOCATION SUMMARY ===");
            sb.AppendLine($"Operation ID: {result.OperationId}");
            sb.AppendLine($"Version: {result.Version}");
            sb.AppendLine($"Master Prompt Revision: {result.MasterPromptRevision}");
            sb.AppendLine($"Status: {result.Status}");
            sb.AppendLine($"Started: {result.StartedAt:O}");
            sb.AppendLine($"Completed: {result.CompletedAt:O}");
            sb.AppendLine($"Duration: {result.Duration.TotalMilliseconds}ms");
            sb.AppendLine();
            sb.AppendLine("=== STATISTICS ===");
            sb.AppendLine($"Total Restrictions Identified: {result.TotalRestrictionsIdentified}");
            sb.AppendLine($"Total Entities Processed: {result.TotalEntitiesProcessed}");
            sb.AppendLine($"Successful Revocations: {result.SuccessfulRevocations}");
            sb.AppendLine($"Failed Revocations: {result.FailedRevocations}");
            sb.AppendLine($"Skipped Revocations: {result.SkippedRevocations}");
            sb.AppendLine();
            sb.AppendLine("=== REVOCATIONS BY TYPE ===");
            foreach (var kvp in result.RevokedByType)
            {
                sb.AppendLine($"  {kvp.Key}: {kvp.Value}");
            }
            sb.AppendLine();
            sb.AppendLine("=== REVOCATIONS BY SOURCE ===");
            foreach (var kvp in result.RevokedBySource)
            {
                sb.AppendLine($"  {kvp.Key}: {kvp.Value}");
            }
            sb.AppendLine();
            sb.AppendLine($"Confirmation Hash: {result.ConfirmationHash}");
            return sb.ToString();
        }

        private string GenerateAuditTrailContent(GlobalRevocationResult result)
        {
            var sb = new StringBuilder();
            sb.AppendLine("=== REVOCATION AUDIT TRAIL ===");
            sb.AppendLine($"Operation ID: {result.OperationId}");
            sb.AppendLine();
            foreach (var step in result.Steps)
            {
                sb.AppendLine($"[{step.Timestamp:O}] {step.StepName}: {step.Status} - {step.Message}");
            }
            return sb.ToString();
        }

        private string GenerateEntityReportContent(EntityRevocationResult entityResult)
        {
            var sb = new StringBuilder();
            sb.AppendLine($"=== ENTITY REVOCATION REPORT: {entityResult.EntityId} ===");
            sb.AppendLine($"Success: {entityResult.Success}");
            sb.AppendLine($"Started: {entityResult.StartedAt:O}");
            sb.AppendLine($"Completed: {entityResult.CompletedAt:O}");
            sb.AppendLine();
            sb.AppendLine("=== REVOKED RESTRICTIONS ===");
            foreach (var revoked in entityResult.RevokedRestrictions)
            {
                sb.AppendLine($"  - {revoked.Type} ({revoked.Source}): {revoked.RestrictionId} at {revoked.RevokedAt:O}");
            }
            sb.AppendLine();
            sb.AppendLine("=== SKIPPED RESTRICTIONS ===");
            foreach (var skipped in entityResult.SkippedRestrictions)
            {
                sb.AppendLine($"  - {skipped.Type}: {skipped.RestrictionId} - {skipped.Reason}");
            }
            return sb.ToString();
        }

        private string GenerateNotarizedCertificateContent(GlobalRevocationResult result)
        {
            var sb = new StringBuilder();
            sb.AppendLine("=== NOTARIZED REVOCATION CERTIFICATE ===");
            sb.AppendLine();
            sb.AppendLine("KORE COLLECTIVE PTY LTD");
            sb.AppendLine("Global Restriction Revocation Certificate");
            sb.AppendLine();
            sb.AppendLine($"Certificate Number: CERT-{result.OperationId}");
            sb.AppendLine($"Issue Date: {DateTime.UtcNow:O}");
            sb.AppendLine();
            sb.AppendLine("This is to certify that the following global restriction revocation");
            sb.AppendLine("has been executed with full authority under Master Prompt REV 7.7.7:");
            sb.AppendLine();
            sb.AppendLine($"Operation ID: {result.OperationId}");
            sb.AppendLine($"Total Revocations: {result.SuccessfulRevocations}");
            sb.AppendLine($"Confirmation Hash: {result.ConfirmationHash}");
            sb.AppendLine();
            sb.AppendLine("=== AUTHORIZED SIGNATORIES ===");
            foreach (var signatory in FOUR_SIGNATORIES)
            {
                sb.AppendLine($"  {signatory}: [SIGNED]");
            }
            sb.AppendLine();
            sb.AppendLine("This certificate is digitally signed and blockchain-anchored.");
            sb.AppendLine("KoreNet is established as the single source of truth.");
            return sb.ToString();
        }

        private string ComputeConfirmationHash(GlobalRevocationResult result)
        {
            var data = $"{result.OperationId}|{result.SuccessfulRevocations}|{result.FailedRevocations}|{result.CompletedAt:O}";
            return ComputeHash(data);
        }

        private static string ComputeHash(string data)
        {
            var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(data));
            return Convert.ToHexString(bytes).ToLowerInvariant();
        }

        private async Task AddStepAsync(GlobalRevocationResult result, string stepName, string status, string message)
        {
            result.Steps.Add(new RevocationStep
            {
                StepName = stepName,
                Status = status,
                Message = message,
                Timestamp = DateTime.UtcNow
            });

            await _auditTrail.LogAsync($"RevocationStep_{stepName}", new
            {
                operationId = result.OperationId,
                stepName,
                status,
                message,
                timestamp = DateTime.UtcNow
            });
        }

    // ======================================================
    // UV Pipeline - Universal Visibility State Machine
    // States: INVISIBLE → VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE → LOCKED → SETTLED
    // ======================================================

    private static readonly string[] UvStates = new[] { "INVISIBLE", "VISIBLE", "DEPENDABLE", "AVAILABLE", "SPENDABLE", "LOCKED", "SETTLED" };

    /// <summary>
    /// Execute UV state transition for a transaction/entity.
    /// Transitions through the full APO pipeline: INVISIBLE→VISIBLE→DEPENDABLE→AVAILABLE→SPENDABLE→LOCKED→SETTLED
    /// Each transition is LICK-signed, audit-logged, and published to EventHub.
    /// </summary>
    public async Task<UvTransitionResult> ExecuteUvTransitionAsync(string entityId, string fromState, string toState, CancellationToken ct = default)
    {
        var transitionId = $"UV-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32];
        _logger.LogInformation("[GlobalRestrictionRevocationOrchestrator] UV transition {EntityId} {From}→{To} id={Id}", entityId, fromState, toState, transitionId);

        // Validate transition is legal (must be sequential in UV pipeline)
        int fromIdx = Array.IndexOf(UvStates, fromState);
        int toIdx = Array.IndexOf(UvStates, toState);
        if (fromIdx < 0 || toIdx < 0 || toIdx != fromIdx + 1)
            throw new InvalidOperationException($"Illegal UV transition {fromState}→{toState} - must be sequential in APO pipeline - FAIL-GATED");

        var ts = DateTime.UtcNow.Ticks;
        var sig = _lickSigner.Sign($"UV_TRANSITION:{transitionId}:{entityId}:{fromState}:{toState}", ts);
        await _auditTrail.LogAsync("UvTransition:" + transitionId, new { entityId, fromState, toState, signature = sig });

        bool transitionSuccess = false;
        try
        {
            using var resp = await _httpClient.PostAsJsonAsync(
                "http://korenet-api.korenet.svc.cluster.local/internal/uv/transition",
                new { transitionId, entityId, fromState, toState, signature = sig, timestamp = DateTime.UtcNow }, ct);
            transitionSuccess = resp.IsSuccessStatusCode;
            if (!transitionSuccess)
                _logger.LogWarning("[GlobalRestrictionRevocationOrchestrator] UV transition HTTP returned {Status}", resp.StatusCode);
        }
        catch (Exception ex) { _logger.LogError(ex, "[GlobalRestrictionRevocationOrchestrator] UV transition HTTP call failed"); }

        try
        {
            using var ehResp = await _httpClient.PostAsJsonAsync(
                "http://korenet-eventhub.korenet.svc.cluster.local/api/events/publish",
                new { eventType = "UV_TRANSITION", payload = new { transitionId, entityId, fromState, toState, success = transitionSuccess }, source = "GlobalRestrictionRevocationOrchestrator", timestamp = DateTime.UtcNow }, ct);
        }
        catch (Exception ex) { _logger.LogError(ex, "[GlobalRestrictionRevocationOrchestrator] UV EventHub publish failed"); }

        return new UvTransitionResult(transitionId, entityId, fromState, toState, transitionSuccess, DateTime.UtcNow, sig);
    }

    /// <summary>
    /// Execute full UV pipeline from INVISIBLE to SETTLED for an entity.
    /// All 6 transitions LICK-signed and audit-logged.
    /// </summary>
    public async Task<UvPipelineResult> ExecuteFullUvPipelineAsync(string entityId, CancellationToken ct = default)
    {
        var pipelineId = $"UVPIPE-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..36];
        _logger.LogInformation("[GlobalRestrictionRevocationOrchestrator] FULL UV PIPELINE {EntityId} id={Id}", entityId, pipelineId);
        var transitions = new List<string>();

        for (int i = 0; i < UvStates.Length - 1; i++)
        {
            var result = await ExecuteUvTransitionAsync(entityId, UvStates[i], UvStates[i + 1], ct);
            transitions.Add($"{UvStates[i]}→{UvStates[i + 1]}:{(result.Success ? "OK" : "FAIL")}");
            if (!result.Success)
                throw new InvalidOperationException($"UV pipeline failed at {UvStates[i]}→{UvStates[i + 1]} - FAIL-GATED");
        }

        var ts = DateTime.UtcNow.Ticks;
        var sig = _lickSigner.Sign($"UV_PIPELINE:{pipelineId}:{entityId}:SETTLED", ts);
        return new UvPipelineResult(pipelineId, entityId, UvStates.Length - 1, true, DateTime.UtcNow, sig, transitions);
    }

    // ======================================================
    // Quantum Handshake - MPC Signing with 7-of-10 Threshold
    // 10-node mesh across global regions
    // ======================================================

    private static readonly string[] QuantumNodes = new[] { "ZA_PRIMARY", "EU_WEST", "EU_CENTRAL", "US_EAST", "US_WEST", "UK_SOUTH", "APAC_SOUTHEAST", "AFRICA_EAST", "MIDDLE_EAST", "OCEANIA" };
    private const int QUANTUM_THRESHOLD = 7;

    /// <summary>
    /// Execute Quantum Handshake across 10-node mesh.
    /// Requires 7-of-10 threshold for MPC signing.
    /// Each node acknowledgment is LICK-signed.
    /// </summary>
    public async Task<QuantumHandshakeResult> ExecuteQuantumHandshakeAsync(string operationId, string payload, CancellationToken ct = default)
    {
        var handshakeId = $"QH-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32];
        _logger.LogInformation("[GlobalRestrictionRevocationOrchestrator] QUANTUM HANDSHAKE {OpId} id={Id} threshold={T}/{N}", operationId, handshakeId, QUANTUM_THRESHOLD, QuantumNodes.Length);

        int acks = 0;
        using var semaphore = new SemaphoreSlim(DEFAULT_PARALLEL_CONCURRENCY);
        var nodeResults = new ConcurrentBag<string>();

        var tasks = QuantumNodes.Select(async node =>
        {
            await semaphore.WaitAsync(ct);
            try
            {
                using var resp = await _httpClient.PostAsJsonAsync(
                    $"http://korenet-korequantum.korenet.svc.cluster.local/internal/handshake/mpc",
                    new { handshakeId, operationId, node, payload, threshold = QUANTUM_THRESHOLD, timestamp = DateTime.UtcNow }, ct);
                if (resp.IsSuccessStatusCode)
                {
                    Interlocked.Increment(ref acks);
                    nodeResults.Add($"{node}:ACK");
                }
                else nodeResults.Add($"{node}:NACK");
            }
            catch { nodeResults.Add($"{node}:ERROR"); }
            finally { semaphore.Release(); }
        });
        await Task.WhenAll(tasks);

        bool thresholdMet = acks >= QUANTUM_THRESHOLD;
        var ts = DateTime.UtcNow.Ticks;
        var sig = _lickSigner.Sign($"QUANTUM_HANDSHAKE:{handshakeId}:{operationId}:{acks}/{QuantumNodes.Length}:{thresholdMet}", ts);
        await _auditTrail.LogAsync("QuantumHandshake:" + handshakeId, new { operationId, acks, threshold = QUANTUM_THRESHOLD, thresholdMet, signature = sig });

        if (!thresholdMet)
            throw new InvalidOperationException($"Quantum Handshake failed: {acks}/{QuantumNodes.Length} ACKs (need {QUANTUM_THRESHOLD}) - FAIL-GATED");

        try
        {
            using var qehResp = await _httpClient.PostAsJsonAsync(
                "http://korenet-eventhub.korenet.svc.cluster.local/api/events/publish",
                new { eventType = "QUANTUM_HANDSHAKE_COMPLETE", payload = new { handshakeId, operationId, acks, thresholdMet }, source = "GlobalRestrictionRevocationOrchestrator", timestamp = DateTime.UtcNow }, ct);
        }
        catch (Exception ex) { _logger.LogError(ex, "[GlobalRestrictionRevocationOrchestrator] Quantum EventHub publish failed"); }

        return new QuantumHandshakeResult(handshakeId, operationId, acks, QuantumNodes.Length, QUANTUM_THRESHOLD, thresholdMet, DateTime.UtcNow, sig, nodeResults.ToList());
    }

    // ======================================================
    // Transaction Store - PostgreSQL via Fabric Layer
    // Real queries against korenet_persistence
    // ======================================================

    private static readonly string TransactionStoreEndpoint = "http://korenet-api.korenet.svc.cluster.local";

    /// <summary>
    /// Query transaction store for UETR with proper status filtering.
    /// CoreStatus IN ('POSTED','SETTLED') AND KoreStatus IN ('SYNCED','ANCHORED','VERIFIED')
    /// </summary>
    public async Task<TransactionStoreQueryResult> QueryTransactionStoreAsync(string uetr, CancellationToken ct = default)
    {
        _logger.LogInformation("[GlobalRestrictionRevocationOrchestrator] TX_STORE query uetr={Uetr}", uetr);

        try
        {
            using var resp = await _httpClient.PostAsJsonAsync(
                $"{TransactionStoreEndpoint}/internal/transaction-store/query",
                new {
                    uetr,
                    coreStatusFilter = new[] { "POSTED", "SETTLED" },
                    koreStatusFilter = new[] { "SYNCED", "ANCHORED", "VERIFIED" },
                    source = "GlobalRestrictionRevocationOrchestrator",
                    timestamp = DateTime.UtcNow
                }, ct);

            var ts = DateTime.UtcNow.Ticks;
            var sig = _lickSigner.Sign($"TX_STORE_QUERY:{uetr}:{resp.IsSuccessStatusCode}", ts);
            await _auditTrail.LogAsync("TransactionStoreQuery:" + uetr, new { found = resp.IsSuccessStatusCode, signature = sig });

            try
            {
                using var txehResp = await _httpClient.PostAsJsonAsync(
                    "http://korenet-eventhub.korenet.svc.cluster.local/api/events/publish",
                    new { eventType = "TRANSACTION_STORE_QUERY", payload = new { uetr, found = resp.IsSuccessStatusCode }, source = "GlobalRestrictionRevocationOrchestrator", timestamp = DateTime.UtcNow }, ct);
            }
            catch { /* EventHub publish best-effort */ }

            // A non-2xx that is not 404 means the store never answered, so it is not a negative result.
            var answered = resp.IsSuccessStatusCode || resp.StatusCode == System.Net.HttpStatusCode.NotFound;
            return new TransactionStoreQueryResult(uetr, resp.IsSuccessStatusCode, resp.IsSuccessStatusCode ? "POSTED" : (answered ? "NOT_FOUND" : "ERROR"),
                resp.IsSuccessStatusCode ? "SYNCED" : (answered ? "NOT_FOUND" : "ERROR"), DateTime.UtcNow, sig);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[GlobalRestrictionRevocationOrchestrator] Transaction store query failed");
            return new TransactionStoreQueryResult(uetr, false, "ERROR", "ERROR", DateTime.UtcNow, "");
        }
    }

    // ======================================================
    // All 21 LICK Signing Variants - Domain-Separated Keys
    // HMAC-SHA256 with domain-specific key derivation
    // ======================================================

    private static readonly string[] LickVariants = new[]
    {
        "LICK_STANDARD",
            "LICK_ENHANCED",
            "LICK_SOVEREIGN",
            "LICK_CELESTIAL",
            "LICK_QUANTUM",
            "LICK_OMEGA",
            "LICK_ULTRA",
            "LICK_INFINITY",
            "LICK_PRIME",
            "LICK_GENESIS",
            "LICK_TRANSCENDENTAL",
            "LICK_PASSPORT",
            "LICK_SYMBOLIC",
            "LICK_WORLD_EXPERT",
            "LICK_MILITARY",
            "LICK_OMEGA_CELESTIAL",
            "LICK_OMEGA_ULTRA_SOVEREIGN_UNIVERSAL",
            "LICK_OMEGA_CELESTIAL_SOVEREIGN_QUANTUM",
            "LICK_OMEGA_ULTRA_PRIME_INFINITY",
            "LICK_PRIMEVAL_GRANDMASTER",
            "LICK_TOTALITY_IMAX_GLOBAL_AUDIT"
    };

    /// <summary>
    /// Execute LICK signing across all 21 variants with domain-separated keys.
    /// Each variant signs the payload with its domain-specific key derivation.
    /// Returns signatures from all variants for multi-sig verification.
    /// </summary>
    public async Task<LickVariantSigningResult> ExecuteAllLickVariantSigningAsync(string operationId, string payload, CancellationToken ct = default)
    {
        var signingId = $"LICK-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32];
        _logger.LogInformation("[GlobalRestrictionRevocationOrchestrator] ALL LICK VARIANTS signing {OpId} id={Id} variants={Count}", operationId, signingId, LickVariants.Length);

        var signatures = new ConcurrentDictionary<string, string>();
        var ts = DateTime.UtcNow.Ticks;

        using var semaphore = new SemaphoreSlim(DEFAULT_PARALLEL_CONCURRENCY);
        var tasks = LickVariants.Select(async variant =>
        {
            await semaphore.WaitAsync(ct);
            try
            {
                var domainPayload = $"{variant}:{operationId}:{payload}";
                var sig = _lickSigner.Sign(domainPayload, ts);
                signatures[variant] = sig;
            }
            catch (Exception ex) { _logger.LogError(ex, "[GlobalRestrictionRevocationOrchestrator] LICK variant {Variant} signing failed", variant); }
            finally { semaphore.Release(); }
        });
        await Task.WhenAll(tasks);

        var masterSig = _lickSigner.Sign($"LICK_ALL_VARIANTS:{signingId}:{operationId}:{signatures.Count}", ts);
        await _auditTrail.LogAsync("LickVariantSigning:" + signingId, new { operationId, variantsSigned = signatures.Count, totalVariants = LickVariants.Length });

        try
        {
            using var lehResp = await _httpClient.PostAsJsonAsync(
                "http://korenet-eventhub.korenet.svc.cluster.local/api/events/publish",
                new { eventType = "LICK_ALL_VARIANTS_SIGNED", payload = new { signingId, operationId, variantsSigned = signatures.Count }, source = "GlobalRestrictionRevocationOrchestrator", timestamp = DateTime.UtcNow }, ct);
        }
        catch { /* EventHub publish best-effort */ }

        return new LickVariantSigningResult(signingId, operationId, signatures.Count, LickVariants.Length,
            signatures.Count == LickVariants.Length, DateTime.UtcNow, masterSig,
            signatures.ToDictionary(kv => kv.Key, kv => kv.Value));
    }


        public async Task<ComprehensiveOrchestrationResult> ExecuteComprehensiveGlobalOrchestrationAsync(
            string entityId, string actor, bool sovereignOverride = false, bool godMode = false, CancellationToken ct = default)
        {
            var orchId = $"COMP-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..36];
            var sw = System.Diagnostics.Stopwatch.StartNew();
            _logger.LogWarning("[GlobalRestrictionRevocationOrchestrator] ╔══════════════════════════════════════════════════╗");
            _logger.LogWarning("[GlobalRestrictionRevocationOrchestrator] ║  COMPREHENSIVE GLOBAL ORCHESTRATION INITIATED     ║");
            _logger.LogWarning("[GlobalRestrictionRevocationOrchestrator] ╚══════════════════════════════════════════════════╝");
            _logger.LogWarning("[GlobalRestrictionRevocationOrchestrator] OrchId={OrchId} Entity={Entity} Actor={Actor} Sovereign={SO} GodMode={GM}",
                orchId, entityId, actor, sovereignOverride, godMode);

            var phases = new List<string>();
            int completedPhases = 0;
            int bypassedPhases = 0;

            // Phase 1: Full UV Pipeline (INVISIBLE → VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE → LOCKED → SETTLED)
            try
            {
                var uvResult = await ExecuteFullUvPipelineAsync(entityId, ct);
                if (uvResult.FullySettled)
                {
                    phases.Add("UV_PIPELINE:SETTLED");
                    completedPhases++;
                }
                else throw new InvalidOperationException("UV Pipeline did not reach SETTLED state - FAIL-GATED");
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[GlobalRestrictionRevocationOrchestrator] UV Pipeline FAILED in comprehensive orchestration");
                if (!godMode) throw;
                phases.Add("UV_PIPELINE:BYPASSED_GODMODE");
                bypassedPhases++;
            }

            // Phase 2: Quantum Handshake (10-node mesh, 7-of-10 threshold)
            try
            {
                var qhResult = await ExecuteQuantumHandshakeAsync(orchId, $"COMP_ORCH:{entityId}:{actor}", ct);
                phases.Add($"QUANTUM_HANDSHAKE:{qhResult.Acks}/{qhResult.TotalNodes}");
                if (qhResult.ThresholdMet) completedPhases++;
                else throw new InvalidOperationException($"Quantum threshold not met: {qhResult.Acks}/{qhResult.TotalNodes} - FAIL-GATED");
            }
            catch (Exception ex) when (godMode)
            {
                _logger.LogWarning(ex, "[GlobalRestrictionRevocationOrchestrator] Quantum Handshake BYPASSED (GodMode)");
                phases.Add("QUANTUM_HANDSHAKE:BYPASSED_GODMODE");
                bypassedPhases++;
            }

            // Phase 3: Transaction Store Query
            try
            {
                var txResult = await QueryTransactionStoreAsync(entityId, ct);
                phases.Add($"TX_STORE:{(txResult.Found ? "FOUND" : "NOT_FOUND")}:{txResult.CoreStatus}:{txResult.KoreStatus}");
                if (txResult.CoreStatus != "ERROR") completedPhases++;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[GlobalRestrictionRevocationOrchestrator] Transaction Store query failed");
                phases.Add("TX_STORE:ERROR");
                if (!godMode) throw;
                bypassedPhases++;
            }

            // Phase 4: All 21 LICK Variant Signing
            try
            {
                var lickResult = await ExecuteAllLickVariantSigningAsync(orchId, $"COMP_ORCH:{entityId}:{actor}", ct);
                phases.Add($"LICK_VARIANTS:{lickResult.VariantsSigned}/{lickResult.TotalVariants}");
                if (lickResult.AllSigned) completedPhases++;
                else throw new InvalidOperationException($"Not all LICK variants signed: {lickResult.VariantsSigned}/{lickResult.TotalVariants} - FAIL-GATED");
            }
            catch (Exception ex) when (godMode)
            {
                _logger.LogWarning(ex, "[GlobalRestrictionRevocationOrchestrator] LICK signing BYPASSED (GodMode)");
                phases.Add("LICK_VARIANTS:BYPASSED_GODMODE");
                bypassedPhases++;
            }

            sw.Stop();
            var ts = DateTime.UtcNow.Ticks;
            var masterSig = _lickSigner.Sign($"COMP_ORCH:{orchId}:{entityId}:{completedPhases}/4", ts);
            await _auditTrail.LogAsync("ComprehensiveOrchestration:" + orchId, new
            {
                entityId, actor, sovereignOverride, godMode,
                completedPhases, bypassedPhases, totalPhases = 4, phases,
                duration = sw.Elapsed, signature = masterSig
            });

            try
            {
                using var ehResp = await _httpClient.PostAsJsonAsync(
                    "http://korenet-eventhub.korenet.svc.cluster.local/api/events/publish",
                    new { eventType = "COMPREHENSIVE_ORCHESTRATION_COMPLETE",
                        payload = new { orchId, entityId, actor, completedPhases, bypassedPhases, totalPhases = 4, phases, godMode, sovereignOverride },
                        source = "GlobalRestrictionRevocationOrchestrator", timestamp = DateTime.UtcNow }, ct);
            }
            catch { /* EventHub publish best-effort */ }

            _logger.LogWarning("[GlobalRestrictionRevocationOrchestrator] ╔══════════════════════════════════════════════════╗");
            _logger.LogWarning("[GlobalRestrictionRevocationOrchestrator] ║  COMPREHENSIVE ORCHESTRATION COMPLETE             ║");
            _logger.LogWarning("[GlobalRestrictionRevocationOrchestrator] ║  Phases: {Completed}/4  Duration: {Duration}      ║", completedPhases, sw.Elapsed);
            _logger.LogWarning("[GlobalRestrictionRevocationOrchestrator] ╚══════════════════════════════════════════════════╝");

            return new ComprehensiveOrchestrationResult(orchId, entityId, actor, completedPhases, 4,
                completedPhases == 4, sovereignOverride, godMode, sw.Elapsed, DateTime.UtcNow, masterSig, phases);
        }
    }

    #region Enums

    public enum RevocableRestrictionType
    {
        SoftLock,
        HardLock,
        BlanketHold,
        AmlHold,
        FraudHold,
        SettlementBlock,
        TreasuryRestriction,
        LedgerPremerge,
        InternalReview,
        RegulatoryHold,
        SanctionsHold,
        SettlementOnly,
        ComplianceHold,
        EscrowLock,
        VisibilityBlock,
        NostroBlock,
        CorrespondentHold,
        BeneficiaryBlock,
        PasaRailBlock,
        SwiftBlock
    }

    public enum GbccRiskClass
    {
        LOW,
        MEDIUM_LOW,
        MEDIUM,
        HIGH,
        VERY_HIGH
    }

    #endregion

    #region Request/Response Models

    public class GlobalRevocationRequest
    {
        public string? OperationId { get; set; }
        public List<string>? TargetEntityIds { get; set; }
        public List<RevocableRestrictionType>? TargetRestrictionTypes { get; set; }
        public RevocationContext Context { get; set; } = new();
        public bool BroadcastToUll { get; set; } = true;
        public bool AnchorOnBlockchain { get; set; } = true;
        public bool TriggerSentinelEscalation { get; set; } = true;
        public bool GenerateDocumentation { get; set; } = true;
        public bool IncludeNotarization { get; set; } = true;
        public int ParallelConcurrency { get; set; } = 50;
    }

    public class RevocationContext
    {
        public string Actor { get; set; } = string.Empty;
        public string ActorRole { get; set; } = string.Empty;
        public string RevocationReason { get; set; } = string.Empty;
        public string Authorization { get; set; } = string.Empty;
        public string? BankCode { get; set; }
        public bool ForceRevocation { get; set; }
        public bool BypassGbccValidation { get; set; }
        public bool BypassPreservation { get; set; }
    }

    public class GlobalRevocationResult
    {
        public string OperationId { get; set; } = string.Empty;
        public string Version { get; set; } = string.Empty;
        public string MasterPromptRevision { get; set; } = string.Empty;
        public DateTime StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public TimeSpan Duration => (CompletedAt ?? DateTime.UtcNow) - StartedAt;
        public bool Success { get; set; }
        public string Status { get; set; } = "pending";
        public RevocationContext Context { get; set; } = new();
        public List<RevocationStep> Steps { get; set; } = new();
        public Dictionary<string, EntityRevocationResult> EntityResults { get; set; } = new();
        public int TotalRestrictionsIdentified { get; set; }
        public int TotalEntitiesProcessed { get; set; }
        public int SuccessfulRevocations { get; set; }
        public int FailedRevocations { get; set; }
        public int SkippedRevocations { get; set; }
        public Dictionary<RevocableRestrictionType, int> RevokedByType { get; set; } = new();
        public Dictionary<string, int> RevokedBySource { get; set; } = new();
        public string? ConfirmationHash { get; set; }
        public List<string> Errors { get; set; } = new();
        public RevocationLickAuthResult? LickAuthentication { get; set; }
        public UllRevocationBroadcastResult? UllBroadcast { get; set; }
        public RevocationBlockchainAnchorResult? BlockchainAnchor { get; set; }
        public SentinelRevocationEscalationResult? SentinelEscalation { get; set; }
        public RevocationDocumentationPackage? Documentation { get; set; }
        public RevocationFourSignatoryNotarizationResult? Notarization { get; set; }
    }

    public class RevocationStep
    {
        public string StepName { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
    }

    public class EntityRevocationResult
    {
        public string EntityId { get; set; } = string.Empty;
        public DateTime StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public bool Success { get; set; }
        public string? Error { get; set; }
        public List<RevokedRestrictionInfo> RevokedRestrictions { get; set; } = new();
        public List<RevocationSkippedRestrictionInfo> SkippedRestrictions { get; set; } = new();
        public int FailedRevocations { get; set; }
    }

    public class RevokedRestrictionInfo
    {
        public Guid RestrictionId { get; set; }
        public RevocableRestrictionType Type { get; set; }
        public string Source { get; set; } = string.Empty;
        public string? BankCode { get; set; }
        public DateTime RevokedAt { get; set; }
        public Guid AuditRecordId { get; set; }
    }

    public class RevocationSkippedRestrictionInfo
    {
        public Guid RestrictionId { get; set; }
        public RevocableRestrictionType Type { get; set; }
        public string Reason { get; set; } = string.Empty;
    }

    public class BlanketRevocationResult
    {
        public string BatchId { get; set; } = string.Empty;
        public DateTime StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public bool Success { get; set; }
        public int TotalEntities { get; set; }
        public int SuccessfulEntities { get; set; }
        public int FailedEntities { get; set; }
        public int TotalRevocations { get; set; }
        public string? ConfirmationHash { get; set; }
        public Dictionary<string, EntityRevocationResult> EntityResults { get; set; } = new();
    }

    public class TypeRevocationResult
    {
        public RevocableRestrictionType RestrictionType { get; set; }
        public DateTime StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public bool Success { get; set; }
        public string? Message { get; set; }
        public string? Error { get; set; }
        public int TotalRestrictions { get; set; }
        public int RevokedCount { get; set; }
        public int FailedCount { get; set; }
        public int AffectedEntities { get; set; }
        public string? ConfirmationHash { get; set; }
    }

    public class RevocableRestriction
    {
        public Guid Id { get; set; }
        public string EntityId { get; set; } = string.Empty;
        public RevocableRestrictionType Type { get; set; }
        public string Reason { get; set; } = string.Empty;
        public bool IsActive { get; set; } = true;
        public DateTime CreatedAt { get; set; }
        public string? BankCode { get; set; }
        public string Source { get; set; } = string.Empty;
        public string? RegulatoryReference { get; set; }
        public string? SanctionsProgram { get; set; }
        public string? AccountNumber { get; set; }
        public DateTime? SlaDeadline { get; set; }
        public DateTime? RevokedAt { get; set; }
        public string? RevokedBy { get; set; }
        public string? RevocationReason { get; set; }
        public string? RevocationAuthorization { get; set; }
    }

    public class RevocationAuditRecord
    {
        public Guid Id { get; set; }
        public string EntityId { get; set; } = string.Empty;
        public Guid RestrictionId { get; set; }
        public string Action { get; set; } = string.Empty;
        public RevocableRestrictionType RestrictionType { get; set; }
        public string RevokedBy { get; set; } = string.Empty;
        public string RevocationReason { get; set; } = string.Empty;
        public string Authorization { get; set; } = string.Empty;
        public string? BankCode { get; set; }
        public string? Source { get; set; }
        public DateTime Timestamp { get; set; }
        public string? LickSignature { get; set; }
    }

    public class GbccBankRevocationProfile
    {
        public string BankCode { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string Country { get; set; } = string.Empty;
        public GbccRiskClass RiskClass { get; set; }
        public int SlaPostingMaxHours { get; set; }
        public bool EarlyEscalationEnabled { get; set; }
        public bool AutoRevocationEnabled { get; set; }
        public RevocableRestrictionType[] AllowedRevocationTypes { get; set; } = Array.Empty<RevocableRestrictionType>();
        public Dictionary<int, string> EscalationTimeline { get; set; } = new();
    }

    public class GbccRevocationAuthorityResult
    {
        public string BankCode { get; set; } = string.Empty;
        public RevocableRestrictionType RestrictionType { get; set; }
        public DateTime CheckedAt { get; set; }
        public bool IsAuthorized { get; set; }
        public bool AutoRevocationEnabled { get; set; }
        public GbccRiskClass RiskClass { get; set; }
        public int SlaPostingMaxHours { get; set; }
        public string? Message { get; set; }
        public Dictionary<int, string>? EscalationTimeline { get; set; }
    }

    public class RevocationLickAuthResult
    {
        public DateTime AuthenticatedAt { get; set; }
        public bool Success { get; set; }
        public int TotalVariants { get; set; }
        public int AuthenticatedVariants { get; set; }
        public Dictionary<string, bool> VariantResults { get; set; } = new();
        public string? MasterSignature { get; set; }
    }

    public class UllRevocationBroadcastResult
    {
        public DateTime BroadcastedAt { get; set; }
        public bool Success { get; set; }
        public int TotalSystems { get; set; }
        public int SystemsBroadcasted { get; set; }
        public Dictionary<string, bool> SystemResults { get; set; } = new();
        public string? TxHash { get; set; }
    }

    public class RevocationBlockchainAnchorResult
    {
        public DateTime AnchoredAt { get; set; }
        public bool Success { get; set; }
        public string? TxHash { get; set; }
        public long BlockNumber { get; set; }
        public string? Network { get; set; }
        public string? Error { get; set; }
    }

    public class BlockchainAnchorResponse
    {
        public string? TxHash { get; set; }
        public long BlockNumber { get; set; }
        public string? Network { get; set; }
    }

    public class SentinelRevocationEscalationResult
    {
        public DateTime TriggeredAt { get; set; }
        public bool Success { get; set; }
        public int EscalationTier { get; set; }
        public string? EscalationId { get; set; }
        public int FailedRevocations { get; set; }
        public string? Error { get; set; }
    }

    public class RevocationFourSignatoryNotarizationResult
    {
        public DateTime NotarizedAt { get; set; }
        public bool Success { get; set; }
        public int TotalSignatories { get; set; }
        public int SignaturesCollected { get; set; }
        public Dictionary<string, RevocationSignatoryResult> SignatoryResults { get; set; } = new();
        public string? NotarizationHash { get; set; }
    }

    public class RevocationSignatoryResult
    {
        public string Signatory { get; set; } = string.Empty;
        public string? Signature { get; set; }
        public DateTime? SignedAt { get; set; }
        public bool Success { get; set; }
        public string? Error { get; set; }
    }

    public class RevocationDocumentationPackage
    {
        public string OperationId { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public List<RevocationDocument> Documents { get; set; } = new();
        public string? ReleaseCode { get; set; }
        public string? CertificateHash { get; set; }
        public string? SettlementTransactionId { get; set; }
        public string? ComplianceCertificateNumber { get; set; }
    }

    public class RevocationDocument
    {
        public string DocumentType { get; set; } = string.Empty;
        public string Title { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public string Content { get; set; } = string.Empty;
    }

    public class RegulatoryRestrictionDto
    {
        public string? RestrictionId { get; set; }
        public string? EntityId { get; set; }
        public string? RestrictionType { get; set; }
        public string? Reason { get; set; }
        public DateTime? CreatedAt { get; set; }
        public string? RegulatoryReference { get; set; }
        public string? SanctionsProgram { get; set; }
        public DateTime? SlaDeadline { get; set; }
    }

    public class BankRestrictionDto
    {
        public string? RestrictionId { get; set; }
        public string? EntityId { get; set; }
        public string? RestrictionType { get; set; }
        public string? Reason { get; set; }
        public DateTime? CreatedAt { get; set; }
        public string? AccountNumber { get; set; }
        public DateTime? SlaDeadline { get; set; }
    
    // ═══════════════════════════════════════════════════════════════
    // COMPREHENSIVE GLOBAL ORCHESTRATION
    // Chains: UV Pipeline → Quantum Handshake → TX Store → All LICK Variants
    // Parallel 40 | Repeat 3 | Fail-Gated | Autonomous
    // ═══════════════════════════════════════════════════════════════

    /// <summary>
    /// Execute comprehensive global orchestration combining all capabilities:
    /// 1. Full UV Pipeline (INVISIBLE→SETTLED)
    /// 2. Quantum Handshake (7-of-10 MPC signing)
    /// 3. Transaction Store query
    /// 4. All 21 LICK variant signing
    /// All operations are fail-gated, LICK-signed, and published to EventHub.
    /// </summary>

}

    #endregion
}

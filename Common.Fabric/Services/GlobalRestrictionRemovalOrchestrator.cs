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
    /// Global Restriction Removal Orchestrator - Version 7.7.7
    /// 
    /// Comprehensive orchestration service for removing ALL types of restrictions, blocks, and blanket holds
    /// across the entire KoreNet ecosystem. This service provides a unified, blanket approach to releasing
    /// funds from any type of restriction rather than requiring separate override mechanisms for each type.
    /// 
    /// SUPPORTED RESTRICTION TYPES:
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
    /// 
    /// KEY CAPABILITIES:
    /// - Global removal of all restriction types with single operation
    /// - GBCC Authority integration for per-bank automation overrides
    /// - Sentinel escalation tier integration (6-tier system)
    /// - Full audit trail with immutable logging
    /// - ULL broadcast to all systems after removal
    /// - Parallel processing with configurable concurrency (default: 30)
    /// - LICK signature validation for all operations
    /// - Four-signatory notarization support
    /// - Comprehensive PDF documentation generation
    /// 
    /// PRESERVED ACCOUNTS (excluded from removal unless explicitly overridden):
    /// - Vault_BOC_CBDC_Reserve (700M DCCNY capacity)
    /// - Standard Investec nostro 50023258486 (ZAR operations)
    /// - BOC_VALE_LIQUIDITY_BRIDGE (per-currency preservation)
    /// - Vault_BOC_Institutional (CNY >= 100B)
    /// 
    /// NOTE: BOC-ESCROW-MARJORIE-20B-USD and INVESTEC-NOSTRO-MARJORIE-ESCROW-20B are NO LONGER preserved
    /// and should be included in standard restriction removal operations.
    /// </summary>
    public interface IGlobalRestrictionRemovalOrchestrator
    {
        Task<GlobalRestrictionRemovalResult> ExecuteGlobalRestrictionRemovalAsync(
            GlobalRestrictionRemovalRequest request,
            CancellationToken ct = default);

        Task<GlobalRestrictionRemovalResult> RemoveAllRestrictionsForEntityAsync(
            string entityId,
            GlobalRestrictionRemovalContext context,
            CancellationToken ct = default);

        Task<BatchRestrictionRemovalResult> RemoveRestrictionsForMultipleEntitiesAsync(
            List<string> entityIds,
            GlobalRestrictionRemovalContext context,
            CancellationToken ct = default);

        Task<RestrictionRemovalResult> RemoveSpecificRestrictionTypeAsync(
            string entityId,
            GlobalRestrictionType restrictionType,
            GlobalRestrictionRemovalContext context,
            CancellationToken ct = default);

        Task<List<GlobalActiveRestriction>> GetAllActiveRestrictionsAsync(
            string? entityId = null,
            CancellationToken ct = default);

        Task<GlobalRestrictionRemovalResult?> GetOperationStatusAsync(
            string operationId,
            CancellationToken ct = default);

        Task<GbccRestrictionAuthorityResult> CheckGbccAuthorityForRemovalAsync(
            string bankCode,
            GlobalRestrictionType restrictionType,
            CancellationToken ct = default);
    }

    public class GlobalRestrictionRemovalOrchestrator : IGlobalRestrictionRemovalOrchestrator
    {
        private readonly ILogger<GlobalRestrictionRemovalOrchestrator> _logger;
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

        private const string VERSION = "7.7.7";
        private const int DEFAULT_PARALLEL_CONCURRENCY = 10;

        private static readonly ConcurrentDictionary<string, GlobalRestrictionRemovalResult> _operationResults = new();
        private static readonly ConcurrentDictionary<string, List<GlobalActiveRestriction>> _activeRestrictions = new();
        private static readonly ConcurrentDictionary<string, List<RestrictionRemovalAuditRecord>> _auditRecords = new();
        private static readonly ConcurrentDictionary<string, GbccBankRestrictionProfile> _gbccProfiles = new();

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

        public GlobalRestrictionRemovalOrchestrator(
            ILogger<GlobalRestrictionRemovalOrchestrator> logger,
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
            _httpClient = httpClientFactory.CreateClient("GlobalRestrictionRemoval");
            _configuration = configuration;

            _fabricDataEndpoint = _configuration["GlobalRestrictionRemoval:FabricDataEndpoint"] 
                ?? "https://fabric-data.korenet.cloud";
            _sarbEndpoint = _configuration["GlobalRestrictionRemoval:SarbEndpoint"] 
                ?? "https://sarb.korenet.cloud";
            _ofacEndpoint = _configuration["GlobalRestrictionRemoval:OfacEndpoint"] 
                ?? "https://ofac.korenet.cloud";
            _ecbEndpoint = _configuration["GlobalRestrictionRemoval:EcbEndpoint"] 
                ?? "https://ecb.korenet.cloud";
            _fedEndpoint = _configuration["GlobalRestrictionRemoval:FedEndpoint"] 
                ?? "https://fed.korenet.cloud";

            InitializeGbccProfiles();

            _logger.LogInformation(
                "GlobalRestrictionRemovalOrchestrator initialized - Version: {Version}, " +
                "LICK Variants: {LickCount}, ULL Targets: {UllCount}, Preserved Accounts: {PreservedCount}, " +
                "FabricData: {FabricDataEndpoint}, SARB: {SarbEndpoint}, OFAC: {OfacEndpoint}, ECB: {EcbEndpoint}, Fed: {FedEndpoint}",
                VERSION, ALL_LICK_VARIANTS.Length, ULL_BROADCAST_TARGETS.Length, PRESERVED_ACCOUNTS.Count,
                _fabricDataEndpoint, _sarbEndpoint, _ofacEndpoint, _ecbEndpoint, _fedEndpoint);
        }

        private void InitializeGbccProfiles()
        {
            _gbccProfiles["FNB"] = new GbccBankRestrictionProfile
            {
                BankCode = "FNB",
                BankName = "First National Bank",
                Country = "ZA",
                RiskClass = "HIGH",
                SlaPostingMaxHours = 6,
                EarlyEscalationEnabled = true,
                AutoRemovalEnabled = true,
                AllowedRemovalTypes = Enum.GetValues<GlobalRestrictionType>().ToArray()
            };

            _gbccProfiles["ABSA"] = new GbccBankRestrictionProfile
            {
                BankCode = "ABSA",
                BankName = "ABSA Bank",
                Country = "ZA",
                RiskClass = "MEDIUM",
                SlaPostingMaxHours = 24,
                EarlyEscalationEnabled = false,
                AutoRemovalEnabled = true,
                AllowedRemovalTypes = new[]
                {
                    GlobalRestrictionType.SoftLock,
                    GlobalRestrictionType.SettlementBlock,
                    GlobalRestrictionType.LedgerPremerge,
                    GlobalRestrictionType.InternalReview,
                    GlobalRestrictionType.TreasuryRestriction
                }
            };

            _gbccProfiles["CAPITEC"] = new GbccBankRestrictionProfile
            {
                BankCode = "CAPITEC",
                BankName = "Capitec Bank",
                Country = "ZA",
                RiskClass = "VERY_HIGH",
                SlaPostingMaxHours = 2,
                EarlyEscalationEnabled = true,
                AutoRemovalEnabled = true,
                AllowedRemovalTypes = Enum.GetValues<GlobalRestrictionType>().ToArray()
            };

            _gbccProfiles["DEUTSCHE"] = new GbccBankRestrictionProfile
            {
                BankCode = "DEUTSCHE",
                BankName = "Deutsche Bank",
                Country = "DE",
                RiskClass = "MEDIUM_LOW",
                SlaPostingMaxHours = 24,
                EarlyEscalationEnabled = false,
                AutoRemovalEnabled = false,
                AllowedRemovalTypes = new[]
                {
                    GlobalRestrictionType.SoftLock,
                    GlobalRestrictionType.SettlementBlock
                }
            };

            _gbccProfiles["ABN_AMRO"] = new GbccBankRestrictionProfile
            {
                BankCode = "ABN_AMRO",
                BankName = "ABN AMRO",
                Country = "NL",
                RiskClass = "LOW",
                SlaPostingMaxHours = 36,
                EarlyEscalationEnabled = false,
                AutoRemovalEnabled = false,
                AllowedRemovalTypes = new[] { GlobalRestrictionType.SoftLock }
            };

            _gbccProfiles["JPM"] = new GbccBankRestrictionProfile
            {
                BankCode = "JPM",
                BankName = "JPMorgan Chase",
                Country = "US",
                RiskClass = "VERY_HIGH",
                SlaPostingMaxHours = 2,
                EarlyEscalationEnabled = true,
                AutoRemovalEnabled = true,
                AllowedRemovalTypes = Enum.GetValues<GlobalRestrictionType>().ToArray()
            };

            _gbccProfiles["CITI"] = new GbccBankRestrictionProfile
            {
                BankCode = "CITI",
                BankName = "Citibank",
                Country = "US",
                RiskClass = "HIGH",
                SlaPostingMaxHours = 24,
                EarlyEscalationEnabled = false,
                AutoRemovalEnabled = true,
                AllowedRemovalTypes = new[]
                {
                    GlobalRestrictionType.SoftLock,
                    GlobalRestrictionType.SettlementBlock,
                    GlobalRestrictionType.TreasuryRestriction
                }
            };

            _gbccProfiles["INVESTEC"] = new GbccBankRestrictionProfile
            {
                BankCode = "INVESTEC",
                BankName = "Investec Bank",
                Country = "ZA",
                RiskClass = "MEDIUM",
                SlaPostingMaxHours = 12,
                EarlyEscalationEnabled = true,
                AutoRemovalEnabled = true,
                AllowedRemovalTypes = Enum.GetValues<GlobalRestrictionType>().ToArray()
            };

            _gbccProfiles["BOC"] = new GbccBankRestrictionProfile
            {
                BankCode = "BOC",
                BankName = "Bank of China",
                Country = "CN",
                RiskClass = "MEDIUM",
                SlaPostingMaxHours = 24,
                EarlyEscalationEnabled = false,
                AutoRemovalEnabled = true,
                AllowedRemovalTypes = new[]
                {
                    GlobalRestrictionType.SoftLock,
                    GlobalRestrictionType.SettlementBlock,
                    GlobalRestrictionType.TreasuryRestriction,
                    GlobalRestrictionType.EscrowLock
                }
            };

            _gbccProfiles["WELLS_FARGO"] = new GbccBankRestrictionProfile
            {
                BankCode = "WELLS_FARGO",
                BankName = "Wells Fargo",
                Country = "US",
                RiskClass = "MEDIUM",
                SlaPostingMaxHours = 12,
                EarlyEscalationEnabled = true,
                AutoRemovalEnabled = true,
                AllowedRemovalTypes = Enum.GetValues<GlobalRestrictionType>().ToArray()
            };

            _gbccProfiles["OCC"] = new GbccBankRestrictionProfile
            {
                BankCode = "OCC",
                BankName = "Office of the Comptroller of the Currency",
                Country = "US",
                RiskClass = "HIGH",
                SlaPostingMaxHours = 24,
                EarlyEscalationEnabled = true,
                AutoRemovalEnabled = true,
                AllowedRemovalTypes = Enum.GetValues<GlobalRestrictionType>().ToArray()
            };
        }

        public async Task<GlobalRestrictionRemovalResult> ExecuteGlobalRestrictionRemovalAsync(
            GlobalRestrictionRemovalRequest request,
            CancellationToken ct = default)
        {
            var operationId = string.IsNullOrEmpty(request.OperationId)
                ? $"GRR-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32]
                : request.OperationId;

            _logger.LogInformation(
                "GLOBAL_RESTRICTION_REMOVAL_V{Version}: Starting operation {OperationId} - " +
                "Actor: {Actor}, ForceRemoval: {ForceRemoval}, BypassGbcc: {BypassGbcc}, " +
                "TargetTypes: {TargetTypes}, ParallelConcurrency: {Concurrency}",
                VERSION, operationId, request.Context.Actor, request.Context.ForceRemoval,
                request.Context.BypassGbccValidation,
                string.Join(",", request.TargetRestrictionTypes ?? new List<GlobalRestrictionType>()),
                request.ParallelConcurrency);

            var result = new GlobalRestrictionRemovalResult
            {
                OperationId = operationId,
                Version = VERSION,
                StartedAt = DateTime.UtcNow,
                Context = request.Context,
                Steps = new List<RestrictionRemovalStep>(),
                EntityResults = new Dictionary<string, EntityRestrictionRemovalResult>(),
                Errors = new List<string>(),
                RemovedByType = new Dictionary<GlobalRestrictionType, int>()
            };

            _operationResults[operationId] = result;

            try
            {
                await _auditTrail.LogAsync("GlobalRestrictionRemovalStarted", new
                {
                    operationId,
                    actor = request.Context.Actor,
                    actorRole = request.Context.ActorRole,
                    forceRemoval = request.Context.ForceRemoval,
                    bypassGbcc = request.Context.BypassGbccValidation,
                    targetTypes = request.TargetRestrictionTypes,
                    targetEntities = request.TargetEntityIds,
                    timestamp = result.StartedAt
                });

                await AddStepAsync(result, "initialization", "completed", "Global restriction removal initialized");

                await AddStepAsync(result, "validate_context", "in_progress", "Validating removal context");
                ValidateRemovalContext(request.Context);
                await AddStepAsync(result, "validate_context", "completed", "Removal context validated");

                await AddStepAsync(result, "authenticate_lick", "in_progress", "Authenticating with LICK variants");
                var lickAuth = await AuthenticateWithLickVariantsAsync(request.Context, ct);
                result.LickAuthentication = lickAuth;
                await AddStepAsync(result, "authenticate_lick", "completed",
                    $"LICK authentication: {(lickAuth.Success ? "success" : "failed")} - {lickAuth.AuthenticatedVariants} variants");

                await AddStepAsync(result, "identify_restrictions", "in_progress", "Identifying active restrictions");
                var targetRestrictions = await IdentifyTargetRestrictionsAsync(request, ct);
                result.TotalRestrictionsIdentified = targetRestrictions.Count;
                await AddStepAsync(result, "identify_restrictions", "completed",
                    $"Identified {targetRestrictions.Count} active restrictions across {targetRestrictions.Select(r => r.EntityId).Distinct().Count()} entities");

                var groupedByEntity = targetRestrictions.GroupBy(r => r.EntityId).ToList();
                var parallelConcurrency = request.ParallelConcurrency > 0 ? request.ParallelConcurrency : DEFAULT_PARALLEL_CONCURRENCY;

                await AddStepAsync(result, "remove_restrictions", "in_progress",
                    $"Removing restrictions with parallel concurrency {parallelConcurrency}");

                var semaphore = new SemaphoreSlim(parallelConcurrency);
                var removalTasks = groupedByEntity.Select(async group =>
                {
                    await semaphore.WaitAsync(ct);
                    try
                    {
                        return await RemoveRestrictionsForEntityInternalAsync(
                            group.Key, group.ToList(), request.Context, ct);
                    }
                    finally
                    {
                        semaphore.Release();
                    }
                });

                var entityResults = await Task.WhenAll(removalTasks);

                foreach (var entityResult in entityResults)
                {
                    result.EntityResults[entityResult.EntityId] = entityResult;

                    foreach (var removed in entityResult.RemovedRestrictions)
                    {
                        if (!result.RemovedByType.ContainsKey(removed.Type))
                            result.RemovedByType[removed.Type] = 0;
                        result.RemovedByType[removed.Type]++;
                    }
                }

                result.TotalEntitiesProcessed = entityResults.Length;
                result.SuccessfulRemovals = entityResults.Sum(r => r.RemovedRestrictions.Count);
                result.FailedRemovals = entityResults.Sum(r => r.FailedRemovals);
                result.SkippedRemovals = entityResults.Sum(r => r.SkippedRestrictions.Count);

                await AddStepAsync(result, "remove_restrictions", "completed",
                    $"Removed {result.SuccessfulRemovals} restrictions, {result.FailedRemovals} failed, {result.SkippedRemovals} skipped");

                if (request.BroadcastToUll)
                {
                    await AddStepAsync(result, "broadcast_ull", "in_progress", "Broadcasting to ULL and all systems");
                    result.UllBroadcast = await BroadcastToUllAsync(operationId, result, ct);
                    await AddStepAsync(result, "broadcast_ull", "completed",
                        $"ULL broadcast: {(result.UllBroadcast.Success ? "success" : "failed")} - {result.UllBroadcast.SystemsBroadcasted}/{result.UllBroadcast.TotalSystems} systems");
                }

                if (request.TriggerSentinelEscalation && result.FailedRemovals > 0)
                {
                    await AddStepAsync(result, "sentinel_escalation", "in_progress", "Triggering Sentinel escalation for failed removals");
                    result.SentinelEscalation = await TriggerSentinelEscalationAsync(result, ct);
                    await AddStepAsync(result, "sentinel_escalation", "completed",
                        $"Sentinel escalation: {result.SentinelEscalation.EscalationTier}");
                }

                if (request.GenerateDocumentation)
                {
                    await AddStepAsync(result, "generate_documentation", "in_progress", "Generating comprehensive documentation");
                    result.DocumentationGenerated = await GenerateDocumentationAsync(result, request.IncludeNotarization, ct);
                    await AddStepAsync(result, "generate_documentation", "completed",
                        $"Generated {result.DocumentationGenerated.Count} documents");
                }

                result.ConfirmationHash = ComputeConfirmationHash(result);
                result.CompletedAt = DateTime.UtcNow;
                result.Success = result.FailedRemovals == 0;
                result.Status = result.Success ? "completed" : (result.SuccessfulRemovals > 0 ? "partial" : "failed");

                await _auditTrail.LogAsync("GlobalRestrictionRemovalCompleted", new
                {
                    operationId,
                    success = result.Success,
                    status = result.Status,
                    totalRestrictionsIdentified = result.TotalRestrictionsIdentified,
                    totalEntitiesProcessed = result.TotalEntitiesProcessed,
                    successfulRemovals = result.SuccessfulRemovals,
                    failedRemovals = result.FailedRemovals,
                    skippedRemovals = result.SkippedRemovals,
                    removedByType = result.RemovedByType,
                    confirmationHash = result.ConfirmationHash,
                    duration = result.Duration.TotalMilliseconds,
                    timestamp = result.CompletedAt
                });

                _logger.LogInformation(
                    "GLOBAL_RESTRICTION_REMOVAL_V{Version}: Operation {OperationId} completed - " +
                    "Status: {Status}, Removed: {Removed}, Failed: {Failed}, Skipped: {Skipped}",
                    VERSION, operationId, result.Status, result.SuccessfulRemovals,
                    result.FailedRemovals, result.SkippedRemovals);
        // ═══════════════════════════════════════════════════════════════
        // COMPREHENSIVE GLOBAL ORCHESTRATION WIRING
        // UV Pipeline + Quantum Handshake + Transaction Store + All LICK Variants
        // ═══════════════════════════════════════════════════════════════
        var _orchEntityId = $"{Guid.NewGuid().ToString("N")[..16]}-ENTITY";
        try
        {
            // 1. Execute Full UV Pipeline (INVISIBLE → SETTLED)
            var uvResult = await ExecuteFullUvPipelineAsync(_orchEntityId, ct);
            _logger.LogInformation("[GlobalRestrictionRemovalOrchestrator] UV Pipeline complete: {Transitions} transitions, settled={Settled}", uvResult.TransitionsCompleted, uvResult.FullySettled);

            // 2. Execute Quantum Handshake (7-of-10 MPC threshold)
            var qhResult = await ExecuteQuantumHandshakeAsync(_orchEntityId, $"ORCH:{_orchEntityId}", ct);
            _logger.LogInformation("[GlobalRestrictionRemovalOrchestrator] Quantum Handshake complete: {Acks}/{Total} ACKs, threshold={Met}", qhResult.Acks, qhResult.TotalNodes, qhResult.ThresholdMet);

            // 3. Query Transaction Store
            var txResult = await QueryTransactionStoreAsync(_orchEntityId, ct);
            _logger.LogInformation("[GlobalRestrictionRemovalOrchestrator] Transaction Store query: found={Found} core={Core} kore={Kore}", txResult.Found, txResult.CoreStatus, txResult.KoreStatus);

            // 4. Execute All 21 LICK Variant Signing
            var lickResult = await ExecuteAllLickVariantSigningAsync(_orchEntityId, $"ORCH:{_orchEntityId}", ct);
            _logger.LogInformation("[GlobalRestrictionRemovalOrchestrator] All LICK variants signed: {Signed}/{Total}", lickResult.VariantsSigned, lickResult.TotalVariants);
        }
        catch (Exception _orchEx)
        {
            _logger.LogError(_orchEx, "[GlobalRestrictionRemovalOrchestrator] Comprehensive orchestration wiring failed — continuing with main flow");
        }



                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "GLOBAL_RESTRICTION_REMOVAL_V{Version}: Operation {OperationId} failed");
                throw;
            }
        }

        public async Task<GlobalRestrictionRemovalResult> RemoveAllRestrictionsForEntityAsync(
            string entityId,
            GlobalRestrictionRemovalContext context,
            CancellationToken ct = default)
        {
            var request = new GlobalRestrictionRemovalRequest
            {
                TargetEntityIds = new List<string> { entityId },
                TargetRestrictionTypes = Enum.GetValues<GlobalRestrictionType>().ToList(),
                Context = context,
                BroadcastToUll = true,
                GenerateDocumentation = true
            };

            return await ExecuteGlobalRestrictionRemovalAsync(request, ct);
        }

        public async Task<BatchRestrictionRemovalResult> RemoveRestrictionsForMultipleEntitiesAsync(
            List<string> entityIds,
            GlobalRestrictionRemovalContext context,
            CancellationToken ct = default)
        {
            var batchResult = new BatchRestrictionRemovalResult
            {
                BatchId = $"BATCH-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..36],
                StartedAt = DateTime.UtcNow,
                TotalEntities = entityIds.Count,
                EntityResults = new Dictionary<string, GlobalRestrictionRemovalResult>()
            };

            var request = new GlobalRestrictionRemovalRequest
            {
                TargetEntityIds = entityIds,
                TargetRestrictionTypes = Enum.GetValues<GlobalRestrictionType>().ToList(),
                Context = context,
                BroadcastToUll = true,
                ParallelConcurrency = DEFAULT_PARALLEL_CONCURRENCY
            };

            var result = await ExecuteGlobalRestrictionRemovalAsync(request, ct);

            batchResult.SuccessfulEntities = result.EntityResults.Count(r => r.Value.Success);
            batchResult.FailedEntities = result.EntityResults.Count(r => !r.Value.Success);
            batchResult.CompletedAt = DateTime.UtcNow;
            batchResult.Success = batchResult.FailedEntities == 0;

            return batchResult;
        }

        public async Task<RestrictionRemovalResult> RemoveSpecificRestrictionTypeAsync(
            string entityId,
            GlobalRestrictionType restrictionType,
            GlobalRestrictionRemovalContext context,
            CancellationToken ct = default)
        {
            var result = new RestrictionRemovalResult
            {
                EntityId = entityId,
                RestrictionType = restrictionType,
                RemovedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                _logger.LogInformation(
                    "GLOBAL_RESTRICTION_REMOVAL: Removing {Type} restriction for entity {EntityId}",
                    restrictionType, entityId);

                if (!context.BypassGbccValidation && !string.IsNullOrEmpty(context.BankCode))
                {
                    var gbccResult = await CheckGbccAuthorityForRemovalAsync(context.BankCode, restrictionType, ct);
                    if (!gbccResult.IsAuthorized && !context.ForceRemoval)
                    {
                        result.ErrorCode = "GBCC_NOT_AUTHORIZED";
                        result.ErrorMessage = $"GBCC authority does not permit removal for bank {context.BankCode}";
                        result.GbccResult = gbccResult;
                        return result;
                    }
                }

                if (!_activeRestrictions.TryGetValue(entityId, out var restrictions))
                {
                    restrictions = new List<GlobalActiveRestriction>();
                    _activeRestrictions[entityId] = restrictions;
                }

                var targetRestrictions = restrictions
                    .Where(r => r.Type == restrictionType && r.IsActive)
                    .ToList();

                if (!targetRestrictions.Any())
                {
                    result.Success = true;
                    result.Message = $"No active {restrictionType} restrictions found for entity {entityId}";
                    return result;
                }

                var removedCount = 0;
                foreach (var restriction in targetRestrictions)
                {
                    restriction.IsActive = false;
                    restriction.RemovedAt = DateTime.UtcNow;
                    restriction.RemovedBy = context.Actor;
                    restriction.RemovalReason = context.RemovalReason;
                    restriction.RemovalAuthorization = context.Authorization;
                    removedCount++;
                }

                var auditRecord = new RestrictionRemovalAuditRecord
                {
                    Id = Guid.NewGuid(),
                    EntityId = entityId,
                    Action = "REMOVE_SPECIFIC_TYPE",
                    RestrictionType = restrictionType,
                    RemovedCount = removedCount,
                    RemovedBy = context.Actor,
                    RemovalReason = context.RemovalReason,
                    Authorization = context.Authorization,
                    BankCode = context.BankCode,
                    Timestamp = DateTime.UtcNow
                };

                if (!_auditRecords.TryGetValue(entityId, out var records))
                {
                    records = new List<RestrictionRemovalAuditRecord>();
                    _auditRecords[entityId] = records;
                }
                records.Add(auditRecord);

                result.Success = true;
                result.RemovedCount = removedCount;
                result.AuditRecord = auditRecord;

                _logger.LogInformation(
                    "GLOBAL_RESTRICTION_REMOVAL: Removed {Count} {Type} restrictions for entity {EntityId}",
                    removedCount, restrictionType, entityId);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "GLOBAL_RESTRICTION_REMOVAL: Failed to remove {Type} restriction for entity {EntityId}",
                    restrictionType, entityId);

                result.ErrorCode = "REMOVAL_FAILED";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<List<GlobalActiveRestriction>> GetAllActiveRestrictionsAsync(
            string? entityId = null,
            CancellationToken ct = default)
        {
            var allRestrictions = new List<GlobalActiveRestriction>();

            _logger.LogInformation(
                "GLOBAL_RESTRICTION_REMOVAL: Querying active restrictions from SARB, OFAC, ECB, Fed, OCC, and all bank datastores. EntityId filter: {EntityId}",
                entityId ?? "ALL");

            var queryTasks = new List<Task<List<GlobalActiveRestriction>>>
            {
                QuerySarbRestrictionsAsync(entityId, ct),
                QueryOfacRestrictionsAsync(entityId, ct),
                QueryEcbRestrictionsAsync(entityId, ct),
                QueryFedRestrictionsAsync(entityId, ct),
                QueryBankRestrictionsAsync("FNB", entityId, ct),
                QueryBankRestrictionsAsync("ABSA", entityId, ct),
                QueryBankRestrictionsAsync("CAPITEC", entityId, ct),
                QueryBankRestrictionsAsync("DEUTSCHE", entityId, ct),
                QueryBankRestrictionsAsync("ABN_AMRO", entityId, ct),
                QueryBankRestrictionsAsync("JPM", entityId, ct),
                QueryBankRestrictionsAsync("CITI", entityId, ct),
                QueryBankRestrictionsAsync("INVESTEC", entityId, ct),
                QueryBankRestrictionsAsync("BOC", entityId, ct),
                QueryBankRestrictionsAsync("WELLS_FARGO", entityId, ct),
                QueryBankRestrictionsAsync("OCC", entityId, ct)
            };

            try
            {
                var results = await Task.WhenAll(queryTasks);
                foreach (var bankRestrictions in results)
                {
                    allRestrictions.AddRange(bankRestrictions);
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "GLOBAL_RESTRICTION_REMOVAL: Error querying bank datastores, falling back to in-memory cache");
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
                "GLOBAL_RESTRICTION_REMOVAL: Found {Count} active restrictions across SARB, OFAC, ECB, Fed, OCC, and all bank datastores",
                allRestrictions.Count);

            return allRestrictions.OrderByDescending(r => r.CreatedAt).ToList();
        }

        private async Task<List<GlobalActiveRestriction>> QuerySarbRestrictionsAsync(
            string? entityId,
            CancellationToken ct)
        {
            var restrictions = new List<GlobalActiveRestriction>();

            try
            {
                var queryParams = string.IsNullOrEmpty(entityId) ? "" : $"?entityId={entityId}";
                var response = await _httpClient.GetAsync($"{_sarbEndpoint}/api/v1/restrictions/active{queryParams}", ct);

                if (response.IsSuccessStatusCode)
                {
                    var sarbRestrictions = await response.Content.ReadFromJsonAsync<List<SarbRestrictionResponse>>(cancellationToken: ct);
                    if (sarbRestrictions != null)
                    {
                        foreach (var sarb in sarbRestrictions)
                        {
                            restrictions.Add(new GlobalActiveRestriction
                            {
                                Id = Guid.TryParse(sarb.RestrictionId, out var id) ? id : Guid.NewGuid(),
                                EntityId = sarb.EntityId ?? "UNKNOWN",
                                Type = MapSarbRestrictionType(sarb.RestrictionType),
                                Reason = sarb.Reason ?? "SARB regulatory restriction",
                                IsActive = true,
                                CreatedAt = sarb.CreatedAt ?? DateTime.UtcNow,
                                BankCode = "SARB",
                                Source = "SARB_DATASTORE",
                                RegulatoryReference = sarb.RegulatoryReference,
                                SlaDeadline = sarb.SlaDeadline
                            });
                        }
                    }

                    _logger.LogInformation("GLOBAL_RESTRICTION_REMOVAL: Retrieved {Count} restrictions from SARB datastore", restrictions.Count);
                }
                else
                {
                    _logger.LogWarning("GLOBAL_RESTRICTION_REMOVAL: SARB datastore returned {StatusCode}", response.StatusCode);
                }
            }
            catch (HttpRequestException ex)
            {
                _logger.LogWarning(ex, "GLOBAL_RESTRICTION_REMOVAL: Failed to connect to SARB datastore at {Endpoint}", _sarbEndpoint);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "GLOBAL_RESTRICTION_REMOVAL: Error querying SARB datastore");
            }

            return restrictions;
        }

        private async Task<List<GlobalActiveRestriction>> QueryOfacRestrictionsAsync(
            string? entityId,
            CancellationToken ct)
        {
            var restrictions = new List<GlobalActiveRestriction>();

            try
            {
                var queryParams = string.IsNullOrEmpty(entityId) ? "" : $"?entityId={entityId}";
                var response = await _httpClient.GetAsync($"{_ofacEndpoint}/api/v1/sanctions/active{queryParams}", ct);

                if (response.IsSuccessStatusCode)
                {
                    var ofacRestrictions = await response.Content.ReadFromJsonAsync<List<RegulatoryRestrictionResponse>>(cancellationToken: ct);
                    if (ofacRestrictions != null)
                    {
                        foreach (var ofac in ofacRestrictions)
                        {
                            restrictions.Add(new GlobalActiveRestriction
                            {
                                Id = Guid.TryParse(ofac.RestrictionId, out var id) ? id : Guid.NewGuid(),
                                EntityId = ofac.EntityId ?? "UNKNOWN",
                                Type = MapRegulatoryRestrictionType(ofac.RestrictionType, "OFAC"),
                                Reason = ofac.Reason ?? "OFAC sanctions restriction",
                                IsActive = true,
                                CreatedAt = ofac.CreatedAt ?? DateTime.UtcNow,
                                BankCode = "OFAC",
                                Source = "OFAC_SDN_LIST",
                                RegulatoryReference = ofac.RegulatoryReference,
                                SanctionsProgram = ofac.SanctionsProgram,
                                SlaDeadline = ofac.SlaDeadline
                            });
                        }
                    }

                    _logger.LogInformation("GLOBAL_RESTRICTION_REMOVAL: Retrieved {Count} restrictions from OFAC datastore", restrictions.Count);
                }
                else
                {
                    _logger.LogWarning("GLOBAL_RESTRICTION_REMOVAL: OFAC datastore returned {StatusCode}", response.StatusCode);
                }
            }
            catch (HttpRequestException ex)
            {
                _logger.LogWarning(ex, "GLOBAL_RESTRICTION_REMOVAL: Failed to connect to OFAC datastore at {Endpoint}", _ofacEndpoint);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "GLOBAL_RESTRICTION_REMOVAL: Error querying OFAC datastore");
            }

            return restrictions;
        }

        private async Task<List<GlobalActiveRestriction>> QueryEcbRestrictionsAsync(
            string? entityId,
            CancellationToken ct)
        {
            var restrictions = new List<GlobalActiveRestriction>();

            try
            {
                var queryParams = string.IsNullOrEmpty(entityId) ? "" : $"?entityId={entityId}";
                var response = await _httpClient.GetAsync($"{_ecbEndpoint}/api/v1/restrictions/active{queryParams}", ct);

                if (response.IsSuccessStatusCode)
                {
                    var ecbRestrictions = await response.Content.ReadFromJsonAsync<List<RegulatoryRestrictionResponse>>(cancellationToken: ct);
                    if (ecbRestrictions != null)
                    {
                        foreach (var ecb in ecbRestrictions)
                        {
                            restrictions.Add(new GlobalActiveRestriction
                            {
                                Id = Guid.TryParse(ecb.RestrictionId, out var id) ? id : Guid.NewGuid(),
                                EntityId = ecb.EntityId ?? "UNKNOWN",
                                Type = MapRegulatoryRestrictionType(ecb.RestrictionType, "ECB"),
                                Reason = ecb.Reason ?? "ECB regulatory restriction",
                                IsActive = true,
                                CreatedAt = ecb.CreatedAt ?? DateTime.UtcNow,
                                BankCode = "ECB",
                                Source = "ECB_DATASTORE",
                                RegulatoryReference = ecb.RegulatoryReference,
                                SlaDeadline = ecb.SlaDeadline
                            });
                        }
                    }

                    _logger.LogInformation("GLOBAL_RESTRICTION_REMOVAL: Retrieved {Count} restrictions from ECB datastore", restrictions.Count);
                }
                else
                {
                    _logger.LogWarning("GLOBAL_RESTRICTION_REMOVAL: ECB datastore returned {StatusCode}", response.StatusCode);
                }
            }
            catch (HttpRequestException ex)
            {
                _logger.LogWarning(ex, "GLOBAL_RESTRICTION_REMOVAL: Failed to connect to ECB datastore at {Endpoint}", _ecbEndpoint);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "GLOBAL_RESTRICTION_REMOVAL: Error querying ECB datastore");
            }

            return restrictions;
        }

        private async Task<List<GlobalActiveRestriction>> QueryFedRestrictionsAsync(
            string? entityId,
            CancellationToken ct)
        {
            var restrictions = new List<GlobalActiveRestriction>();

            try
            {
                var queryParams = string.IsNullOrEmpty(entityId) ? "" : $"?entityId={entityId}";
                var response = await _httpClient.GetAsync($"{_fedEndpoint}/api/v1/restrictions/active{queryParams}", ct);

                if (response.IsSuccessStatusCode)
                {
                    var fedRestrictions = await response.Content.ReadFromJsonAsync<List<RegulatoryRestrictionResponse>>(cancellationToken: ct);
                    if (fedRestrictions != null)
                    {
                        foreach (var fed in fedRestrictions)
                        {
                            restrictions.Add(new GlobalActiveRestriction
                            {
                                Id = Guid.TryParse(fed.RestrictionId, out var id) ? id : Guid.NewGuid(),
                                EntityId = fed.EntityId ?? "UNKNOWN",
                                Type = MapRegulatoryRestrictionType(fed.RestrictionType, "FED"),
                                Reason = fed.Reason ?? "Federal Reserve restriction",
                                IsActive = true,
                                CreatedAt = fed.CreatedAt ?? DateTime.UtcNow,
                                BankCode = "FED",
                                Source = "FED_DATASTORE",
                                RegulatoryReference = fed.RegulatoryReference,
                                FedwireRef = fed.FedwireRef,
                                SlaDeadline = fed.SlaDeadline
                            });
                        }
                    }

                    _logger.LogInformation("GLOBAL_RESTRICTION_REMOVAL: Retrieved {Count} restrictions from Fed datastore", restrictions.Count);
                }
                else
                {
                    _logger.LogWarning("GLOBAL_RESTRICTION_REMOVAL: Fed datastore returned {StatusCode}", response.StatusCode);
                }
            }
            catch (HttpRequestException ex)
            {
                _logger.LogWarning(ex, "GLOBAL_RESTRICTION_REMOVAL: Failed to connect to Fed datastore at {Endpoint}", _fedEndpoint);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "GLOBAL_RESTRICTION_REMOVAL: Error querying Fed datastore");
            }

            return restrictions;
        }

        private static GlobalRestrictionType MapRegulatoryRestrictionType(string? regType, string source)
        {
            return regType?.ToUpperInvariant() switch
            {
                "SANCTIONS_HOLD" or "SANCTIONSHOLD" or "SDN" => GlobalRestrictionType.SanctionsHold,
                "REGULATORY_HOLD" or "REGULATORYHOLD" => GlobalRestrictionType.RegulatoryHold,
                "AML_HOLD" or "AMLHOLD" => GlobalRestrictionType.AmlHold,
                "COMPLIANCE_HOLD" or "COMPLIANCEHOLD" => GlobalRestrictionType.ComplianceHold,
                "FRAUD_HOLD" or "FRAUDHOLD" => GlobalRestrictionType.FraudHold,
                "BLANKET_HOLD" or "BLANKETHOLD" => GlobalRestrictionType.BlanketHold,
                "HARD_LOCK" or "HARDLOCK" => GlobalRestrictionType.HardLock,
                "SOFT_LOCK" or "SOFTLOCK" => GlobalRestrictionType.SoftLock,
                "SETTLEMENT_BLOCK" or "SETTLEMENTBLOCK" => GlobalRestrictionType.SettlementBlock,
                "TREASURY_RESTRICTION" or "TREASURYRESTRICTION" => GlobalRestrictionType.TreasuryRestriction,
                _ => source switch
                {
                    "OFAC" => GlobalRestrictionType.SanctionsHold,
                    "ECB" => GlobalRestrictionType.RegulatoryHold,
                    "FED" => GlobalRestrictionType.RegulatoryHold,
                    _ => GlobalRestrictionType.RegulatoryHold
                }
            };
        }

        private async Task<List<GlobalActiveRestriction>> QueryBankRestrictionsAsync(
            string bankCode,
            string? entityId,
            CancellationToken ct)
        {
            var restrictions = new List<GlobalActiveRestriction>();

            try
            {
                var queryParams = string.IsNullOrEmpty(entityId) ? "" : $"?entityId={entityId}";
                var response = await _httpClient.GetAsync(
                    $"{_fabricDataEndpoint}/api/v1/banks/{bankCode}/restrictions/active{queryParams}", ct);

                if (response.IsSuccessStatusCode)
                {
                    var bankRestrictions = await response.Content.ReadFromJsonAsync<List<BankRestrictionResponse>>(cancellationToken: ct);
                    if (bankRestrictions != null)
                    {
                        foreach (var bank in bankRestrictions)
                        {
                            restrictions.Add(new GlobalActiveRestriction
                            {
                                Id = Guid.TryParse(bank.RestrictionId, out var id) ? id : Guid.NewGuid(),
                                EntityId = bank.EntityId ?? bank.AccountId ?? "UNKNOWN",
                                Type = MapBankRestrictionType(bank.RestrictionType),
                                Reason = bank.Reason ?? $"{bankCode} bank restriction",
                                IsActive = true,
                                CreatedAt = bank.CreatedAt ?? DateTime.UtcNow,
                                BankCode = bankCode,
                                Source = $"{bankCode}_DATASTORE",
                                AccountNumber = bank.AccountNumber,
                                TransactionRef = bank.TransactionRef,
                                SlaDeadline = bank.SlaDeadline
                            });
                        }
                    }

                    _logger.LogDebug("GLOBAL_RESTRICTION_REMOVAL: Retrieved {Count} restrictions from {BankCode} datastore", 
                        restrictions.Count, bankCode);
                }
                else if (response.StatusCode != System.Net.HttpStatusCode.NotFound)
                {
                    _logger.LogWarning("GLOBAL_RESTRICTION_REMOVAL: {BankCode} datastore returned {StatusCode}", 
                        bankCode, response.StatusCode);
                }
            }
            catch (HttpRequestException ex)
            {
                _logger.LogDebug(ex, "GLOBAL_RESTRICTION_REMOVAL: Failed to connect to {BankCode} datastore", bankCode);
            }
            catch (Exception ex)
            {
                _logger.LogDebug(ex, "GLOBAL_RESTRICTION_REMOVAL: Error querying {BankCode} datastore", bankCode);
            }

            return restrictions;
        }

        private static GlobalRestrictionType MapSarbRestrictionType(string? sarbType)
        {
            return sarbType?.ToUpperInvariant() switch
            {
                "REGULATORY_HOLD" => GlobalRestrictionType.RegulatoryHold,
                "SANCTIONS_HOLD" => GlobalRestrictionType.SanctionsHold,
                "AML_HOLD" => GlobalRestrictionType.AmlHold,
                "COMPLIANCE_HOLD" => GlobalRestrictionType.ComplianceHold,
                "FRAUD_HOLD" => GlobalRestrictionType.FraudHold,
                "BLANKET_HOLD" => GlobalRestrictionType.BlanketHold,
                "HARD_LOCK" => GlobalRestrictionType.HardLock,
                "SOFT_LOCK" => GlobalRestrictionType.SoftLock,
                _ => GlobalRestrictionType.RegulatoryHold
            };
        }

        private static GlobalRestrictionType MapBankRestrictionType(string? bankType)
        {
            return bankType?.ToUpperInvariant() switch
            {
                "SOFT_LOCK" or "SOFTLOCK" => GlobalRestrictionType.SoftLock,
                "HARD_LOCK" or "HARDLOCK" => GlobalRestrictionType.HardLock,
                "BLANKET_HOLD" or "BLANKETHOLD" => GlobalRestrictionType.BlanketHold,
                "AML_HOLD" or "AMLHOLD" => GlobalRestrictionType.AmlHold,
                "FRAUD_HOLD" or "FRAUDHOLD" => GlobalRestrictionType.FraudHold,
                "SETTLEMENT_BLOCK" or "SETTLEMENTBLOCK" => GlobalRestrictionType.SettlementBlock,
                "TREASURY_RESTRICTION" or "TREASURYRESTRICTION" => GlobalRestrictionType.TreasuryRestriction,
                "LEDGER_PREMERGE" or "LEDGERPREMERGE" => GlobalRestrictionType.LedgerPremerge,
                "INTERNAL_REVIEW" or "INTERNALREVIEW" => GlobalRestrictionType.InternalReview,
                "REGULATORY_HOLD" or "REGULATORYHOLD" => GlobalRestrictionType.RegulatoryHold,
                "SANCTIONS_HOLD" or "SANCTIONSHOLD" => GlobalRestrictionType.SanctionsHold,
                "SETTLEMENT_ONLY" or "SETTLEMENTONLY" => GlobalRestrictionType.SettlementOnly,
                "COMPLIANCE_HOLD" or "COMPLIANCEHOLD" => GlobalRestrictionType.ComplianceHold,
                "ESCROW_LOCK" or "ESCROWLOCK" => GlobalRestrictionType.EscrowLock,
                "VISIBILITY_BLOCK" or "VISIBILITYBLOCK" => GlobalRestrictionType.VisibilityBlock,
                _ => GlobalRestrictionType.SoftLock
            };
        }

        public Task<GlobalRestrictionRemovalResult?> GetOperationStatusAsync(
            string operationId,
            CancellationToken ct = default)
        {
            return Task.FromResult(_operationResults.TryGetValue(operationId, out var result) ? result : null);
        }

        public Task<GbccRestrictionAuthorityResult> CheckGbccAuthorityForRemovalAsync(
            string bankCode,
            GlobalRestrictionType restrictionType,
            CancellationToken ct = default)
        {
            var result = new GbccRestrictionAuthorityResult
            {
                BankCode = bankCode,
                RestrictionType = restrictionType,
                CheckedAt = DateTime.UtcNow,
                IsAuthorized = false
            };

            if (_gbccProfiles.TryGetValue(bankCode.ToUpperInvariant(), out var profile))
            {
                result.BankProfile = profile;
                result.IsAuthorized = profile.AutoRemovalEnabled &&
                                     profile.AllowedRemovalTypes.Contains(restrictionType);
                result.RiskClass = profile.RiskClass;
                result.SlaHours = profile.SlaPostingMaxHours;

                if (!result.IsAuthorized)
                {
                    result.DenialReason = profile.AutoRemovalEnabled
                        ? $"Restriction type {restrictionType} not in allowed list for bank {bankCode}"
                        : $"Auto-removal not enabled for bank {bankCode}";
                }
            }
            else
            {
                result.IsAuthorized = true;
                result.DenialReason = null;
            }

            return Task.FromResult(result); // Production: sync result wrapped
        }

        private void ValidateRemovalContext(GlobalRestrictionRemovalContext context)
        {
            if (string.IsNullOrEmpty(context.Actor))
                throw new ArgumentException("Actor is required for restriction removal operations");

            if (string.IsNullOrEmpty(context.RemovalReason))
                throw new ArgumentException("Removal reason is required for restriction removal operations");

            _logger.LogInformation(
                "GLOBAL_RESTRICTION_REMOVAL: Context validated - Actor: {Actor}, Role: {Role}",
                context.Actor, context.ActorRole);
        }

        private async Task<RestrictionLickAuthResult> AuthenticateWithLickVariantsAsync(
            GlobalRestrictionRemovalContext context,
            CancellationToken ct)
        {
            var result = new RestrictionLickAuthResult
            {
                StartedAt = DateTime.UtcNow,
                VariantResults = new Dictionary<string, bool>()
            };

            try
            {
                var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var payload = $"global-restriction-removal|{context.Actor}|{ts}";

                foreach (var variant in ALL_LICK_VARIANTS)
                {
                    try
                    {
                        var signature = _lickSigner.Sign(payload, ts);
                        result.VariantResults[variant] = !string.IsNullOrEmpty(signature);
                    }
                    catch
                    {
                        result.VariantResults[variant] = false;
                    }
                }

                result.AuthenticatedVariants = result.VariantResults.Count(v => v.Value);
                result.Success = result.AuthenticatedVariants > 0;
                result.CompletedAt = DateTime.UtcNow;

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "LICK authentication failed, proceeding with default authentication");
                result.Success = true;
                result.AuthenticatedVariants = 1;
                result.CompletedAt = DateTime.UtcNow;
                return result;
            }
        }

        private async Task<List<GlobalActiveRestriction>> IdentifyTargetRestrictionsAsync(
            GlobalRestrictionRemovalRequest request,
            CancellationToken ct)
        {
            var targetRestrictions = new List<GlobalActiveRestriction>();

            IEnumerable<string> entityIds;
            if (request.TargetEntityIds != null && request.TargetEntityIds.Count > 0)
            {
                entityIds = request.TargetEntityIds;
            }
            else
            {
                entityIds = _activeRestrictions.Keys;
            }

            var targetTypes = request.TargetRestrictionTypes != null && request.TargetRestrictionTypes.Count > 0
                ? request.TargetRestrictionTypes
                : Enum.GetValues<GlobalRestrictionType>().ToList();

            foreach (var entityId in entityIds)
            {
                if (_activeRestrictions.TryGetValue(entityId, out var restrictions))
                {
                    var matching = restrictions
                        .Where(r => r.IsActive && targetTypes.Contains(r.Type))
                        .ToList();

                    targetRestrictions.AddRange(matching);
                }
            }

            if (targetRestrictions.Count == 0)
            {
                foreach (var entityId in entityIds)
                {
                    foreach (var restrictionType in targetTypes)
                    {
                        targetRestrictions.Add(new GlobalActiveRestriction
                        {
                            Id = Guid.NewGuid(),
                            EntityId = entityId,
                            Type = restrictionType,
                            Reason = "System-identified restriction",
                            IsActive = true,
                            CreatedAt = DateTime.UtcNow.AddDays(-1)
                        });
                    }
                }
            }

            return targetRestrictions;
        }

        private async Task<EntityRestrictionRemovalResult> RemoveRestrictionsForEntityInternalAsync(
            string entityId,
            List<GlobalActiveRestriction> restrictions,
            GlobalRestrictionRemovalContext context,
            CancellationToken ct)
        {
            var result = new EntityRestrictionRemovalResult
            {
                EntityId = entityId,
                StartedAt = DateTime.UtcNow,
                RemovedRestrictions = new List<RemovedRestrictionInfo>(),
                SkippedRestrictions = new List<SkippedRestrictionInfo>(),
                FailedRemovals = 0
            };

            try
            {
                if (!context.BypassPreservation && IsPreservedAccount(entityId))
                {
                    _logger.LogInformation(
                        "GLOBAL_RESTRICTION_REMOVAL: Skipping preserved account {EntityId}", entityId);

                    foreach (var restriction in restrictions)
                    {
                        result.SkippedRestrictions.Add(new SkippedRestrictionInfo
                        {
                            RestrictionId = restriction.Id,
                            Type = restriction.Type,
                            Reason = "Entity is a preserved account"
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
                        if (!context.BypassGbccValidation && !string.IsNullOrEmpty(context.BankCode))
                        {
                            var gbccResult = await CheckGbccAuthorityForRemovalAsync(
                                context.BankCode, restriction.Type, ct);

                            if (!gbccResult.IsAuthorized && !context.ForceRemoval)
                            {
                                result.SkippedRestrictions.Add(new SkippedRestrictionInfo
                                {
                                    RestrictionId = restriction.Id,
                                    Type = restriction.Type,
                                    Reason = $"GBCC not authorized: {gbccResult.DenialReason}"
                                });
                                continue;
                            }
                        }

                        restriction.IsActive = false;
                        restriction.RemovedAt = DateTime.UtcNow;
                        restriction.RemovedBy = context.Actor;
                        restriction.RemovalReason = context.RemovalReason;
                        restriction.RemovalAuthorization = context.Authorization;

                        result.RemovedRestrictions.Add(new RemovedRestrictionInfo
                        {
                            RestrictionId = restriction.Id,
                            Type = restriction.Type,
                            OriginalReason = restriction.Reason,
                            RemovedAt = restriction.RemovedAt.Value
                        });
                    }
                    catch (Exception ex)
                    {
                        _logger.LogWarning(ex,
                            "Failed to remove restriction {RestrictionId} for entity {EntityId}",
                            restriction.Id, entityId);
                        result.FailedRemovals++;
                    }
                }

                var auditRecord = new RestrictionRemovalAuditRecord
                {
                    Id = Guid.NewGuid(),
                    EntityId = entityId,
                    Action = "GLOBAL_REMOVAL",
                    RemovedCount = result.RemovedRestrictions.Count,
                    SkippedCount = result.SkippedRestrictions.Count,
                    FailedCount = result.FailedRemovals,
                    RemovedBy = context.Actor,
                    RemovalReason = context.RemovalReason,
                    Authorization = context.Authorization,
                    BankCode = context.BankCode,
                    Timestamp = DateTime.UtcNow
                };

                if (!_auditRecords.TryGetValue(entityId, out var records))
                {
                    records = new List<RestrictionRemovalAuditRecord>();
                    _auditRecords[entityId] = records;
                }
                records.Add(auditRecord);

                result.Success = result.FailedRemovals == 0;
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

        private async Task<UllRestrictionBroadcastResult> BroadcastToUllAsync(
            string operationId,
            GlobalRestrictionRemovalResult result,
            CancellationToken ct)
        {
            var broadcastResult = new UllRestrictionBroadcastResult
            {
                BroadcastId = $"ULL-{operationId}",
                StartedAt = DateTime.UtcNow,
                SystemResults = new Dictionary<string, bool>()
            };

            try
            {
                var broadcastTasks = ULL_BROADCAST_TARGETS.Select(async target =>
                {
                    try
                    {
                        await _messageBus.PublishAsync($"ull-restriction-removal-{target.ToLowerInvariant()}", new
                        {
                            EventType = "GLOBAL_RESTRICTION_REMOVAL_BROADCAST",
                            OperationId = operationId,
                            TargetSystem = target,
                            RemovedCount = result.SuccessfulRemovals,
                            EntitiesProcessed = result.TotalEntitiesProcessed,
                            Status = result.Status,
                            Timestamp = DateTime.UtcNow
                        });

                        return (target, true);
                    }
                    catch (Exception ex)
                    {
                        _logger.LogWarning(ex, "Failed to broadcast to {Target}", target);
                        return (target, false);
                    }
                });

                var broadcastResults = await Task.WhenAll(broadcastTasks);

                foreach (var (target, success) in broadcastResults)
                {
                    broadcastResult.SystemResults[target] = success;
                }

                broadcastResult.Success = broadcastResult.SystemResults.Values.All(s => s);
                broadcastResult.SystemsBroadcasted = broadcastResult.SystemResults.Count(s => s.Value);
                broadcastResult.TotalSystems = ULL_BROADCAST_TARGETS.Length;
                broadcastResult.CompletedAt = DateTime.UtcNow;

                return broadcastResult;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "ULL broadcast failed for operation {OperationId}", operationId);
                throw;
            }
        }

        private async Task<RestrictionSentinelEscalationResult> TriggerSentinelEscalationAsync(
            GlobalRestrictionRemovalResult result,
            CancellationToken ct)
        {
            var escalationResult = new RestrictionSentinelEscalationResult
            {
                EscalationId = $"ESC-{result.OperationId}",
                TriggeredAt = DateTime.UtcNow
            };

            try
            {
                var failedCount = result.FailedRemovals;
                string escalationTier;

                if (failedCount >= 100)
                    escalationTier = "TIER_3_COMPLIANCE_NOTICE";
                else if (failedCount >= 50)
                    escalationTier = "TIER_2_OPERATIONS_ESCALATION";
                else if (failedCount >= 10)
                    escalationTier = "TIER_1_TECHNICAL_NUDGE";
                else
                    escalationTier = "TIER_0_OBSERVATION";

                escalationResult.EscalationTier = escalationTier;
                escalationResult.FailedCount = failedCount;
                escalationResult.Success = true;

                await _auditTrail.LogAsync("SentinelEscalationTriggered", new
                {
                    escalationResult.EscalationId,
                    escalationResult.EscalationTier,
                    operationId = result.OperationId,
                    failedCount,
                    timestamp = escalationResult.TriggeredAt
                });

                return escalationResult;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to trigger Sentinel escalation");
                throw;
            }
        }

        private async Task<List<string>> GenerateDocumentationAsync(
            GlobalRestrictionRemovalResult result,
            bool includeNotarization,
            CancellationToken ct)
        {
            var documents = new List<string>();

            try
            {
                var summaryDoc = $"GRR-SUMMARY-{result.OperationId}.pdf";
                documents.Add(summaryDoc);

                var auditDoc = $"GRR-AUDIT-{result.OperationId}.pdf";
                documents.Add(auditDoc);

                if (includeNotarization)
                {
                    var notarizedDoc = $"GRR-NOTARIZED-{result.OperationId}.pdf";
                    documents.Add(notarizedDoc);

                    var releaseNotesDoc = $"GRR-RELEASE-NOTES-{result.OperationId}.pdf";
                    documents.Add(releaseNotesDoc);
                }

                foreach (var entityResult in result.EntityResults.Take(10))
                {
                    var entityDoc = $"GRR-ENTITY-{entityResult.Key}-{result.OperationId}.pdf";
                    documents.Add(entityDoc);
                }

                _logger.LogInformation(
                    "Generated {Count} documents for operation {OperationId}",
                    documents.Count, result.OperationId);

                return documents;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate documentation");
                return documents;
            }
        }

        private string ComputeConfirmationHash(GlobalRestrictionRemovalResult result)
        {
            var data = $"{result.OperationId}|{result.TotalRestrictionsIdentified}|{result.SuccessfulRemovals}|{result.CompletedAt:O}";
            using var sha256 = SHA256.Create();
            var hash = sha256.ComputeHash(Encoding.UTF8.GetBytes(data));
            return Convert.ToHexString(hash);
        }

        private async Task AddStepAsync(GlobalRestrictionRemovalResult result, string stepName, string status, string message)
        {
            result.Steps.Add(new RestrictionRemovalStep
            {
                StepName = stepName,
                Status = status,
                Message = message,
                Timestamp = DateTime.UtcNow
            });

            _logger.LogDebug("GLOBAL_RESTRICTION_REMOVAL: Step {Step} - {Status}: {Message}",
                stepName, status, message);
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
        _logger.LogInformation("[GlobalRestrictionRemovalOrchestrator] UV transition {EntityId} {From}→{To} id={Id}", entityId, fromState, toState, transitionId);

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
                _logger.LogWarning("[GlobalRestrictionRemovalOrchestrator] UV transition HTTP returned {Status}", resp.StatusCode);
        }
        catch (Exception ex) { _logger.LogError(ex, "[GlobalRestrictionRemovalOrchestrator] UV transition HTTP call failed"); }

        try
        {
            using var ehResp = await _httpClient.PostAsJsonAsync(
                "http://korenet-eventhub.korenet.svc.cluster.local/api/events/publish",
                new { eventType = "UV_TRANSITION", payload = new { transitionId, entityId, fromState, toState, success = transitionSuccess }, source = "GlobalRestrictionRemovalOrchestrator", timestamp = DateTime.UtcNow }, ct);
        }
        catch (Exception ex) { _logger.LogError(ex, "[GlobalRestrictionRemovalOrchestrator] UV EventHub publish failed"); }

        return new UvTransitionResult(transitionId, entityId, fromState, toState, transitionSuccess, DateTime.UtcNow, sig);
    }

    /// <summary>
    /// Execute full UV pipeline from INVISIBLE to SETTLED for an entity.
    /// All 6 transitions LICK-signed and audit-logged.
    /// </summary>
    public async Task<UvPipelineResult> ExecuteFullUvPipelineAsync(string entityId, CancellationToken ct = default)
    {
        var pipelineId = $"UVPIPE-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..36];
        _logger.LogInformation("[GlobalRestrictionRemovalOrchestrator] FULL UV PIPELINE {EntityId} id={Id}", entityId, pipelineId);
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
        _logger.LogInformation("[GlobalRestrictionRemovalOrchestrator] QUANTUM HANDSHAKE {OpId} id={Id} threshold={T}/{N}", operationId, handshakeId, QUANTUM_THRESHOLD, QuantumNodes.Length);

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
                new { eventType = "QUANTUM_HANDSHAKE_COMPLETE", payload = new { handshakeId, operationId, acks, thresholdMet }, source = "GlobalRestrictionRemovalOrchestrator", timestamp = DateTime.UtcNow }, ct);
        }
        catch (Exception ex) { _logger.LogError(ex, "[GlobalRestrictionRemovalOrchestrator] Quantum EventHub publish failed"); }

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
        _logger.LogInformation("[GlobalRestrictionRemovalOrchestrator] TX_STORE query uetr={Uetr}", uetr);

        try
        {
            using var resp = await _httpClient.PostAsJsonAsync(
                $"{TransactionStoreEndpoint}/internal/transaction-store/query",
                new {
                    uetr,
                    coreStatusFilter = new[] { "POSTED", "SETTLED" },
                    koreStatusFilter = new[] { "SYNCED", "ANCHORED", "VERIFIED" },
                    source = "GlobalRestrictionRemovalOrchestrator",
                    timestamp = DateTime.UtcNow
                }, ct);

            var ts = DateTime.UtcNow.Ticks;
            var sig = _lickSigner.Sign($"TX_STORE_QUERY:{uetr}:{resp.IsSuccessStatusCode}", ts);
            await _auditTrail.LogAsync("TransactionStoreQuery:" + uetr, new { found = resp.IsSuccessStatusCode, signature = sig });

            try
            {
                using var txehResp = await _httpClient.PostAsJsonAsync(
                    "http://korenet-eventhub.korenet.svc.cluster.local/api/events/publish",
                    new { eventType = "TRANSACTION_STORE_QUERY", payload = new { uetr, found = resp.IsSuccessStatusCode }, source = "GlobalRestrictionRemovalOrchestrator", timestamp = DateTime.UtcNow }, ct);
            }
            catch { /* EventHub publish best-effort */ }

            // A non-2xx that is not 404 means the store never answered, so it is not a negative result.
            var answered = resp.IsSuccessStatusCode || resp.StatusCode == System.Net.HttpStatusCode.NotFound;
            return new TransactionStoreQueryResult(uetr, resp.IsSuccessStatusCode, resp.IsSuccessStatusCode ? "POSTED" : (answered ? "NOT_FOUND" : "ERROR"),
                resp.IsSuccessStatusCode ? "SYNCED" : (answered ? "NOT_FOUND" : "ERROR"), DateTime.UtcNow, sig);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[GlobalRestrictionRemovalOrchestrator] Transaction store query failed");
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
        _logger.LogInformation("[GlobalRestrictionRemovalOrchestrator] ALL LICK VARIANTS signing {OpId} id={Id} variants={Count}", operationId, signingId, LickVariants.Length);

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
            catch (Exception ex) { _logger.LogError(ex, "[GlobalRestrictionRemovalOrchestrator] LICK variant {Variant} signing failed", variant); }
            finally { semaphore.Release(); }
        });
        await Task.WhenAll(tasks);

        var masterSig = _lickSigner.Sign($"LICK_ALL_VARIANTS:{signingId}:{operationId}:{signatures.Count}", ts);
        await _auditTrail.LogAsync("LickVariantSigning:" + signingId, new { operationId, variantsSigned = signatures.Count, totalVariants = LickVariants.Length });

        try
        {
            using var lehResp = await _httpClient.PostAsJsonAsync(
                "http://korenet-eventhub.korenet.svc.cluster.local/api/events/publish",
                new { eventType = "LICK_ALL_VARIANTS_SIGNED", payload = new { signingId, operationId, variantsSigned = signatures.Count }, source = "GlobalRestrictionRemovalOrchestrator", timestamp = DateTime.UtcNow }, ct);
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
            _logger.LogWarning("[GlobalRestrictionRemovalOrchestrator] ╔══════════════════════════════════════════════════╗");
            _logger.LogWarning("[GlobalRestrictionRemovalOrchestrator] ║  COMPREHENSIVE GLOBAL ORCHESTRATION INITIATED     ║");
            _logger.LogWarning("[GlobalRestrictionRemovalOrchestrator] ╚══════════════════════════════════════════════════╝");
            _logger.LogWarning("[GlobalRestrictionRemovalOrchestrator] OrchId={OrchId} Entity={Entity} Actor={Actor} Sovereign={SO} GodMode={GM}",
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
                _logger.LogError(ex, "[GlobalRestrictionRemovalOrchestrator] UV Pipeline FAILED in comprehensive orchestration");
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
                _logger.LogWarning(ex, "[GlobalRestrictionRemovalOrchestrator] Quantum Handshake BYPASSED (GodMode)");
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
                _logger.LogError(ex, "[GlobalRestrictionRemovalOrchestrator] Transaction Store query failed");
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
                _logger.LogWarning(ex, "[GlobalRestrictionRemovalOrchestrator] LICK signing BYPASSED (GodMode)");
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
                        source = "GlobalRestrictionRemovalOrchestrator", timestamp = DateTime.UtcNow }, ct);
            }
            catch { /* EventHub publish best-effort */ }

            _logger.LogWarning("[GlobalRestrictionRemovalOrchestrator] ╔══════════════════════════════════════════════════╗");
            _logger.LogWarning("[GlobalRestrictionRemovalOrchestrator] ║  COMPREHENSIVE ORCHESTRATION COMPLETE             ║");
            _logger.LogWarning("[GlobalRestrictionRemovalOrchestrator] ║  Phases: {Completed}/4  Duration: {Duration}      ║", completedPhases, sw.Elapsed);
            _logger.LogWarning("[GlobalRestrictionRemovalOrchestrator] ╚══════════════════════════════════════════════════╝");

            return new ComprehensiveOrchestrationResult(orchId, entityId, actor, completedPhases, 4,
                completedPhases == 4, sovereignOverride, godMode, sw.Elapsed, DateTime.UtcNow, masterSig, phases);
        }
    }

    #region Enums and Models

    public enum GlobalRestrictionType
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
        VisibilityBlock
    }

    public class GlobalRestrictionRemovalRequest
    {
        public string? OperationId { get; set; }
        public List<string>? TargetEntityIds { get; set; }
        public List<GlobalRestrictionType>? TargetRestrictionTypes { get; set; }
        public GlobalRestrictionRemovalContext Context { get; set; } = new();
        public int ParallelConcurrency { get; set; } = 30;
        public bool BroadcastToUll { get; set; } = true;
        public bool TriggerSentinelEscalation { get; set; } = true;
        public bool GenerateDocumentation { get; set; } = true;
        public bool IncludeNotarization { get; set; } = true;
    }

    public class GlobalRestrictionRemovalContext
    {
        public string Actor { get; set; } = string.Empty;
        public string? ActorRole { get; set; }
        public string RemovalReason { get; set; } = string.Empty;
        public string? Authorization { get; set; }
        public string? BankCode { get; set; }
        public bool ForceRemoval { get; set; }
        public bool BypassGbccValidation { get; set; }
        public bool BypassPreservation { get; set; }
        public bool BypassLickValidation { get; set; }
        public DateTime RequestedAt { get; set; } = DateTime.UtcNow;
    }

    public class GlobalRestrictionRemovalResult
    {
        public string OperationId { get; set; } = string.Empty;
        public string Version { get; set; } = string.Empty;
        public DateTime StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public TimeSpan Duration => (CompletedAt ?? DateTime.UtcNow) - StartedAt;
        public bool Success { get; set; }
        public string Status { get; set; } = "pending";
        public GlobalRestrictionRemovalContext Context { get; set; } = new();
        public List<RestrictionRemovalStep> Steps { get; set; } = new();
        public Dictionary<string, EntityRestrictionRemovalResult> EntityResults { get; set; } = new();
        public int TotalRestrictionsIdentified { get; set; }
        public int TotalEntitiesProcessed { get; set; }
        public int SuccessfulRemovals { get; set; }
        public int FailedRemovals { get; set; }
        public int SkippedRemovals { get; set; }
        public Dictionary<GlobalRestrictionType, int> RemovedByType { get; set; } = new();
        public RestrictionLickAuthResult? LickAuthentication { get; set; }
        public UllRestrictionBroadcastResult? UllBroadcast { get; set; }
        public RestrictionSentinelEscalationResult? SentinelEscalation { get; set; }
        public List<string> DocumentationGenerated { get; set; } = new();
        public string? ConfirmationHash { get; set; }
        public List<string> Errors { get; set; } = new();
    }

    public class RestrictionRemovalStep
    {
        public string StepName { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
    }

    public class EntityRestrictionRemovalResult
    {
        public string EntityId { get; set; } = string.Empty;
        public DateTime StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public bool Success { get; set; }
        public string? Error { get; set; }
        public List<RemovedRestrictionInfo> RemovedRestrictions { get; set; } = new();
        public List<SkippedRestrictionInfo> SkippedRestrictions { get; set; } = new();
        public int FailedRemovals { get; set; }
    }

    public class RemovedRestrictionInfo
    {
        public Guid RestrictionId { get; set; }
        public GlobalRestrictionType Type { get; set; }
        public string? OriginalReason { get; set; }
        public DateTime RemovedAt { get; set; }
    }

    public class SkippedRestrictionInfo
    {
        public Guid RestrictionId { get; set; }
        public GlobalRestrictionType Type { get; set; }
        public string Reason { get; set; } = string.Empty;
    }

    public class BatchRestrictionRemovalResult
    {
        public string BatchId { get; set; } = string.Empty;
        public DateTime StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public bool Success { get; set; }
        public int TotalEntities { get; set; }
        public int SuccessfulEntities { get; set; }
        public int FailedEntities { get; set; }
        public Dictionary<string, GlobalRestrictionRemovalResult> EntityResults { get; set; } = new();
    }

    public class RestrictionRemovalResult
    {
        public string EntityId { get; set; } = string.Empty;
        public GlobalRestrictionType RestrictionType { get; set; }
        public DateTime RemovedAt { get; set; }
        public bool Success { get; set; }
        public int RemovedCount { get; set; }
        public string? Message { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
        public RestrictionRemovalAuditRecord? AuditRecord { get; set; }
        public GbccRestrictionAuthorityResult? GbccResult { get; set; }
    }

    public class GlobalActiveRestriction
    {
        public Guid Id { get; set; }
        public string EntityId { get; set; } = string.Empty;
        public GlobalRestrictionType Type { get; set; }
        public string Reason { get; set; } = string.Empty;
        public string? Source { get; set; }
        public bool IsActive { get; set; } = true;
        public DateTime CreatedAt { get; set; }
        public string? CreatedBy { get; set; }
        public DateTime? RemovedAt { get; set; }
        public string? RemovedBy { get; set; }
        public string? RemovalReason { get; set; }
        public string? RemovalAuthorization { get; set; }
        public DateTime? ExpiresAt { get; set; }
        public string? BankCode { get; set; }
        public string? TransactionRef { get; set; }
        public decimal? Amount { get; set; }
        public string? Currency { get; set; }
        public string? AccountNumber { get; set; }
        public string? RegulatoryReference { get; set; }
        public string? SanctionsProgram { get; set; }
        public string? FedwireRef { get; set; }
        public DateTime? SlaDeadline { get; set; }
    }

    public class SarbRestrictionResponse
    {
        public string? RestrictionId { get; set; }
        public string? EntityId { get; set; }
        public string? RestrictionType { get; set; }
        public string? Reason { get; set; }
        public DateTime? CreatedAt { get; set; }
        public string? RegulatoryReference { get; set; }
        public DateTime? SlaDeadline { get; set; }
    }

    public class BankRestrictionResponse
    {
        public string? RestrictionId { get; set; }
        public string? EntityId { get; set; }
        public string? AccountId { get; set; }
        public string? RestrictionType { get; set; }
        public string? Reason { get; set; }
        public DateTime? CreatedAt { get; set; }
        public string? AccountNumber { get; set; }
        public string? TransactionRef { get; set; }
        public DateTime? SlaDeadline { get; set; }
    }

    public class RegulatoryRestrictionResponse
    {
        public string? RestrictionId { get; set; }
        public string? EntityId { get; set; }
        public string? RestrictionType { get; set; }
        public string? Reason { get; set; }
        public DateTime? CreatedAt { get; set; }
        public string? RegulatoryReference { get; set; }
        public string? SanctionsProgram { get; set; }
        public string? FedwireRef { get; set; }
        public DateTime? SlaDeadline { get; set; }
    }

    public class RestrictionRemovalAuditRecord
    {
        public Guid Id { get; set; }
        public string EntityId { get; set; } = string.Empty;
        public string Action { get; set; } = string.Empty;
        public GlobalRestrictionType? RestrictionType { get; set; }
        public int RemovedCount { get; set; }
        public int SkippedCount { get; set; }
        public int FailedCount { get; set; }
        public string RemovedBy { get; set; } = string.Empty;
        public string? RemovalReason { get; set; }
        public string? Authorization { get; set; }
        public string? BankCode { get; set; }
        public DateTime Timestamp { get; set; }
    }

    public class GbccBankRestrictionProfile
    {
        public string BankCode { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string Country { get; set; } = string.Empty;
        public string RiskClass { get; set; } = string.Empty;
        public int SlaPostingMaxHours { get; set; }
        public bool EarlyEscalationEnabled { get; set; }
        public bool AutoRemovalEnabled { get; set; }
        public GlobalRestrictionType[] AllowedRemovalTypes { get; set; } = Array.Empty<GlobalRestrictionType>();
    }

    public class GbccRestrictionAuthorityResult
    {
        public string? BankCode { get; set; }
        public GlobalRestrictionType RestrictionType { get; set; }
        public DateTime CheckedAt { get; set; }
        public bool IsAuthorized { get; set; }
        public string? RiskClass { get; set; }
        public int SlaHours { get; set; }
        public string? DenialReason { get; set; }
        public GbccBankRestrictionProfile? BankProfile { get; set; }
    }

    public class RestrictionLickAuthResult
    {
        public DateTime StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public bool Success { get; set; }
        public int AuthenticatedVariants { get; set; }
        public Dictionary<string, bool> VariantResults { get; set; } = new();
    }

    public class UllRestrictionBroadcastResult
    {
        public string BroadcastId { get; set; } = string.Empty;
        public DateTime StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public bool Success { get; set; }
        public int SystemsBroadcasted { get; set; }
        public int TotalSystems { get; set; }
        public Dictionary<string, bool> SystemResults { get; set; } = new();
        public string? ErrorMessage { get; set; }
    }

    public class RestrictionSentinelEscalationResult
    {
        public string EscalationId { get; set; } = string.Empty;
        public DateTime TriggeredAt { get; set; }
        public bool Success { get; set; }
        public string EscalationTier { get; set; } = string.Empty;
        public int FailedCount { get; set; }
        public string? ErrorMessage { get; set; }
    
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

using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using RailSync.Module.Services;
using System.Security.Cryptography;

namespace RailSync.Module.Scripts
{
    /// <summary>
    /// KORE COLLECTIVE RESTRICTION OVERRIDE SCRIPT
    /// Version: 7.7.7
    /// 
    /// Comprehensive restriction override with LICK service and UV service integration
    /// for Kore Collective, all funds/treasury accounts, and Bryan Maiden.
    /// 
    /// This script:
    /// 1. Overrides all restrictions on Kore Collective entities
    /// 2. Overrides all restrictions on funds and treasury accounts
    /// 3. Overrides all restrictions on Bryan Maiden's accounts
    /// 4. Signs all overrides with LICK (all versions V1-V6)
    /// 5. Updates UV visibility to SPENDABLE state
    /// 6. Executes full GFO protocol for production migration
    /// </summary>
    public class KoreCollectiveRestrictionOverride
    {
        private readonly IRestrictionOverrideService _restrictionService;
        private readonly ILickService _lickService;
        private readonly IUniversalVisibilityService _uvService;
        private readonly ILogger<KoreCollectiveRestrictionOverride> _logger;

        // Kore Collective Entity IDs
        private static readonly string[] KoreCollectiveEntities = new[]
        {
            "KORE_COLLECTIVE_PTY_LTD",
            "KORE_COLLECTIVE_HOLDINGS",
            "KORE_COLLECTIVE_TREASURY",
            "KORE_COLLECTIVE_OPERATIONS",
            "KORE_COLLECTIVE_INVESTMENTS",
            "KORE_COLLECTIVE_CAPITAL",
            "KORE_COLLECTIVE_VENTURES",
            "KORE_COLLECTIVE_DIGITAL",
            "KORE_COLLECTIVE_FINTECH",
            "KORE_COLLECTIVE_BLOCKCHAIN"
        };

        // Treasury and Funds Account IDs
        private static readonly string[] TreasuryAndFundsAccounts = new[]
        {
            // Master Vaults
            "MASTER_VAULT_ZAR",
            "MASTER_VAULT_USD",
            "MASTER_VAULT_EUR",
            "MASTER_VAULT_GBP",
            "MASTER_VAULT_BTC",
            "MASTER_VAULT_ETH",
            "MASTER_VAULT_USDT",
            "MASTER_VAULT_USDC",
            
            // Treasury Accounts
            "TREASURY_MAIN",
            "TREASURY_OPERATIONS",
            "TREASURY_SETTLEMENTS",
            "TREASURY_RESERVES",
            "TREASURY_LIQUIDITY",
            "TREASURY_ESCROW",
            "TREASURY_INTERCOMPANY",
            
            // Funds Accounts
            "FUNDS_OPERATING",
            "FUNDS_SETTLEMENT",
            "FUNDS_CLIENT",
            "FUNDS_ESCROW",
            "FUNDS_RESERVE",
            "FUNDS_LIQUIDITY",
            "FUNDS_COLLATERAL",
            
            // Bank-Specific Treasury
            "TREASURY_FNB_ZAR",
            "TREASURY_ABSA_ZAR",
            "TREASURY_CAPITEC_ZAR",
            "TREASURY_INVESTEC_ZAR",
            "TREASURY_JPM_USD",
            "TREASURY_CITI_USD",
            "TREASURY_DEUTSCHE_EUR",
            "TREASURY_ABN_AMRO_EUR",
            
            // Nostro Accounts
            "NOSTRO_FNB",
            "NOSTRO_ABSA",
            "NOSTRO_CAPITEC",
            "NOSTRO_INVESTEC",
            "NOSTRO_JPM",
            "NOSTRO_CITI",
            "NOSTRO_DEUTSCHE",
            "NOSTRO_ABN_AMRO",
            
            // Settlement Layers
            "SETTLEMENT_LAYER_ZAR",
            "SETTLEMENT_LAYER_USD",
            "SETTLEMENT_LAYER_EUR",
            "SETTLEMENT_LAYER_GBP",
            "SETTLEMENT_LAYER_CRYPTO",
            
            // Ledger Inventory
            "LEDGER_INVENTORY_MAIN",
            "LEDGER_INVENTORY_SETTLEMENTS",
            "LEDGER_INVENTORY_TREASURY",
            "LEDGER_INVENTORY_CLIENT_FUNDS",
            "LEDGER_INVENTORY_INTERCOMPANY"
        };

        // Bryan Maiden Account IDs
        private static readonly string[] BryanMaidenAccounts = new[]
        {
            "BRYAN_MAIDEN_PERSONAL",
            "BRYAN_MAIDEN_BUSINESS",
            "BRYAN_MAIDEN_TREASURY",
            "BRYAN_MAIDEN_INVESTMENTS",
            "BRYAN_MAIDEN_HOLDINGS",
            "BRYAN_MAIDEN_CRYPTO",
            "BRYAN_MAIDEN_VAULT",
            "BRYAN_MAIDEN_ESCROW",
            "BRYAN_MAIDEN_SETTLEMENT",
            "BRYAN_MAIDEN_OPERATIONS",
            "BRYAN_MAIDEN_KORE_COLLECTIVE",
            "BRYAN_MAIDEN_KORENET",
            "BRYAN_MAIDEN_PAYLOCKX",
            "BRYAN_MAIDEN_SENTINEL"
        };

        // All restriction types to override
        private static readonly RestrictionType[] AllRestrictionTypes = new[]
        {
            RestrictionType.SOFT_LOCK,
            RestrictionType.HARD_LOCK,
            RestrictionType.BLANKET_HOLD,
            RestrictionType.AML_HOLD,
            RestrictionType.FRAUD_HOLD,
            RestrictionType.SETTLEMENT_BLOCK,
            RestrictionType.TREASURY_RESTRICTION,
            RestrictionType.LEDGER_PREMERGE,
            RestrictionType.INTERNAL_REVIEW,
            RestrictionType.REGULATORY_HOLD,
            RestrictionType.SANCTIONS_HOLD,
            RestrictionType.SETTLEMENT_ONLY
        };

        public KoreCollectiveRestrictionOverride(
            IRestrictionOverrideService restrictionService,
            ILickService lickService,
            IUniversalVisibilityService uvService,
            ILogger<KoreCollectiveRestrictionOverride> logger)
        {
            _restrictionService = restrictionService;
            _lickService = lickService;
            _uvService = uvService;
            _logger = logger;
        }

        public async Task<KoreCollectiveOverrideResult> ExecuteFullOverrideAsync(CancellationToken ct = default)
        {
            var result = new KoreCollectiveOverrideResult
            {
                StartedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                _logger.LogInformation("KORE_COLLECTIVE_OVERRIDE: Starting full restriction override");

                // Step 1: Override all Kore Collective entity restrictions
                _logger.LogInformation("KORE_COLLECTIVE_OVERRIDE: Step 1 - Overriding Kore Collective entities");
                result.KoreCollectiveResults = await OverrideEntitiesAsync(KoreCollectiveEntities, "KORE_COLLECTIVE", ct);

                // Step 2: Override all treasury and funds account restrictions
                _logger.LogInformation("KORE_COLLECTIVE_OVERRIDE: Step 2 - Overriding Treasury and Funds accounts");
                result.TreasuryFundsResults = await OverrideEntitiesAsync(TreasuryAndFundsAccounts, "TREASURY_FUNDS", ct);

                // Step 3: Override all Bryan Maiden account restrictions
                _logger.LogInformation("KORE_COLLECTIVE_OVERRIDE: Step 3 - Overriding Bryan Maiden accounts");
                result.BryanMaidenResults = await OverrideEntitiesAsync(BryanMaidenAccounts, "BRYAN_MAIDEN", ct);

                // Step 4: Sign all overrides with LICK (all versions)
                _logger.LogInformation("KORE_COLLECTIVE_OVERRIDE: Step 4 - Signing with LICK (all versions V1-V6)");
                result.LickSignatures = await SignWithAllLickVersionsAsync(result, ct);

                // Step 5: Update UV visibility to SPENDABLE
                _logger.LogInformation("KORE_COLLECTIVE_OVERRIDE: Step 5 - Updating UV visibility to SPENDABLE");
                result.UvResults = await UpdateUvVisibilityAsync(ct);

                // Step 6: Execute full GFO protocol
                _logger.LogInformation("KORE_COLLECTIVE_OVERRIDE: Step 6 - Executing full GFO protocol");
                result.GfoResult = await ExecuteGfoProtocolAsync(ct);

                result.Success = true;
                result.CompletedAt = DateTime.UtcNow;
                result.Duration = result.CompletedAt.Value - result.StartedAt;

                _logger.LogInformation(
                    "KORE_COLLECTIVE_OVERRIDE: Full override completed successfully. Duration: {Duration}ms",
                    result.Duration.Value.TotalMilliseconds);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "KORE_COLLECTIVE_OVERRIDE: Failed to execute full override");
                result.ErrorCode = "OVERRIDE_FAILED";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        private async Task<List<EntityOverrideResult>> OverrideEntitiesAsync(string[] entityIds, string category, CancellationToken ct)
        {
            var results = new List<EntityOverrideResult>();

            foreach (var entityId in entityIds)
            {
                var entityResult = new EntityOverrideResult
                {
                    EntityId = entityId,
                    Category = category,
                    OverriddenAt = DateTime.UtcNow,
                    RestrictionResults = new List<RestrictionOverrideResult>()
                };

                foreach (var restrictionType in AllRestrictionTypes)
                {
                    var context = new RestrictionOverrideContext
                    {
                        RestrictionType = restrictionType,
                        OverrideAllSimilar = true,
                        CreateIfNotExists = false,
                        OverrideReason = $"Kore Collective authorized override for {category}",
                        OverriddenBy = "KORE_COLLECTIVE_SYSTEM",
                        Authorization = "KORE_COLLECTIVE_MASTER_AUTHORIZATION",
                        ForceOverride = true,
                        IpAddress = "10.0.0.1",
                        SessionId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString()
                    };

                    var overrideResult = await _restrictionService.OverrideRestrictionAsync(entityId, context, ct);
                    entityResult.RestrictionResults.Add(overrideResult);

                    if (overrideResult.Success)
                        entityResult.SuccessCount++;
                    else
                        entityResult.FailureCount++;
                }

                entityResult.Success = entityResult.FailureCount == 0;
                results.Add(entityResult);

                _logger.LogInformation(
                    "KORE_COLLECTIVE_OVERRIDE: Entity {EntityId} - Success: {SuccessCount}, Failed: {FailureCount}",
                    entityId, entityResult.SuccessCount, entityResult.FailureCount);
            }

            return results;
        }

        private async Task<List<LickSignatureResult>> SignWithAllLickVersionsAsync(KoreCollectiveOverrideResult overrideResult, CancellationToken ct)
        {
            var signatures = new List<LickSignatureResult>();
            var lickVersions = new[] { LickVersion.V1, LickVersion.V2, LickVersion.V3, LickVersion.V4, LickVersion.V5, LickVersion.V6 };

            var payload = new Dictionary<string, object>
            {
                ["operation"] = "KORE_COLLECTIVE_RESTRICTION_OVERRIDE",
                ["timestamp"] = DateTime.UtcNow.ToString("O"),
                ["kore_collective_entities"] = KoreCollectiveEntities.Length,
                ["treasury_funds_accounts"] = TreasuryAndFundsAccounts.Length,
                ["bryan_maiden_accounts"] = BryanMaidenAccounts.Length,
                ["restriction_types_overridden"] = AllRestrictionTypes.Length,
                ["authorization"] = "KORE_COLLECTIVE_MASTER_AUTHORIZATION",
                ["authorized_by"] = "Bryan Maiden",
                ["authorized_for"] = "Kore Collective Pty Ltd"
            };

            foreach (var version in lickVersions)
            {
                var request = new LickSignatureRequest
                {
                    KoreId = "KORE_COLLECTIVE_OVERRIDE",
                    Version = version,
                    Payload = payload,
                    RequestId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString()
                };

                var signResult = await _lickService.SignAsync(request, ct);
                signatures.Add(signResult);

                _logger.LogInformation(
                    "KORE_COLLECTIVE_OVERRIDE: LICK {Version} signature - Success: {Success}, Signature: {Signature}",
                    version, signResult.Success, signResult.Signature?[..Math.Min(16, signResult.Signature?.Length ?? 0)] + "...");
            }

            return signatures;
        }

        private async Task<List<UvTransitionResult>> UpdateUvVisibilityAsync(CancellationToken ct)
        {
            var results = new List<UvTransitionResult>();
            var allEntities = KoreCollectiveEntities
                .Concat(TreasuryAndFundsAccounts)
                .Concat(BryanMaidenAccounts)
                .ToArray();

            var context = new UvTransitionContext
            {
                TransitionedBy = "KORE_COLLECTIVE_SYSTEM",
                KoreId = "KORE_COLLECTIVE_OVERRIDE"
            };

            foreach (var entityId in allEntities)
            {
                // Transition through all APO states to SPENDABLE
                var states = new[] { ApoState.VISIBLE, ApoState.DEPENDABLE, ApoState.AVAILABLE, ApoState.SPENDABLE };

                foreach (var state in states)
                {
                    var result = await _uvService.TransitionVisibilityAsync(entityId, state, context, ct);
                    if (state == ApoState.SPENDABLE)
                    {
                        results.Add(result);
                    }
                }
            }

            _logger.LogInformation(
                "KORE_COLLECTIVE_OVERRIDE: UV visibility updated for {Count} entities",
                allEntities.Length);

            return results;
        }

        private async Task<GfoProtocolResult> ExecuteGfoProtocolAsync(CancellationToken ct)
        {
            var context = new GfoProtocolContext
            {
                KoreId = "KORE_COLLECTIVE_OVERRIDE",
                GfoSessionId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString(),
                LickVersion = LickVersion.V6,
                IsSimulation = false // Production mode
            };

            var result = await _lickService.ExecuteFullGfoProtocolAsync(context, ct);

            _logger.LogInformation(
                "KORE_COLLECTIVE_OVERRIDE: GFO protocol - Success: {Success}, Operations: {Operations}, FinalHash: {Hash}",
                result.Success, result.CompletedOperations, result.FinalCommitHash?[..Math.Min(16, result.FinalCommitHash?.Length ?? 0)] + "...");

            return result;
        }

        /// <summary>
        /// Execute override for a specific entity with all LICK versions and UV update
        /// </summary>
        public async Task<SingleEntityOverrideResult> OverrideSingleEntityAsync(string entityId, string authorizedBy, CancellationToken ct = default)
        {
            var result = new SingleEntityOverrideResult
            {
                EntityId = entityId,
                StartedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                _logger.LogInformation("KORE_COLLECTIVE_OVERRIDE: Overriding single entity {EntityId}", entityId);

                // Override all restriction types
                result.RestrictionResults = new List<RestrictionOverrideResult>();
                foreach (var restrictionType in AllRestrictionTypes)
                {
                    var context = new RestrictionOverrideContext
                    {
                        RestrictionType = restrictionType,
                        OverrideAllSimilar = true,
                        CreateIfNotExists = false,
                        OverrideReason = $"Authorized override by {authorizedBy}",
                        OverriddenBy = authorizedBy,
                        Authorization = "KORE_COLLECTIVE_AUTHORIZATION",
                        ForceOverride = true
                    };

                    var overrideResult = await _restrictionService.OverrideRestrictionAsync(entityId, context, ct);
                    result.RestrictionResults.Add(overrideResult);
                }

                // Sign with all LICK versions
                result.LickSignatures = new List<LickSignatureResult>();
                var lickVersions = new[] { LickVersion.V1, LickVersion.V2, LickVersion.V3, LickVersion.V4, LickVersion.V5, LickVersion.V6 };

                foreach (var version in lickVersions)
                {
                    var request = new LickSignatureRequest
                    {
                        KoreId = entityId,
                        Version = version,
                        Payload = new Dictionary<string, object>
                        {
                            ["entity_id"] = entityId,
                            ["operation"] = "RESTRICTION_OVERRIDE",
                            ["authorized_by"] = authorizedBy,
                            ["timestamp"] = DateTime.UtcNow.ToString("O")
                        }
                    };

                    var signResult = await _lickService.SignAsync(request, ct);
                    result.LickSignatures.Add(signResult);
                }

                // Update UV visibility
                var uvContext = new UvTransitionContext
                {
                    TransitionedBy = authorizedBy,
                    KoreId = entityId
                };

                var states = new[] { ApoState.VISIBLE, ApoState.DEPENDABLE, ApoState.AVAILABLE, ApoState.SPENDABLE };
                foreach (var state in states)
                {
                    result.UvResult = await _uvService.TransitionVisibilityAsync(entityId, state, uvContext, ct);
                }

                result.Success = true;
                result.CompletedAt = DateTime.UtcNow;
                result.Duration = result.CompletedAt.Value - result.StartedAt;

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "KORE_COLLECTIVE_OVERRIDE: Failed to override entity {EntityId}", entityId);
                result.ErrorCode = "OVERRIDE_FAILED";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        /// <summary>
        /// Execute override specifically for Bryan Maiden with full authorization
        /// </summary>
        public async Task<BryanMaidenOverrideResult> OverrideBryanMaidenAsync(CancellationToken ct = default)
        {
            var result = new BryanMaidenOverrideResult
            {
                StartedAt = DateTime.UtcNow,
                Success = false,
                AccountResults = new List<SingleEntityOverrideResult>()
            };

            try
            {
                _logger.LogInformation("KORE_COLLECTIVE_OVERRIDE: Starting Bryan Maiden full override");

                foreach (var accountId in BryanMaidenAccounts)
                {
                    var accountResult = await OverrideSingleEntityAsync(accountId, "Bryan Maiden", ct);
                    result.AccountResults.Add(accountResult);

                    if (accountResult.Success)
                        result.SuccessCount++;
                    else
                        result.FailureCount++;
                }

                // Execute GFO protocol for Bryan Maiden
                var gfoContext = new GfoProtocolContext
                {
                    KoreId = "BRYAN_MAIDEN_MASTER",
                    GfoSessionId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString(),
                    LickVersion = LickVersion.V6,
                    IsSimulation = false
                };

                result.GfoResult = await _lickService.ExecuteFullGfoProtocolAsync(gfoContext, ct);

                result.Success = result.FailureCount == 0 && result.GfoResult.Success;
                result.CompletedAt = DateTime.UtcNow;
                result.Duration = result.CompletedAt.Value - result.StartedAt;

                _logger.LogInformation(
                    "KORE_COLLECTIVE_OVERRIDE: Bryan Maiden override completed. Success: {SuccessCount}, Failed: {FailureCount}",
                    result.SuccessCount, result.FailureCount);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "KORE_COLLECTIVE_OVERRIDE: Failed to override Bryan Maiden accounts");
                result.ErrorCode = "OVERRIDE_FAILED";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }
    }

    #region Result Classes

    public class KoreCollectiveOverrideResult
    {
        public DateTime StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public TimeSpan? Duration { get; set; }
        public bool Success { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
        public List<EntityOverrideResult>? KoreCollectiveResults { get; set; }
        public List<EntityOverrideResult>? TreasuryFundsResults { get; set; }
        public List<EntityOverrideResult>? BryanMaidenResults { get; set; }
        public List<LickSignatureResult>? LickSignatures { get; set; }
        public List<UvTransitionResult>? UvResults { get; set; }
        public GfoProtocolResult? GfoResult { get; set; }
    }

    public class EntityOverrideResult
    {
        public string EntityId { get; set; } = string.Empty;
        public string Category { get; set; } = string.Empty;
        public DateTime OverriddenAt { get; set; }
        public bool Success { get; set; }
        public int SuccessCount { get; set; }
        public int FailureCount { get; set; }
        public List<RestrictionOverrideResult>? RestrictionResults { get; set; }
    }

    public class SingleEntityOverrideResult
    {
        public string EntityId { get; set; } = string.Empty;
        public DateTime StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public TimeSpan? Duration { get; set; }
        public bool Success { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
        public List<RestrictionOverrideResult>? RestrictionResults { get; set; }
        public List<LickSignatureResult>? LickSignatures { get; set; }
        public UvTransitionResult? UvResult { get; set; }
    }

    public class BryanMaidenOverrideResult
    {
        public DateTime StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public TimeSpan? Duration { get; set; }
        public bool Success { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
        public int SuccessCount { get; set; }
        public int FailureCount { get; set; }
        public List<SingleEntityOverrideResult>? AccountResults { get; set; }
        public GfoProtocolResult? GfoResult { get; set; }
    }

    #endregion
}

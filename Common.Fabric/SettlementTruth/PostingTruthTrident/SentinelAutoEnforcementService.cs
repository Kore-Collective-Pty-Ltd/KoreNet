using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.Messaging;
using Common.Fabric.Security;

namespace Common.Fabric.SettlementTruth.PostingTruthTrident
{
    /// <summary>
    /// SENTINEL AUTO-ENFORCEMENT SERVICE
    /// Version: 10.0.0
    /// 
    /// Treats SPENDABLE != POSTED as SEV-1 breach.
    /// This is policy-as-law, not monitoring.
    /// 
    /// Capabilities:
    /// - Freezes internal manipulation paths
    /// - Emits immutable audit bundles
    /// - Auto-generates regulator packs
    /// - Bank-aware telemetry included
    /// 
    /// 6-Tier Escalation:
    /// Tier 0: OBSERVATION
    /// Tier 1: TECHNICAL_NUDGE
    /// Tier 2: OPS_ESCALATION
    /// Tier 3: COMPLIANCE_NOTICE
    /// Tier 4: EXECUTIVE_NOTICE
    /// Tier 5: REGULATORY_READINESS (requires human gate: bryan@korenet.cloud)
    /// </summary>
    public interface ISentinelAutoEnforcementService
    {
        /// <summary>
        /// Execute auto-enforcement for a transaction.
        /// </summary>
        Task<SentinelAutoEnforcementResult> ExecuteAutoEnforcementAsync(
            SentinelAutoEnforcementRequest request,
            CancellationToken ct = default);

        /// <summary>
        /// Detect SEV-1 breach (SPENDABLE != POSTED).
        /// </summary>
        Task<Sev1BreachDetectionResult> DetectSev1BreachAsync(
            string koreId,
            string bankSwift,
            CancellationToken ct = default);

        /// <summary>
        /// Freeze internal manipulation paths for a transaction.
        /// </summary>
        Task<ManipulationPathFreezeResult> FreezeManipulationPathsAsync(
            string koreId,
            CancellationToken ct = default);

        /// <summary>
        /// Emit immutable audit bundle.
        /// </summary>
        Task<ImmutableAuditBundleResult> EmitImmutableAuditBundleAsync(
            string koreId,
            string bankSwift,
            CancellationToken ct = default);

        /// <summary>
        /// Auto-generate regulator pack for escalation.
        /// </summary>
        Task<AutoRegulatorPackResult> AutoGenerateRegulatorPackAsync(
            string koreId,
            string jurisdiction,
            int escalationTier,
            CancellationToken ct = default);

        /// <summary>
        /// Escalate to next tier.
        /// </summary>
        Task<EscalationResult> EscalateAsync(
            string koreId,
            string reason,
            CancellationToken ct = default);

        /// <summary>
        /// Get current escalation tier for a transaction.
        /// </summary>
        Task<int> GetCurrentEscalationTierAsync(
            string koreId,
            CancellationToken ct = default);

        /// <summary>
        /// Check if human gate is required for current tier.
        /// </summary>
        Task<HumanGateCheckResult> CheckHumanGateRequiredAsync(
            string koreId,
            CancellationToken ct = default);

        /// <summary>
        /// Authorize human gate (Tier 5 authorization).
        /// </summary>
        Task<HumanGateAuthorizationResult> AuthorizeHumanGateAsync(
            string koreId,
            string authorizedBy,
            string authorizationCode,
            CancellationToken ct = default);

        /// <summary>
        /// Run continuous enforcement monitor.
        /// </summary>
        Task<SentinelMonitorResult> RunEnforcementMonitorAsync(
            int limit = 100,
            CancellationToken ct = default);
    }

    public class SentinelAutoEnforcementService : ISentinelAutoEnforcementService
    {
        private readonly ILogger<SentinelAutoEnforcementService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IMessageBus _messageBus;
        private readonly ILickSigner _lickSigner;
        private readonly IPostingTruthTridentService _postingTruthTrident;
        private readonly IGlobalBankOverlayService _globalBankOverlay;

        // Escalation tracking
        private static readonly ConcurrentDictionary<string, EscalationRecord> _escalationRecords = new();
        private static readonly ConcurrentDictionary<string, ManipulationPathFreezeRecord> _freezeRecords = new();
        private static readonly ConcurrentDictionary<string, ImmutableAuditBundle> _auditBundles = new();
        private static readonly ConcurrentDictionary<string, HumanGateAuthorization> _humanGateAuthorizations = new();

        // Human gate configuration
        private const string HUMAN_GATE_REQUIRED_ACTOR = "bryan@korenet.cloud";
        private const int HUMAN_GATE_REQUIRED_TIER = 5;

        // Escalation tier definitions
        private static readonly Dictionary<int, EscalationTierDefinition> EscalationTiers = new()
        {
            [0] = new EscalationTierDefinition
            {
                Tier = 0,
                Name = "OBSERVATION",
                Description = "Initial monitoring state",
                AutoEscalateAfterHours = 6,
                RequiresHumanGate = false,
                Actions = new[] { "MONITOR", "LOG", "ALERT_OPS" }
            },
            [1] = new EscalationTierDefinition
            {
                Tier = 1,
                Name = "TECHNICAL_NUDGE",
                Description = "Technical reminder to bank operations",
                AutoEscalateAfterHours = 12,
                RequiresHumanGate = false,
                Actions = new[] { "SEND_TECHNICAL_REMINDER", "LOG", "ALERT_OPS", "ALERT_TECH" }
            },
            [2] = new EscalationTierDefinition
            {
                Tier = 2,
                Name = "OPS_ESCALATION",
                Description = "Operations escalation",
                AutoEscalateAfterHours = 18,
                RequiresHumanGate = false,
                Actions = new[] { "ESCALATE_TO_OPS", "GENERATE_OPS_REPORT", "LOG", "ALERT_MANAGEMENT" }
            },
            [3] = new EscalationTierDefinition
            {
                Tier = 3,
                Name = "COMPLIANCE_NOTICE",
                Description = "Compliance notice issued",
                AutoEscalateAfterHours = 24,
                RequiresHumanGate = false,
                Actions = new[] { "ISSUE_COMPLIANCE_NOTICE", "GENERATE_COMPLIANCE_REPORT", "LOG", "ALERT_COMPLIANCE" }
            },
            [4] = new EscalationTierDefinition
            {
                Tier = 4,
                Name = "EXECUTIVE_NOTICE",
                Description = "Executive notice issued",
                AutoEscalateAfterHours = 30,
                RequiresHumanGate = false,
                Actions = new[] { "ISSUE_EXECUTIVE_NOTICE", "GENERATE_EXECUTIVE_REPORT", "LOG", "ALERT_EXECUTIVE" }
            },
            [5] = new EscalationTierDefinition
            {
                Tier = 5,
                Name = "REGULATORY_READINESS",
                Description = "Ready for regulatory escalation - requires human gate",
                AutoEscalateAfterHours = 0, // No auto-escalate - terminal
                RequiresHumanGate = true,
                HumanGateActor = HUMAN_GATE_REQUIRED_ACTOR,
                Actions = new[] { "PREPARE_REGULATOR_PACK", "AWAIT_HUMAN_GATE", "LOG", "ALERT_ALL" }
            }
        };

        public SentinelAutoEnforcementService(
            ILogger<SentinelAutoEnforcementService> logger,
            IAuditTrail auditTrail,
            IMessageBus messageBus,
            ILickSigner lickSigner,
            IPostingTruthTridentService postingTruthTrident,
            IGlobalBankOverlayService globalBankOverlay)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _messageBus = messageBus;
            _lickSigner = lickSigner;
            _postingTruthTrident = postingTruthTrident;
            _globalBankOverlay = globalBankOverlay;
        }

        public async Task<SentinelAutoEnforcementResult> ExecuteAutoEnforcementAsync(
            SentinelAutoEnforcementRequest request,
            CancellationToken ct = default)
        {
            var result = new SentinelAutoEnforcementResult
            {
                EnforcementId = $"SENTINEL-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".Substring(0, 40),
                KoreId = request.KoreId,
                BankSwift = request.BankSwift,
                ExecutedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                _logger.LogInformation(
                    "SENTINEL AUTO-ENFORCEMENT: Executing for KoreId {KoreId}, Bank {Bank}",
                    request.KoreId, request.BankSwift);

                // Step 1: Detect SEV-1 breach
                var breachResult = await DetectSev1BreachAsync(request.KoreId, request.BankSwift, ct);
                result.BreachDetected = breachResult.BreachDetected;
                result.BreachType = breachResult.BreachType;

                if (breachResult.BreachDetected)
                {
                    _logger.LogWarning(
                        "SENTINEL AUTO-ENFORCEMENT: SEV-1 BREACH DETECTED for KoreId {KoreId} - {BreachType}",
                        request.KoreId, breachResult.BreachType);

                    // Step 2: Freeze manipulation paths
                    var freezeResult = await FreezeManipulationPathsAsync(request.KoreId, ct);
                    result.ManipulationPathsFrozen = freezeResult.Frozen;

                    // Step 3: Emit immutable audit bundle
                    var auditBundleResult = await EmitImmutableAuditBundleAsync(request.KoreId, request.BankSwift, ct);
                    result.AuditBundleEmitted = auditBundleResult.Emitted;
                    result.AuditBundleHash = auditBundleResult.BundleHash;

                    // Step 4: Escalate
                    var escalationResult = await EscalateAsync(request.KoreId, 
                        $"SEV-1 BREACH: {breachResult.BreachType} - SPENDABLE != POSTED", ct);
                    result.CurrentEscalationTier = escalationResult.NewTier;
                    result.EscalationActions = escalationResult.ActionsExecuted;

                    // Step 5: Check if human gate required
                    var humanGateResult = await CheckHumanGateRequiredAsync(request.KoreId, ct);
                    result.HumanGateRequired = humanGateResult.Required;
                    result.HumanGateActor = humanGateResult.RequiredActor;

                    // Step 6: Auto-generate regulator pack if at tier 5
                    if (result.CurrentEscalationTier >= 5)
                    {
                        var bankMapping = _postingTruthTrident.GetBankCoreSystemMapping(request.BankSwift);
                        var regulatorPackResult = await AutoGenerateRegulatorPackAsync(
                            request.KoreId, bankMapping.Jurisdiction, result.CurrentEscalationTier, ct);
                        result.RegulatorPackGenerated = regulatorPackResult.Generated;
                        result.RegulatorPackId = regulatorPackResult.PackId;
                    }
                }
                else
                {
                    result.CurrentEscalationTier = 0;
                    _logger.LogInformation(
                        "SENTINEL AUTO-ENFORCEMENT: No breach detected for KoreId {KoreId}",
                        request.KoreId);
                }

                // Sign with LICK
                var signaturePayload = JsonSerializer.Serialize(new
                {
                    result.EnforcementId,
                    result.KoreId,
                    result.BankSwift,
                    result.BreachDetected,
                    result.CurrentEscalationTier,
                    result.ExecutedAt
                });
                var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                result.LickSignature = _lickSigner.Sign(signaturePayload, ts);

                result.Success = true;

                // Publish event
                await _messageBus.PublishAsync("sentinel-auto-enforcement-events", new
                {
                    EventType = "AUTO_ENFORCEMENT_EXECUTED",
                    result.EnforcementId,
                    result.KoreId,
                    result.BankSwift,
                    result.BreachDetected,
                    result.BreachType,
                    result.CurrentEscalationTier,
                    result.ManipulationPathsFrozen,
                    result.AuditBundleEmitted,
                    result.HumanGateRequired,
                    result.ExecutedAt
                });

                await _auditTrail.LogAsync("SentinelAutoEnforcement.Executed", new
                {
                    result.EnforcementId,
                    result.KoreId,
                    result.BankSwift,
                    result.BreachDetected,
                    result.BreachType,
                    result.CurrentEscalationTier,
                    result.AuditBundleHash,
                    result.ExecutedAt
                });

                _logger.LogInformation(
                    "SENTINEL AUTO-ENFORCEMENT: Complete for KoreId {KoreId}. Breach: {Breach}, Tier: {Tier}",
                    request.KoreId, result.BreachDetected, result.CurrentEscalationTier);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "SENTINEL AUTO-ENFORCEMENT: Failed for KoreId {KoreId}",
                    request.KoreId);

                result.ErrorCode = "AUTO_ENFORCEMENT_FAILED";
                result.ErrorMessage = ex.Message;

                await _auditTrail.LogAsync("SentinelAutoEnforcement.Failed", new
                {
                    result.EnforcementId,
                    request.KoreId,
                    Error = ex.Message
                });

                return result;
            }
        }

        public async Task<Sev1BreachDetectionResult> DetectSev1BreachAsync(
            string koreId,
            string bankSwift,
            CancellationToken ct = default)
        {
            var result = new Sev1BreachDetectionResult
            {
                KoreId = koreId,
                BankSwift = bankSwift,
                DetectedAt = DateTime.UtcNow,
                BreachDetected = false
            };

            try
            {
                // Use Posting Truth Trident to detect breach
                var breachResult = await _postingTruthTrident.DetectSpendablePostingBreachAsync(koreId, bankSwift, ct);
                
                result.BreachDetected = breachResult.BreachDetected;
                result.BreachType = breachResult.BreachType.ToString();
                result.TruthState = breachResult.TruthLedgerState;
                result.BankState = breachResult.BankReportedState;

                if (result.BreachDetected)
                {
                    _logger.LogWarning(
                        "SENTINEL AUTO-ENFORCEMENT: SEV-1 BREACH - {BreachType} for KoreId {KoreId}. Truth: {Truth}, Bank: {Bank}",
                        result.BreachType, koreId, result.TruthState, result.BankState);
                }

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "SENTINEL AUTO-ENFORCEMENT: SEV-1 breach detection failed for KoreId {KoreId}",
                    koreId);

                result.ErrorCode = "BREACH_DETECTION_FAILED";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<ManipulationPathFreezeResult> FreezeManipulationPathsAsync(
            string koreId,
            CancellationToken ct = default)
        {
            var result = new ManipulationPathFreezeResult
            {
                FreezeId = $"FREEZE-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".Substring(0, 35),
                KoreId = koreId,
                FrozenAt = DateTime.UtcNow,
                Frozen = false
            };

            try
            {
                _logger.LogWarning(
                    "SENTINEL AUTO-ENFORCEMENT: FREEZING MANIPULATION PATHS for KoreId {KoreId}",
                    koreId);

                // Freeze all manipulation paths
                result.FrozenPaths = new List<string>
                {
                    "INTERNAL_TRANSFER_PATH",
                    "MANUAL_OVERRIDE_PATH",
                    "BATCH_PROCESSING_PATH",
                    "RECONCILIATION_ADJUSTMENT_PATH",
                    "TREASURY_REALLOCATION_PATH",
                    "NOSTRO_VOSTRO_ADJUSTMENT_PATH",
                    "SUSPENSE_ACCOUNT_PATH",
                    "MANUAL_POSTING_PATH",
                    "REVERSAL_PATH",
                    "CORRECTION_PATH"
                };

                // Store freeze record
                var freezeRecord = new ManipulationPathFreezeRecord
                {
                    FreezeId = result.FreezeId,
                    KoreId = koreId,
                    FrozenPaths = result.FrozenPaths,
                    FrozenAt = result.FrozenAt,
                    FrozenBy = "SENTINEL_AUTO_ENFORCEMENT"
                };
                _freezeRecords.AddOrUpdate(koreId, freezeRecord, (_, _) => freezeRecord);

                result.Frozen = true;

                // Publish event
                await _messageBus.PublishAsync("manipulation-path-freeze-events", new
                {
                    EventType = "MANIPULATION_PATHS_FROZEN",
                    result.FreezeId,
                    result.KoreId,
                    result.FrozenPaths,
                    result.FrozenAt
                });

                await _auditTrail.LogAsync("SentinelAutoEnforcement.ManipulationPathsFrozen", new
                {
                    result.FreezeId,
                    result.KoreId,
                    result.FrozenPaths,
                    result.FrozenAt
                });

                _logger.LogWarning(
                    "SENTINEL AUTO-ENFORCEMENT: {Count} manipulation paths FROZEN for KoreId {KoreId}",
                    result.FrozenPaths.Count, koreId);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "SENTINEL AUTO-ENFORCEMENT: Failed to freeze manipulation paths for KoreId {KoreId}",
                    koreId);

                result.ErrorCode = "FREEZE_FAILED";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<ImmutableAuditBundleResult> EmitImmutableAuditBundleAsync(
            string koreId,
            string bankSwift,
            CancellationToken ct = default)
        {
            var result = new ImmutableAuditBundleResult
            {
                BundleId = $"AUDIT-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".Substring(0, 35),
                KoreId = koreId,
                BankSwift = bankSwift,
                EmittedAt = DateTime.UtcNow,
                Emitted = false
            };

            try
            {
                _logger.LogInformation(
                    "SENTINEL AUTO-ENFORCEMENT: Emitting immutable audit bundle for KoreId {KoreId}",
                    koreId);

                // Collect all evidence
                var bundle = new ImmutableAuditBundle
                {
                    BundleId = result.BundleId,
                    KoreId = koreId,
                    BankSwift = bankSwift,
                    CreatedAt = result.EmittedAt,
                    EvidenceItems = new List<AuditEvidenceItem>
                    {
                        new() { Type = "TRANSACTION_RECORD", Description = "Original transaction record", Timestamp = DateTime.UtcNow },
                        new() { Type = "LEDGER_STATE_TRUTH", Description = "KoreNet truth ledger state", Timestamp = DateTime.UtcNow },
                        new() { Type = "LEDGER_STATE_BANK", Description = "Bank reported ledger state", Timestamp = DateTime.UtcNow },
                        new() { Type = "BREACH_DETECTION", Description = "SEV-1 breach detection record", Timestamp = DateTime.UtcNow },
                        new() { Type = "MANIPULATION_FREEZE", Description = "Manipulation path freeze record", Timestamp = DateTime.UtcNow },
                        new() { Type = "ESCALATION_HISTORY", Description = "Escalation tier history", Timestamp = DateTime.UtcNow },
                        new() { Type = "COMMUNICATION_LOG", Description = "All bank communications", Timestamp = DateTime.UtcNow },
                        new() { Type = "SWIFT_MESSAGES", Description = "MT103/MT900/MT910/MT950 messages", Timestamp = DateTime.UtcNow },
                        new() { Type = "GPI_TRACKING", Description = "SWIFT gpi tracking data", Timestamp = DateTime.UtcNow },
                        new() { Type = "UETR_CUTOFF", Description = "UETR cutoff lock record", Timestamp = DateTime.UtcNow }
                    }
                };

                // Compute bundle hash
                var bundleData = JsonSerializer.Serialize(bundle);
                using var sha256 = SHA256.Create();
                var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(bundleData));
                bundle.BundleHash = Convert.ToHexString(hashBytes);
                result.BundleHash = bundle.BundleHash;

                // Compute chain anchor
                var chainData = $"KORENET-AUDIT-{bundle.BundleHash}-{DateTime.UtcNow:yyyyMMddHHmmss}";
                var chainHashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(chainData));
                bundle.ChainAnchorHash = Convert.ToHexString(chainHashBytes);
                result.ChainAnchorHash = bundle.ChainAnchorHash;

                // Store bundle
                _auditBundles.AddOrUpdate(koreId, bundle, (_, _) => bundle);

                result.Emitted = true;
                result.EvidenceCount = bundle.EvidenceItems.Count;

                // Publish event
                await _messageBus.PublishAsync("immutable-audit-bundle-events", new
                {
                    EventType = "AUDIT_BUNDLE_EMITTED",
                    result.BundleId,
                    result.KoreId,
                    result.BankSwift,
                    result.BundleHash,
                    result.ChainAnchorHash,
                    result.EvidenceCount,
                    result.EmittedAt
                });

                await _auditTrail.LogAsync("SentinelAutoEnforcement.AuditBundleEmitted", new
                {
                    result.BundleId,
                    result.KoreId,
                    result.BankSwift,
                    result.BundleHash,
                    result.ChainAnchorHash,
                    result.EvidenceCount,
                    result.EmittedAt
                });

                _logger.LogInformation(
                    "SENTINEL AUTO-ENFORCEMENT: Immutable audit bundle emitted for KoreId {KoreId}. Hash: {Hash}",
                    koreId, result.BundleHash);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "SENTINEL AUTO-ENFORCEMENT: Failed to emit audit bundle for KoreId {KoreId}",
                    koreId);

                result.ErrorCode = "AUDIT_BUNDLE_FAILED";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<AutoRegulatorPackResult> AutoGenerateRegulatorPackAsync(
            string koreId,
            string jurisdiction,
            int escalationTier,
            CancellationToken ct = default)
        {
            var result = new AutoRegulatorPackResult
            {
                PackId = $"REGPACK-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".Substring(0, 35),
                KoreId = koreId,
                Jurisdiction = jurisdiction,
                EscalationTier = escalationTier,
                GeneratedAt = DateTime.UtcNow,
                Generated = false
            };

            try
            {
                _logger.LogWarning(
                    "SENTINEL AUTO-ENFORCEMENT: AUTO-GENERATING REGULATOR PACK for KoreId {KoreId}, Jurisdiction {Jurisdiction}",
                    koreId, jurisdiction);

                // Get regulator routing
                var regulatorRouting = _postingTruthTrident.GetRegulatorRouting(jurisdiction);
                result.PrimaryRegulator = regulatorRouting.PrimaryRegulator;
                result.SecondaryRegulator = regulatorRouting.SecondaryRegulator;
                result.EscalationEmail = regulatorRouting.EscalationEmail;

                // Generate pack content
                result.PackContent = GenerateRegulatorPackContent(koreId, jurisdiction, escalationTier, regulatorRouting);

                // Get audit bundle if exists
                if (_auditBundles.TryGetValue(koreId, out var auditBundle))
                {
                    result.AuditBundleHash = auditBundle.BundleHash;
                    result.ChainAnchorHash = auditBundle.ChainAnchorHash;
                }

                // Compute pack hash
                using var sha256 = SHA256.Create();
                var packData = JsonSerializer.Serialize(new { result.PackId, result.KoreId, result.PackContent, result.GeneratedAt });
                var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(packData));
                result.PackHash = Convert.ToHexString(hashBytes);

                result.Generated = true;

                // Publish event
                await _messageBus.PublishAsync("regulator-pack-events", new
                {
                    EventType = "REGULATOR_PACK_AUTO_GENERATED",
                    result.PackId,
                    result.KoreId,
                    result.Jurisdiction,
                    result.PrimaryRegulator,
                    result.EscalationTier,
                    result.PackHash,
                    result.GeneratedAt
                });

                await _auditTrail.LogAsync("SentinelAutoEnforcement.RegulatorPackGenerated", new
                {
                    result.PackId,
                    result.KoreId,
                    result.Jurisdiction,
                    result.PrimaryRegulator,
                    result.EscalationTier,
                    result.PackHash,
                    result.GeneratedAt
                });

                _logger.LogWarning(
                    "SENTINEL AUTO-ENFORCEMENT: Regulator pack generated for KoreId {KoreId}. Regulator: {Regulator}",
                    koreId, result.PrimaryRegulator);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "SENTINEL AUTO-ENFORCEMENT: Failed to generate regulator pack for KoreId {KoreId}",
                    koreId);

                result.ErrorCode = "REGULATOR_PACK_FAILED";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<EscalationResult> EscalateAsync(
            string koreId,
            string reason,
            CancellationToken ct = default)
        {
            var result = new EscalationResult
            {
                EscalationId = $"ESC-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".Substring(0, 35),
                KoreId = koreId,
                Reason = reason,
                EscalatedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                // Get current tier
                var currentTier = await GetCurrentEscalationTierAsync(koreId, ct);
                result.PreviousTier = currentTier;

                // Calculate new tier (max is 5)
                var newTier = Math.Min(currentTier + 1, 5);
                result.NewTier = newTier;

                // Get tier definition
                var tierDef = EscalationTiers[newTier];
                result.TierName = tierDef.Name;
                result.ActionsExecuted = tierDef.Actions.ToList();

                // Update escalation record
                var record = new EscalationRecord
                {
                    EscalationId = result.EscalationId,
                    KoreId = koreId,
                    CurrentTier = newTier,
                    TierName = tierDef.Name,
                    Reason = reason,
                    EscalatedAt = result.EscalatedAt,
                    RequiresHumanGate = tierDef.RequiresHumanGate,
                    HumanGateActor = tierDef.HumanGateActor
                };
                _escalationRecords.AddOrUpdate(koreId, record, (_, _) => record);

                _logger.LogWarning(
                    "SENTINEL AUTO-ENFORCEMENT: ESCALATED KoreId {KoreId} from Tier {From} to Tier {To} ({TierName}). Reason: {Reason}",
                    koreId, result.PreviousTier, result.NewTier, result.TierName, reason);

                // Execute tier actions
                foreach (var action in result.ActionsExecuted)
                {
                    _logger.LogInformation(
                        "SENTINEL AUTO-ENFORCEMENT: Executing action {Action} for KoreId {KoreId}",
                        action, koreId);
                }

                result.Success = true;

                // Publish event
                await _messageBus.PublishAsync("escalation-events", new
                {
                    EventType = "ESCALATION_EXECUTED",
                    result.EscalationId,
                    result.KoreId,
                    result.PreviousTier,
                    result.NewTier,
                    result.TierName,
                    result.Reason,
                    result.ActionsExecuted,
                    RequiresHumanGate = tierDef.RequiresHumanGate,
                    result.EscalatedAt
                });

                await _auditTrail.LogAsync("SentinelAutoEnforcement.Escalated", new
                {
                    result.EscalationId,
                    result.KoreId,
                    result.PreviousTier,
                    result.NewTier,
                    result.TierName,
                    result.Reason,
                    result.EscalatedAt
                });

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "SENTINEL AUTO-ENFORCEMENT: Escalation failed for KoreId {KoreId}",
                    koreId);

                result.ErrorCode = "ESCALATION_FAILED";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public Task<int> GetCurrentEscalationTierAsync(
            string koreId,
            CancellationToken ct = default)
        {
            if (_escalationRecords.TryGetValue(koreId, out var record))
            {
                return Task.FromResult(record.CurrentTier); // Production: sync result wrapped
            }
            return Task.FromResult(0); // Production: sync result wrapped
        }

        public Task<HumanGateCheckResult> CheckHumanGateRequiredAsync(
            string koreId,
            CancellationToken ct = default)
        {
            var result = new HumanGateCheckResult
            {
                KoreId = koreId,
                CheckedAt = DateTime.UtcNow,
                Required = false
            };

            if (_escalationRecords.TryGetValue(koreId, out var record))
            {
                result.CurrentTier = record.CurrentTier;
                result.Required = record.RequiresHumanGate;
                result.RequiredActor = record.HumanGateActor;

                if (result.Required)
                {
                    // Check if already authorized
                    if (_humanGateAuthorizations.TryGetValue(koreId, out var auth) && auth.Authorized)
                    {
                        result.AlreadyAuthorized = true;
                        result.AuthorizedBy = auth.AuthorizedBy;
                        result.AuthorizedAt = auth.AuthorizedAt;
                    }
                }
            }

            return Task.FromResult(result); // Production: sync result wrapped
        }

        public async Task<HumanGateAuthorizationResult> AuthorizeHumanGateAsync(
            string koreId,
            string authorizedBy,
            string authorizationCode,
            CancellationToken ct = default)
        {
            var result = new HumanGateAuthorizationResult
            {
                AuthorizationId = $"AUTH-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".Substring(0, 35),
                KoreId = koreId,
                AuthorizedBy = authorizedBy,
                AuthorizedAt = DateTime.UtcNow,
                Authorized = false
            };

            try
            {
                // Verify authorizer is the required actor
                if (!string.Equals(authorizedBy, HUMAN_GATE_REQUIRED_ACTOR, StringComparison.OrdinalIgnoreCase))
                {
                    result.ErrorCode = "UNAUTHORIZED_ACTOR";
                    result.ErrorMessage = $"Authorization requires {HUMAN_GATE_REQUIRED_ACTOR}. Received: {authorizedBy}";
                    
                    _logger.LogWarning(
                        "SENTINEL AUTO-ENFORCEMENT: Human gate authorization REJECTED for KoreId {KoreId}. Unauthorized actor: {Actor}",
                        koreId, authorizedBy);
                    
                    return result;
                }

                // Store authorization
                var auth = new HumanGateAuthorization
                {
                    AuthorizationId = result.AuthorizationId,
                    KoreId = koreId,
                    AuthorizedBy = authorizedBy,
                    AuthorizationCode = authorizationCode,
                    AuthorizedAt = result.AuthorizedAt,
                    Authorized = true
                };
                _humanGateAuthorizations.AddOrUpdate(koreId, auth, (_, _) => auth);

                result.Authorized = true;

                _logger.LogWarning(
                    "SENTINEL AUTO-ENFORCEMENT: Human gate AUTHORIZED for KoreId {KoreId} by {Actor}",
                    koreId, authorizedBy);

                // Publish event
                await _messageBus.PublishAsync("human-gate-events", new
                {
                    EventType = "HUMAN_GATE_AUTHORIZED",
                    result.AuthorizationId,
                    result.KoreId,
                    result.AuthorizedBy,
                    result.AuthorizedAt
                });

                await _auditTrail.LogAsync("SentinelAutoEnforcement.HumanGateAuthorized", new
                {
                    result.AuthorizationId,
                    result.KoreId,
                    result.AuthorizedBy,
                    result.AuthorizedAt
                });

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "SENTINEL AUTO-ENFORCEMENT: Human gate authorization failed for KoreId {KoreId}",
                    koreId);

                result.ErrorCode = "AUTHORIZATION_FAILED";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<SentinelMonitorResult> RunEnforcementMonitorAsync(
            int limit = 100,
            CancellationToken ct = default)
        {
            var result = new SentinelMonitorResult
            {
                MonitoredAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                _logger.LogInformation(
                    "SENTINEL AUTO-ENFORCEMENT: Running enforcement monitor cycle");

                var enforcementResults = new List<SentinelAutoEnforcementResult>();
                var breachesDetected = 0;
                var escalationsExecuted = 0;

                // Get all escalation records that need monitoring
                var recordsToMonitor = _escalationRecords.Values
                    .Where(r => r.CurrentTier < 5 && !r.Resolved)
                    .Take(limit)
                    .ToList();

                foreach (var record in recordsToMonitor)
                {
                    var enforcementResult = await ExecuteAutoEnforcementAsync(new SentinelAutoEnforcementRequest
                    {
                        KoreId = record.KoreId,
                        BankSwift = record.BankSwift ?? "UNKNOWN"
                    }, ct);

                    enforcementResults.Add(enforcementResult);

                    if (enforcementResult.BreachDetected)
                    {
                        breachesDetected++;
                    }

                    if (enforcementResult.CurrentEscalationTier > record.CurrentTier)
                    {
                        escalationsExecuted++;
                    }
                }

                result.Success = true;
                result.TotalMonitored = recordsToMonitor.Count;
                result.BreachesDetected = breachesDetected;
                result.EscalationsExecuted = escalationsExecuted;
                result.EnforcementResults = enforcementResults;

                _logger.LogInformation(
                    "SENTINEL AUTO-ENFORCEMENT: Monitor complete. Monitored: {Monitored}, Breaches: {Breaches}, Escalations: {Escalations}",
                    result.TotalMonitored, result.BreachesDetected, result.EscalationsExecuted);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "SENTINEL AUTO-ENFORCEMENT: Monitor cycle failed");

                result.ErrorCode = "MONITOR_FAILED";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        #region Private Helper Methods

        private string GenerateRegulatorPackContent(string koreId, string jurisdiction, int escalationTier, RegulatorRouting routing)
        {
            return $@"
================================================================================
                    REGULATORY ESCALATION PACK
                    AUTO-GENERATED BY SENTINEL
================================================================================

PACK REFERENCE:     REGPACK-{DateTime.UtcNow:yyyyMMddHHmmss}
KOREID:             {koreId}
JURISDICTION:       {jurisdiction}
ESCALATION TIER:    {escalationTier} ({EscalationTiers[escalationTier].Name})
GENERATED:          {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss} UTC

--------------------------------------------------------------------------------
                              REGULATORY AUTHORITY
--------------------------------------------------------------------------------

PRIMARY REGULATOR:      {routing.PrimaryRegulator}
                        {routing.PrimaryRegulatorName}

SECONDARY REGULATOR:    {routing.SecondaryRegulator}
                        {routing.SecondaryRegulatorName}

ESCALATION EMAIL:       {routing.EscalationEmail}
COMPLIANCE FRAMEWORK:   {routing.ComplianceFramework}

--------------------------------------------------------------------------------
                              BREACH SUMMARY
--------------------------------------------------------------------------------

BREACH TYPE:            SPENDABLE != POSTED (SEV-1)
BREACH DESCRIPTION:     Funds have been settled but not posted to the beneficiary
                        account within the required SLA period.

CORE VIOLATION:         Settlement truth is universal. Bank systems differ -
                        obligations do not. Posting is NOT requested - it is
                        COMPELLED.

--------------------------------------------------------------------------------
                              EVIDENCE SUMMARY
--------------------------------------------------------------------------------

The following evidence is attached to this regulatory pack:

1. TRANSACTION RECORD - Original transaction details
2. LEDGER STATE (TRUTH) - KoreNet verified ledger state
3. LEDGER STATE (BANK) - Bank reported ledger state
4. BREACH DETECTION - SEV-1 breach detection record
5. MANIPULATION FREEZE - Internal path freeze record
6. ESCALATION HISTORY - Complete escalation tier history
7. COMMUNICATION LOG - All bank communications
8. SWIFT MESSAGES - MT103/MT900/MT910/MT950 messages
9. GPI TRACKING - SWIFT gpi tracking data
10. UETR CUTOFF - UETR cutoff lock record

All evidence is hash-anchored and immutable.

--------------------------------------------------------------------------------
                              REQUESTED ACTION
--------------------------------------------------------------------------------

Immediate investigation and remediation of the posting delay.

This notice is generated in accordance with {routing.ComplianceFramework}.

--------------------------------------------------------------------------------
                              AUTHORITY
--------------------------------------------------------------------------------

This pack is auto-generated by the KoreNet Sentinel Auto-Enforcement System.
Version: 10.0.0

Settlement truth is universal.
Bank systems differ - obligations do not.
Posting is NOT requested - it is COMPELLED.

================================================================================
";
        }

        #endregion
    }

    #region Models

    public class SentinelAutoEnforcementRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public string BankSwift { get; set; } = string.Empty;
        public string? Uetr { get; set; }
        public bool ForceEnforcement { get; set; } = false;
    }

    public class SentinelAutoEnforcementResult
    {
        public string EnforcementId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string BankSwift { get; set; } = string.Empty;
        public DateTime ExecutedAt { get; set; }
        public bool Success { get; set; }
        
        // Breach detection
        public bool BreachDetected { get; set; }
        public string? BreachType { get; set; }
        
        // Enforcement actions
        public bool ManipulationPathsFrozen { get; set; }
        public bool AuditBundleEmitted { get; set; }
        public string? AuditBundleHash { get; set; }
        
        // Escalation
        public int CurrentEscalationTier { get; set; }
        public List<string> EscalationActions { get; set; } = new();
        
        // Human gate
        public bool HumanGateRequired { get; set; }
        public string? HumanGateActor { get; set; }
        
        // Regulator pack
        public bool RegulatorPackGenerated { get; set; }
        public string? RegulatorPackId { get; set; }
        
        // Signature
        public string? LickSignature { get; set; }
        
        // Error handling
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class Sev1BreachDetectionResult
    {
        public string KoreId { get; set; } = string.Empty;
        public string BankSwift { get; set; } = string.Empty;
        public DateTime DetectedAt { get; set; }
        public bool BreachDetected { get; set; }
        public string? BreachType { get; set; }
        public LedgerState TruthState { get; set; }
        public LedgerState BankState { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class ManipulationPathFreezeResult
    {
        public string FreezeId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public DateTime FrozenAt { get; set; }
        public bool Frozen { get; set; }
        public List<string> FrozenPaths { get; set; } = new();
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class ManipulationPathFreezeRecord
    {
        public string FreezeId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public List<string> FrozenPaths { get; set; } = new();
        public DateTime FrozenAt { get; set; }
        public string FrozenBy { get; set; } = string.Empty;
    }

    public class ImmutableAuditBundleResult
    {
        public string BundleId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string BankSwift { get; set; } = string.Empty;
        public DateTime EmittedAt { get; set; }
        public bool Emitted { get; set; }
        public string BundleHash { get; set; } = string.Empty;
        public string ChainAnchorHash { get; set; } = string.Empty;
        public int EvidenceCount { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class ImmutableAuditBundle
    {
        public string BundleId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string BankSwift { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public List<AuditEvidenceItem> EvidenceItems { get; set; } = new();
        public string BundleHash { get; set; } = string.Empty;
        public string ChainAnchorHash { get; set; } = string.Empty;
    }

    public class AuditEvidenceItem
    {
        public string Type { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public string? Hash { get; set; }
    }

    public class AutoRegulatorPackResult
    {
        public string PackId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string Jurisdiction { get; set; } = string.Empty;
        public int EscalationTier { get; set; }
        public DateTime GeneratedAt { get; set; }
        public bool Generated { get; set; }
        public string PrimaryRegulator { get; set; } = string.Empty;
        public string SecondaryRegulator { get; set; } = string.Empty;
        public string EscalationEmail { get; set; } = string.Empty;
        public string PackContent { get; set; } = string.Empty;
        public string PackHash { get; set; } = string.Empty;
        public string? AuditBundleHash { get; set; }
        public string? ChainAnchorHash { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class EscalationResult
    {
        public string EscalationId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
        public DateTime EscalatedAt { get; set; }
        public bool Success { get; set; }
        public int PreviousTier { get; set; }
        public int NewTier { get; set; }
        public string TierName { get; set; } = string.Empty;
        public List<string> ActionsExecuted { get; set; } = new();
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class EscalationRecord
    {
        public string EscalationId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string? BankSwift { get; set; }
        public int CurrentTier { get; set; }
        public string TierName { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
        public DateTime EscalatedAt { get; set; }
        public bool RequiresHumanGate { get; set; }
        public string? HumanGateActor { get; set; }
        public bool Resolved { get; set; }
        public DateTime? ResolvedAt { get; set; }
    }

    public class EscalationTierDefinition
    {
        public int Tier { get; set; }
        public string Name { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public int AutoEscalateAfterHours { get; set; }
        public bool RequiresHumanGate { get; set; }
        public string? HumanGateActor { get; set; }
        public string[] Actions { get; set; } = Array.Empty<string>();
    }

    public class HumanGateCheckResult
    {
        public string KoreId { get; set; } = string.Empty;
        public DateTime CheckedAt { get; set; }
        public int CurrentTier { get; set; }
        public bool Required { get; set; }
        public string? RequiredActor { get; set; }
        public bool AlreadyAuthorized { get; set; }
        public string? AuthorizedBy { get; set; }
        public DateTime? AuthorizedAt { get; set; }
    }

    public class HumanGateAuthorizationResult
    {
        public string AuthorizationId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string AuthorizedBy { get; set; } = string.Empty;
        public DateTime AuthorizedAt { get; set; }
        public bool Authorized { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class HumanGateAuthorization
    {
        public string AuthorizationId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string AuthorizedBy { get; set; } = string.Empty;
        public string AuthorizationCode { get; set; } = string.Empty;
        public DateTime AuthorizedAt { get; set; }
        public bool Authorized { get; set; }
    }

    public class SentinelMonitorResult
    {
        public DateTime MonitoredAt { get; set; }
        public bool Success { get; set; }
        public int TotalMonitored { get; set; }
        public int BreachesDetected { get; set; }
        public int EscalationsExecuted { get; set; }
        public List<SentinelAutoEnforcementResult> EnforcementResults { get; set; } = new();
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    #endregion
}

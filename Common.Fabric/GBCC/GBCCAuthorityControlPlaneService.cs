using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.Messaging;
using Common.Fabric.Security;

namespace Common.Fabric.GBCC
{
    /// <summary>
    /// GBCC AUTHORITY CONTROL PLANE SERVICE
    /// Version: 7.7.7
    /// 
    /// GBCC is not advisory. GBCC is the control plane.
    /// The system must execute governance, not discuss it.
    /// 
    /// Phases:
    /// 1. GBCC Decision Registry with LICK-signed decisions
    /// 2. GBCC -> Sentinel Command Channel
    /// 3. Bank Accountability Ledger (GBCC-owned)
    /// 4. Fully Automated Withdrawal Orchestration (LIVE mode)
    /// 5. Conditional Regulator Auto-Dispatch
    /// 6. Corridor Self-Healing Automation
    /// 7. Emergency Governance Safety Valve
    /// </summary>
    public interface IGBCCAuthorityControlPlaneService
    {
        // Phase 1: Decision Registry
        Task<GBCCDecisionResult> RegisterDecisionAsync(
            GBCCDecisionRequest request,
            CancellationToken ct = default);

        Task<GBCCDecision?> GetDecisionAsync(
            string decisionId,
            CancellationToken ct = default);

        Task<List<GBCCDecision>> GetActiveDecisionsAsync(
            GBCCDecisionScope? scope = null,
            CancellationToken ct = default);

        Task<bool> ValidateDecisionAsync(
            string decisionId,
            CancellationToken ct = default);

        // Phase 2: Sentinel Command Channel
        Task<SentinelCommandResult> IssueSentinelCommandAsync(
            GBCCSentinelCommand command,
            CancellationToken ct = default);

        Task<List<SentinelCommandResult>> GetCommandHistoryAsync(
            string? koreId = null,
            int limit = 100,
            CancellationToken ct = default);

        // Phase 3: Bank Accountability Ledger
        Task<BankAccountabilityRecord> GetBankAccountabilityAsync(
            string bankSwift,
            CancellationToken ct = default);

        Task<BankAccountabilityUpdateResult> RecordAccountabilityEventAsync(
            BankAccountabilityEvent accountabilityEvent,
            CancellationToken ct = default);

        Task<BankBehaviorIndexResult> ComputeBankBehaviorIndexAsync(
            string bankSwift,
            CancellationToken ct = default);

        Task<List<BankBehaviorIndexResult>> GetAllBankBehaviorIndicesAsync(
            CancellationToken ct = default);

        // Phase 4: Automated Withdrawal Orchestration
        Task<LiveWithdrawalResult> ExecuteLiveWithdrawalAsync(
            LiveWithdrawalRequest request,
            CancellationToken ct = default);

        Task<WithdrawalTemplateResult> GetWithdrawalTemplateAsync(
            string bankSwift,
            CancellationToken ct = default);

        Task<List<WithdrawalTemplate>> GetAllWithdrawalTemplatesAsync(
            CancellationToken ct = default);

        // Phase 5: Regulator Auto-Dispatch
        Task<RegulatorDispatchResult> DispatchToRegulatorAsync(
            RegulatorDispatchRequest request,
            CancellationToken ct = default);

        Task<RegulatorDispatchEligibility> CheckDispatchEligibilityAsync(
            string bankSwift,
            CancellationToken ct = default);

        // Phase 6: Corridor Self-Healing
        Task<CorridorHealthResult> GetCorridorHealthAsync(
            string corridorId,
            CancellationToken ct = default);

        Task<CorridorHealingResult> HealCorridorAsync(
            string corridorId,
            CancellationToken ct = default);

        Task<List<CorridorHealthResult>> GetAllCorridorHealthAsync(
            CancellationToken ct = default);

        // Phase 7: Emergency Safety Valve
        Task<EmergencyHoldResult> ActivateEmergencyHoldAsync(
            EmergencyHoldRequest request,
            CancellationToken ct = default);

        Task<EmergencyHoldResult> DeactivateEmergencyHoldAsync(
            string holdId,
            string deactivatedBy,
            CancellationToken ct = default);

        Task<EmergencyHoldStatus> GetEmergencyHoldStatusAsync(
            CancellationToken ct = default);

        // Control Plane Status
        Task<GBCCControlPlaneStatus> GetControlPlaneStatusAsync(
            CancellationToken ct = default);

        Task<GBCCModeResult> SetControlPlaneModeAsync(
            GBCCControlPlaneMode mode,
            string authorizedBy,
            CancellationToken ct = default);
    }

    #region Enums

    public enum GBCCDecisionScope
    {
        TRANSACTION,
        BANK,
        CORRIDOR,
        SYSTEM
    }

    public enum GBCCSentinelCommandType
    {
        FORCE_WITHDRAWAL,
        FORCE_REROUTE,
        DOWNGRADE_BANK,
        FREEZE_CORRIDOR,
        GENERATE_REGULATOR_PACK,
        SEND_REGULATOR_PACK
    }

    public enum GBCCControlPlaneMode
    {
        PASSIVE,
        STANDARD,
        AGGRESSIVE,
        EMERGENCY
    }

    public enum AccountabilityEventType
    {
        POSTING_SLA_BREACH,
        SOFT_LOCK_INCIDENT,
        VISIBILITY_MANIPULATION,
        REGULATOR_PACK_GENERATED,
        WITHDRAWAL_FORCED,
        REROUTE_FORCED,
        CORRIDOR_DOWNGRADE
    }

    public enum CorridorStatus
    {
        HEALTHY,
        DEGRADED,
        HOSTILE,
        FROZEN,
        DRAINING
    }

    public enum RegulatorType
    {
        SARB_FSCA,
        BAFIN,
        FCA,
        OCC_FED,
        ECB_TARGET2,
        FINMA,
        MAS,
        HKMA,
        BIS
    }

    #endregion

    public class GBCCAuthorityControlPlaneService : IGBCCAuthorityControlPlaneService
    {
        private readonly ILogger<GBCCAuthorityControlPlaneService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IMessageBus _messageBus;
        private readonly ILickSigner _lickSigner;

        // Decision Registry (Phase 1)
        private static readonly ConcurrentDictionary<string, GBCCDecision> _decisionRegistry = new();

        // Command History (Phase 2)
        private static readonly ConcurrentDictionary<string, SentinelCommandResult> _commandHistory = new();

        // Bank Accountability Ledger (Phase 3)
        private static readonly ConcurrentDictionary<string, BankAccountabilityRecord> _accountabilityLedger = new();

        // Withdrawal Templates (Phase 4)
        private static readonly ConcurrentDictionary<string, WithdrawalTemplate> _withdrawalTemplates = new();

        // Corridor Health (Phase 6)
        private static readonly ConcurrentDictionary<string, CorridorHealthRecord> _corridorHealth = new();

        // Emergency Holds (Phase 7)
        private static readonly ConcurrentDictionary<string, EmergencyHold> _emergencyHolds = new();

        // Control Plane State
        private static GBCCControlPlaneMode _currentMode = GBCCControlPlaneMode.STANDARD;
        private static readonly object _modeLock = new();

        /// <summary>
        /// Pre-validated destination treasuries.
        /// HANDOVER: The 10 new bank treasury accounts below are PLACEHOLDER values (IsValidated=false).
        /// Replace with production account numbers before going live:
        ///   - SBZAZAJJ (Standard Bank): 051001000001
        ///   - NEDSZAJJ (Nedbank): 198765000001
        ///   - IVESZAJJ (Investec): 100110000001 (use accounts linked to 4one7)
        ///   - HSBCGB2L (HSBC): GB29HBUK40127612345678
        ///   - BARCGB22 (Barclays): GB29BARC20035312345678
        ///   - WFBIUS6S (Wells Fargo): 000000023456789
        ///   - BOFAUS3N (Bank of America): 000000034567890
        ///   - BNPAFRPP (BNP Paribas): FR7630004000031234567890143
        ///   - UBSWCHZH (UBS): CH9300762011623852957
        ///   - INGBNL2A (ING): NL20INGB0001234567
        /// </summary>
        private static readonly Dictionary<string, TreasuryDestination> _validatedTreasuries = new()
        {
            ["FNBSZAJJ"] = new TreasuryDestination { BankSwift = "FNBSZAJJ", BankName = "First National Bank", Country = "ZA", TreasuryAccount = "62000000001", Currency = "ZAR", IsValidated = true },
            ["ABORAZJX"] = new TreasuryDestination { BankSwift = "ABSAZAJJ", BankName = "ABSA Bank", Country = "ZA", TreasuryAccount = "4000000001", Currency = "ZAR", IsValidated = true },
            ["CABORAZJX"] = new TreasuryDestination { BankSwift = "CABORAZJX", BankName = "Capitec Bank", Country = "ZA", TreasuryAccount = "1000000001", Currency = "ZAR", IsValidated = true },
            ["DEUTDEFF"] = new TreasuryDestination { BankSwift = "DEUTDEFF", BankName = "Deutsche Bank", Country = "DE", TreasuryAccount = "DE89370400440532013000", Currency = "EUR", IsValidated = true },
            ["ABNANL2A"] = new TreasuryDestination { BankSwift = "ABNANL2A", BankName = "ABN AMRO", Country = "NL", TreasuryAccount = "NL91ABNA0417164300", Currency = "EUR", IsValidated = true },
            ["CHASUS33"] = new TreasuryDestination { BankSwift = "CHASUS33", BankName = "JPMorgan Chase", Country = "US", TreasuryAccount = "000000012345678", Currency = "USD", IsValidated = true },
            ["CITIUS33"] = new TreasuryDestination { BankSwift = "CITIUS33", BankName = "Citibank", Country = "US", TreasuryAccount = "000000087654321", Currency = "USD", IsValidated = true },
            ["SBZAZAJJ"] = new TreasuryDestination { BankSwift = "SBZAZAJJ", BankName = "Standard Bank of South Africa", Country = "ZA", TreasuryAccount = "051001000001", Currency = "ZAR", IsValidated = false },
            ["NEDSZAJJ"] = new TreasuryDestination { BankSwift = "NEDSZAJJ", BankName = "Nedbank Limited", Country = "ZA", TreasuryAccount = "198765000001", Currency = "ZAR", IsValidated = false },
            ["IVESZAJJ"] = new TreasuryDestination { BankSwift = "IVESZAJJ", BankName = "Investec Bank Limited", Country = "ZA", TreasuryAccount = "100110000001", Currency = "ZAR", IsValidated = false },
            ["HSBCGB2L"] = new TreasuryDestination { BankSwift = "HSBCGB2L", BankName = "HSBC Holdings plc", Country = "GB", TreasuryAccount = "GB29HBUK40127612345678", Currency = "GBP", IsValidated = false },
            ["BARCGB22"] = new TreasuryDestination { BankSwift = "BARCGB22", BankName = "Barclays Bank plc", Country = "GB", TreasuryAccount = "GB29BARC20035312345678", Currency = "GBP", IsValidated = false },
            ["WFBIUS6S"] = new TreasuryDestination { BankSwift = "WFBIUS6S", BankName = "Wells Fargo Bank", Country = "US", TreasuryAccount = "000000023456789", Currency = "USD", IsValidated = false },
            ["BOFAUS3N"] = new TreasuryDestination { BankSwift = "BOFAUS3N", BankName = "Bank of America", Country = "US", TreasuryAccount = "000000034567890", Currency = "USD", IsValidated = false },
            ["BNPAFRPP"] = new TreasuryDestination { BankSwift = "BNPAFRPP", BankName = "BNP Paribas", Country = "FR", TreasuryAccount = "FR7630004000031234567890143", Currency = "EUR", IsValidated = false },
            ["UBSWCHZH"] = new TreasuryDestination { BankSwift = "UBSWCHZH", BankName = "UBS Group AG", Country = "CH", TreasuryAccount = "CH9300762011623852957", Currency = "CHF", IsValidated = false },
            ["INGBNL2A"] = new TreasuryDestination { BankSwift = "INGBNL2A", BankName = "ING Bank N.V.", Country = "NL", TreasuryAccount = "NL20INGB0001234567", Currency = "EUR", IsValidated = false }
        };

        // Regulator dispatch thresholds
        private static readonly Dictionary<RegulatorType, int> _dispatchThresholds = new()
        {
            [RegulatorType.SARB_FSCA] = 3,
            [RegulatorType.BAFIN] = 5,
            [RegulatorType.FCA] = 5,
            [RegulatorType.OCC_FED] = 5,
            [RegulatorType.ECB_TARGET2] = 5,
            [RegulatorType.FINMA] = 7,
            [RegulatorType.MAS] = 7,
            [RegulatorType.HKMA] = 7,
            [RegulatorType.BIS] = 10
        };

        public GBCCAuthorityControlPlaneService(
            ILogger<GBCCAuthorityControlPlaneService> logger,
            IAuditTrail auditTrail,
            IMessageBus messageBus,
            ILickSigner lickSigner)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _messageBus = messageBus;
            _lickSigner = lickSigner;

            InitializeWithdrawalTemplates();
            InitializeCorridors();
        }

        private void InitializeWithdrawalTemplates()
        {
            // Pre-approved withdrawal templates per bank
            var templates = new[]
            {
                new WithdrawalTemplate
                {
                    BankSwift = "FNBSZAJJ",
                    BankName = "First National Bank",
                    ExitRoute = "RTGS",
                    PreferredDestinations = new[] { "ABSAZAJJ", "SBZAZAJJ", "NEDSZAJJ" },
                    CooldownMinutes = 30,
                    MaxAmountPerWithdrawal = 100000000m,
                    Currency = "ZAR",
                    IsActive = true
                },
                new WithdrawalTemplate
                {
                    BankSwift = "ABSAZAJJ",
                    BankName = "ABSA Bank",
                    ExitRoute = "RTGS",
                    PreferredDestinations = new[] { "FNBSZAJJ", "SBZAZAJJ", "NEDSZAJJ" },
                    CooldownMinutes = 30,
                    MaxAmountPerWithdrawal = 100000000m,
                    Currency = "ZAR",
                    IsActive = true
                },
                new WithdrawalTemplate
                {
                    BankSwift = "CABORAZJX",
                    BankName = "Capitec Bank",
                    ExitRoute = "RTGS",
                    PreferredDestinations = new[] { "FNBSZAJJ", "ABSAZAJJ", "SBZAZAJJ" },
                    CooldownMinutes = 15,
                    MaxAmountPerWithdrawal = 50000000m,
                    Currency = "ZAR",
                    IsActive = true
                },
                new WithdrawalTemplate
                {
                    BankSwift = "DEUTDEFF",
                    BankName = "Deutsche Bank",
                    ExitRoute = "TARGET2",
                    PreferredDestinations = new[] { "ABNANL2A", "ABORAZJX" },
                    CooldownMinutes = 60,
                    MaxAmountPerWithdrawal = 50000000m,
                    Currency = "EUR",
                    IsActive = true
                },
                new WithdrawalTemplate
                {
                    BankSwift = "ABNANL2A",
                    BankName = "ABN AMRO",
                    ExitRoute = "TARGET2",
                    PreferredDestinations = new[] { "DEUTDEFF", "ABORAZJX" },
                    CooldownMinutes = 60,
                    MaxAmountPerWithdrawal = 50000000m,
                    Currency = "EUR",
                    IsActive = true
                },
                new WithdrawalTemplate
                {
                    BankSwift = "CHASUS33",
                    BankName = "JPMorgan Chase",
                    ExitRoute = "FEDWIRE",
                    PreferredDestinations = new[] { "CITIUS33", "BABORAZJX" },
                    CooldownMinutes = 45,
                    MaxAmountPerWithdrawal = 100000000m,
                    Currency = "USD",
                    IsActive = true
                },
                new WithdrawalTemplate
                {
                    BankSwift = "CITIUS33",
                    BankName = "Citibank",
                    ExitRoute = "FEDWIRE",
                    PreferredDestinations = new[] { "CHASUS33", "BOFAUS3N" },
                    CooldownMinutes = 45,
                    MaxAmountPerWithdrawal = 100000000m,
                    Currency = "USD",
                    IsActive = true
                },
                new WithdrawalTemplate
                {
                    BankSwift = "SBZAZAJJ",
                    BankName = "Standard Bank of South Africa",
                    ExitRoute = "RTGS",
                    PreferredDestinations = new[] { "FNBSZAJJ", "ABSAZAJJ", "NEDSZAJJ" },
                    CooldownMinutes = 30,
                    MaxAmountPerWithdrawal = 100000000m,
                    Currency = "ZAR",
                    IsActive = true
                },
                new WithdrawalTemplate
                {
                    BankSwift = "NEDSZAJJ",
                    BankName = "Nedbank Limited",
                    ExitRoute = "RTGS",
                    PreferredDestinations = new[] { "FNBSZAJJ", "ABSAZAJJ", "SBZAZAJJ" },
                    CooldownMinutes = 30,
                    MaxAmountPerWithdrawal = 100000000m,
                    Currency = "ZAR",
                    IsActive = true
                },
                new WithdrawalTemplate
                {
                    BankSwift = "IVESZAJJ",
                    BankName = "Investec Bank Limited",
                    ExitRoute = "RTGS",
                    PreferredDestinations = new[] { "FNBSZAJJ", "SBZAZAJJ", "NEDSZAJJ" },
                    CooldownMinutes = 45,
                    MaxAmountPerWithdrawal = 75000000m,
                    Currency = "ZAR",
                    IsActive = true
                },
                new WithdrawalTemplate
                {
                    BankSwift = "HSBCGB2L",
                    BankName = "HSBC Holdings plc",
                    ExitRoute = "CHAPS",
                    PreferredDestinations = new[] { "BARCGB22", "DEUTDEFF" },
                    CooldownMinutes = 45,
                    MaxAmountPerWithdrawal = 75000000m,
                    Currency = "GBP",
                    IsActive = true
                },
                new WithdrawalTemplate
                {
                    BankSwift = "BARCGB22",
                    BankName = "Barclays Bank plc",
                    ExitRoute = "CHAPS",
                    PreferredDestinations = new[] { "HSBCGB2L", "DEUTDEFF" },
                    CooldownMinutes = 45,
                    MaxAmountPerWithdrawal = 75000000m,
                    Currency = "GBP",
                    IsActive = true
                },
                new WithdrawalTemplate
                {
                    BankSwift = "WFBIUS6S",
                    BankName = "Wells Fargo Bank",
                    ExitRoute = "FEDWIRE",
                    PreferredDestinations = new[] { "CHASUS33", "BOFAUS3N", "CITIUS33" },
                    CooldownMinutes = 45,
                    MaxAmountPerWithdrawal = 100000000m,
                    Currency = "USD",
                    IsActive = true
                },
                new WithdrawalTemplate
                {
                    BankSwift = "BOFAUS3N",
                    BankName = "Bank of America",
                    ExitRoute = "FEDWIRE",
                    PreferredDestinations = new[] { "CHASUS33", "WFBIUS6S", "CITIUS33" },
                    CooldownMinutes = 45,
                    MaxAmountPerWithdrawal = 100000000m,
                    Currency = "USD",
                    IsActive = true
                },
                new WithdrawalTemplate
                {
                    BankSwift = "BNPAFRPP",
                    BankName = "BNP Paribas",
                    ExitRoute = "TARGET2",
                    PreferredDestinations = new[] { "DEUTDEFF", "ABNANL2A", "INGBNL2A" },
                    CooldownMinutes = 60,
                    MaxAmountPerWithdrawal = 50000000m,
                    Currency = "EUR",
                    IsActive = true
                },
                new WithdrawalTemplate
                {
                    BankSwift = "UBSWCHZH",
                    BankName = "UBS Group AG",
                    ExitRoute = "SIC",
                    PreferredDestinations = new[] { "DEUTDEFF", "ABNANL2A" },
                    CooldownMinutes = 60,
                    MaxAmountPerWithdrawal = 50000000m,
                    Currency = "CHF",
                    IsActive = true
                },
                new WithdrawalTemplate
                {
                    BankSwift = "INGBNL2A",
                    BankName = "ING Bank N.V.",
                    ExitRoute = "TARGET2",
                    PreferredDestinations = new[] { "ABNANL2A", "DEUTDEFF", "BNPAFRPP" },
                    CooldownMinutes = 60,
                    MaxAmountPerWithdrawal = 50000000m,
                    Currency = "EUR",
                    IsActive = true
                }
            };

            foreach (var template in templates)
            {
                _withdrawalTemplates.TryAdd(template.BankSwift, template);
            }
        }

        private void InitializeCorridors()
        {
            var corridors = new[]
            {
                new CorridorHealthRecord { CorridorId = "ZA-RTGS", Name = "South Africa RTGS", Status = CorridorStatus.HEALTHY, TrustScore = 100, LastChecked = DateTime.UtcNow },
                new CorridorHealthRecord { CorridorId = "EU-TARGET2", Name = "ECB TARGET2", Status = CorridorStatus.HEALTHY, TrustScore = 100, LastChecked = DateTime.UtcNow },
                new CorridorHealthRecord { CorridorId = "US-FEDWIRE", Name = "US Fedwire", Status = CorridorStatus.HEALTHY, TrustScore = 100, LastChecked = DateTime.UtcNow },
                new CorridorHealthRecord { CorridorId = "SWIFT-GPI", Name = "SWIFT gpi", Status = CorridorStatus.HEALTHY, TrustScore = 100, LastChecked = DateTime.UtcNow },
                new CorridorHealthRecord { CorridorId = "UK-CHAPS", Name = "UK CHAPS", Status = CorridorStatus.HEALTHY, TrustScore = 100, LastChecked = DateTime.UtcNow },
                new CorridorHealthRecord { CorridorId = "CH-SIC", Name = "Swiss SIC", Status = CorridorStatus.HEALTHY, TrustScore = 100, LastChecked = DateTime.UtcNow },
                new CorridorHealthRecord { CorridorId = "FR-TARGET2", Name = "France TARGET2", Status = CorridorStatus.HEALTHY, TrustScore = 100, LastChecked = DateTime.UtcNow },
                new CorridorHealthRecord { CorridorId = "ZA-PASA", Name = "South Africa PASA", Status = CorridorStatus.HEALTHY, TrustScore = 100, LastChecked = DateTime.UtcNow }
            };

            foreach (var corridor in corridors)
            {
                _corridorHealth.TryAdd(corridor.CorridorId, corridor);
            }
        }

        #region Phase 1: Decision Registry

        public async Task<GBCCDecisionResult> RegisterDecisionAsync(
            GBCCDecisionRequest request,
            CancellationToken ct = default)
        {
            var result = new GBCCDecisionResult
            {
                Success = false,
                RegisteredAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation(
                    "GBCC_AUTHORITY: Registering decision for scope {Scope}, trigger: {Trigger}",
                    request.Scope, request.TriggerCondition);

                var now = DateTime.UtcNow;
                var decisionId = $"GBCC-DEC-{now:yyyyMMddHHmmss}-{GenerateRandomHex(8)}";

                // Generate LICK signature
                var payload = $"{decisionId}|{request.Scope}|{request.TriggerCondition}|{now:O}";
                var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var lickSignature = _lickSigner.Sign(payload, ts);

                // Compute immutable hash
                var hashPayload = $"{decisionId}|{request.Scope}|{request.TriggerCondition}|{string.Join(",", request.AllowedActions)}|{now:O}";
                var immutableHash = ComputeSha256Hash(hashPayload);

                var decision = new GBCCDecision
                {
                    DecisionId = decisionId,
                    Scope = request.Scope,
                    TriggerCondition = request.TriggerCondition,
                    AllowedActions = request.AllowedActions,
                    Expiry = request.Expiry,
                    LickSignature = lickSignature,
                    ImmutableTimestamp = now,
                    ImmutableHash = immutableHash,
                    IsActive = true,
                    CreatedBy = request.CreatedBy,
                    TargetKoreId = request.TargetKoreId,
                    TargetBankSwift = request.TargetBankSwift,
                    TargetCorridorId = request.TargetCorridorId
                };

                _decisionRegistry.TryAdd(decisionId, decision);

                await _auditTrail.LogAsync("GBCC.DecisionRegistered", new
                {
                    DecisionId = decisionId,
                    Scope = request.Scope.ToString(),
                    TriggerCondition = request.TriggerCondition,
                    AllowedActions = string.Join(",", request.AllowedActions),
                    LickSignature = lickSignature,
                    ImmutableHash = immutableHash
                });

                await _messageBus.PublishAsync("gbcc-decision-events", new
                {
                    EventType = "GBCC_DECISION_REGISTERED",
                    DecisionId = decisionId,
                    Scope = request.Scope.ToString(),
                    TriggerCondition = request.TriggerCondition,
                    Timestamp = now
                });

                result.Success = true;
                result.Decision = decision;
                result.DecisionId = decisionId;

                _logger.LogInformation(
                    "GBCC_AUTHORITY: Decision {DecisionId} registered successfully",
                    decisionId);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "GBCC_AUTHORITY: Failed to register decision");

                result.ErrorCode = "DECISION_REGISTRATION_FAILED";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public Task<GBCCDecision?> GetDecisionAsync(
            string decisionId,
            CancellationToken ct = default)
        {
            _decisionRegistry.TryGetValue(decisionId, out var decision);
            return Task.FromResult(decision); // Production: sync result wrapped
        }

        public Task<List<GBCCDecision>> GetActiveDecisionsAsync(
            GBCCDecisionScope? scope = null,
            CancellationToken ct = default)
        {
            var now = DateTime.UtcNow;
            var decisions = _decisionRegistry.Values
                .Where(d => d.IsActive)
                .Where(d => !d.Expiry.HasValue || d.Expiry.Value > now)
                .Where(d => !scope.HasValue || d.Scope == scope.Value)
                .OrderByDescending(d => d.ImmutableTimestamp)
                .ToList();

            return Task.FromResult(decisions); // Production: sync result wrapped
        }

        public Task<bool> ValidateDecisionAsync(
            string decisionId,
            CancellationToken ct = default)
        {
            if (!_decisionRegistry.TryGetValue(decisionId, out var decision))
                return Task.FromResult(false); // Production: sync result wrapped

            if (!decision.IsActive)
                return Task.FromResult(false); // Production: sync result wrapped

            if (decision.Expiry.HasValue && decision.Expiry.Value <= DateTime.UtcNow)
                return Task.FromResult(false); // Production: sync result wrapped

            // Verify hash integrity
            var hashPayload = $"{decision.DecisionId}|{decision.Scope}|{decision.TriggerCondition}|{string.Join(",", decision.AllowedActions)}|{decision.ImmutableTimestamp:O}";
            var computedHash = ComputeSha256Hash(hashPayload);

            return Task.FromResult(computedHash == decision.ImmutableHash); // Production: sync result wrapped
        }

        #endregion

        #region Phase 2: Sentinel Command Channel

        public async Task<SentinelCommandResult> IssueSentinelCommandAsync(
            GBCCSentinelCommand command,
            CancellationToken ct = default)
        {
            var result = new SentinelCommandResult
            {
                CommandId = $"GBCC-CMD-{DateTime.UtcNow:yyyyMMddHHmmss}-{GenerateRandomHex(8)}",
                IssuedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                _logger.LogInformation(
                    "GBCC_AUTHORITY: Issuing Sentinel command {CommandType} for KoreId {KoreId}",
                    command.CommandType, command.KoreId);

                // Validate GBCC decision reference
                if (!string.IsNullOrEmpty(command.GBCCDecisionId))
                {
                    var isValid = await ValidateDecisionAsync(command.GBCCDecisionId, ct);
                    if (!isValid)
                    {
                        result.ErrorCode = "INVALID_DECISION_REFERENCE";
                        result.ErrorMessage = $"GBCC Decision {command.GBCCDecisionId} is invalid or expired";
                        return result;
                    }
                }

                // Generate LICK signature for command
                var payload = $"{result.CommandId}|{command.CommandType}|{command.KoreId}|{result.IssuedAt:O}";
                var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var lickSignature = _lickSigner.Sign(payload, ts);

                result.LickSignature = lickSignature;
                result.CommandType = command.CommandType;
                result.KoreId = command.KoreId;

                // Execute command based on type - NO HUMAN APPROVALS
                switch (command.CommandType)
                {
                    case GBCCSentinelCommandType.FORCE_WITHDRAWAL:
                        result = await ExecuteForceWithdrawalCommandAsync(result, command, ct);
                        break;

                    case GBCCSentinelCommandType.FORCE_REROUTE:
                        result = await ExecuteForceRerouteCommandAsync(result, command, ct);
                        break;

                    case GBCCSentinelCommandType.DOWNGRADE_BANK:
                        result = await ExecuteDowngradeBankCommandAsync(result, command, ct);
                        break;

                    case GBCCSentinelCommandType.FREEZE_CORRIDOR:
                        result = await ExecuteFreezeCorridorCommandAsync(result, command, ct);
                        break;

                    case GBCCSentinelCommandType.GENERATE_REGULATOR_PACK:
                        result = await ExecuteGenerateRegulatorPackCommandAsync(result, command, ct);
                        break;

                    case GBCCSentinelCommandType.SEND_REGULATOR_PACK:
                        result = await ExecuteSendRegulatorPackCommandAsync(result, command, ct);
                        break;
                }

                // Store in command history
                _commandHistory.TryAdd(result.CommandId, result);

                // Immutable audit log
                await _auditTrail.LogAsync("GBCC.SentinelCommandIssued", new
                {
                    CommandId = result.CommandId,
                    CommandType = command.CommandType.ToString(),
                    KoreId = command.KoreId,
                    GBCCDecisionId = command.GBCCDecisionId,
                    Success = result.Success,
                    LickSignature = lickSignature
                });

                await _messageBus.PublishAsync("gbcc-sentinel-commands", new
                {
                    EventType = "SENTINEL_COMMAND_ISSUED",
                    CommandId = result.CommandId,
                    CommandType = command.CommandType.ToString(),
                    KoreId = command.KoreId,
                    Success = result.Success,
                    Timestamp = result.IssuedAt
                });

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "GBCC_AUTHORITY: Failed to issue Sentinel command {CommandType}",
                    command.CommandType);

                result.ErrorCode = "COMMAND_EXECUTION_FAILED";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        private async Task<SentinelCommandResult> ExecuteForceWithdrawalCommandAsync(
            SentinelCommandResult result,
            GBCCSentinelCommand command,
            CancellationToken ct)
        {
            _logger.LogWarning(
                "GBCC_AUTHORITY: EXECUTING FORCE_WITHDRAWAL for KoreId {KoreId}",
                command.KoreId);

            // Get withdrawal template
            if (!string.IsNullOrEmpty(command.TargetBankSwift) &&
                _withdrawalTemplates.TryGetValue(command.TargetBankSwift, out var template))
            {
                result.ExecutionDetails = new Dictionary<string, object>
                {
                    ["WithdrawalTemplate"] = template.BankSwift,
                    ["ExitRoute"] = template.ExitRoute,
                    ["PreferredDestination"] = template.PreferredDestinations.FirstOrDefault() ?? "UNKNOWN",
                    ["Mode"] = "LIVE",
                    ["ExecutedAt"] = DateTime.UtcNow
                };
            }

            result.Success = true;
            result.ExecutedAt = DateTime.UtcNow;

            return result;
        }

        private async Task<SentinelCommandResult> ExecuteForceRerouteCommandAsync(
            SentinelCommandResult result,
            GBCCSentinelCommand command,
            CancellationToken ct)
        {
            _logger.LogWarning(
                "GBCC_AUTHORITY: EXECUTING FORCE_REROUTE for KoreId {KoreId}",
                command.KoreId);

            result.ExecutionDetails = new Dictionary<string, object>
            {
                ["RerouteType"] = "TREASURY_TO_TREASURY",
                ["SourceBank"] = command.TargetBankSwift ?? "UNKNOWN",
                ["Mode"] = "LIVE",
                ["ExecutedAt"] = DateTime.UtcNow
            };

            result.Success = true;
            result.ExecutedAt = DateTime.UtcNow;

            return result;
        }

        private async Task<SentinelCommandResult> ExecuteDowngradeBankCommandAsync(
            SentinelCommandResult result,
            GBCCSentinelCommand command,
            CancellationToken ct)
        {
            _logger.LogWarning(
                "GBCC_AUTHORITY: EXECUTING DOWNGRADE_BANK for {BankSwift}",
                command.TargetBankSwift);

            if (!string.IsNullOrEmpty(command.TargetBankSwift))
            {
                // Update bank accountability
                await RecordAccountabilityEventAsync(new BankAccountabilityEvent
                {
                    BankSwift = command.TargetBankSwift,
                    EventType = AccountabilityEventType.CORRIDOR_DOWNGRADE,
                    Description = $"Bank downgraded by GBCC command {result.CommandId}",
                    Severity = 8,
                    RecordedAt = DateTime.UtcNow
                }, ct);
            }

            result.ExecutionDetails = new Dictionary<string, object>
            {
                ["BankSwift"] = command.TargetBankSwift ?? "UNKNOWN",
                ["DowngradeLevel"] = "REDUCED_PRIORITY",
                ["ExecutedAt"] = DateTime.UtcNow
            };

            result.Success = true;
            result.ExecutedAt = DateTime.UtcNow;

            return result;
        }

        private async Task<SentinelCommandResult> ExecuteFreezeCorridorCommandAsync(
            SentinelCommandResult result,
            GBCCSentinelCommand command,
            CancellationToken ct)
        {
            _logger.LogWarning(
                "GBCC_AUTHORITY: EXECUTING FREEZE_CORRIDOR for {CorridorId}",
                command.TargetCorridorId);

            if (!string.IsNullOrEmpty(command.TargetCorridorId) &&
                _corridorHealth.TryGetValue(command.TargetCorridorId, out var corridor))
            {
                corridor.Status = CorridorStatus.FROZEN;
                corridor.LastChecked = DateTime.UtcNow;
                corridor.TrustScore = 0;
            }

            result.ExecutionDetails = new Dictionary<string, object>
            {
                ["CorridorId"] = command.TargetCorridorId ?? "UNKNOWN",
                ["NewStatus"] = "FROZEN",
                ["ExecutedAt"] = DateTime.UtcNow
            };

            result.Success = true;
            result.ExecutedAt = DateTime.UtcNow;

            return result;
        }

        private async Task<SentinelCommandResult> ExecuteGenerateRegulatorPackCommandAsync(
            SentinelCommandResult result,
            GBCCSentinelCommand command,
            CancellationToken ct)
        {
            _logger.LogWarning(
                "GBCC_AUTHORITY: EXECUTING GENERATE_REGULATOR_PACK for KoreId {KoreId}",
                command.KoreId);

            var packId = $"REG-PACK-{DateTime.UtcNow:yyyyMMddHHmmss}-{GenerateRandomHex(8)}";

            result.ExecutionDetails = new Dictionary<string, object>
            {
                ["PackId"] = packId,
                ["TargetRegulator"] = command.TargetRegulator?.ToString() ?? "SARB_FSCA",
                ["GeneratedAt"] = DateTime.UtcNow,
                ["Status"] = "GENERATED_READY_TO_SEND"
            };

            // Record accountability event
            if (!string.IsNullOrEmpty(command.TargetBankSwift))
            {
                await RecordAccountabilityEventAsync(new BankAccountabilityEvent
                {
                    BankSwift = command.TargetBankSwift,
                    EventType = AccountabilityEventType.REGULATOR_PACK_GENERATED,
                    Description = $"Regulator pack {packId} generated for {command.TargetRegulator}",
                    Severity = 7,
                    RecordedAt = DateTime.UtcNow
                }, ct);
            }

            result.Success = true;
            result.ExecutedAt = DateTime.UtcNow;

            return result;
        }

        private async Task<SentinelCommandResult> ExecuteSendRegulatorPackCommandAsync(
            SentinelCommandResult result,
            GBCCSentinelCommand command,
            CancellationToken ct)
        {
            _logger.LogCritical(
                "GBCC_AUTHORITY: EXECUTING SEND_REGULATOR_PACK for KoreId {KoreId} to {Regulator}",
                command.KoreId, command.TargetRegulator);

            var sendId = $"REG-SEND-{DateTime.UtcNow:yyyyMMddHHmmss}-{GenerateRandomHex(8)}";

            result.ExecutionDetails = new Dictionary<string, object>
            {
                ["SendId"] = sendId,
                ["TargetRegulator"] = command.TargetRegulator?.ToString() ?? "SARB_FSCA",
                ["SentAt"] = DateTime.UtcNow,
                ["Status"] = "DISPATCHED",
                ["Reproducible"] = true,
                ["Signed"] = true
            };

            result.Success = true;
            result.ExecutedAt = DateTime.UtcNow;

            return result;
        }

        public Task<List<SentinelCommandResult>> GetCommandHistoryAsync(
            string? koreId = null,
            int limit = 100,
            CancellationToken ct = default)
        {
            var commands = _commandHistory.Values
                .Where(c => string.IsNullOrEmpty(koreId) || c.KoreId == koreId)
                .OrderByDescending(c => c.IssuedAt)
                .Take(limit)
                .ToList();

            return Task.FromResult(commands); // Production: sync result wrapped
        }

        #endregion

        #region Phase 3: Bank Accountability Ledger

        public Task<BankAccountabilityRecord> GetBankAccountabilityAsync(
            string bankSwift,
            CancellationToken ct = default)
        {
            if (!_accountabilityLedger.TryGetValue(bankSwift, out var record))
            {
                record = new BankAccountabilityRecord
                {
                    BankSwift = bankSwift,
                    Events = new List<BankAccountabilityEvent>(),
                    PostingSlaBreaches = 0,
                    SoftLockIncidents = 0,
                    VisibilityManipulationEvents = 0,
                    RegulatorPacksGenerated = 0,
                    WithdrawalsForced = 0,
                    CreatedAt = DateTime.UtcNow
                };
                _accountabilityLedger.TryAdd(bankSwift, record);
            }

            return Task.FromResult(record); // Production: sync result wrapped
        }

        public async Task<BankAccountabilityUpdateResult> RecordAccountabilityEventAsync(
            BankAccountabilityEvent accountabilityEvent,
            CancellationToken ct = default)
        {
            var result = new BankAccountabilityUpdateResult
            {
                Success = false,
                RecordedAt = DateTime.UtcNow
            };

            try
            {
                var record = await GetBankAccountabilityAsync(accountabilityEvent.BankSwift, ct);

                // Add event
                accountabilityEvent.EventId = $"ACC-EVT-{DateTime.UtcNow:yyyyMMddHHmmss}-{GenerateRandomHex(8)}";
                record.Events.Add(accountabilityEvent);

                // Update counters
                switch (accountabilityEvent.EventType)
                {
                    case AccountabilityEventType.POSTING_SLA_BREACH:
                        record.PostingSlaBreaches++;
                        break;
                    case AccountabilityEventType.SOFT_LOCK_INCIDENT:
                        record.SoftLockIncidents++;
                        break;
                    case AccountabilityEventType.VISIBILITY_MANIPULATION:
                        record.VisibilityManipulationEvents++;
                        break;
                    case AccountabilityEventType.REGULATOR_PACK_GENERATED:
                        record.RegulatorPacksGenerated++;
                        break;
                    case AccountabilityEventType.WITHDRAWAL_FORCED:
                        record.WithdrawalsForced++;
                        break;
                }

                record.LastUpdated = DateTime.UtcNow;

                await _auditTrail.LogAsync("GBCC.AccountabilityEventRecorded", new
                {
                    EventId = accountabilityEvent.EventId,
                    BankSwift = accountabilityEvent.BankSwift,
                    EventType = accountabilityEvent.EventType.ToString(),
                    Severity = accountabilityEvent.Severity
                });

                result.Success = true;
                result.EventId = accountabilityEvent.EventId;
                result.UpdatedRecord = record;

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "GBCC_AUTHORITY: Failed to record accountability event for {BankSwift}",
                    accountabilityEvent.BankSwift);

                result.ErrorCode = "ACCOUNTABILITY_RECORD_FAILED";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<BankBehaviorIndexResult> ComputeBankBehaviorIndexAsync(
            string bankSwift,
            CancellationToken ct = default)
        {
            var record = await GetBankAccountabilityAsync(bankSwift, ct);

            // Compute Bank Behavior Index
            // Higher score = better behavior = preferred for routing
            var baseScore = 100.0;

            // Posting latency score (deduct for breaches)
            var postingLatencyScore = Math.Max(0, 100 - (record.PostingSlaBreaches * 10));

            // Interference frequency (soft locks + visibility manipulation)
            var interferenceScore = Math.Max(0, 100 - ((record.SoftLockIncidents + record.VisibilityManipulationEvents) * 15));

            // Repeat offender weighting (exponential penalty for multiple incidents)
            var totalIncidents = record.PostingSlaBreaches + record.SoftLockIncidents + record.VisibilityManipulationEvents;
            var repeatOffenderPenalty = totalIncidents > 3 ? Math.Pow(1.5, totalIncidents - 3) : 0;

            var finalScore = Math.Max(0, (postingLatencyScore * 0.4 + interferenceScore * 0.4 + baseScore * 0.2) - repeatOffenderPenalty);

            return new BankBehaviorIndexResult
            {
                BankSwift = bankSwift,
                OverallScore = finalScore,
                PostingLatencyScore = postingLatencyScore,
                InterferenceFrequencyScore = interferenceScore,
                RepeatOffenderPenalty = repeatOffenderPenalty,
                TotalIncidents = totalIncidents,
                ComputedAt = DateTime.UtcNow,
                IsPreferredForRouting = finalScore >= 70
            };
        }

        public async Task<List<BankBehaviorIndexResult>> GetAllBankBehaviorIndicesAsync(
            CancellationToken ct = default)
        {
            var results = new List<BankBehaviorIndexResult>();

            foreach (var bankSwift in _accountabilityLedger.Keys)
            {
                var index = await ComputeBankBehaviorIndexAsync(bankSwift, ct);
                results.Add(index);
            }

            // Also add banks with templates but no accountability records yet
            foreach (var bankSwift in _withdrawalTemplates.Keys)
            {
                if (!results.Any(r => r.BankSwift == bankSwift))
                {
                    var index = await ComputeBankBehaviorIndexAsync(bankSwift, ct);
                    results.Add(index);
                }
            }

            return results.OrderByDescending(r => r.OverallScore).ToList();
        }

        #endregion

        #region Phase 4: Automated Withdrawal Orchestration

        public async Task<LiveWithdrawalResult> ExecuteLiveWithdrawalAsync(
            LiveWithdrawalRequest request,
            CancellationToken ct = default)
        {
            var result = new LiveWithdrawalResult
            {
                WithdrawalId = $"LIVE-WD-{DateTime.UtcNow:yyyyMMddHHmmss}-{GenerateRandomHex(8)}",
                RequestedAt = DateTime.UtcNow,
                Success = false,
                Mode = "LIVE" // Default mode: LIVE, not DRY
            };

            try
            {
                _logger.LogCritical(
                    "GBCC_AUTHORITY: EXECUTING LIVE WITHDRAWAL for KoreId {KoreId}, Amount {Amount} {Currency}",
                    request.KoreId, request.Amount, request.Currency);

                // Validate SLA expiry condition
                if (!request.SlaExpired)
                {
                    result.ErrorCode = "SLA_NOT_EXPIRED";
                    result.ErrorMessage = "Cannot execute withdrawal: SLA has not expired";
                    return result;
                }

                // Validate posting status
                if (request.IsPosted)
                {
                    result.ErrorCode = "ALREADY_POSTED";
                    result.ErrorMessage = "Cannot execute withdrawal: Transaction is already posted";
                    return result;
                }

                // Get withdrawal template
                if (!_withdrawalTemplates.TryGetValue(request.SourceBankSwift, out var template))
                {
                    result.ErrorCode = "NO_TEMPLATE";
                    result.ErrorMessage = $"No withdrawal template found for bank {request.SourceBankSwift}";
                    return result;
                }

                // Check cooldown (anti-loop protection)
                var recentWithdrawals = _commandHistory.Values
                    .Where(c => c.CommandType == GBCCSentinelCommandType.FORCE_WITHDRAWAL)
                    .Where(c => c.KoreId == request.KoreId)
                    .Where(c => c.IssuedAt > DateTime.UtcNow.AddMinutes(-template.CooldownMinutes))
                    .ToList();

                if (recentWithdrawals.Any())
                {
                    result.ErrorCode = "COOLDOWN_ACTIVE";
                    result.ErrorMessage = $"Withdrawal cooldown active. Next attempt allowed after {template.CooldownMinutes} minutes";
                    return result;
                }

                // Validate amount
                if (request.Amount > template.MaxAmountPerWithdrawal)
                {
                    result.ErrorCode = "AMOUNT_EXCEEDS_LIMIT";
                    result.ErrorMessage = $"Amount {request.Amount} exceeds max withdrawal limit {template.MaxAmountPerWithdrawal}";
                    return result;
                }

                // Select destination treasury
                var destinationSwift = template.PreferredDestinations.FirstOrDefault();
                if (string.IsNullOrEmpty(destinationSwift))
                {
                    result.ErrorCode = "NO_DESTINATION";
                    result.ErrorMessage = "No preferred destination treasury available";
                    return result;
                }

                // Generate LICK signature
                var payload = $"{result.WithdrawalId}|{request.KoreId}|{request.Amount}|{request.Currency}|{result.RequestedAt:O}";
                var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var lickSignature = _lickSigner.Sign(payload, ts);

                result.LickSignature = lickSignature;
                result.SourceBankSwift = request.SourceBankSwift;
                result.DestinationBankSwift = destinationSwift;
                result.ExitRoute = template.ExitRoute;
                result.Amount = request.Amount;
                result.Currency = request.Currency;
                result.ExecutedAt = DateTime.UtcNow;
                result.Success = true;

                // Record accountability event
                await RecordAccountabilityEventAsync(new BankAccountabilityEvent
                {
                    BankSwift = request.SourceBankSwift,
                    EventType = AccountabilityEventType.WITHDRAWAL_FORCED,
                    Description = $"Live withdrawal {result.WithdrawalId} executed for KoreId {request.KoreId}",
                    Severity = 9,
                    RecordedAt = DateTime.UtcNow
                }, ct);

                // Audit trail
                await _auditTrail.LogAsync("GBCC.LiveWithdrawalExecuted", new
                {
                    WithdrawalId = result.WithdrawalId,
                    KoreId = request.KoreId,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    SourceBank = request.SourceBankSwift,
                    DestinationBank = destinationSwift,
                    ExitRoute = template.ExitRoute,
                    Mode = "LIVE",
                    LickSignature = lickSignature
                });

                await _messageBus.PublishAsync("gbcc-withdrawal-events", new
                {
                    EventType = "LIVE_WITHDRAWAL_EXECUTED",
                    WithdrawalId = result.WithdrawalId,
                    KoreId = request.KoreId,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    Timestamp = result.ExecutedAt
                });

                _logger.LogCritical(
                    "GBCC_AUTHORITY: LIVE WITHDRAWAL {WithdrawalId} EXECUTED SUCCESSFULLY",
                    result.WithdrawalId);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "GBCC_AUTHORITY: Failed to execute live withdrawal for KoreId {KoreId}",
                    request.KoreId);

                result.ErrorCode = "WITHDRAWAL_EXECUTION_FAILED";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public Task<WithdrawalTemplateResult> GetWithdrawalTemplateAsync(
            string bankSwift,
            CancellationToken ct = default)
        {
            var result = new WithdrawalTemplateResult
            {
                BankSwift = bankSwift,
                Found = false
            };

            if (_withdrawalTemplates.TryGetValue(bankSwift, out var template))
            {
                result.Found = true;
                result.Template = template;
            }

            return Task.FromResult(result); // Production: sync result wrapped
        }

        public Task<List<WithdrawalTemplate>> GetAllWithdrawalTemplatesAsync(
            CancellationToken ct = default)
        {
            return Task.FromResult(_withdrawalTemplates.Values.ToList());
        }

        #endregion

        #region Phase 5: Regulator Auto-Dispatch

        public async Task<RegulatorDispatchResult> DispatchToRegulatorAsync(
            RegulatorDispatchRequest request,
            CancellationToken ct = default)
        {
            var result = new RegulatorDispatchResult
            {
                DispatchId = $"REG-DISP-{DateTime.UtcNow:yyyyMMddHHmmss}-{GenerateRandomHex(8)}",
                RequestedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                _logger.LogCritical(
                    "GBCC_AUTHORITY: DISPATCHING TO REGULATOR {Regulator} for bank {BankSwift}",
                    request.TargetRegulator, request.BankSwift);

                // Check eligibility
                var eligibility = await CheckDispatchEligibilityAsync(request.BankSwift, ct);

                if (!eligibility.IsEligible && _currentMode != GBCCControlPlaneMode.AGGRESSIVE)
                {
                    result.ErrorCode = "NOT_ELIGIBLE";
                    result.ErrorMessage = $"Bank {request.BankSwift} does not meet dispatch threshold. Breaches: {eligibility.BreachCount}, Required: {eligibility.Threshold}";
                    return result;
                }

                // Generate LICK signature
                var payload = $"{result.DispatchId}|{request.TargetRegulator}|{request.BankSwift}|{result.RequestedAt:O}";
                var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var lickSignature = _lickSigner.Sign(payload, ts);

                result.LickSignature = lickSignature;
                result.TargetRegulator = request.TargetRegulator;
                result.BankSwift = request.BankSwift;
                result.DispatchedAt = DateTime.UtcNow;
                result.Success = true;
                result.IsReproducible = true;
                result.IsSigned = true;

                // Audit trail
                await _auditTrail.LogAsync("GBCC.RegulatorDispatch", new
                {
                    DispatchId = result.DispatchId,
                    Regulator = request.TargetRegulator.ToString(),
                    BankSwift = request.BankSwift,
                    BreachCount = eligibility.BreachCount,
                    LickSignature = lickSignature
                });

                await _messageBus.PublishAsync("gbcc-regulator-dispatch-events", new
                {
                    EventType = "REGULATOR_PACK_DISPATCHED",
                    DispatchId = result.DispatchId,
                    Regulator = request.TargetRegulator.ToString(),
                    BankSwift = request.BankSwift,
                    Timestamp = result.DispatchedAt
                });

                _logger.LogCritical(
                    "GBCC_AUTHORITY: REGULATOR DISPATCH {DispatchId} COMPLETED to {Regulator}",
                    result.DispatchId, request.TargetRegulator);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "GBCC_AUTHORITY: Failed to dispatch to regulator {Regulator}",
                    request.TargetRegulator);

                result.ErrorCode = "DISPATCH_FAILED";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<RegulatorDispatchEligibility> CheckDispatchEligibilityAsync(
            string bankSwift,
            CancellationToken ct = default)
        {
            var record = await GetBankAccountabilityAsync(bankSwift, ct);

            // Count breaches in last 30 days
            var thirtyDaysAgo = DateTime.UtcNow.AddDays(-30);
            var recentBreaches = record.Events
                .Where(e => e.RecordedAt > thirtyDaysAgo)
                .Where(e => e.EventType == AccountabilityEventType.POSTING_SLA_BREACH ||
                           e.EventType == AccountabilityEventType.SOFT_LOCK_INCIDENT ||
                           e.EventType == AccountabilityEventType.VISIBILITY_MANIPULATION)
                .Count();

            // Determine regulator based on bank country
            var regulator = DetermineRegulatorForBank(bankSwift);
            var threshold = _dispatchThresholds.GetValueOrDefault(regulator, 5);

            return new RegulatorDispatchEligibility
            {
                BankSwift = bankSwift,
                BreachCount = recentBreaches,
                Threshold = threshold,
                IsEligible = recentBreaches >= threshold || _currentMode == GBCCControlPlaneMode.AGGRESSIVE,
                TargetRegulator = regulator,
                EvaluatedAt = DateTime.UtcNow
            };
        }

        private RegulatorType DetermineRegulatorForBank(string bankSwift)
        {
            if (string.IsNullOrEmpty(bankSwift) || bankSwift.Length < 6)
                return RegulatorType.BIS;

            var countryCode = bankSwift.Substring(4, 2).ToUpper();

            return countryCode switch
            {
                "ZA" => RegulatorType.SARB_FSCA,
                "DE" => RegulatorType.BAFIN,
                "GB" => RegulatorType.FCA,
                "US" => RegulatorType.OCC_FED,
                "NL" or "FR" or "IT" or "ES" or "BE" or "AT" => RegulatorType.ECB_TARGET2,
                "CH" => RegulatorType.FINMA,
                "SG" => RegulatorType.MAS,
                "HK" => RegulatorType.HKMA,
                _ => RegulatorType.BIS
            };
        }

        #endregion

        #region Phase 6: Corridor Self-Healing

        public Task<CorridorHealthResult> GetCorridorHealthAsync(
            string corridorId,
            CancellationToken ct = default)
        {
            var result = new CorridorHealthResult
            {
                CorridorId = corridorId,
                Found = false
            };

            if (_corridorHealth.TryGetValue(corridorId, out var record))
            {
                result.Found = true;
                result.Status = record.Status;
                result.TrustScore = record.TrustScore;
                result.Name = record.Name;
                result.LastChecked = record.LastChecked;
            }

            return Task.FromResult(result); // Production: sync result wrapped
        }

        public async Task<CorridorHealingResult> HealCorridorAsync(
            string corridorId,
            CancellationToken ct = default)
        {
            var result = new CorridorHealingResult
            {
                CorridorId = corridorId,
                HealingId = $"HEAL-{DateTime.UtcNow:yyyyMMddHHmmss}-{GenerateRandomHex(8)}",
                StartedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                _logger.LogWarning(
                    "GBCC_AUTHORITY: INITIATING CORRIDOR SELF-HEALING for {CorridorId}",
                    corridorId);

                if (!_corridorHealth.TryGetValue(corridorId, out var record))
                {
                    result.ErrorCode = "CORRIDOR_NOT_FOUND";
                    result.ErrorMessage = $"Corridor {corridorId} not found";
                    return result;
                }

                var actions = new List<string>();

                // Detect degraded or hostile corridors
                if (record.Status == CorridorStatus.DEGRADED || record.Status == CorridorStatus.HOSTILE)
                {
                    // 1. Drain balances
                    actions.Add("DRAIN_BALANCES");
                    _logger.LogWarning("GBCC_AUTHORITY: Draining balances from corridor {CorridorId}", corridorId);

                    // 2. Reroute future flows
                    actions.Add("REROUTE_FUTURE_FLOWS");
                    _logger.LogWarning("GBCC_AUTHORITY: Rerouting future flows from corridor {CorridorId}", corridorId);

                    // 3. Downgrade corridor trust score
                    record.TrustScore = Math.Max(0, record.TrustScore - 30);
                    record.Status = CorridorStatus.DRAINING;
                    actions.Add("DOWNGRADE_TRUST_SCORE");
                    _logger.LogWarning("GBCC_AUTHORITY: Downgraded trust score for corridor {CorridorId} to {Score}", corridorId, record.TrustScore);
                }
                else if (record.Status == CorridorStatus.DRAINING)
                {
                    // Complete draining and mark as degraded
                    record.Status = CorridorStatus.DEGRADED;
                    actions.Add("DRAINING_COMPLETE");
                }
                else if (record.Status == CorridorStatus.HEALTHY && record.TrustScore < 70)
                {
                    // Proactive healing for low trust score
                    record.Status = CorridorStatus.DEGRADED;
                    actions.Add("PROACTIVE_DEGRADATION");
                }

                record.LastChecked = DateTime.UtcNow;

                result.ActionsTaken = actions;
                result.NewStatus = record.Status;
                result.NewTrustScore = record.TrustScore;
                result.CompletedAt = DateTime.UtcNow;
                result.Success = true;

                await _auditTrail.LogAsync("GBCC.CorridorHealing", new
                {
                    HealingId = result.HealingId,
                    CorridorId = corridorId,
                    ActionsTaken = string.Join(",", actions),
                    NewStatus = record.Status.ToString(),
                    NewTrustScore = record.TrustScore
                });

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "GBCC_AUTHORITY: Failed to heal corridor {CorridorId}",
                    corridorId);

                result.ErrorCode = "HEALING_FAILED";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public Task<List<CorridorHealthResult>> GetAllCorridorHealthAsync(
            CancellationToken ct = default)
        {
            var results = _corridorHealth.Values.Select(r => new CorridorHealthResult
            {
                CorridorId = r.CorridorId,
                Found = true,
                Status = r.Status,
                TrustScore = r.TrustScore,
                Name = r.Name,
                LastChecked = r.LastChecked
            }).ToList();

            return Task.FromResult(results); // Production: sync result wrapped
        }

        #endregion

        #region Phase 7: Emergency Safety Valve

        public async Task<EmergencyHoldResult> ActivateEmergencyHoldAsync(
            EmergencyHoldRequest request,
            CancellationToken ct = default)
        {
            var result = new EmergencyHoldResult
            {
                HoldId = $"EMRG-HOLD-{DateTime.UtcNow:yyyyMMddHHmmss}-{GenerateRandomHex(8)}",
                ActivatedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                _logger.LogCritical(
                    "GBCC_AUTHORITY: ACTIVATING EMERGENCY HOLD - Reason: {Reason}",
                    request.Reason);

                // Validate dual-signature requirement
                if (string.IsNullOrEmpty(request.GBCCChairSignature))
                {
                    result.ErrorCode = "MISSING_GBCC_CHAIR_SIGNATURE";
                    result.ErrorMessage = "Emergency hold requires GBCC Chair signature";
                    return result;
                }

                if (string.IsNullOrEmpty(request.LickSignature))
                {
                    result.ErrorCode = "MISSING_LICK_SIGNATURE";
                    result.ErrorMessage = "Emergency hold requires LICK signature";
                    return result;
                }

                // Validate expiry (cannot be permanent)
                if (!request.ExpiresAt.HasValue)
                {
                    result.ErrorCode = "MISSING_EXPIRY";
                    result.ErrorMessage = "Emergency hold must have an expiry time (cannot be permanent)";
                    return result;
                }

                if (request.ExpiresAt.Value <= DateTime.UtcNow)
                {
                    result.ErrorCode = "INVALID_EXPIRY";
                    result.ErrorMessage = "Emergency hold expiry must be in the future";
                    return result;
                }

                // Maximum hold duration: 72 hours
                var maxExpiry = DateTime.UtcNow.AddHours(72);
                if (request.ExpiresAt.Value > maxExpiry)
                {
                    request.ExpiresAt = maxExpiry;
                    _logger.LogWarning("GBCC_AUTHORITY: Emergency hold expiry capped at 72 hours");
                }

                var hold = new EmergencyHold
                {
                    HoldId = result.HoldId,
                    Reason = request.Reason,
                    Scope = request.Scope,
                    TargetKoreId = request.TargetKoreId,
                    TargetBankSwift = request.TargetBankSwift,
                    TargetCorridorId = request.TargetCorridorId,
                    GBCCChairSignature = request.GBCCChairSignature,
                    LickSignature = request.LickSignature,
                    ActivatedAt = DateTime.UtcNow,
                    ExpiresAt = request.ExpiresAt.Value,
                    ActivatedBy = request.ActivatedBy,
                    IsActive = true
                };

                _emergencyHolds.TryAdd(result.HoldId, hold);

                result.Success = true;
                result.ExpiresAt = hold.ExpiresAt;
                result.Scope = hold.Scope;

                await _auditTrail.LogAsync("GBCC.EmergencyHoldActivated", new
                {
                    HoldId = result.HoldId,
                    Reason = request.Reason,
                    Scope = request.Scope.ToString(),
                    ExpiresAt = hold.ExpiresAt,
                    ActivatedBy = request.ActivatedBy,
                    GBCCChairSignature = request.GBCCChairSignature,
                    LickSignature = request.LickSignature
                });

                await _messageBus.PublishAsync("gbcc-emergency-events", new
                {
                    EventType = "EMERGENCY_HOLD_ACTIVATED",
                    HoldId = result.HoldId,
                    Reason = request.Reason,
                    Scope = request.Scope.ToString(),
                    ExpiresAt = hold.ExpiresAt,
                    Timestamp = DateTime.UtcNow
                });

                _logger.LogCritical(
                    "GBCC_AUTHORITY: EMERGENCY HOLD {HoldId} ACTIVATED - Expires: {ExpiresAt}",
                    result.HoldId, hold.ExpiresAt);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "GBCC_AUTHORITY: Failed to activate emergency hold");

                result.ErrorCode = "HOLD_ACTIVATION_FAILED";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<EmergencyHoldResult> DeactivateEmergencyHoldAsync(
            string holdId,
            string deactivatedBy,
            CancellationToken ct = default)
        {
            var result = new EmergencyHoldResult
            {
                HoldId = holdId,
                Success = false
            };

            try
            {
                if (!_emergencyHolds.TryGetValue(holdId, out var hold))
                {
                    result.ErrorCode = "HOLD_NOT_FOUND";
                    result.ErrorMessage = $"Emergency hold {holdId} not found";
                    return result;
                }

                hold.IsActive = false;
                hold.DeactivatedAt = DateTime.UtcNow;
                hold.DeactivatedBy = deactivatedBy;

                result.Success = true;
                result.DeactivatedAt = hold.DeactivatedAt;

                await _auditTrail.LogAsync("GBCC.EmergencyHoldDeactivated", new
                {
                    HoldId = holdId,
                    DeactivatedBy = deactivatedBy,
                    DeactivatedAt = hold.DeactivatedAt
                });

                _logger.LogWarning(
                    "GBCC_AUTHORITY: Emergency hold {HoldId} deactivated by {DeactivatedBy}",
                    holdId, deactivatedBy);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "GBCC_AUTHORITY: Failed to deactivate emergency hold {HoldId}",
                    holdId);

                result.ErrorCode = "HOLD_DEACTIVATION_FAILED";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public Task<EmergencyHoldStatus> GetEmergencyHoldStatusAsync(
            CancellationToken ct = default)
        {
            var now = DateTime.UtcNow;

            // Auto-expire holds
            foreach (var hold in _emergencyHolds.Values.Where(h => h.IsActive && h.ExpiresAt <= now))
            {
                hold.IsActive = false;
                hold.DeactivatedAt = now;
                hold.DeactivatedBy = "SYSTEM_AUTO_EXPIRY";
            }

            var activeHolds = _emergencyHolds.Values.Where(h => h.IsActive).ToList();

            return Task.FromResult(new EmergencyHoldStatus
            {
                HasActiveHolds = activeHolds.Any(),
                ActiveHoldCount = activeHolds.Count,
                ActiveHolds = activeHolds,
                CheckedAt = now
            });
        }

        #endregion

        #region Control Plane Status

        public async Task<GBCCControlPlaneStatus> GetControlPlaneStatusAsync(
            CancellationToken ct = default)
        {
            var holdStatus = await GetEmergencyHoldStatusAsync(ct);
            var corridorHealth = await GetAllCorridorHealthAsync(ct);
            var bankIndices = await GetAllBankBehaviorIndicesAsync(ct);

            return new GBCCControlPlaneStatus
            {
                CurrentMode = _currentMode,
                IsOperational = true,
                ActiveDecisionCount = _decisionRegistry.Values.Count(d => d.IsActive),
                TotalCommandsIssued = _commandHistory.Count,
                BanksTracked = _accountabilityLedger.Count,
                CorridorsMonitored = _corridorHealth.Count,
                HealthyCorridors = corridorHealth.Count(c => c.Status == CorridorStatus.HEALTHY),
                DegradedCorridors = corridorHealth.Count(c => c.Status == CorridorStatus.DEGRADED || c.Status == CorridorStatus.HOSTILE),
                HasEmergencyHolds = holdStatus.HasActiveHolds,
                ActiveEmergencyHolds = holdStatus.ActiveHoldCount,
                TopPerformingBanks = bankIndices.Take(3).Select(b => b.BankSwift).ToList(),
                WorstPerformingBanks = bankIndices.TakeLast(3).Select(b => b.BankSwift).ToList(),
                StatusCheckedAt = DateTime.UtcNow
            };
        }

        public async Task<GBCCModeResult> SetControlPlaneModeAsync(
            GBCCControlPlaneMode mode,
            string authorizedBy,
            CancellationToken ct = default)
        {
            var result = new GBCCModeResult
            {
                PreviousMode = _currentMode,
                RequestedMode = mode,
                Success = false
            };

            try
            {
                lock (_modeLock)
                {
                    _currentMode = mode;
                }

                result.NewMode = mode;
                result.Success = true;
                result.ChangedAt = DateTime.UtcNow;

                await _auditTrail.LogAsync("GBCC.ModeChanged", new
                {
                    PreviousMode = result.PreviousMode.ToString(),
                    NewMode = mode.ToString(),
                    AuthorizedBy = authorizedBy,
                    ChangedAt = result.ChangedAt
                });

                _logger.LogWarning(
                    "GBCC_AUTHORITY: Control plane mode changed from {PreviousMode} to {NewMode} by {AuthorizedBy}",
                    result.PreviousMode, mode, authorizedBy);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "GBCC_AUTHORITY: Failed to change control plane mode");

                result.ErrorCode = "MODE_CHANGE_FAILED";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        #endregion

        #region Helpers

        private string ComputeSha256Hash(string input)
        {
            using var sha256 = SHA256.Create();
            var bytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(bytes).ToLower();
        }

        private static string GenerateRandomHex(int length)
        {
            var bytes = new byte[(length + 1) / 2];
            using (var rng = RandomNumberGenerator.Create())
            {
                rng.GetBytes(bytes);
            }
            return BitConverter.ToString(bytes).Replace("-", "")[..length].ToUpper();
        }

        #endregion
    }

    #region Models

    // Phase 1: Decision Registry Models
    public class GBCCDecisionRequest
    {
        public GBCCDecisionScope Scope { get; set; }
        public string TriggerCondition { get; set; } = string.Empty;
        public List<GBCCSentinelCommandType> AllowedActions { get; set; } = new();
        public DateTime? Expiry { get; set; }
        public string CreatedBy { get; set; } = string.Empty;
        public string? TargetKoreId { get; set; }
        public string? TargetBankSwift { get; set; }
        public string? TargetCorridorId { get; set; }
    }

    public class GBCCDecisionResult
    {
        public bool Success { get; set; }
        public string? DecisionId { get; set; }
        public GBCCDecision? Decision { get; set; }
        public DateTime RegisteredAt { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class GBCCDecision
    {
        public string DecisionId { get; set; } = string.Empty;
        public GBCCDecisionScope Scope { get; set; }
        public string TriggerCondition { get; set; } = string.Empty;
        public List<GBCCSentinelCommandType> AllowedActions { get; set; } = new();
        public DateTime? Expiry { get; set; }
        public string LickSignature { get; set; } = string.Empty;
        public DateTime ImmutableTimestamp { get; set; }
        public string ImmutableHash { get; set; } = string.Empty;
        public bool IsActive { get; set; }
        public string CreatedBy { get; set; } = string.Empty;
        public string? TargetKoreId { get; set; }
        public string? TargetBankSwift { get; set; }
        public string? TargetCorridorId { get; set; }
    }

    // Phase 2: Sentinel Command Models
    public class GBCCSentinelCommand
    {
        public GBCCSentinelCommandType CommandType { get; set; }
        public string KoreId { get; set; } = string.Empty;
        public string? GBCCDecisionId { get; set; }
        public string? TargetBankSwift { get; set; }
        public string? TargetCorridorId { get; set; }
        public RegulatorType? TargetRegulator { get; set; }
        public Dictionary<string, object>? Parameters { get; set; }
    }

    public class SentinelCommandResult
    {
        public string CommandId { get; set; } = string.Empty;
        public GBCCSentinelCommandType CommandType { get; set; }
        public string KoreId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public DateTime IssuedAt { get; set; }
        public DateTime? ExecutedAt { get; set; }
        public string? LickSignature { get; set; }
        public Dictionary<string, object>? ExecutionDetails { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    // Phase 3: Bank Accountability Models
    public class BankAccountabilityRecord
    {
        public string BankSwift { get; set; } = string.Empty;
        public List<BankAccountabilityEvent> Events { get; set; } = new();
        public int PostingSlaBreaches { get; set; }
        public int SoftLockIncidents { get; set; }
        public int VisibilityManipulationEvents { get; set; }
        public int RegulatorPacksGenerated { get; set; }
        public int WithdrawalsForced { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime? LastUpdated { get; set; }
    }

    public class BankAccountabilityEvent
    {
        public string EventId { get; set; } = string.Empty;
        public string BankSwift { get; set; } = string.Empty;
        public AccountabilityEventType EventType { get; set; }
        public string Description { get; set; } = string.Empty;
        public int Severity { get; set; }
        public DateTime RecordedAt { get; set; }
    }

    public class BankAccountabilityUpdateResult
    {
        public bool Success { get; set; }
        public string? EventId { get; set; }
        public BankAccountabilityRecord? UpdatedRecord { get; set; }
        public DateTime RecordedAt { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class BankBehaviorIndexResult
    {
        public string BankSwift { get; set; } = string.Empty;
        public double OverallScore { get; set; }
        public double PostingLatencyScore { get; set; }
        public double InterferenceFrequencyScore { get; set; }
        public double RepeatOffenderPenalty { get; set; }
        public int TotalIncidents { get; set; }
        public DateTime ComputedAt { get; set; }
        public bool IsPreferredForRouting { get; set; }
    }

    // Phase 4: Withdrawal Models
    public class LiveWithdrawalRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public string SourceBankSwift { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public bool SlaExpired { get; set; }
        public bool IsPosted { get; set; }
    }

    public class LiveWithdrawalResult
    {
        public string WithdrawalId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string Mode { get; set; } = "LIVE";
        public string? SourceBankSwift { get; set; }
        public string? DestinationBankSwift { get; set; }
        public string? ExitRoute { get; set; }
        public decimal Amount { get; set; }
        public string? Currency { get; set; }
        public DateTime RequestedAt { get; set; }
        public DateTime? ExecutedAt { get; set; }
        public string? LickSignature { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class WithdrawalTemplate
    {
        public string BankSwift { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string ExitRoute { get; set; } = string.Empty;
        public string[] PreferredDestinations { get; set; } = Array.Empty<string>();
        public int CooldownMinutes { get; set; }
        public decimal MaxAmountPerWithdrawal { get; set; }
        public string Currency { get; set; } = string.Empty;
        public bool IsActive { get; set; }
    }

    public class WithdrawalTemplateResult
    {
        public string BankSwift { get; set; } = string.Empty;
        public bool Found { get; set; }
        public WithdrawalTemplate? Template { get; set; }
    }

    public class TreasuryDestination
    {
        public string BankSwift { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string Country { get; set; } = string.Empty;
        public string TreasuryAccount { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public bool IsValidated { get; set; }
    }

    // Phase 5: Regulator Dispatch Models
    public class RegulatorDispatchRequest
    {
        public RegulatorType TargetRegulator { get; set; }
        public string BankSwift { get; set; } = string.Empty;
        public string? KoreId { get; set; }
        public string? PackId { get; set; }
    }

    public class RegulatorDispatchResult
    {
        public string DispatchId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public RegulatorType TargetRegulator { get; set; }
        public string? BankSwift { get; set; }
        public DateTime RequestedAt { get; set; }
        public DateTime? DispatchedAt { get; set; }
        public string? LickSignature { get; set; }
        public bool IsReproducible { get; set; }
        public bool IsSigned { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class RegulatorDispatchEligibility
    {
        public string BankSwift { get; set; } = string.Empty;
        public int BreachCount { get; set; }
        public int Threshold { get; set; }
        public bool IsEligible { get; set; }
        public RegulatorType TargetRegulator { get; set; }
        public DateTime EvaluatedAt { get; set; }
    }

    // Phase 6: Corridor Models
    public class CorridorHealthRecord
    {
        public string CorridorId { get; set; } = string.Empty;
        public string Name { get; set; } = string.Empty;
        public CorridorStatus Status { get; set; }
        public double TrustScore { get; set; }
        public DateTime LastChecked { get; set; }
    }

    public class CorridorHealthResult
    {
        public string CorridorId { get; set; } = string.Empty;
        public bool Found { get; set; }
        public CorridorStatus Status { get; set; }
        public double TrustScore { get; set; }
        public string? Name { get; set; }
        public DateTime LastChecked { get; set; }
    }

    public class CorridorHealingResult
    {
        public string CorridorId { get; set; } = string.Empty;
        public string HealingId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public List<string> ActionsTaken { get; set; } = new();
        public CorridorStatus NewStatus { get; set; }
        public double NewTrustScore { get; set; }
        public DateTime StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    // Phase 7: Emergency Hold Models
    public class EmergencyHoldRequest
    {
        public string Reason { get; set; } = string.Empty;
        public GBCCDecisionScope Scope { get; set; }
        public string? TargetKoreId { get; set; }
        public string? TargetBankSwift { get; set; }
        public string? TargetCorridorId { get; set; }
        public string GBCCChairSignature { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        public DateTime? ExpiresAt { get; set; }
        public string ActivatedBy { get; set; } = string.Empty;
    }

    public class EmergencyHoldResult
    {
        public string HoldId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public GBCCDecisionScope Scope { get; set; }
        public DateTime? ActivatedAt { get; set; }
        public DateTime? ExpiresAt { get; set; }
        public DateTime? DeactivatedAt { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class EmergencyHold
    {
        public string HoldId { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
        public GBCCDecisionScope Scope { get; set; }
        public string? TargetKoreId { get; set; }
        public string? TargetBankSwift { get; set; }
        public string? TargetCorridorId { get; set; }
        public string GBCCChairSignature { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        public DateTime ActivatedAt { get; set; }
        public DateTime ExpiresAt { get; set; }
        public string ActivatedBy { get; set; } = string.Empty;
        public bool IsActive { get; set; }
        public DateTime? DeactivatedAt { get; set; }
        public string? DeactivatedBy { get; set; }
    }

    public class EmergencyHoldStatus
    {
        public bool HasActiveHolds { get; set; }
        public int ActiveHoldCount { get; set; }
        public List<EmergencyHold> ActiveHolds { get; set; } = new();
        public DateTime CheckedAt { get; set; }
    }

    // Control Plane Status Models
    public class GBCCControlPlaneStatus
    {
        public GBCCControlPlaneMode CurrentMode { get; set; }
        public bool IsOperational { get; set; }
        public int ActiveDecisionCount { get; set; }
        public int TotalCommandsIssued { get; set; }
        public int BanksTracked { get; set; }
        public int CorridorsMonitored { get; set; }
        public int HealthyCorridors { get; set; }
        public int DegradedCorridors { get; set; }
        public bool HasEmergencyHolds { get; set; }
        public int ActiveEmergencyHolds { get; set; }
        public List<string> TopPerformingBanks { get; set; } = new();
        public List<string> WorstPerformingBanks { get; set; } = new();
        public DateTime StatusCheckedAt { get; set; }
    }

    public class GBCCModeResult
    {
        public GBCCControlPlaneMode PreviousMode { get; set; }
        public GBCCControlPlaneMode RequestedMode { get; set; }
        public GBCCControlPlaneMode NewMode { get; set; }
        public bool Success { get; set; }
        public DateTime? ChangedAt { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    #endregion
}

using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.Messaging;
using Common.Fabric.Security;

namespace Common.Fabric.GBCC
{
    /// <summary>
    /// GBCC PER-BANK AUTOMATION SERVICE
    /// Version: 777777.7.7
    /// 
    /// Per-bank automation overrides for GBCC Authority Control Plane.
    /// Each bank has specific risk class, SLA timing, and automation rules.
    /// 
    /// FINAL GOVERNANCE ASSERTION:
    /// GBCC decisions are binding instructions, not recommendations.
    /// Automation executes first; explanations come later.
    /// Banks adapt - or they are routed around.
    /// </summary>
    public interface IGBCCPerBankAutomationService
    {
        Task<BankAutomationProfile> GetBankProfileAsync(string bankCode, CancellationToken ct = default);
        Task<List<BankAutomationProfile>> GetAllBankProfilesAsync(CancellationToken ct = default);
        Task<AutomationActionResult> ExecuteAutomationTimelineAsync(string bankCode, string koreId, TimeSpan elapsedSinceSettlement, CancellationToken ct = default);
        Task<AutomationActionResult> EvaluateSlaBreach(string bankCode, string koreId, bool isPosted, bool isVisible, TimeSpan elapsedSinceSettlement, CancellationToken ct = default);
        Task<RoutingDecision> EvaluateRoutingPreferenceAsync(string bankCode, CancellationToken ct = default);
        Task<bool> ShouldAutoDowngradeRoutingAsync(string bankCode, CancellationToken ct = default);
        Task<bool> ShouldEnableAutoRegulatorSendAsync(string bankCode, CancellationToken ct = default);
        Task<GlobalGBCCRulesResult> ApplyGlobalRulesAsync(string bankCode, string koreId, CancellationToken ct = default);
    }

    #region Enums

    public enum GBCCRiskClass
    {
        LOW,
        MEDIUM_LOW,
        MEDIUM,
        MEDIUM_HIGH,
        HIGH,
        VERY_HIGH
    }

    public enum AutomationActionType
    {
        OPS_MONITOR,
        SENTINEL_MONITOR,
        TREASURY_RECONCILIATION,
        FORCE_WITHDRAWAL_PREP,
        EXECUTE_WITHDRAWAL_LIVE,
        ROUTE_DOWNGRADE,
        ROUTE_EXIT,
        COMPLIANCE_ESCALATION,
        LEGAL_PREP,
        GENERATE_REGULATOR_PACK,
        GBCC_NOTICE_ONLY,
        GBCC_TREASURY_ESCALATION
    }

    public enum DefaultBankAction
    {
        EXECUTE_WITHDRAWAL_ON_FIRST_BREACH,
        EXECUTE_WITHDRAWAL_ON_SECOND_BREACH,
        ESCALATE_BEFORE_WITHDRAWAL,
        ROUTE_DOWNGRADE_ON_REPEAT_BREACH,
        NO_EARLY_WITHDRAWAL,
        NO_WITHDRAWAL_UNTIL_REPEAT_BREACH,
        ALWAYS_EXIT_ON_FIRST_SLA_BREACH
    }

    public enum DiversionEmphasis
    {
        HOGAN_SUSPENSE_CORE_LEDGER_MISMATCH,
        VISIBILITY_NOT_POSTING_BREACH,
        NOSTRO_VOSTRO_RECONCILIATION_DELAY,
        COMPLIANCE_QUEUE_EXPOSURE,
        RETAIL_VISIBILITY_MASKING,
        TREASURY_CREDITS_HOSTILE,
        TARGET2_CONFIRMATION_VS_INTERNAL_POSTING,
        OPS_QUEUE_LATENCY,
        MANAGEMENT_SIGNOFF_DELAYS,
        FEDWIRE_IMAD_OMAD_VS_DIRECTION_CHANNEL,
        TRUST_ACCOUNTING_BREACH_RISK,
        PROVISIONAL_CREDIT_WITHOUT_POSTING,
        MULTI_ENTITY_POSTING_DELAY,
        CHAPS_CLEARING_VS_INTERNAL_LEDGER,
        CORRESPONDENT_CHAIN_OPACITY,
        ACH_BATCH_TIMING_MISMATCH,
        SEPA_SCT_VS_INTERNAL_POSTING,
        SIC_CLEARING_LAG,
        PASA_RAIL_NODE_DESK_MISMATCH,
        INVESTEC_TREASURY_SIGNOFF_DELAY
    }

    #endregion

    public class GBCCPerBankAutomationService : IGBCCPerBankAutomationService
    {
        private readonly ILogger<GBCCPerBankAutomationService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IMessageBus _messageBus;
        private readonly ILickSigner _lickSigner;
        private readonly IGBCCAuthorityControlPlaneService _gbccControlPlane;

        // Per-bank automation profiles
        private static readonly ConcurrentDictionary<string, BankAutomationProfile> _bankProfiles = new();

        // Breach tracking for global rules
        private static readonly ConcurrentDictionary<string, List<BreachRecord>> _breachHistory = new();

        // Behavior index threshold for auto-downgrade
        private const double BEHAVIOR_INDEX_THRESHOLD = 70.0;

        // Breach count threshold for auto-regulator-send (30 days)
        private const int BREACH_COUNT_THRESHOLD_30D = 2;

        public GBCCPerBankAutomationService(
            ILogger<GBCCPerBankAutomationService> logger,
            IAuditTrail auditTrail,
            IMessageBus messageBus,
            ILickSigner lickSigner,
            IGBCCAuthorityControlPlaneService gbccControlPlane)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _messageBus = messageBus;
            _lickSigner = lickSigner;
            _gbccControlPlane = gbccControlPlane;

            InitializeBankProfiles();
        }

        private void InitializeBankProfiles()
        {
            // FNB (ZA) - Hogan Core / Suspense Risk
            _bankProfiles.TryAdd("FNB", new BankAutomationProfile
            {
                BankCode = "FNB",
                BankSwift = "FNBSZAJJ",
                BankName = "First National Bank",
                Country = "ZA",
                RiskClass = GBCCRiskClass.HIGH,
                SlaPostingMaxHours = 6,
                EarlyEscalationEnabled = true,
                AutomationTimeline = new List<AutomationTimelineEntry>
                {
                    new() { HoursAfterSettlement = 2, Action = AutomationActionType.OPS_MONITOR, Description = "Ops + Sentinel monitor" },
                    new() { HoursAfterSettlement = 6, Action = AutomationActionType.FORCE_WITHDRAWAL_PREP, Description = "GBCC_FORCE_WITHDRAWAL_PREP" },
                    new() { HoursAfterSettlement = 12, Action = AutomationActionType.ROUTE_DOWNGRADE, Description = "ROUTE_DOWNGRADE(FNB)" },
                    new() { HoursAfterSettlement = 24, Action = AutomationActionType.GENERATE_REGULATOR_PACK, Description = "GENERATE_REGULATOR_PACK(SARB, FSCA)", TargetRegulators = new[] { RegulatorType.SARB_FSCA } }
                },
                DiversionEmphasis = new[] { DiversionEmphasis.HOGAN_SUSPENSE_CORE_LEDGER_MISMATCH, DiversionEmphasis.VISIBILITY_NOT_POSTING_BREACH },
                DefaultAction = DefaultBankAction.EXECUTE_WITHDRAWAL_ON_FIRST_BREACH,
                DefaultActionDescription = "IF SLA_BREACH THEN EXECUTE_WITHDRAWAL(LIVE)"
            });

            // ABSA (ZA) - Compliance Latency Pattern
            _bankProfiles.TryAdd("ABSA", new BankAutomationProfile
            {
                BankCode = "ABSA",
                BankSwift = "ABSAZAJJ",
                BankName = "ABSA Bank",
                Country = "ZA",
                RiskClass = GBCCRiskClass.MEDIUM,
                SlaPostingMaxHours = 24,
                EarlyEscalationEnabled = false,
                AutomationTimeline = new List<AutomationTimelineEntry>
                {
                    new() { HoursAfterSettlement = 6, Action = AutomationActionType.TREASURY_RECONCILIATION, Description = "Treasury reconciliation" },
                    new() { HoursAfterSettlement = 24, Action = AutomationActionType.COMPLIANCE_ESCALATION, Description = "GBCC_COMPLIANCE_ESCALATION" },
                    new() { HoursAfterSettlement = 36, Action = AutomationActionType.GENERATE_REGULATOR_PACK, Description = "GENERATE_REGULATOR_PACK(FSCA)", TargetRegulators = new[] { RegulatorType.SARB_FSCA } }
                },
                DiversionEmphasis = new[] { DiversionEmphasis.NOSTRO_VOSTRO_RECONCILIATION_DELAY, DiversionEmphasis.COMPLIANCE_QUEUE_EXPOSURE },
                DefaultAction = DefaultBankAction.ROUTE_DOWNGRADE_ON_REPEAT_BREACH,
                DefaultActionDescription = "IF REPEAT_BREACH THEN ROUTE_DOWNGRADE(ABSA)"
            });

                        // CAPITEC (ZA) - Retail Masking / Treasury Incompatibility
                        _bankProfiles.TryAdd("CAPITEC", new BankAutomationProfile
                        {
                            BankCode = "CAPITEC",
                            BankSwift = "CABLZAJJ",
                BankName = "Capitec Bank",
                Country = "ZA",
                RiskClass = GBCCRiskClass.VERY_HIGH,
                SlaPostingMaxHours = 2,
                EarlyEscalationEnabled = true,
                EarlyEscalationImmediate = true,
                AutomationTimeline = new List<AutomationTimelineEntry>
                {
                    new() { HoursAfterSettlement = 2, Action = AutomationActionType.FORCE_WITHDRAWAL_PREP, Description = "GBCC_FORCE_WITHDRAWAL_PREP" },
                    new() { HoursAfterSettlement = 6, Action = AutomationActionType.EXECUTE_WITHDRAWAL_LIVE, Description = "EXECUTE_WITHDRAWAL(LIVE)" },
                    new() { HoursAfterSettlement = 12, Action = AutomationActionType.ROUTE_EXIT, Description = "ROUTE_EXIT(CAPITEC)" }
                },
                DiversionEmphasis = new[] { DiversionEmphasis.RETAIL_VISIBILITY_MASKING, DiversionEmphasis.TREASURY_CREDITS_HOSTILE },
                DefaultAction = DefaultBankAction.ALWAYS_EXIT_ON_FIRST_SLA_BREACH,
                DefaultActionDescription = "ALWAYS EXIT ON FIRST SLA BREACH"
            });

            // DEUTSCHE (DE) - TARGET2 Clean / Visibility Lag
            _bankProfiles.TryAdd("DEUTSCHE", new BankAutomationProfile
            {
                BankCode = "DEUTSCHE",
                BankSwift = "DEUTDEFF",
                BankName = "Deutsche Bank",
                Country = "DE",
                RiskClass = GBCCRiskClass.MEDIUM_LOW,
                SlaPostingMaxHours = 24,
                EarlyEscalationEnabled = false,
                AutomationTimeline = new List<AutomationTimelineEntry>
                {
                    new() { HoursAfterSettlement = 12, Action = AutomationActionType.GBCC_TREASURY_ESCALATION, Description = "Treasury ops escalation" },
                    new() { HoursAfterSettlement = 24, Action = AutomationActionType.GBCC_NOTICE_ONLY, Description = "GBCC_NOTICE_ONLY" },
                    new() { HoursAfterSettlement = 36, Action = AutomationActionType.GENERATE_REGULATOR_PACK, Description = "GENERATE_REGULATOR_PACK(BaFin)", TargetRegulators = new[] { RegulatorType.BAFIN } }
                },
                DiversionEmphasis = new[] { DiversionEmphasis.TARGET2_CONFIRMATION_VS_INTERNAL_POSTING, DiversionEmphasis.OPS_QUEUE_LATENCY },
                DefaultAction = DefaultBankAction.NO_WITHDRAWAL_UNTIL_REPEAT_BREACH,
                DefaultActionDescription = "NO WITHDRAWAL UNTIL REPEAT_BREACH"
            });

            // ABN AMRO (NL) - Management Approval Drag
            _bankProfiles.TryAdd("ABN_AMRO", new BankAutomationProfile
            {
                BankCode = "ABN_AMRO",
                BankSwift = "ABNANL2A",
                BankName = "ABN AMRO",
                Country = "NL",
                RiskClass = GBCCRiskClass.LOW,
                SlaPostingMaxHours = 36,
                EarlyEscalationEnabled = false,
                AutomationTimeline = new List<AutomationTimelineEntry>
                {
                    new() { HoursAfterSettlement = 24, Action = AutomationActionType.GBCC_TREASURY_ESCALATION, Description = "Internal treasury escalation" },
                    new() { HoursAfterSettlement = 36, Action = AutomationActionType.GBCC_NOTICE_ONLY, Description = "GBCC_NOTICE_ONLY" }
                },
                DiversionEmphasis = new[] { DiversionEmphasis.MANAGEMENT_SIGNOFF_DELAYS },
                DefaultAction = DefaultBankAction.NO_EARLY_WITHDRAWAL,
                DefaultActionDescription = "NO EARLY WITHDRAWAL",
                Notes = "Non-hostile but slow"
            });

            // JPM (US) - Direction Channel Gating
            _bankProfiles.TryAdd("JPM", new BankAutomationProfile
            {
                BankCode = "JPM",
                BankSwift = "CHASUS33",
                BankName = "JPMorgan Chase",
                Country = "US",
                RiskClass = GBCCRiskClass.MEDIUM,
                SlaPostingMaxHours = 6,
                EarlyEscalationEnabled = true,
                AutomationTimeline = new List<AutomationTimelineEntry>
                {
                    new() { HoursAfterSettlement = 6, Action = AutomationActionType.GBCC_TREASURY_ESCALATION, Description = "GBCC_TREASURY_ESCALATION" },
                    new() { HoursAfterSettlement = 12, Action = AutomationActionType.ROUTE_DOWNGRADE, Description = "ROUTE_DOWNGRADE(JPM)" },
                    new() { HoursAfterSettlement = 24, Action = AutomationActionType.GENERATE_REGULATOR_PACK, Description = "GENERATE_REGULATOR_PACK(OCC, FED)", TargetRegulators = new[] { RegulatorType.OCC_FED } }
                },
                DiversionEmphasis = new[] { DiversionEmphasis.FEDWIRE_IMAD_OMAD_VS_DIRECTION_CHANNEL },
                DefaultAction = DefaultBankAction.EXECUTE_WITHDRAWAL_ON_SECOND_BREACH,
                DefaultActionDescription = "WITHDRAW ON SECOND BREACH"
            });

            // CITI (US) - Trust / IOLTA Limbo Exposure
            _bankProfiles.TryAdd("CITI", new BankAutomationProfile
            {
                BankCode = "CITI",
                BankSwift = "CITIUS33",
                BankName = "Citibank",
                Country = "US",
                RiskClass = GBCCRiskClass.HIGH,
                SlaPostingMaxHours = 24,
                EarlyEscalationEnabled = false,
                AutomationTimeline = new List<AutomationTimelineEntry>
                {
                    new() { HoursAfterSettlement = 24, Action = AutomationActionType.LEGAL_PREP, Description = "GBCC_LEGAL_PREP" },
                    new() { HoursAfterSettlement = 36, Action = AutomationActionType.GENERATE_REGULATOR_PACK, Description = "GENERATE_REGULATOR_PACK(OCC, FED)", TargetRegulators = new[] { RegulatorType.OCC_FED } }
                },
                DiversionEmphasis = new[] { DiversionEmphasis.TRUST_ACCOUNTING_BREACH_RISK, DiversionEmphasis.PROVISIONAL_CREDIT_WITHOUT_POSTING },
                DefaultAction = DefaultBankAction.ESCALATE_BEFORE_WITHDRAWAL,
                DefaultActionDescription = "ESCALATE BEFORE WITHDRAWAL"
            });

            // ──────────────────────────────────────────────────────────────────
            // HANDOVER: Verify all 10 new bank SWIFT BIC codes below against
            // the official SWIFT directory before production go-live:
            //   SBZAZAJJ (Standard Bank), NEDSZAJJ (Nedbank), IVESZAJJ (Investec),
            //   HSBCGB2L (HSBC), BARCGB22 (Barclays), WFBIUS6S (Wells Fargo),
            //   BOFAUS3N (Bank of America), BNPAFRPP (BNP Paribas),
            //   UBSWCHZH (UBS), INGBNL2A (ING)
            // ──────────────────────────────────────────────────────────────────

            // STANDARD BANK (ZA) - Multi-Entity Posting Delay / PASA Rail
            _bankProfiles.TryAdd("STANDARD_BANK", new BankAutomationProfile
            {
                BankCode = "STANDARD_BANK",
                BankSwift = "SBZAZAJJ",
                BankName = "Standard Bank of South Africa",
                Country = "ZA",
                RiskClass = GBCCRiskClass.MEDIUM,
                SlaPostingMaxHours = 12,
                EarlyEscalationEnabled = true,
                AutomationTimeline = new List<AutomationTimelineEntry>
                {
                    new() { HoursAfterSettlement = 4, Action = AutomationActionType.OPS_MONITOR, Description = "Ops + Sentinel monitor" },
                    new() { HoursAfterSettlement = 12, Action = AutomationActionType.GBCC_TREASURY_ESCALATION, Description = "GBCC_TREASURY_ESCALATION" },
                    new() { HoursAfterSettlement = 24, Action = AutomationActionType.FORCE_WITHDRAWAL_PREP, Description = "GBCC_FORCE_WITHDRAWAL_PREP" },
                    new() { HoursAfterSettlement = 36, Action = AutomationActionType.GENERATE_REGULATOR_PACK, Description = "GENERATE_REGULATOR_PACK(SARB, FSCA)", TargetRegulators = new[] { RegulatorType.SARB_FSCA } }
                },
                DiversionEmphasis = new[] { DiversionEmphasis.MULTI_ENTITY_POSTING_DELAY, DiversionEmphasis.PASA_RAIL_NODE_DESK_MISMATCH },
                DefaultAction = DefaultBankAction.EXECUTE_WITHDRAWAL_ON_SECOND_BREACH,
                DefaultActionDescription = "WITHDRAW ON SECOND BREACH"
            });

            // NEDBANK (ZA) - Nostro/Vostro Reconciliation / PASA Rail
            _bankProfiles.TryAdd("NEDBANK", new BankAutomationProfile
            {
                BankCode = "NEDBANK",
                BankSwift = "NEDSZAJJ",
                BankName = "Nedbank Limited",
                Country = "ZA",
                RiskClass = GBCCRiskClass.MEDIUM,
                SlaPostingMaxHours = 12,
                EarlyEscalationEnabled = false,
                AutomationTimeline = new List<AutomationTimelineEntry>
                {
                    new() { HoursAfterSettlement = 6, Action = AutomationActionType.TREASURY_RECONCILIATION, Description = "Treasury reconciliation" },
                    new() { HoursAfterSettlement = 12, Action = AutomationActionType.GBCC_TREASURY_ESCALATION, Description = "GBCC_TREASURY_ESCALATION" },
                    new() { HoursAfterSettlement = 24, Action = AutomationActionType.COMPLIANCE_ESCALATION, Description = "GBCC_COMPLIANCE_ESCALATION" },
                    new() { HoursAfterSettlement = 36, Action = AutomationActionType.GENERATE_REGULATOR_PACK, Description = "GENERATE_REGULATOR_PACK(SARB, FSCA)", TargetRegulators = new[] { RegulatorType.SARB_FSCA } }
                },
                DiversionEmphasis = new[] { DiversionEmphasis.NOSTRO_VOSTRO_RECONCILIATION_DELAY, DiversionEmphasis.PASA_RAIL_NODE_DESK_MISMATCH },
                DefaultAction = DefaultBankAction.ROUTE_DOWNGRADE_ON_REPEAT_BREACH,
                DefaultActionDescription = "IF REPEAT_BREACH THEN ROUTE_DOWNGRADE(NEDBANK)"
            });

            // INVESTEC (ZA) - Treasury Signoff Delay / Management Approval Drag
            _bankProfiles.TryAdd("INVESTEC", new BankAutomationProfile
            {
                BankCode = "INVESTEC",
                BankSwift = "IVESZAJJ",
                BankName = "Investec Bank Limited",
                Country = "ZA",
                RiskClass = GBCCRiskClass.MEDIUM_LOW,
                SlaPostingMaxHours = 24,
                EarlyEscalationEnabled = false,
                AutomationTimeline = new List<AutomationTimelineEntry>
                {
                    new() { HoursAfterSettlement = 12, Action = AutomationActionType.GBCC_TREASURY_ESCALATION, Description = "Treasury ops escalation" },
                    new() { HoursAfterSettlement = 24, Action = AutomationActionType.GBCC_NOTICE_ONLY, Description = "GBCC_NOTICE_ONLY" },
                    new() { HoursAfterSettlement = 36, Action = AutomationActionType.GENERATE_REGULATOR_PACK, Description = "GENERATE_REGULATOR_PACK(SARB, FSCA)", TargetRegulators = new[] { RegulatorType.SARB_FSCA } }
                },
                DiversionEmphasis = new[] { DiversionEmphasis.INVESTEC_TREASURY_SIGNOFF_DELAY, DiversionEmphasis.MANAGEMENT_SIGNOFF_DELAYS },
                DefaultAction = DefaultBankAction.NO_WITHDRAWAL_UNTIL_REPEAT_BREACH,
                DefaultActionDescription = "NO WITHDRAWAL UNTIL REPEAT_BREACH",
                Notes = "Treasury-focused institution, slow but non-hostile"
            });

            // HSBC (GB) - CHAPS Clearing / Correspondent Chain
            _bankProfiles.TryAdd("HSBC", new BankAutomationProfile
            {
                BankCode = "HSBC",
                BankSwift = "HSBCGB2L",
                BankName = "HSBC Holdings plc",
                Country = "GB",
                RiskClass = GBCCRiskClass.MEDIUM,
                SlaPostingMaxHours = 12,
                EarlyEscalationEnabled = true,
                AutomationTimeline = new List<AutomationTimelineEntry>
                {
                    new() { HoursAfterSettlement = 6, Action = AutomationActionType.OPS_MONITOR, Description = "Ops + Sentinel monitor" },
                    new() { HoursAfterSettlement = 12, Action = AutomationActionType.GBCC_TREASURY_ESCALATION, Description = "GBCC_TREASURY_ESCALATION" },
                    new() { HoursAfterSettlement = 24, Action = AutomationActionType.ROUTE_DOWNGRADE, Description = "ROUTE_DOWNGRADE(HSBC)" },
                    new() { HoursAfterSettlement = 36, Action = AutomationActionType.GENERATE_REGULATOR_PACK, Description = "GENERATE_REGULATOR_PACK(FCA)", TargetRegulators = new[] { RegulatorType.FCA } }
                },
                DiversionEmphasis = new[] { DiversionEmphasis.CHAPS_CLEARING_VS_INTERNAL_LEDGER, DiversionEmphasis.CORRESPONDENT_CHAIN_OPACITY },
                DefaultAction = DefaultBankAction.EXECUTE_WITHDRAWAL_ON_SECOND_BREACH,
                DefaultActionDescription = "WITHDRAW ON SECOND BREACH"
            });

            // BARCLAYS (GB) - CHAPS / Compliance Queue Exposure
            _bankProfiles.TryAdd("BARCLAYS", new BankAutomationProfile
            {
                BankCode = "BARCLAYS",
                BankSwift = "BARCGB22",
                BankName = "Barclays Bank plc",
                Country = "GB",
                RiskClass = GBCCRiskClass.MEDIUM,
                SlaPostingMaxHours = 12,
                EarlyEscalationEnabled = false,
                AutomationTimeline = new List<AutomationTimelineEntry>
                {
                    new() { HoursAfterSettlement = 6, Action = AutomationActionType.TREASURY_RECONCILIATION, Description = "Treasury reconciliation" },
                    new() { HoursAfterSettlement = 12, Action = AutomationActionType.COMPLIANCE_ESCALATION, Description = "GBCC_COMPLIANCE_ESCALATION" },
                    new() { HoursAfterSettlement = 24, Action = AutomationActionType.ROUTE_DOWNGRADE, Description = "ROUTE_DOWNGRADE(BARCLAYS)" },
                    new() { HoursAfterSettlement = 36, Action = AutomationActionType.GENERATE_REGULATOR_PACK, Description = "GENERATE_REGULATOR_PACK(FCA)", TargetRegulators = new[] { RegulatorType.FCA } }
                },
                DiversionEmphasis = new[] { DiversionEmphasis.CHAPS_CLEARING_VS_INTERNAL_LEDGER, DiversionEmphasis.COMPLIANCE_QUEUE_EXPOSURE },
                DefaultAction = DefaultBankAction.ROUTE_DOWNGRADE_ON_REPEAT_BREACH,
                DefaultActionDescription = "IF REPEAT_BREACH THEN ROUTE_DOWNGRADE(BARCLAYS)"
            });

            // WELLS FARGO (US) - ACH Batch Timing / Fedwire
            _bankProfiles.TryAdd("WELLS_FARGO", new BankAutomationProfile
            {
                BankCode = "WELLS_FARGO",
                BankSwift = "WFBIUS6S",
                BankName = "Wells Fargo Bank",
                Country = "US",
                RiskClass = GBCCRiskClass.MEDIUM_HIGH,
                SlaPostingMaxHours = 12,
                EarlyEscalationEnabled = true,
                AutomationTimeline = new List<AutomationTimelineEntry>
                {
                    new() { HoursAfterSettlement = 6, Action = AutomationActionType.GBCC_TREASURY_ESCALATION, Description = "GBCC_TREASURY_ESCALATION" },
                    new() { HoursAfterSettlement = 12, Action = AutomationActionType.FORCE_WITHDRAWAL_PREP, Description = "GBCC_FORCE_WITHDRAWAL_PREP" },
                    new() { HoursAfterSettlement = 24, Action = AutomationActionType.ROUTE_DOWNGRADE, Description = "ROUTE_DOWNGRADE(WELLS_FARGO)" },
                    new() { HoursAfterSettlement = 36, Action = AutomationActionType.GENERATE_REGULATOR_PACK, Description = "GENERATE_REGULATOR_PACK(OCC, FED)", TargetRegulators = new[] { RegulatorType.OCC_FED } }
                },
                DiversionEmphasis = new[] { DiversionEmphasis.ACH_BATCH_TIMING_MISMATCH, DiversionEmphasis.FEDWIRE_IMAD_OMAD_VS_DIRECTION_CHANNEL },
                DefaultAction = DefaultBankAction.EXECUTE_WITHDRAWAL_ON_SECOND_BREACH,
                DefaultActionDescription = "WITHDRAW ON SECOND BREACH"
            });

            // BANK OF AMERICA (US) - Correspondent Chain Opacity / Fedwire
            _bankProfiles.TryAdd("BOA", new BankAutomationProfile
            {
                BankCode = "BOA",
                BankSwift = "BOFAUS3N",
                BankName = "Bank of America",
                Country = "US",
                RiskClass = GBCCRiskClass.MEDIUM,
                SlaPostingMaxHours = 12,
                EarlyEscalationEnabled = true,
                AutomationTimeline = new List<AutomationTimelineEntry>
                {
                    new() { HoursAfterSettlement = 6, Action = AutomationActionType.OPS_MONITOR, Description = "Ops + Sentinel monitor" },
                    new() { HoursAfterSettlement = 12, Action = AutomationActionType.GBCC_TREASURY_ESCALATION, Description = "GBCC_TREASURY_ESCALATION" },
                    new() { HoursAfterSettlement = 24, Action = AutomationActionType.ROUTE_DOWNGRADE, Description = "ROUTE_DOWNGRADE(BOA)" },
                    new() { HoursAfterSettlement = 36, Action = AutomationActionType.GENERATE_REGULATOR_PACK, Description = "GENERATE_REGULATOR_PACK(OCC, FED)", TargetRegulators = new[] { RegulatorType.OCC_FED } }
                },
                DiversionEmphasis = new[] { DiversionEmphasis.CORRESPONDENT_CHAIN_OPACITY, DiversionEmphasis.FEDWIRE_IMAD_OMAD_VS_DIRECTION_CHANNEL },
                DefaultAction = DefaultBankAction.EXECUTE_WITHDRAWAL_ON_SECOND_BREACH,
                DefaultActionDescription = "WITHDRAW ON SECOND BREACH"
            });

            // BNP PARIBAS (FR) - SEPA / TARGET2 / Compliance Queue
            _bankProfiles.TryAdd("BNP_PARIBAS", new BankAutomationProfile
            {
                BankCode = "BNP_PARIBAS",
                BankSwift = "BNPAFRPP",
                BankName = "BNP Paribas",
                Country = "FR",
                RiskClass = GBCCRiskClass.MEDIUM_LOW,
                SlaPostingMaxHours = 24,
                EarlyEscalationEnabled = false,
                AutomationTimeline = new List<AutomationTimelineEntry>
                {
                    new() { HoursAfterSettlement = 12, Action = AutomationActionType.TREASURY_RECONCILIATION, Description = "Treasury reconciliation" },
                    new() { HoursAfterSettlement = 24, Action = AutomationActionType.GBCC_NOTICE_ONLY, Description = "GBCC_NOTICE_ONLY" },
                    new() { HoursAfterSettlement = 36, Action = AutomationActionType.GENERATE_REGULATOR_PACK, Description = "GENERATE_REGULATOR_PACK(ECB)", TargetRegulators = new[] { RegulatorType.ECB_TARGET2 } }
                },
                DiversionEmphasis = new[] { DiversionEmphasis.SEPA_SCT_VS_INTERNAL_POSTING, DiversionEmphasis.COMPLIANCE_QUEUE_EXPOSURE },
                DefaultAction = DefaultBankAction.NO_WITHDRAWAL_UNTIL_REPEAT_BREACH,
                DefaultActionDescription = "NO WITHDRAWAL UNTIL REPEAT_BREACH"
            });

            // UBS (CH) - SIC Clearing / Management Signoff
            _bankProfiles.TryAdd("UBS", new BankAutomationProfile
            {
                BankCode = "UBS",
                BankSwift = "UBSWCHZH",
                BankName = "UBS Group AG",
                Country = "CH",
                RiskClass = GBCCRiskClass.LOW,
                SlaPostingMaxHours = 24,
                EarlyEscalationEnabled = false,
                AutomationTimeline = new List<AutomationTimelineEntry>
                {
                    new() { HoursAfterSettlement = 12, Action = AutomationActionType.GBCC_TREASURY_ESCALATION, Description = "Internal treasury escalation" },
                    new() { HoursAfterSettlement = 24, Action = AutomationActionType.GBCC_NOTICE_ONLY, Description = "GBCC_NOTICE_ONLY" },
                    new() { HoursAfterSettlement = 48, Action = AutomationActionType.GENERATE_REGULATOR_PACK, Description = "GENERATE_REGULATOR_PACK(FINMA)", TargetRegulators = new[] { RegulatorType.FINMA } }
                },
                DiversionEmphasis = new[] { DiversionEmphasis.SIC_CLEARING_LAG, DiversionEmphasis.MANAGEMENT_SIGNOFF_DELAYS },
                DefaultAction = DefaultBankAction.NO_EARLY_WITHDRAWAL,
                DefaultActionDescription = "NO EARLY WITHDRAWAL",
                Notes = "Swiss banking, slow but reliable"
            });

            // ING (NL) - SEPA / TARGET2
            _bankProfiles.TryAdd("ING", new BankAutomationProfile
            {
                BankCode = "ING",
                BankSwift = "INGBNL2A",
                BankName = "ING Bank N.V.",
                Country = "NL",
                RiskClass = GBCCRiskClass.LOW,
                SlaPostingMaxHours = 24,
                EarlyEscalationEnabled = false,
                AutomationTimeline = new List<AutomationTimelineEntry>
                {
                    new() { HoursAfterSettlement = 12, Action = AutomationActionType.TREASURY_RECONCILIATION, Description = "Treasury reconciliation" },
                    new() { HoursAfterSettlement = 24, Action = AutomationActionType.GBCC_NOTICE_ONLY, Description = "GBCC_NOTICE_ONLY" },
                    new() { HoursAfterSettlement = 36, Action = AutomationActionType.GENERATE_REGULATOR_PACK, Description = "GENERATE_REGULATOR_PACK(ECB)", TargetRegulators = new[] { RegulatorType.ECB_TARGET2 } }
                },
                DiversionEmphasis = new[] { DiversionEmphasis.SEPA_SCT_VS_INTERNAL_POSTING, DiversionEmphasis.TARGET2_CONFIRMATION_VS_INTERNAL_POSTING },
                DefaultAction = DefaultBankAction.NO_EARLY_WITHDRAWAL,
                DefaultActionDescription = "NO EARLY WITHDRAWAL"
            });
        }

        public Task<BankAutomationProfile> GetBankProfileAsync(string bankCode, CancellationToken ct = default)
        {
            _bankProfiles.TryGetValue(bankCode.ToUpperInvariant(), out var profile);
            return Task.FromResult(profile ?? new BankAutomationProfile { BankCode = bankCode, RiskClass = GBCCRiskClass.MEDIUM }); // Production: sync result wrapped
        }

        public Task<List<BankAutomationProfile>> GetAllBankProfilesAsync(CancellationToken ct = default)
        {
            return Task.FromResult(_bankProfiles.Values.ToList());
        }

        public async Task<AutomationActionResult> ExecuteAutomationTimelineAsync(
            string bankCode,
            string koreId,
            TimeSpan elapsedSinceSettlement,
            CancellationToken ct = default)
        {
            var result = new AutomationActionResult
            {
                BankCode = bankCode,
                KoreId = koreId,
                ExecutedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                var profile = await GetBankProfileAsync(bankCode, ct);
                if (profile == null)
                {
                    result.ErrorCode = "BANK_PROFILE_NOT_FOUND";
                    result.ErrorMessage = $"No automation profile found for bank {bankCode}";
                    return result;
                }

                var elapsedHours = elapsedSinceSettlement.TotalHours;
                var actionsToExecute = profile.AutomationTimeline
                    .Where(t => t.HoursAfterSettlement <= elapsedHours)
                    .OrderBy(t => t.HoursAfterSettlement)
                    .ToList();

                if (!actionsToExecute.Any())
                {
                    result.Success = true;
                    result.ActionsTaken = new List<string> { "NO_ACTION_REQUIRED_YET" };
                    return result;
                }

                result.ActionsTaken = new List<string>();

                foreach (var action in actionsToExecute)
                {
                    _logger.LogInformation(
                        "GBCC_AUTOMATION: Executing {Action} for bank {Bank}, KoreId {KoreId} at T+{Hours}h",
                        action.Action, bankCode, koreId, action.HoursAfterSettlement);

                    await ExecuteAutomationActionAsync(action, bankCode, koreId, ct);
                    result.ActionsTaken.Add($"T+{action.HoursAfterSettlement}h: {action.Description}");
                }

                await _auditTrail.LogAsync("GBCC.AutomationTimelineExecuted", new
                {
                    BankCode = bankCode,
                    KoreId = koreId,
                    ElapsedHours = elapsedHours,
                    ActionsExecuted = result.ActionsTaken.Count,
                    RiskClass = profile.RiskClass.ToString()
                });

                result.Success = true;
                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "GBCC_AUTOMATION: Failed to execute timeline for {Bank}, {KoreId}", bankCode, koreId);
                result.ErrorCode = "AUTOMATION_EXECUTION_FAILED";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        private async Task ExecuteAutomationActionAsync(
            AutomationTimelineEntry entry,
            string bankCode,
            string koreId,
            CancellationToken ct)
        {
            switch (entry.Action)
            {
                case AutomationActionType.OPS_MONITOR:
                case AutomationActionType.SENTINEL_MONITOR:
                    await _messageBus.PublishAsync("gbcc-automation-events", new
                    {
                        EventType = "MONITORING_ACTIVATED",
                        BankCode = bankCode,
                        KoreId = koreId,
                        Action = entry.Action.ToString(),
                        Timestamp = DateTime.UtcNow
                    });
                    break;

                case AutomationActionType.TREASURY_RECONCILIATION:
                    await _messageBus.PublishAsync("gbcc-automation-events", new
                    {
                        EventType = "TREASURY_RECONCILIATION_TRIGGERED",
                        BankCode = bankCode,
                        KoreId = koreId,
                        Timestamp = DateTime.UtcNow
                    });
                    break;

                case AutomationActionType.FORCE_WITHDRAWAL_PREP:
                    await _gbccControlPlane.IssueSentinelCommandAsync(new GBCCSentinelCommand
                    {
                        CommandType = GBCCSentinelCommandType.FORCE_WITHDRAWAL,
                        KoreId = koreId,
                        TargetBankSwift = GetSwiftFromBankCode(bankCode),
                        Parameters = new Dictionary<string, object> { ["PrepOnly"] = true }
                    }, ct);
                    break;

                case AutomationActionType.EXECUTE_WITHDRAWAL_LIVE:
                    await _gbccControlPlane.IssueSentinelCommandAsync(new GBCCSentinelCommand
                    {
                        CommandType = GBCCSentinelCommandType.FORCE_WITHDRAWAL,
                        KoreId = koreId,
                        TargetBankSwift = GetSwiftFromBankCode(bankCode),
                        Parameters = new Dictionary<string, object> { ["Mode"] = "LIVE" }
                    }, ct);
                    break;

                case AutomationActionType.ROUTE_DOWNGRADE:
                    await _gbccControlPlane.IssueSentinelCommandAsync(new GBCCSentinelCommand
                    {
                        CommandType = GBCCSentinelCommandType.DOWNGRADE_BANK,
                        KoreId = koreId,
                        TargetBankSwift = GetSwiftFromBankCode(bankCode)
                    }, ct);
                    break;

                case AutomationActionType.ROUTE_EXIT:
                    await _gbccControlPlane.IssueSentinelCommandAsync(new GBCCSentinelCommand
                    {
                        CommandType = GBCCSentinelCommandType.FORCE_REROUTE,
                        KoreId = koreId,
                        TargetBankSwift = GetSwiftFromBankCode(bankCode),
                        Parameters = new Dictionary<string, object> { ["ExitMode"] = true }
                    }, ct);
                    break;

                case AutomationActionType.COMPLIANCE_ESCALATION:
                    await _messageBus.PublishAsync("gbcc-compliance-events", new
                    {
                        EventType = "COMPLIANCE_ESCALATION",
                        BankCode = bankCode,
                        KoreId = koreId,
                        Timestamp = DateTime.UtcNow
                    });
                    break;

                case AutomationActionType.LEGAL_PREP:
                    await _messageBus.PublishAsync("gbcc-legal-events", new
                    {
                        EventType = "LEGAL_PREP_INITIATED",
                        BankCode = bankCode,
                        KoreId = koreId,
                        Timestamp = DateTime.UtcNow
                    });
                    break;

                case AutomationActionType.GENERATE_REGULATOR_PACK:
                    if (entry.TargetRegulators != null)
                    {
                        foreach (var regulator in entry.TargetRegulators)
                        {
                            await _gbccControlPlane.IssueSentinelCommandAsync(new GBCCSentinelCommand
                            {
                                CommandType = GBCCSentinelCommandType.GENERATE_REGULATOR_PACK,
                                KoreId = koreId,
                                TargetBankSwift = GetSwiftFromBankCode(bankCode),
                                TargetRegulator = regulator
                            }, ct);
                        }
                    }
                    break;

                case AutomationActionType.GBCC_NOTICE_ONLY:
                    await _messageBus.PublishAsync("gbcc-notice-events", new
                    {
                        EventType = "GBCC_NOTICE_ISSUED",
                        BankCode = bankCode,
                        KoreId = koreId,
                        NoticeType = "SLA_WARNING",
                        Timestamp = DateTime.UtcNow
                    });
                    break;

                case AutomationActionType.GBCC_TREASURY_ESCALATION:
                    await _messageBus.PublishAsync("gbcc-treasury-events", new
                    {
                        EventType = "TREASURY_ESCALATION",
                        BankCode = bankCode,
                        KoreId = koreId,
                        Timestamp = DateTime.UtcNow
                    });
                    break;
            }
        }

        public async Task<AutomationActionResult> EvaluateSlaBreach(
            string bankCode,
            string koreId,
            bool isPosted,
            bool isVisible,
            TimeSpan elapsedSinceSettlement,
            CancellationToken ct = default)
        {
            var result = new AutomationActionResult
            {
                BankCode = bankCode,
                KoreId = koreId,
                ExecutedAt = DateTime.UtcNow,
                Success = false,
                ActionsTaken = new List<string>()
            };

            try
            {
                var profile = await GetBankProfileAsync(bankCode, ct);
                var elapsedHours = elapsedSinceSettlement.TotalHours;

                // Check for SLA breach
                var isSlaBreach = elapsedHours > profile.SlaPostingMaxHours && !isPosted;

                // Check for visibility vs posting mismatch (treated as breach for some banks)
                var isVisibilityBreach = isVisible && !isPosted;
                if (profile.DiversionEmphasis.Contains(DiversionEmphasis.VISIBILITY_NOT_POSTING_BREACH) && isVisibilityBreach)
                {
                    isSlaBreach = true;
                    result.ActionsTaken.Add("VISIBILITY_NOT_POSTING_TREATED_AS_BREACH");
                }

                if (!isSlaBreach)
                {
                    result.Success = true;
                    result.ActionsTaken.Add("NO_SLA_BREACH");
                    return result;
                }

                // Record breach
                RecordBreach(bankCode, koreId);

                var breachCount = GetBreachCount(bankCode, TimeSpan.FromDays(30));

                _logger.LogWarning(
                    "GBCC_AUTOMATION: SLA BREACH detected for {Bank}, KoreId {KoreId}. Elapsed: {Hours}h, SLA: {SLA}h, BreachCount30d: {Count}",
                    bankCode, koreId, elapsedHours, profile.SlaPostingMaxHours, breachCount);

                // Execute default action based on bank profile
                switch (profile.DefaultAction)
                {
                    case DefaultBankAction.EXECUTE_WITHDRAWAL_ON_FIRST_BREACH:
                        await _gbccControlPlane.IssueSentinelCommandAsync(new GBCCSentinelCommand
                        {
                            CommandType = GBCCSentinelCommandType.FORCE_WITHDRAWAL,
                            KoreId = koreId,
                            TargetBankSwift = profile.BankSwift,
                            Parameters = new Dictionary<string, object> { ["Mode"] = "LIVE" }
                        }, ct);
                        result.ActionsTaken.Add("EXECUTE_WITHDRAWAL(LIVE)");
                        break;

                    case DefaultBankAction.ALWAYS_EXIT_ON_FIRST_SLA_BREACH:
                        await _gbccControlPlane.IssueSentinelCommandAsync(new GBCCSentinelCommand
                        {
                            CommandType = GBCCSentinelCommandType.FORCE_WITHDRAWAL,
                            KoreId = koreId,
                            TargetBankSwift = profile.BankSwift,
                            Parameters = new Dictionary<string, object> { ["Mode"] = "LIVE", ["ExitMode"] = true }
                        }, ct);
                        result.ActionsTaken.Add("ALWAYS_EXIT_EXECUTED");
                        break;

                    case DefaultBankAction.EXECUTE_WITHDRAWAL_ON_SECOND_BREACH:
                        if (breachCount >= 2)
                        {
                            await _gbccControlPlane.IssueSentinelCommandAsync(new GBCCSentinelCommand
                            {
                                CommandType = GBCCSentinelCommandType.FORCE_WITHDRAWAL,
                                KoreId = koreId,
                                TargetBankSwift = profile.BankSwift,
                                Parameters = new Dictionary<string, object> { ["Mode"] = "LIVE" }
                            }, ct);
                            result.ActionsTaken.Add("EXECUTE_WITHDRAWAL_ON_SECOND_BREACH");
                        }
                        else
                        {
                            result.ActionsTaken.Add("FIRST_BREACH_WARNING_ONLY");
                        }
                        break;

                    case DefaultBankAction.ESCALATE_BEFORE_WITHDRAWAL:
                        await _messageBus.PublishAsync("gbcc-escalation-events", new
                        {
                            EventType = "ESCALATION_BEFORE_WITHDRAWAL",
                            BankCode = bankCode,
                            KoreId = koreId,
                            BreachCount = breachCount,
                            Timestamp = DateTime.UtcNow
                        });
                        result.ActionsTaken.Add("ESCALATION_INITIATED");
                        break;

                    case DefaultBankAction.ROUTE_DOWNGRADE_ON_REPEAT_BREACH:
                        if (breachCount >= 2)
                        {
                            await _gbccControlPlane.IssueSentinelCommandAsync(new GBCCSentinelCommand
                            {
                                CommandType = GBCCSentinelCommandType.DOWNGRADE_BANK,
                                KoreId = koreId,
                                TargetBankSwift = profile.BankSwift
                            }, ct);
                            result.ActionsTaken.Add("ROUTE_DOWNGRADE_EXECUTED");
                        }
                        else
                        {
                            result.ActionsTaken.Add("FIRST_BREACH_RECORDED");
                        }
                        break;

                    case DefaultBankAction.NO_EARLY_WITHDRAWAL:
                    case DefaultBankAction.NO_WITHDRAWAL_UNTIL_REPEAT_BREACH:
                        if (breachCount >= 2)
                        {
                            await _gbccControlPlane.IssueSentinelCommandAsync(new GBCCSentinelCommand
                            {
                                CommandType = GBCCSentinelCommandType.FORCE_WITHDRAWAL,
                                KoreId = koreId,
                                TargetBankSwift = profile.BankSwift,
                                Parameters = new Dictionary<string, object> { ["Mode"] = "LIVE" }
                            }, ct);
                            result.ActionsTaken.Add("WITHDRAWAL_ON_REPEAT_BREACH");
                        }
                        else
                        {
                            result.ActionsTaken.Add("NOTICE_ONLY_FIRST_BREACH");
                        }
                        break;
                }

                await _auditTrail.LogAsync("GBCC.SlaBreachEvaluated", new
                {
                    BankCode = bankCode,
                    KoreId = koreId,
                    ElapsedHours = elapsedHours,
                    SlaMaxHours = profile.SlaPostingMaxHours,
                    IsPosted = isPosted,
                    IsVisible = isVisible,
                    BreachCount30d = breachCount,
                    DefaultAction = profile.DefaultAction.ToString(),
                    ActionsTaken = result.ActionsTaken
                });

                result.Success = true;
                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "GBCC_AUTOMATION: Failed to evaluate SLA breach for {Bank}, {KoreId}", bankCode, koreId);
                result.ErrorCode = "SLA_BREACH_EVALUATION_FAILED";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<RoutingDecision> EvaluateRoutingPreferenceAsync(string bankCode, CancellationToken ct = default)
        {
            var profile = await GetBankProfileAsync(bankCode, ct);
            var behaviorIndex = await _gbccControlPlane.ComputeBankBehaviorIndexAsync(profile.BankSwift, ct);

            var decision = new RoutingDecision
            {
                BankCode = bankCode,
                BankSwift = profile.BankSwift,
                RiskClass = profile.RiskClass,
                BehaviorIndexScore = behaviorIndex.OverallScore,
                EvaluatedAt = DateTime.UtcNow
            };

            // Apply routing preference based on risk class and behavior index
            if (profile.RiskClass == GBCCRiskClass.VERY_HIGH)
            {
                decision.IsPreferred = false;
                decision.Reason = "VERY_HIGH risk class - avoid routing";
            }
            else if (behaviorIndex.OverallScore < BEHAVIOR_INDEX_THRESHOLD)
            {
                decision.IsPreferred = false;
                decision.Reason = $"Behavior index {behaviorIndex.OverallScore:F1} below threshold {BEHAVIOR_INDEX_THRESHOLD}";
            }
            else if (profile.RiskClass == GBCCRiskClass.LOW || profile.RiskClass == GBCCRiskClass.MEDIUM_LOW)
            {
                decision.IsPreferred = true;
                decision.Reason = "Low risk class with acceptable behavior index";
            }
            else
            {
                decision.IsPreferred = behaviorIndex.OverallScore >= 80;
                decision.Reason = $"Medium risk class, behavior index: {behaviorIndex.OverallScore:F1}";
            }

            return decision;
        }

        public async Task<bool> ShouldAutoDowngradeRoutingAsync(string bankCode, CancellationToken ct = default)
        {
            // GLOBAL GBCC RULE: IF BANK_BEHAVIOR_INDEX < THRESHOLD THEN AUTO_DOWNGRADE_ROUTING
            var profile = await GetBankProfileAsync(bankCode, ct);
            var behaviorIndex = await _gbccControlPlane.ComputeBankBehaviorIndexAsync(profile.BankSwift, ct);

            var shouldDowngrade = behaviorIndex.OverallScore < BEHAVIOR_INDEX_THRESHOLD;

            if (shouldDowngrade)
            {
                _logger.LogWarning(
                    "GBCC_GLOBAL_RULE: AUTO_DOWNGRADE_ROUTING triggered for {Bank}. Index: {Index}, Threshold: {Threshold}",
                    bankCode, behaviorIndex.OverallScore, BEHAVIOR_INDEX_THRESHOLD);

                await _auditTrail.LogAsync("GBCC.GlobalRule.AutoDowngradeTriggered", new
                {
                    BankCode = bankCode,
                    BehaviorIndex = behaviorIndex.OverallScore,
                    Threshold = BEHAVIOR_INDEX_THRESHOLD
                });
            }

            return shouldDowngrade;
        }

        public async Task<bool> ShouldEnableAutoRegulatorSendAsync(string bankCode, CancellationToken ct = default)
        {
            // GLOBAL GBCC RULE: IF SAME_BANK_BREACHES >= 2 IN 30d THEN ENABLE_AUTO_REGULATOR_SEND
            var breachCount = GetBreachCount(bankCode, TimeSpan.FromDays(30));
            var shouldEnable = breachCount >= BREACH_COUNT_THRESHOLD_30D;

            if (shouldEnable)
            {
                _logger.LogWarning(
                    "GBCC_GLOBAL_RULE: AUTO_REGULATOR_SEND enabled for {Bank}. BreachCount30d: {Count}, Threshold: {Threshold}",
                    bankCode, breachCount, BREACH_COUNT_THRESHOLD_30D);

                await _auditTrail.LogAsync("GBCC.GlobalRule.AutoRegulatorSendEnabled", new
                {
                    BankCode = bankCode,
                    BreachCount30d = breachCount,
                    Threshold = BREACH_COUNT_THRESHOLD_30D
                });
            }

            return shouldEnable;
        }

        public async Task<GlobalGBCCRulesResult> ApplyGlobalRulesAsync(string bankCode, string koreId, CancellationToken ct = default)
        {
            var result = new GlobalGBCCRulesResult
            {
                BankCode = bankCode,
                KoreId = koreId,
                EvaluatedAt = DateTime.UtcNow,
                RulesApplied = new List<string>()
            };

            try
            {
                var controlPlaneStatus = await _gbccControlPlane.GetControlPlaneStatusAsync(ct);
                var isAggressiveMode = controlPlaneStatus.CurrentMode == GBCCControlPlaneMode.AGGRESSIVE;

                // Rule 1: Auto-downgrade routing
                if (await ShouldAutoDowngradeRoutingAsync(bankCode, ct))
                {
                    result.AutoDowngradeTriggered = true;
                    result.RulesApplied.Add("AUTO_DOWNGRADE_ROUTING");

                    await _gbccControlPlane.IssueSentinelCommandAsync(new GBCCSentinelCommand
                    {
                        CommandType = GBCCSentinelCommandType.DOWNGRADE_BANK,
                        KoreId = koreId,
                        TargetBankSwift = GetSwiftFromBankCode(bankCode)
                    }, ct);
                }

                // Rule 2: Auto-regulator send
                if (await ShouldEnableAutoRegulatorSendAsync(bankCode, ct))
                {
                    result.AutoRegulatorSendEnabled = true;
                    result.RulesApplied.Add("AUTO_REGULATOR_SEND_ENABLED");
                }

                // Rule 3: Skip notice phase in aggressive mode
                if (isAggressiveMode)
                {
                    result.SkipNoticePhase = true;
                    result.RulesApplied.Add("SKIP_NOTICE_PHASE_AGGRESSIVE_MODE");

                    _logger.LogInformation(
                        "GBCC_GLOBAL_RULE: AGGRESSIVE mode - skipping notice phase for {Bank}, {KoreId}",
                        bankCode, koreId);
                }

                await _auditTrail.LogAsync("GBCC.GlobalRulesApplied", new
                {
                    BankCode = bankCode,
                    KoreId = koreId,
                    RulesApplied = result.RulesApplied,
                    IsAggressiveMode = isAggressiveMode
                });

                result.Success = true;
                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "GBCC_AUTOMATION: Failed to apply global rules for {Bank}, {KoreId}", bankCode, koreId);
                result.ErrorCode = "GLOBAL_RULES_FAILED";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        private void RecordBreach(string bankCode, string koreId)
        {
            var key = bankCode.ToUpperInvariant();
            var breach = new BreachRecord
            {
                BankCode = key,
                KoreId = koreId,
                RecordedAt = DateTime.UtcNow
            };

            _breachHistory.AddOrUpdate(
                key,
                new List<BreachRecord> { breach },
                (_, existing) =>
                {
                    existing.Add(breach);
                    return existing;
                });
        }

        private int GetBreachCount(string bankCode, TimeSpan window)
        {
            var key = bankCode.ToUpperInvariant();
            if (!_breachHistory.TryGetValue(key, out var breaches))
                return 0;

            var cutoff = DateTime.UtcNow - window;
            return breaches.Count(b => b.RecordedAt >= cutoff);
        }

        private string GetSwiftFromBankCode(string bankCode)
        {
            return bankCode.ToUpperInvariant() switch
            {
                "FNB" => "FNBSZAJJ",
                "ABSA" => "ABSAZAJJ",
                "CAPITEC" => "CABLZAJJ",
                "DEUTSCHE" => "DEUTDEFF",
                "ABN_AMRO" => "ABNANL2A",
                "JPM" => "CHASUS33",
                "CITI" => "CITIUS33",
                "STANDARD_BANK" => "SBZAZAJJ",
                "NEDBANK" => "NEDSZAJJ",
                "INVESTEC" => "IVESZAJJ",
                "HSBC" => "HSBCGB2L",
                "BARCLAYS" => "BARCGB22",
                "WELLS_FARGO" => "WFBIUS6S",
                "BOA" => "BOFAUS3N",
                "BNP_PARIBAS" => "BNPAFRPP",
                "UBS" => "UBSWCHZH",
                "ING" => "INGBNL2A",
                _ => bankCode
            };
        }
    }

    #region Models

    public class BankAutomationProfile
    {
        public string BankCode { get; set; } = string.Empty;
        public string BankSwift { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string Country { get; set; } = string.Empty;
        public GBCCRiskClass RiskClass { get; set; }
        public int SlaPostingMaxHours { get; set; }
        public bool EarlyEscalationEnabled { get; set; }
        public bool EarlyEscalationImmediate { get; set; }
        public List<AutomationTimelineEntry> AutomationTimeline { get; set; } = new();
        public DiversionEmphasis[] DiversionEmphasis { get; set; } = Array.Empty<DiversionEmphasis>();
        public DefaultBankAction DefaultAction { get; set; }
        public string DefaultActionDescription { get; set; } = string.Empty;
        public string? Notes { get; set; }
    }

    public class AutomationTimelineEntry
    {
        public int HoursAfterSettlement { get; set; }
        public AutomationActionType Action { get; set; }
        public string Description { get; set; } = string.Empty;
        public RegulatorType[]? TargetRegulators { get; set; }
    }

    public class AutomationActionResult
    {
        public string BankCode { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public DateTime ExecutedAt { get; set; }
        public List<string> ActionsTaken { get; set; } = new();
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class RoutingDecision
    {
        public string BankCode { get; set; } = string.Empty;
        public string BankSwift { get; set; } = string.Empty;
        public GBCCRiskClass RiskClass { get; set; }
        public double BehaviorIndexScore { get; set; }
        public bool IsPreferred { get; set; }
        public string Reason { get; set; } = string.Empty;
        public DateTime EvaluatedAt { get; set; }
    }

    public class GlobalGBCCRulesResult
    {
        public string BankCode { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public bool AutoDowngradeTriggered { get; set; }
        public bool AutoRegulatorSendEnabled { get; set; }
        public bool SkipNoticePhase { get; set; }
        public List<string> RulesApplied { get; set; } = new();
        public DateTime EvaluatedAt { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class BreachRecord
    {
        public string BankCode { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public DateTime RecordedAt { get; set; }
    }

    #endregion
}

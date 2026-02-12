using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.Messaging;
using Common.Fabric.Security;
using System.Security.Cryptography;

namespace Common.Fabric.SettlementTruth.PostingTruthTrident
{
    /// <summary>
    /// GLOBAL BANK OVERLAY SERVICE
    /// Version: 10.0.0
    /// 
    /// Applies automatically to:
    /// - All banks
    /// - All core systems
    /// - All jurisdictions
    /// 
    /// Includes:
    /// - Core-bank mapping (Hogan, T24, SAP, Flexcube, Finacle, etc.)
    /// - Desk normalization (Treasury Ops != excuse)
    /// - Language adapter (retail / treasury / correspondent / fintech)
    /// - Regulator routing matrix (ZA / EU / UK / US / fallback)
    /// - Narrative suppression ("batch", "server", "still checking" = ignored)
    /// </summary>
    public interface IGlobalBankOverlayService
    {
        /// <summary>
        /// Apply global bank overlay to a transaction.
        /// </summary>
        Task<GlobalBankOverlayResult> ApplyOverlayAsync(
            GlobalBankOverlayRequest request,
            CancellationToken ct = default);

        /// <summary>
        /// Get bank-specific micro-overlay configuration.
        /// </summary>
        BankMicroOverlay GetBankMicroOverlay(string bankSwift);

        /// <summary>
        /// Normalize desk terminology (Treasury Ops != excuse).
        /// </summary>
        DeskNormalizationResult NormalizeDesk(string deskName, string bankSwift);

        /// <summary>
        /// Get language adapter for communication style.
        /// </summary>
        LanguageAdapter GetLanguageAdapter(string bankSwift, CommunicationContext context);

        /// <summary>
        /// Check if bank response contains suppressed narrative.
        /// </summary>
        NarrativeSuppressionResult CheckNarrativeSuppression(string bankResponse);

        /// <summary>
        /// Generate one-page Treasury Posting Instruction for bank.
        /// </summary>
        Task<OnePageTreasuryInstruction> GenerateOnePageInstructionAsync(
            string koreId,
            string bankSwift,
            CancellationToken ct = default);

        /// <summary>
        /// Generate banker translation sheet (plain English, zero fluff).
        /// </summary>
        BankerTranslationSheet GenerateBankerTranslationSheet(string bankSwift);

        /// <summary>
        /// Get Sentinel deployable policy config for bank.
        /// </summary>
        SentinelPolicyConfig GetSentinelPolicyConfig(string bankSwift);
    }

    public class GlobalBankOverlayService : IGlobalBankOverlayService
    {
        private readonly ILogger<GlobalBankOverlayService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IMessageBus _messageBus;
        private readonly ILickSigner _lickSigner;
        private readonly IPostingTruthTridentService _postingTruthTrident;

        // Bank-specific micro-overlays
        private static readonly ConcurrentDictionary<string, BankMicroOverlay> BankMicroOverlays = new(StringComparer.OrdinalIgnoreCase);

        // Desk normalization mappings
        private static readonly Dictionary<string, string> DeskNormalizationMap = new(StringComparer.OrdinalIgnoreCase)
        {
            // Treasury Ops variations - all normalize to "Settlement Desk"
            ["Treasury Operations"] = "Settlement Desk",
            ["Treasury Ops"] = "Settlement Desk",
            ["Treasury"] = "Settlement Desk",
            ["Treas Ops"] = "Settlement Desk",
            ["Treasury Department"] = "Settlement Desk",
            ["Treasury Services"] = "Settlement Desk",
            ["Treasury Management"] = "Settlement Desk",
            
            // Back Office variations - all normalize to "Operations Desk"
            ["Back Office"] = "Operations Desk",
            ["BackOffice"] = "Operations Desk",
            ["Back-Office"] = "Operations Desk",
            ["BO"] = "Operations Desk",
            ["Operations"] = "Operations Desk",
            ["Ops"] = "Operations Desk",
            ["Middle Office"] = "Operations Desk",
            
            // Reconciliation variations - all normalize to "Posting Confirmation"
            ["Reconciliation"] = "Posting Confirmation",
            ["Recon"] = "Posting Confirmation",
            ["Reconciliation Team"] = "Posting Confirmation",
            ["Recon Team"] = "Posting Confirmation",
            ["Nostro Recon"] = "Posting Confirmation",
            ["Vostro Recon"] = "Posting Confirmation",
            
            // Manual Review variations - all normalize to "Compliance Check"
            ["Manual Review"] = "Compliance Check (Time-Bound)",
            ["Manual Processing"] = "Compliance Check (Time-Bound)",
            ["Manual Intervention"] = "Compliance Check (Time-Bound)",
            ["Pending Review"] = "Compliance Check (Time-Bound)",
            ["Under Review"] = "Compliance Check (Time-Bound)",
            
            // Payments variations
            ["Payments"] = "Settlement Execution",
            ["Payment Operations"] = "Settlement Execution",
            ["Payment Processing"] = "Settlement Execution",
            ["SWIFT Operations"] = "Settlement Execution",
            ["Wire Transfer"] = "Settlement Execution",
            
            // Compliance variations
            ["Compliance"] = "Regulatory Compliance",
            ["AML"] = "Regulatory Compliance",
            ["KYC"] = "Regulatory Compliance",
            ["Financial Crime"] = "Regulatory Compliance",
            ["Sanctions"] = "Regulatory Compliance"
        };

        // Suppressed narratives - these excuses are IGNORED
        private static readonly HashSet<string> SuppressedNarrativePatterns = new(StringComparer.OrdinalIgnoreCase)
        {
            "batch",
            "batch processing",
            "batch job",
            "end of day batch",
            "eod batch",
            "overnight batch",
            "server",
            "server issue",
            "server maintenance",
            "server down",
            "system maintenance",
            "still checking",
            "checking",
            "under review",
            "pending review",
            "system delay",
            "technical delay",
            "processing",
            "in progress",
            "awaiting confirmation",
            "manual review",
            "queue",
            "queued",
            "backlog",
            "high volume",
            "end of day",
            "eod processing",
            "reconciliation pending",
            "ops review",
            "treasury review",
            "back office review",
            "will update",
            "will revert",
            "checking internally",
            "escalating internally",
            "investigating",
            "looking into it",
            "working on it",
            "in the system",
            "system shows",
            "our records show",
            "according to our system"
        };

        public GlobalBankOverlayService(
            ILogger<GlobalBankOverlayService> logger,
            IAuditTrail auditTrail,
            IMessageBus messageBus,
            ILickSigner lickSigner,
            IPostingTruthTridentService postingTruthTrident)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _messageBus = messageBus;
            _lickSigner = lickSigner;
            _postingTruthTrident = postingTruthTrident;

            InitializeBankMicroOverlays();
        }

        private void InitializeBankMicroOverlays()
        {
            // South Africa
            AddMicroOverlay("FIRNZAJJ", "FNB", CoreBankingSystem.Hogan, "ZA", "FNB-Hogan", 6, RiskClassification.HIGH);
            AddMicroOverlay("ABORZA", "ABSA", CoreBankingSystem.SAP, "ZA", "ABSA-SAP", 24, RiskClassification.MEDIUM);
            AddMicroOverlay("CABORZA", "Capitec", CoreBankingSystem.Finacle, "ZA", "CAPITEC-Finacle", 2, RiskClassification.VERY_HIGH);
            AddMicroOverlay("SBZAZAJJ", "Standard Bank", CoreBankingSystem.Finacle, "ZA", "STD-Finacle", 12, RiskClassification.MEDIUM);
            AddMicroOverlay("NEDSZAJJ", "Nedbank", CoreBankingSystem.T24, "ZA", "NED-T24", 12, RiskClassification.MEDIUM);
            AddMicroOverlay("IVESZAJJ", "Investec", CoreBankingSystem.T24, "ZA", "INV-T24", 6, RiskClassification.MEDIUM_LOW);

            // Germany / EU
            AddMicroOverlay("DEUTDEFF", "Deutsche Bank", CoreBankingSystem.T24, "EU", "Deutsche-T24", 24, RiskClassification.MEDIUM_LOW);
            AddMicroOverlay("COBADEFF", "Commerzbank", CoreBankingSystem.SAP, "EU", "COMMERZ-SAP", 24, RiskClassification.MEDIUM);

            // Netherlands / EU
            AddMicroOverlay("ABNANL2A", "ABN AMRO", CoreBankingSystem.Flexcube, "EU", "ABN-Flexcube", 36, RiskClassification.LOW);
            AddMicroOverlay("INGBNL2A", "ING Bank", CoreBankingSystem.T24, "EU", "ING-T24", 24, RiskClassification.MEDIUM);

            // UK
            AddMicroOverlay("BARCGB2L", "Barclays UK", CoreBankingSystem.Finacle, "UK", "BARC-Finacle", 24, RiskClassification.MEDIUM);
            AddMicroOverlay("HSBCGB2L", "HSBC UK", CoreBankingSystem.T24, "UK", "HSBC-T24", 24, RiskClassification.MEDIUM);
            AddMicroOverlay("LOYDGB2L", "Lloyds Bank", CoreBankingSystem.SAP, "UK", "LLOYDS-SAP", 24, RiskClassification.MEDIUM);
            AddMicroOverlay("NWBKGB2L", "NatWest", CoreBankingSystem.Hogan, "UK", "NATWEST-Hogan", 24, RiskClassification.MEDIUM);

            // US
            AddMicroOverlay("CHASUS33", "JPMorgan Chase", CoreBankingSystem.Hogan, "US", "JPM-Hogan", 6, RiskClassification.MEDIUM);
            AddMicroOverlay("CITIUS33", "Citibank", CoreBankingSystem.Flexcube, "US", "CITI-Flexcube", 24, RiskClassification.HIGH);
            AddMicroOverlay("BOFAUS3N", "Bank of America", CoreBankingSystem.Hogan, "US", "BOFA-Hogan", 12, RiskClassification.MEDIUM);
            AddMicroOverlay("WFBIUS6S", "Wells Fargo", CoreBankingSystem.Hogan, "US", "WF-Hogan", 12, RiskClassification.MEDIUM);

            // Hong Kong
            AddMicroOverlay("HSBCHKHH", "HSBC Hong Kong", CoreBankingSystem.T24, "HK", "HSBC-HK-T24", 12, RiskClassification.MEDIUM);
            AddMicroOverlay("SCBLHKHH", "Standard Chartered HK", CoreBankingSystem.Finacle, "HK", "SCB-HK-Finacle", 12, RiskClassification.MEDIUM);

            // China
            AddMicroOverlay("BKCHCNBJ", "Bank of China", CoreBankingSystem.Finacle, "CN", "BOC-Finacle", 24, RiskClassification.MEDIUM);
            AddMicroOverlay("ICBKCNBJ", "ICBC", CoreBankingSystem.Finacle, "CN", "ICBC-Finacle", 24, RiskClassification.MEDIUM);

            // Italy / EU
            AddMicroOverlay("UNCRITM1", "UniCredit", CoreBankingSystem.T24, "EU", "UNICREDIT-T24", 24, RiskClassification.MEDIUM);
        }

        private void AddMicroOverlay(string bankSwift, string bankName, CoreBankingSystem coreSystem, 
            string jurisdiction, string overlayId, int slaHours, RiskClassification risk)
        {
            BankMicroOverlays[bankSwift] = new BankMicroOverlay
            {
                OverlayId = overlayId,
                BankSwift = bankSwift,
                BankName = bankName,
                CoreSystem = coreSystem,
                Jurisdiction = jurisdiction,
                SlaHours = slaHours,
                RiskClassification = risk,
                AutomationOverrideEnabled = true,
                NarrativeSuppressionEnabled = true
            };
        }

        public async Task<GlobalBankOverlayResult> ApplyOverlayAsync(
            GlobalBankOverlayRequest request,
            CancellationToken ct = default)
        {
            var result = new GlobalBankOverlayResult
            {
                OverlayId = $"GBO-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".Substring(0, 35),
                KoreId = request.KoreId,
                BankSwift = request.BankSwift,
                AppliedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                _logger.LogInformation(
                    "GLOBAL BANK OVERLAY: Applying overlay for KoreId {KoreId}, Bank {Bank}",
                    request.KoreId, request.BankSwift);

                // Get bank micro-overlay
                var microOverlay = GetBankMicroOverlay(request.BankSwift);
                result.MicroOverlay = microOverlay;

                // Apply desk normalization if desk name provided
                if (!string.IsNullOrEmpty(request.DeskName))
                {
                    result.DeskNormalization = NormalizeDesk(request.DeskName, request.BankSwift);
                }

                // Get language adapter
                result.LanguageAdapter = GetLanguageAdapter(request.BankSwift, request.CommunicationContext);

                // Check narrative suppression if bank response provided
                if (!string.IsNullOrEmpty(request.BankResponse))
                {
                    result.NarrativeSuppression = CheckNarrativeSuppression(request.BankResponse);
                    
                    if (result.NarrativeSuppression.IsSuppressed)
                    {
                        _logger.LogWarning(
                            "GLOBAL BANK OVERLAY: Narrative SUPPRESSED for KoreId {KoreId} - '{Pattern}' detected",
                            request.KoreId, result.NarrativeSuppression.MatchedPattern);
                    }
                }

                // Get Sentinel policy config
                result.SentinelPolicyConfig = GetSentinelPolicyConfig(request.BankSwift);

                // Sign with LICK
                var signaturePayload = JsonSerializer.Serialize(new
                {
                    result.OverlayId,
                    result.KoreId,
                    result.BankSwift,
                    MicroOverlayId = result.MicroOverlay?.OverlayId,
                    result.AppliedAt
                });
                var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                result.LickSignature = _lickSigner.Sign(signaturePayload, ts);

                result.Success = true;

                await _auditTrail.LogAsync("GlobalBankOverlay.Applied", new
                {
                    result.OverlayId,
                    result.KoreId,
                    result.BankSwift,
                    MicroOverlayId = result.MicroOverlay?.OverlayId,
                    NarrativeSuppressed = result.NarrativeSuppression?.IsSuppressed ?? false,
                    result.AppliedAt
                });

                _logger.LogInformation(
                    "GLOBAL BANK OVERLAY: Applied successfully for KoreId {KoreId}. Overlay: {Overlay}",
                    request.KoreId, result.MicroOverlay?.OverlayId ?? "DEFAULT");

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "GLOBAL BANK OVERLAY: Failed to apply overlay for KoreId {KoreId}",
                    request.KoreId);

                result.ErrorCode = "OVERLAY_FAILED";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public BankMicroOverlay GetBankMicroOverlay(string bankSwift)
        {
            if (string.IsNullOrEmpty(bankSwift))
            {
                return GetDefaultMicroOverlay();
            }

            if (BankMicroOverlays.TryGetValue(bankSwift, out var overlay))
            {
                return overlay;
            }

            // Try prefix match
            var prefix = bankSwift.Length >= 8 ? bankSwift.Substring(0, 8) : bankSwift;
            if (BankMicroOverlays.TryGetValue(prefix, out overlay))
            {
                return overlay;
            }

            return GetDefaultMicroOverlay(bankSwift);
        }

        private BankMicroOverlay GetDefaultMicroOverlay(string? bankSwift = null)
        {
            return new BankMicroOverlay
            {
                OverlayId = "DEFAULT",
                BankSwift = bankSwift ?? "UNKNOWN",
                BankName = "Unknown Bank",
                CoreSystem = CoreBankingSystem.Unknown,
                Jurisdiction = "FALLBACK",
                SlaHours = 24,
                RiskClassification = RiskClassification.MEDIUM,
                AutomationOverrideEnabled = true,
                NarrativeSuppressionEnabled = true
            };
        }

        public DeskNormalizationResult NormalizeDesk(string deskName, string bankSwift)
        {
            var result = new DeskNormalizationResult
            {
                OriginalDeskName = deskName,
                BankSwift = bankSwift,
                NormalizedAt = DateTime.UtcNow
            };

            if (string.IsNullOrEmpty(deskName))
            {
                result.NormalizedDeskName = "Settlement Desk";
                result.WasNormalized = false;
                return result;
            }

            // Check for exact match
            if (DeskNormalizationMap.TryGetValue(deskName, out var normalized))
            {
                result.NormalizedDeskName = normalized;
                result.WasNormalized = true;
                result.NormalizationReason = $"'{deskName}' is NOT a valid excuse for posting delay. Normalized to '{normalized}'.";
                
                _logger.LogInformation(
                    "GLOBAL BANK OVERLAY: Desk normalized - '{Original}' -> '{Normalized}'",
                    deskName, normalized);
                
                return result;
            }

            // Check for partial match
            foreach (var mapping in DeskNormalizationMap)
            {
                if (deskName.Contains(mapping.Key, StringComparison.OrdinalIgnoreCase))
                {
                    result.NormalizedDeskName = mapping.Value;
                    result.WasNormalized = true;
                    result.NormalizationReason = $"'{deskName}' contains '{mapping.Key}' which is NOT a valid excuse. Normalized to '{mapping.Value}'.";
                    return result;
                }
            }

            // No normalization needed
            result.NormalizedDeskName = deskName;
            result.WasNormalized = false;
            return result;
        }

        public LanguageAdapter GetLanguageAdapter(string bankSwift, CommunicationContext context)
        {
            var microOverlay = GetBankMicroOverlay(bankSwift);
            
            var adapter = new LanguageAdapter
            {
                BankSwift = bankSwift,
                Jurisdiction = microOverlay.Jurisdiction,
                Context = context
            };

            // Set language based on jurisdiction
            adapter.PrimaryLanguage = microOverlay.Jurisdiction switch
            {
                "ZA" => "en-ZA",
                "EU" => "en-EU",
                "UK" => "en-GB",
                "US" => "en-US",
                "HK" => "en-HK",
                "CN" => "zh-CN",
                "UAE" => "en-AE",
                _ => "en"
            };

            // Set communication style based on context
            adapter.CommunicationStyle = context switch
            {
                CommunicationContext.Retail => CommunicationStyle.Plain,
                CommunicationContext.Treasury => CommunicationStyle.Technical,
                CommunicationContext.Correspondent => CommunicationStyle.Formal,
                CommunicationContext.Fintech => CommunicationStyle.Direct,
                CommunicationContext.Regulator => CommunicationStyle.Formal,
                _ => CommunicationStyle.Technical
            };

            // Set terminology set
            adapter.TerminologySet = context switch
            {
                CommunicationContext.Retail => "retail_banking",
                CommunicationContext.Treasury => "treasury_operations",
                CommunicationContext.Correspondent => "correspondent_banking",
                CommunicationContext.Fintech => "fintech_api",
                CommunicationContext.Regulator => "regulatory_compliance",
                _ => "standard_banking"
            };

            return adapter;
        }

        public NarrativeSuppressionResult CheckNarrativeSuppression(string bankResponse)
        {
            var result = new NarrativeSuppressionResult
            {
                OriginalResponse = bankResponse,
                CheckedAt = DateTime.UtcNow,
                IsSuppressed = false
            };

            if (string.IsNullOrEmpty(bankResponse))
            {
                return result;
            }

            var lowerResponse = bankResponse.ToLowerInvariant();

            foreach (var pattern in SuppressedNarrativePatterns)
            {
                if (lowerResponse.Contains(pattern.ToLowerInvariant()))
                {
                    result.IsSuppressed = true;
                    result.MatchedPattern = pattern;
                    result.SuppressionReason = $"Response contains suppressed narrative '{pattern}'. This excuse is IGNORED. Posting is MANDATORY.";
                    
                    _logger.LogWarning(
                        "GLOBAL BANK OVERLAY: NARRATIVE SUPPRESSED - Pattern '{Pattern}' detected in response",
                        pattern);
                    
                    return result;
                }
            }

            return result;
        }

        public async Task<OnePageTreasuryInstruction> GenerateOnePageInstructionAsync(
            string koreId,
            string bankSwift,
            CancellationToken ct = default)
        {
            var instruction = new OnePageTreasuryInstruction
            {
                InstructionId = $"OPTI-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".Substring(0, 35),
                KoreId = koreId,
                BankSwift = bankSwift,
                GeneratedAt = DateTime.UtcNow
            };

            try
            {
                var microOverlay = GetBankMicroOverlay(bankSwift);
                instruction.BankName = microOverlay.BankName;
                instruction.CoreSystem = microOverlay.CoreSystem;
                instruction.Jurisdiction = microOverlay.Jurisdiction;
                instruction.SlaHours = microOverlay.SlaHours;

                instruction.InstructionText = GenerateOnePageInstructionText(koreId, microOverlay);
                instruction.Success = true;

                await _auditTrail.LogAsync("GlobalBankOverlay.OnePageInstructionGenerated", new
                {
                    instruction.InstructionId,
                    instruction.KoreId,
                    instruction.BankSwift,
                    instruction.GeneratedAt
                });

                return instruction;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "GLOBAL BANK OVERLAY: Failed to generate one-page instruction for KoreId {KoreId}",
                    koreId);

                instruction.Success = false;
                instruction.ErrorMessage = ex.Message;
                return instruction;
            }
        }

        private string GenerateOnePageInstructionText(string koreId, BankMicroOverlay overlay)
        {
            return $@"
================================================================================
                    ONE-PAGE TREASURY POSTING INSTRUCTION
================================================================================

TO:         {overlay.BankName} Treasury Operations
FROM:       KoreNet Settlement Authority
DATE:       {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss} UTC
REFERENCE:  {koreId}
PRIORITY:   MANDATORY - IMMEDIATE ACTION REQUIRED

--------------------------------------------------------------------------------
                              POSTING REQUIREMENT
--------------------------------------------------------------------------------

This instruction COMPELS immediate posting of settled funds to the beneficiary
account. This is NOT a request. Posting is MANDATORY.

BANK:           {overlay.BankName}
SWIFT:          {overlay.BankSwift}
CORE SYSTEM:    {overlay.CoreSystem}
JURISDICTION:   {overlay.Jurisdiction}
SLA:            {overlay.SlaHours} hours from settlement confirmation

--------------------------------------------------------------------------------
                              COMPLIANCE NOTICE
--------------------------------------------------------------------------------

1. Settlement truth is UNIVERSAL. Bank systems differ - obligations do not.

2. The following responses are NOT ACCEPTED:
   - ""Batch processing"" - NOT a valid excuse
   - ""Server issues"" - NOT a valid excuse
   - ""Still checking"" - NOT a valid excuse
   - ""Treasury review"" - NOT a valid excuse
   - ""Back office"" - NOT a valid excuse

3. SPENDABLE != POSTED constitutes a SEV-1 breach.

4. Silence = Breach. Delay = Escalation. Excuses = Ignored.

--------------------------------------------------------------------------------
                              REQUIRED ACTION
--------------------------------------------------------------------------------

IMMEDIATELY execute posting via {overlay.CoreSystem} core banking system.
Confirm posting reference within {overlay.SlaHours} hours.

Failure to comply will result in automatic regulatory escalation.

--------------------------------------------------------------------------------
                              AUTHORITY
--------------------------------------------------------------------------------

This instruction is issued under KoreNet Posting Truth Trident authority.
Evidence is anchored to immutable audit trail with hash verification.

================================================================================
                    POSTING IS NOT REQUESTED - IT IS COMPELLED
================================================================================
";
        }

        public BankerTranslationSheet GenerateBankerTranslationSheet(string bankSwift)
        {
            var microOverlay = GetBankMicroOverlay(bankSwift);

            return new BankerTranslationSheet
            {
                BankSwift = bankSwift,
                BankName = microOverlay.BankName,
                GeneratedAt = DateTime.UtcNow,
                Translations = new Dictionary<string, string>
                {
                    ["Settlement confirmed"] = "Funds have been received and must be posted immediately",
                    ["Posting required"] = "Credit the beneficiary account NOW",
                    ["SLA breach"] = "You are late. Post immediately or face escalation",
                    ["Narrative suppressed"] = "Your excuse is not accepted. Post the funds",
                    ["SEV-1 breach"] = "Critical violation. Regulatory escalation imminent",
                    ["Treasury Ops"] = "Not an excuse. Post the funds",
                    ["Batch processing"] = "Not an excuse. Post the funds",
                    ["Still checking"] = "Not an excuse. Post the funds",
                    ["Regulator escalation"] = "We will notify your regulator if you don't post",
                    ["Evidence anchored"] = "We have proof. You cannot deny this",
                    ["Posting compelled"] = "This is not a request. You must post",
                    ["Silence = breach"] = "If you don't respond, you are in violation",
                    ["Delay = escalation"] = "Every hour you delay, we escalate further"
                },
                PlainEnglishSummary = $@"
PLAIN ENGLISH FOR {microOverlay.BankName}:

We sent you money. You received it. Now post it to the customer's account.

- Don't tell us about your batch jobs
- Don't tell us about your servers
- Don't tell us you're ""checking""
- Don't tell us Treasury is reviewing

Just post the money.

If you don't post within {microOverlay.SlaHours} hours, we escalate to your regulator.

This is not negotiable.
"
            };
        }

        public SentinelPolicyConfig GetSentinelPolicyConfig(string bankSwift)
        {
            var microOverlay = GetBankMicroOverlay(bankSwift);

            return new SentinelPolicyConfig
            {
                BankSwift = bankSwift,
                BankName = microOverlay.BankName,
                Jurisdiction = microOverlay.Jurisdiction,
                RiskClassification = microOverlay.RiskClassification,
                SlaHours = microOverlay.SlaHours,
                AutomationOverrideEnabled = microOverlay.AutomationOverrideEnabled,
                NarrativeSuppressionEnabled = microOverlay.NarrativeSuppressionEnabled,
                EscalationTiers = new List<EscalationTierConfig>
                {
                    new() { Tier = 0, Name = "OBSERVATION", SlaHours = microOverlay.SlaHours / 4, AutoEscalate = true },
                    new() { Tier = 1, Name = "TECHNICAL_NUDGE", SlaHours = microOverlay.SlaHours / 2, AutoEscalate = true },
                    new() { Tier = 2, Name = "OPS_ESCALATION", SlaHours = microOverlay.SlaHours * 3 / 4, AutoEscalate = true },
                    new() { Tier = 3, Name = "COMPLIANCE_NOTICE", SlaHours = microOverlay.SlaHours, AutoEscalate = true },
                    new() { Tier = 4, Name = "EXECUTIVE_NOTICE", SlaHours = microOverlay.SlaHours * 5 / 4, AutoEscalate = true },
                    new() { Tier = 5, Name = "REGULATORY_READY", SlaHours = microOverlay.SlaHours * 3 / 2, AutoEscalate = false, RequiresHumanGate = true }
                },
                PolicyRules = new List<string>
                {
                    "SPENDABLE_NOT_POSTED_IS_SEV1",
                    "SILENCE_IS_BREACH",
                    "DELAY_IS_ESCALATION",
                    "EXCUSES_ARE_IGNORED",
                    "NARRATIVE_SUPPRESSION_ENABLED",
                    "EVIDENCE_ANCHORING_REQUIRED",
                    "IMMUTABLE_AUDIT_TRAIL"
                }
            };
        }
    }

    #region Models

    public class GlobalBankOverlayRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public string BankSwift { get; set; } = string.Empty;
        public string? DeskName { get; set; }
        public string? BankResponse { get; set; }
        public CommunicationContext CommunicationContext { get; set; } = CommunicationContext.Treasury;
    }

    public class GlobalBankOverlayResult
    {
        public string OverlayId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string BankSwift { get; set; } = string.Empty;
        public DateTime AppliedAt { get; set; }
        public bool Success { get; set; }
        public BankMicroOverlay? MicroOverlay { get; set; }
        public DeskNormalizationResult? DeskNormalization { get; set; }
        public LanguageAdapter? LanguageAdapter { get; set; }
        public NarrativeSuppressionResult? NarrativeSuppression { get; set; }
        public SentinelPolicyConfig? SentinelPolicyConfig { get; set; }
        public string? LickSignature { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class BankMicroOverlay
    {
        public string OverlayId { get; set; } = string.Empty;
        public string BankSwift { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public CoreBankingSystem CoreSystem { get; set; }
        public string Jurisdiction { get; set; } = string.Empty;
        public int SlaHours { get; set; }
        public RiskClassification RiskClassification { get; set; }
        public bool AutomationOverrideEnabled { get; set; }
        public bool NarrativeSuppressionEnabled { get; set; }
    }

    public class DeskNormalizationResult
    {
        public string OriginalDeskName { get; set; } = string.Empty;
        public string NormalizedDeskName { get; set; } = string.Empty;
        public string BankSwift { get; set; } = string.Empty;
        public bool WasNormalized { get; set; }
        public string? NormalizationReason { get; set; }
        public DateTime NormalizedAt { get; set; }
    }

    public class LanguageAdapter
    {
        public string BankSwift { get; set; } = string.Empty;
        public string Jurisdiction { get; set; } = string.Empty;
        public CommunicationContext Context { get; set; }
        public string PrimaryLanguage { get; set; } = "en";
        public CommunicationStyle CommunicationStyle { get; set; }
        public string TerminologySet { get; set; } = string.Empty;
    }

    public class NarrativeSuppressionResult
    {
        public string OriginalResponse { get; set; } = string.Empty;
        public bool IsSuppressed { get; set; }
        public string? MatchedPattern { get; set; }
        public string? SuppressionReason { get; set; }
        public DateTime CheckedAt { get; set; }
    }

    public class OnePageTreasuryInstruction
    {
        public string InstructionId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string BankSwift { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public CoreBankingSystem CoreSystem { get; set; }
        public string Jurisdiction { get; set; } = string.Empty;
        public int SlaHours { get; set; }
        public string InstructionText { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class BankerTranslationSheet
    {
        public string BankSwift { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public Dictionary<string, string> Translations { get; set; } = new();
        public string PlainEnglishSummary { get; set; } = string.Empty;
    }

    public class SentinelPolicyConfig
    {
        public string BankSwift { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string Jurisdiction { get; set; } = string.Empty;
        public RiskClassification RiskClassification { get; set; }
        public int SlaHours { get; set; }
        public bool AutomationOverrideEnabled { get; set; }
        public bool NarrativeSuppressionEnabled { get; set; }
        public List<EscalationTierConfig> EscalationTiers { get; set; } = new();
        public List<string> PolicyRules { get; set; } = new();
    }

    public class EscalationTierConfig
    {
        public int Tier { get; set; }
        public string Name { get; set; } = string.Empty;
        public int SlaHours { get; set; }
        public bool AutoEscalate { get; set; }
        public bool RequiresHumanGate { get; set; }
    }

    public enum RiskClassification
    {
        LOW,
        MEDIUM_LOW,
        MEDIUM,
        HIGH,
        VERY_HIGH,
        CRITICAL
    }

    public enum CommunicationContext
    {
        Retail,
        Treasury,
        Correspondent,
        Fintech,
        Regulator
    }

    public enum CommunicationStyle
    {
        Plain,
        Technical,
        Formal,
        Direct
    }

    #endregion
}

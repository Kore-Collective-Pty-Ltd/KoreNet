using Common.Fabric.Payments;

using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.DependencyInjection.Extensions;
using Microsoft.Extensions.Configuration;
using Common.Fabric.Security;
using Common.Fabric.Logging;
using Common.Fabric.Messaging;
using Common.Fabric.Audit;
using Common.Fabric.Services;
using Common.Fabric.Compliance;
using StackExchange.Redis;
using Common.Fabric.ULL;
using Common.Fabric.Banking;
using Common.Fabric.Validators;
using Common.Fabric.CBDC;
using Common.Fabric.IoT;
using Common.Fabric.ZkProof;
using Common.Fabric.DLT;
using Common.Fabric.KoreChain;
using Common.Fabric.GAPA;
using Common.Fabric.Services.Sentinel;
using Common.Fabric.GBCC;
using Common.Fabric.Services.LedgerAssertion;
using Common.Fabric.SettlementTruth;
using Common.Fabric.SettlementTruth.PostingTruthTrident;
using ConfigManager = Common.Fabric.Configuration;

// Survivable Financial Operating System - 11 Phase Architecture
using Common.Fabric.SurvivabilityCore.Interfaces;
using Common.Fabric.SurvivabilityCore.Services;
using Common.Fabric.FinancialTruthEnforcement.Interfaces;
using Common.Fabric.FinancialTruthEnforcement.Services;
using Common.Fabric.BalanceSheetIntelligence.Interfaces;
using Common.Fabric.BalanceSheetIntelligence.Services;
using Common.Fabric.CapitalLiquidityGovernance.Interfaces;
using Common.Fabric.CapitalLiquidityGovernance.Services;
using Common.Fabric.LegalStructureEncoding.Interfaces;
using Common.Fabric.LegalStructureEncoding.Services;
using Common.Fabric.FinancialControlPlane.Interfaces;
using Common.Fabric.FinancialControlPlane.Services;
using Common.Fabric.MarketIntelligence.Interfaces;
using Common.Fabric.MarketIntelligence.Services;
using Common.Fabric.ProgrammableBalanceSheet.Interfaces;
using Common.Fabric.ProgrammableBalanceSheet.Services;
using Common.Fabric.InstitutionalAPILayer.Interfaces;
using Common.Fabric.InstitutionalAPILayer.Services;
using Common.Fabric.MonetaryControlLayer.Interfaces;
using Common.Fabric.MonetaryControlLayer.Services;
using Common.Fabric.SystemicRiskAdversarial.Interfaces;
using Common.Fabric.SystemicRiskAdversarial.Services;
using Common.Fabric.SurvivableFinancialOS.Interfaces;
using Common.Fabric.SurvivableFinancialOS.Services;

using Common.Fabric.LedgerLayers.Interfaces;
using Common.Fabric.LedgerLayers.SLT;
using Common.Fabric.LedgerLayers.DLT;
using Common.Fabric.LedgerLayers.BEL;
using Common.Fabric.LedgerLayers.Orchestrator;
using Common.Fabric.LedgerLayers.Persistence;

using Common.Fabric.ALIE.Interfaces;
using Common.Fabric.ALIE.Services;
using Common.Fabric.ALIE.Venues;

namespace Common.Fabric
{
    public static class DependencyInjection
    {
        public static IServiceCollection AddCommonFabric(this IServiceCollection services, IConfiguration config)
        {
            services.AddSingleton<IEncryptionService, EncryptionService>();
            services.AddScoped<ILickKeyService, LickKeyService>();
            services.AddScoped<ILickSigner, LickSigner>();

            services.AddScoped<Common.Fabric.Configuration.IConfigurationManager, Common.Fabric.Configuration.ConfigurationManager>();
            services.AddScoped<ICISVerificationService, CISVerificationService>();
            services.AddScoped<IUccFilingVerificationService, UccFilingVerificationService>();
            services.AddScoped<IRegulatoryComplianceService, RegulatoryComplianceService>();

            services.AddSingleton<IWatchlistService, WatchlistService>();
            services.AddScoped<IRwaCalculator, RwaCalculator>();
            services.AddScoped<IBaselCalculationService, BaselCalculationService>();
            services.AddScoped<IFatfValidationService, FatfValidationService>();
            services.AddScoped<ITravelRuleEnvelopeService, TravelRuleEnvelopeService>();
            services.AddScoped<IOfacScreeningService, OfacScreeningService>();
            services.AddScoped<IUNSanctionsScreeningService, UNSanctionsScreeningService>();
            services.AddScoped<IEUSanctionsScreeningService, EUSanctionsScreeningService>();
            services.AddScoped<IPepScreeningService, PepScreeningService>();
            services.AddScoped<ISarbComplianceService, SarbComplianceService>();
            services.AddScoped<IEnhancedDueDiligenceService, EnhancedDueDiligenceService>();
            services.AddScoped<IAdverseEventDueDiligenceService, AdverseEventDueDiligenceService>();
            services.AddScoped<ISarbReportingTriggerService, SarbReportingTriggerService>();
            services.AddScoped<ISourceOfFundsVerificationService, SourceOfFundsVerificationService>();
            services.AddScoped<IRegulatoryComplianceEngine, RegulatoryComplianceEngine>();
            services.AddScoped<IComplianceGatewayService, ComplianceGatewayService>();
            services.AddScoped<IStructuredLogger, StructuredLogger>();

            // KoreNet Event Hubs canonical secondary fan-out sink (control plane:
            // GBCC, Sentinel, Watchdog, KORS, API, Ops, payment mirror, correspondent,
            // cards, workflow, blockchain, notification, settlement, vaults, stripe,
            // wise, teams, agent fleet). The decorator wraps the authoritative
            // Service Bus MessageBus so every IMessageBus.PublishAsync is mirrored
            // to Event Hubs without any per-service code change. When
            // KoreNet:EventHub:Enabled is false (default), NoopKoreEventHubPublisher
            // short-circuits with zero runtime cost.
            services.Configure<KoreEventHubOptions>(config.GetSection(KoreEventHubOptions.SectionName));
            var eventHubEnabled = config.GetSection(KoreEventHubOptions.SectionName)
                .GetValue<bool>(nameof(KoreEventHubOptions.Enabled));
            // TryAdd* semantics: a module that pre-registers IMessageBus or
            // IKoreEventHubPublisher before calling AddCommonFabric keeps its
            // registration. Modules that need the canonical wiring just call
            // AddCommonFabric and do nothing else (see KoreBridge #4431 for the
            // last-registration-wins class of bug this protects against).
            // Post-AddCommonFabric overrides are detected by
            // ValidateCommonFabricMessaging below.
            // Sentinel marker records what AddCommonFabric intended to wire so
            // ValidateCommonFabricMessaging can detect three failure modes:
            //   (1) AddCommonFabric was never called at all
            //   (2) a late AddSingleton/AddScoped<IMessageBus> shadowed the decorator (count > 1)
            //   (3) a PRE-AddCommonFabric IMessageBus registration caused TryAddScoped
            //       to silently no-op, skipping the EventHub mirroring decorator
            // TryAdd(ServiceDescriptor.Singleton(instance)) so a second AddCommonFabric
            // call keeps the first call's marker state — otherwise the validator's
            // Last(marker) would read a marker that disagrees with the actual
            // IMessageBus/IKoreEventHubPublisher registrations (which TryAdd* no-ops
            // leave on the first call's values). Instance-based descriptor keeps
            // ImplementationInstance non-null so the validator can read EventHubEnabled
            // without building a scoped provider.
            services.TryAdd(ServiceDescriptor.Singleton<CommonFabricMessagingMarker>(new CommonFabricMessagingMarker(eventHubEnabled)));
            if (eventHubEnabled)
            {
                services.TryAddSingleton<IKoreEventHubPublisher, KoreEventHubPublisher>();
                services.TryAddScoped<MessageBus>();
                services.TryAddScoped<IMessageBus>(sp => new EventHubMirroringMessageBus(
                    sp.GetRequiredService<MessageBus>(),
                    sp.GetRequiredService<IKoreEventHubPublisher>(),
                    sp.GetRequiredService<Microsoft.Extensions.Logging.ILogger<EventHubMirroringMessageBus>>()));
            }
            else
            {
                services.TryAddSingleton<IKoreEventHubPublisher, NoopKoreEventHubPublisher>();
                services.TryAddScoped<IMessageBus, MessageBus>();
            }
            services.AddScoped<IAuditTrail, AuditTrail>();
            services.AddScoped<IKoreIdService, KoreIdService>();
            services.AddScoped<IKoreIdDisplayGenerator, KoreIdDisplayGenerator>();
            services.AddScoped<IVaultBroadcastService, VaultBroadcastService>();

            // Unified Account Balance Service — aggregates SLT + Nostro + Treasury into one view

            services.AddScoped<IPolicyEngineService, PolicyEngineService>();
            services.AddSingleton<TrustTransparencyService>();
            services.AddScoped<Common.Fabric.Services.IReconciliationService, Common.Fabric.Services.ReconciliationService>();
            services.AddScoped<IReportingService, ReportingService>();
            services.AddScoped<ICardZoneService, CardZoneService>();
            services.AddScoped<IEscrowEngineService, EscrowEngineService>();
            services.AddScoped<IConfigMapVaultService, ConfigMapVaultService>();
            services.AddScoped<IConfigMapUpdateService, ConfigMapUpdateService>();
            services.AddScoped<ITransactionDisplayService, TransactionDisplayService>();

            services.AddScoped<IUniversalLickService, UniversalLickService>();
            services.AddScoped<IUniversalVisibilityService, UniversalVisibilityService>();
            services.AddScoped<IKIPReportPackPDFService, KIPReportPackPDFService>();

            // Ledger Sync Orchestrator - Comprehensive ledger synchronization, merging, and broadcasting
            // Syncs KoreLedger, CoreLedger, ULL, UAL, UBL, KoreChain with OmniVision GodMode and gBCC launch

            // Global Release Orchestrator - Comprehensive global release and account orchestration
            // Version 7.7.7 - All 17 LICK variants, 777 GFO operations, ledger sync merge, ULL broadcast override
            // Features: Global force release, global force final release, auth/ack override, beneficiary ledger release,
            // force escrow release with condition bypass, four-signatory notarization (BW Maiden, Governor, Kore Society, General Benjii),
            // ULL broadcast to all 6 hubs with verification, blockchain anchoring

            // Kore Nation Master Prompt Service - REV 7.7.7
            // EFFECTIVE DATE: 2026-01-17
            // THIS SERVICE IS ABSOLUTE. IT COVERS AUTHORITY -> LEDGER -> NOTIFICATION -> ENFORCEMENT -> CLOSE-OUT.
            // HARD ASSERTIONS (NON-NEGOTIABLE):
            // - Sovereign Principal: Bryan Wayne Maiden
            // - Treasury Commander (Global & Regional): General Benjii
            // - GBCC Authority: General Benjii
            // - GFICH: Clearing & Truth only (NO FUNDS)
            // - REV 7.7.7 supersedes ALL prior revisions
            // PHASES:
            // 1. AUTHORITY LOCK - Invalidate prior mandates, register REV 7.7.7 as sole authority
            // 2. LEDGER CONVERGENCE - SETTLED -> POSTED -> AVAILABLE -> SPENDABLE
            // 3. NOTIFICATIONS & PREADVICE - Distribute bank-specific organograms, issue Go-Live notices
            // 4. SENTINEL ENFORCEMENT - Trigger on divergence, escalate to GBCC/Executives/Regulator
            // TERMINATION CONDITION: Ledger state = SPENDABLE, Confirmation logged, Case closed

            // Sovereign Production Services - SWIFT, Four-Signatory, Comprehensive Traces
            // SwiftTemplateLibrary - Centralized SWIFT message templates with KoreID, ULL, BALKC, compliance, and notarization
            // Provides standardized templates for MT103, MT199, MT910, PACS.008, PAIN.001 messages
            services.AddScoped<ISwiftTemplateLibrary, SwiftTemplateLibrary>();
            services.AddScoped<ISwiftMessageGenerationService, SwiftMessageGenerationService>();
            services.AddScoped<ISwiftComplianceService, SwiftComplianceService>();
            services.AddScoped<IAdvancedSwiftOrchestrationService, AdvancedSwiftOrchestrationService>();
            services.AddScoped<IFourSignatoryNotarizationService, FourSignatoryNotarizationService>();
            services.AddScoped<IComprehensiveTraceGenerationService, ComprehensiveTraceGenerationService>();

            services.AddScoped<IIso20022MessageMapper, Iso20022MessageMapper>();
            services.AddScoped<IUtxoAccountReconciliationService, UtxoAccountReconciliationService>();
            services.AddScoped<IDualLayerValidatorService, DualLayerValidatorService>();
            // services.AddScoped<IUnifiedAuditTrailService, UnifiedAuditTrailService>(); // excluded: Services/UnifiedAuditTrailService.cs


            services.AddScoped<ISentinelPersonaService, SentinelPersonaService>();
            services.AddScoped<ISniffSniffService, SniffSniffService>();
            services.AddScoped<IHummingbirdService, HummingbirdService>();
            services.AddScoped<IKoreAIService, KoreAIService>();
            services.AddScoped<IDevinAIService, DevinAIService>();
            services.AddScoped<IMicrosoftFabricService, MicrosoftFabricService>();
            services.AddScoped<IAzureEventGridService, AzureEventGridService>();
            services.AddScoped<ISignalRService, SignalRService>();
            services.AddScoped<INvidiaAIFoundryService, NvidiaAIFoundryService>();


            // Omega KESF OneKore Quest KoreNation Escrow Smart Contract Services
            services.AddScoped<IQuestOrchestrationBridge, QuestOrchestrationBridge>();

            // Omega Prime Infinity++ Service - Military-grade transaction processing

            // Omega Ultra Sovereign Edition Services - Military Sovereign Omniversal Universal Passport Symbolic KoreOrchestrator
            // Version 7.7.7 - GLOBALLY ACTIVATED
            services.AddScoped<IOmegaUltraVisibilityService, OmegaUltraVisibilityService>();
            services.AddScoped<IOmegaUltraLetterService, OmegaUltraLetterService>();
            services.AddScoped<IOmegaUltraKrptService, OmegaUltraKrptService>();

            // OmniView Visibility Service - Unified LICK-Authenticated Visibility Layer
            // Combines UniversalVisibilityService + OmegaUltraVisibilityService with LICK authentication
            services.AddScoped<IOmniviewVisibilityService, OmniviewVisibilityService>();

            // Omega-Ultra-Prime-Infinity Service - Global orchestration with full visibility and reconciliation

            // Omega-Omega-Prime-Infinity+++ Service - Final Cinematic Theatrical Omnivision Edition
            // Version 7.7.7 - CELESTIAL_SOVEREIGN | QUANTUM_PRIMEVAL | GRANDMASTER | WORLD_EXPERT | MILITARY_OMEGA_ULTRA_PRIME_INFINITY+++
            // Comprehensive orchestration service that integrates KoreNation, Global Passport, and Sovereignty
            // across the entire KoreNet ecosystem including all modules, services, workloads, interfaces,
            // portals, dashboards, hubs, websites, and cronjobs.
            // Supports execution patterns: 2x serial + 100x parallel (10 concurrency)

            // Celestial Layer Service - Military-Sovereign Omniversal Universal Alignment System
            // Implements CELESTIAL.INIT, CELESTIAL.PRIME, and CELESTIAL.TOTALITY modes
            // Aligns KoreLedger, KoreID, VaultRegistry, and NostroMap with LICK signatures

            // Universal Module Integration Services
            // Note: UniversalModuleBase is an abstract base class and should not be registered directly
            // Concrete module implementations should inherit from it but register themselves

            // Omniversal Integration Services
            services.AddScoped<IGlobalContextService, GlobalContextService>();
            services.AddScoped<IValidationPipelineService, ValidationPipelineService>();
            services.AddScoped<IMonitoringEventService, MonitoringEventService>();
            services.AddScoped<IKorePassportService, KorePassportService>();

                        services.AddScoped<IPaystackService, PaystackService>();
                        services.AddHttpClient("Paystack");

                        // U.B.L. Layer 0 - IoT RFID Gateway for Physical Asset Verification
                        services.AddHttpClient<IIoTRfidGateway, IoTRfidGatewayClient>();

                        // U.B.L. Layer 2 - ZK Prover Client for Settlement Proofs
                        services.AddHttpClient<IZkProverClient, ZkProverHttpClient>();

                        // U.B.L. Services - Real implementations with no placeholders
                        services.AddScoped<IIoTAssetVerificationService, IoTAssetVerificationService>();
                        services.AddScoped<IZkSnarkProofService, ZkSnarkProofService>();
                        services.AddScoped<IQuantumResistantEncryptionService, QuantumResistantEncryptionService>();
                        services.AddScoped<ISkrTokenizationService, SkrTokenizationService>();

            // services.AddScoped<LickAuthenticationService>();

                        // Universal Abstraction Layer (UAL) - Unified facade to all KoreNet Universal services
                        // Version 7.7.7 - Military-Sovereign Omniversal Universal Integration

                        // South African Bank DLT Services - Distributed Ledger Technology for all SA banks
                        // Supports: ABSA, FNB, Capitec, Standard Bank, Nedbank, Investec, African Bank, Sasfin,
                        // Ithala, Bidvest, Access Bank, RMB, Discovery, TymeBank, Bank Zero, Grindrod, Postbank, Ubank
                        services.AddSingleton<ISABankRegistry, SABankRegistry>();
                        services.AddScoped<ISABankDLTService, SABankDLTService>();
                        services.AddScoped<ISASWITCHClient>(sp =>
                        {
                            var logger = sp.GetRequiredService<Microsoft.Extensions.Logging.ILogger<SASWITCHClient>>();
                            var bankRegistry = sp.GetRequiredService<ISABankRegistry>();
                            var auditTrail = sp.GetRequiredService<IAuditTrail>();
                            var options = new SASWITCHClientOptions
                            {
                                Endpoint = config["SASWITCH:Endpoint"] ?? "https://saswitch.korenet.cloud",
                                ParticipantId = config["SASWITCH:ParticipantId"] ?? "KORENET001",
                                ApiKey = config["SASWITCH:ApiKey"] ?? "",
                                TimeoutSeconds = int.TryParse(config["SASWITCH:TimeoutSeconds"], out var timeout) ? timeout : 30,
                                EnableRealTimeSettlement = bool.TryParse(config["SASWITCH:EnableRealTimeSettlement"], out var rtgs) ? rtgs : true,
                                SettlementMode = config["SASWITCH:SettlementMode"] ?? "T0"
                            };
                            return new SASWITCHClient(logger, bankRegistry, auditTrail, options);
                        });
                        services.AddScoped<SABankRailAdapterFactory>();

                                                // KoreChain Client - HTTP transport for blockchain anchoring
                                                services.AddSingleton(new KoreChainOptions
                                                {
                                                    Endpoint = config["KoreChain:Endpoint"] ?? "https://korechain.korenet.cloud",
                                                    ApiKey = config["KoreChain:ApiKey"] ?? "",
                                                    Network = config["KoreChain:Network"] ?? "ethereum-mainnet",
                                                    TimeoutSeconds = int.TryParse(config["KoreChain:TimeoutSeconds"], out var t) ? t : 30
                                                });
                                                services.AddHttpClient<IKoreChainClient, KoreChainHttpClient>();

            // Global GAPA Suite - Treasury Operations Automation & Ledger Integrity
            // Version 7.7.7 - Idempotent execution, full audit trail, region-agnostic
            services.AddScoped<IGapaPatchCore, GapaPatchCore>();
            services.AddScoped<ISentinelGlobalGapaRelease, SentinelGlobalGapaRelease>();
            services.AddScoped<IGlobalFinalReleaseDirective, GlobalFinalReleaseDirective>();
            services.AddScoped<IPostReleaseIntegrityMonitor, PostReleaseIntegrityMonitor>();

            // System Clearance Certificate (SCC) and System Invalidation Record (SIR) Services
            // Version 7.7.7 - Immutable certificates, multi-signature, W3C VC export, chain anchoring
            // SCC: Issued on GAPA terminal success with deterministic certificateId
            // SIR: Emitted on post-release regression detection by watchdog
            services.AddScoped<ISystemClearanceCertificateService, SystemClearanceCertificateService>();
            services.AddScoped<ISystemInvalidationRecordService, SystemInvalidationRecordService>();

            // Post-Certificate Execution Layer (PCEL) Services
            // Version 7.7.7 - Automated local bank posting after Global Final Release Certificate issuance
            // Triggers treasury ops notification, suspense release, and posting confirmation tracking
            // Implements escalation logic with configurable SLA (default 30-60 minutes)
            // Customer visibility gating: funds not marked as "Released to Customer" until LocalPostingExecution == POSTED
            services.AddScoped<IPostingInstructionGenerator, PostingInstructionGenerator>();
            services.AddScoped<ILocalPostingExecutionTracker, LocalPostingExecutionTracker>();
            services.AddScoped<IPostCertificateExecutionService, PostCertificateExecutionService>();

            // FORCE_LOCAL_POSTING_EXECUTION Sentinel Action Service
            // Version 7.7.7 - Handles forced local posting when funds are globally released but not locally posted
            // Features: Pre-checks validation, posting instruction generation, multi-channel dispatch, SLA enforcement
            services.AddScoped<IForceLocalPostingService, ForceLocalPostingService>();

            // Treasury Ops Contact Register Service
            // Version 7.7.7 - Establishes and maintains authoritative treasury and operations contact points
            // Features: Formal email generation, outreach logging, SLA tracking, escalation workflow, Sentinel notification
            services.AddHttpClient<ITreasuryOpsContactService, TreasuryOpsContactService>();

            // KoreDoctor - Production-grade connectivity diagnosis and self-healing for PASA financial rails
            // Diagnoses DNS, TCP, TLS, and HTTP reachability for SAMOS, EFT, RTC, PayShap, SASWITCH gateways
            // Resolves unhealthy gateways through ABSA sponsoring bank API or internal PASA bridge fallback
            // services.AddSingleton<IKoreDoctorGatewayResolver, KoreDoctorGatewayResolver>(); // excluded: SettlementTruth/KoreDoctorService.cs
            // services.AddHttpClient<IKoreDoctorService, KoreDoctorService>(); // excluded: SettlementTruth/KoreDoctorService.cs

            // Clearing Resolution Service - Last-Mile Clearing Resolution Workflow
            // Version 7.7.7 - Resolves posted-but-not-credited funds by forcing downstream clearing acknowledgement
            // Features: Stuck transaction identification, delay cause classification, ops resolution instructions,
            // escalation logic, credit confirmation, and comprehensive resolution reporting with audit trail

            // APO Visibility Pipeline Service - Transaction visibility state management
            // Manages transaction visibility states: VISIBLE -> DEPENDABLE -> AVAILABLE -> SPENDABLE
            services.AddScoped<IAPOVisibilityPipelineService, APOVisibilityPipelineService>();

            // Global Clearing Resolution Orchestrator - System-wide clearing resolution coordination
            // Version 7.7.7 - Coordinates clearing resolution across all jurisdictions with multi-ledger sync
            // Features: GFO protocol (25 LICK operations), ULL broadcast to all targets, global visibility metrics,
            // jurisdiction-level processing, ledger sync (KoreLedger, CoreLedger, ULL, UAL, UBL, KoreChain)

            // Last Mile Closing Service - End-of-day/end-of-period closing operations
            // Version 7.7.7 - Finalizes all pending transactions, reconciles ledgers, and closes out the trading day
            // Features: Transaction finalization, ledger reconciliation, nostro/vostro reconciliation,
            // escrow closing (with preservation of critical accounts like BOC 20B, Investec 20B),
            // GFO closing protocol (25 LICK operations), EOD position reporting, ULL broadcast

            // Global Last Mile Closing Orchestrator - System-wide end-of-day/end-of-period closing operations
            // Version 7.7.7 - Coordinates closing operations across all 10 jurisdictions with comprehensive documentation
            // Features: Global closing across ZA/US/GB/EU/AE/UG/CN/SG/HK/AU, GFO protocol (25 LICK operations),
            // multi-ledger sync (KoreLedger, CoreLedger, ULL, UAL, UBL, KoreChain), ULL broadcast to 10 targets,
            // escrow conclusion with smart contract finalization, individual vault release documentation (PDF),
            // comprehensive global closing report pack, escrow preservation (BOC 20B, Investec 20B = 40B USD),
            // tamper lock anchoring, KIP report pack generation

            // GBCC Handover Service - Global Banking Command Centre Operational Control
            // Version 7.7.7 - Formal handover of KoreNet operational control to GBCC
            // Features: System control configuration (opsController, opsAuthority, opsMailbox, controlMode),
            // Sentinel rule binding (AUTO_OPS_LATCH_ON_RELEASE_V1), fallback enablement (AUTO_MANUAL_CREDIT_FALLBACK_V1),
            // Ops mailbox configuration (acbops@korenet.cloud), Bank ACK ingestion hardening (SPF/DKIM/DMARC validation),
            // LICK integration for signing custody acceptance, execution demands, ACK receipts, and SLA breach artifacts,
            // Daily reporting (GBCC Treasury Operations – SLA Breach Extract), internal/external notifications,
            // Verification summary output, reversible via explicit revoke command
            services.AddScoped<IGBCCHandoverService, GBCCHandoverService>();

            // GBCC Operational Authority Service - Full Operational Authority for Live Treasury Execution
            // Version 7.7.7 - Brings GBCC from OBSERVE mode to FULL OPERATIONAL AUTHORITY
            // Scope: GLOBAL | ALL REGIONS | ALL BANKS | ALL ACTIVE LEDGERS
            // Subsystems:
            // 1. Treasury Ops Escalation Bus (TOEB) - Routes stuck/pending transactions to ops teams
            // 2. Forced Posting Authority (FPA) - Manual credit confirmation and ledger override
            // 3. Downstream Visibility Monitor (DVM) - Tracks fund visibility across ledgers
            // 4. Correspondent Bank Trace Orchestrator (FULL MODE) - SWIFT gpi and UETR correlation
            // 5. Sentinel-Bound Authority Mode - Live execution authority binding
            // 6. Ops Contact Resolver - Treasury ops contacts caching
            // 7. Certificate-to-Cash Verifier - Links certificates with spend authority
            // Governance: UV Authentication, LICK signature verification, OmniVision logging
            // Auto-arming triggers: VISIBLE_NOT_SPENDABLE, posting_confirmed+settlement_pending,
            // certificate_issued+funds_not_callable, elapsed_time>30min+not_settled
            services.AddScoped<IGBCCOperationalAuthorityService, GBCCOperationalAuthorityService>();

                        // Global Force Release Service - Version 7.7.7
                        // Implements global force release operations with override auth/ack for all vault types.
                        // Supports: Standard, PayLockX, Institutional, Sovereign, Reserve, Perpetual, Callable,
                        // Infinity, Exchange, Mirror, CryptoWallet, FiatWallet, Escrow, Nostro, Bridge.
                        // Features: Bypass preservation rules, bypass gate authorization, bypass human ACK,
                        // bypass LICK validation, bypass idempotency, comprehensive audit trail,
                        // ULL broadcast, master vault sync, pairing reinstatement, documentation generation.

            // Treasury Booking Post Query Service - Dynamics Integration for Beneficiary Ledger Posting
            // Version 7.7.7 - Triggers treasury booking post queries in Dynamics to encourage posting
            // to customer/beneficiary ledger for all transactions released to beneficiary ledger
            // Features: Single transaction posting, batch processing, released transaction retrieval,
            // Dynamics entry creation with comprehensive field mapping, LICK authentication integration,
            // audit trail logging, message bus integration for downstream processing
            services.AddScoped<ITreasuryBookingPostQueryService, TreasuryBookingPostQueryService>();

            // UMA Integration Service - Cross-module integration for Universal Money Address protocol
            // Version 7.7.7 - Genesis Celestial Quantum State Orchestrated Infinite Grandmaster World Expert Military
            // Provides: Address resolution, payment processing, compliance verification, Travel Rule,
            // cross-module event broadcasting, LICK-authenticated inter-service communication,
            // integration with Treasury, Settlement, Escrow, and all KoreNet modules
            // PRODUCTION ENFORCEMENT: UMA endpoint must be explicitly configured
            services.AddHttpClient("UMA", client =>
            {
                client.BaseAddress = new Uri(config["UMA:Endpoint"] ?? "https://uma.korenet.cloud");
                client.Timeout = TimeSpan.FromSeconds(30);
            });
            services.AddScoped<IUMAIntegrationService, UMAIntegrationService>();

            // Cross-Module Integration Service - Unified integration across all KoreNet modules
            services.AddScoped<ICrossModuleIntegrationService, CrossModuleIntegrationService>();

            // UMA Ecosystem Orchestrator - Genesis Celestial Quantum State Orchestrated Infinite Grandmaster World Expert Military
            // Version 7.7.7 - Deep cross-integration of UMA with entire KoreNet ecosystem
            // Provides: UMA-enhanced settlement workflows, UMA address resolution in treasury operations,
            // UMA compliance verification in escrow contracts, cross-module event broadcasting with UMA context,
            // LICK authentication for all UMA operations, Genesis/Celestial/Quantum state management
            // Integrates with: ComprehensiveSettlementOrchestrator, TreasuryBookingPostQueryService,
            // EscrowSmartContractService, and all 40+ KoreNet modules

            // Celestial Quantum Orchestrator - Genesis State Integration Spine
            // Version 7.7.7 - Final Genesis Celestial Quantum State Orchestrated Infinite Grandmaster World Expert Military
            // Unified orchestration service providing:
            // - Service Registry with parallel 20 health aggregation
            // - KoreID correlation propagation across all services
            // - Cross-module integration with parallel 20 concurrency
            // - Genesis/Celestial/Quantum state management
            // - Unified status endpoints for dashboards and portals
            // Concurrency: Parallel 20 for all operations
            services.AddHttpClient("HealthCheck", client =>
            {
                client.Timeout = TimeSpan.FromSeconds(5);
            });

            // Genesis Celestial Portal Integration Service - Phase 2
            // Version 7.7.7 - Final Genesis Celestial Quantum State Orchestrated Infinite Grandmaster World Expert Military
            // Comprehensive cross-integration service for all KoreNet portals, dashboards, and interfaces:
            // - Portal health aggregation with parallel 20 concurrency
            // - Dashboard status synchronization across all modules
            // - Cross-portal KoreID correlation propagation
            // - Unified status endpoints for all portals and dashboards
            // - CronJob orchestration for portal maintenance
            // - Module integration with parallel 20 concurrency
            // - Website integration with parallel 20 concurrency
            // Concurrency: Parallel 20 for all operations

            // Priority Service Orchestrator - Phase 4
            // Version 7.7.7 - Genesis Celestial Quantum State Orchestrated Infinite Grandmaster World Expert Military
            // Orchestrates the 13 priority KoreNet services that must be live in production:
            // korehq, quest, one.korenet, quantum handshake, korenow, hummingbird,
            // korenation, koreguard, watchdog, koredoctor, sentinel, apikoremesh, globalesh
            // Features:
            // - Health aggregation across all priority services with parallel 20 concurrency
            // - Service integration with tier-based ordering (Core, Quantum, Integration, Security, Sovereign, Infrastructure, Operations)
            // - Service synchronization with dependency-aware execution
            // - Unified status reporting across priority services, ecosystem, and portals
            // - Genesis Phase 4 execution with 6-step orchestration workflow
            // Concurrency: Parallel 20 for all operations

            // Military-Sovereign Orchestrator - Phase 5
            // Version 7.7.7 - Genesis Celestial Quantum State Orchestrated Infinite Grandmaster World Expert Military
            // Provides military-grade orchestration with blockchain bridge integration and compliance
            // Features:
            // - Health aggregation across blockchain bridges and compliance frameworks with parallel 20 concurrency
            // - Blockchain bridge orchestration for 7 chains (Ethereum, Bitcoin, Tron, Polygon, BSC, Avalanche, Arbitrum)
            // - Cross-chain bridge orchestration (Ethereum-Bitcoin, Tron-Ethereum, BSC-Polygon)
            // - Compliance framework orchestration (Basel III, FATF, OFAC, SARB, FCA, SEC, GDPR, PCI DSS)
            // - Military command execution (sovereign-lockdown, quantum-shield, bridge-isolation, compliance-sweep, audit-cascade, health-pulse, sync-all, status-report)
            // - Genesis Phase 5 execution with 7-step orchestration workflow
            // Concurrency: Parallel 20 for all operations

            // Omniversal Settlement Orchestrator - Phase 6
            // Version 7.7.7 - Genesis Celestial Quantum State Orchestrated Infinite Grandmaster World Expert Military
            // Provides 6-layer settlement architecture with escrow smart contracts and LICK authentication
            // Features:
            // - 6-layer settlement architecture (Account Validation, Settlement Posting, Ledger Posting, Merge & Reconcile, Payment Execution, Product Integration)
            // - 9 escrow smart contracts (Master, Layer0-5, Atomic, Multisig)
            // - 8 LICK authentication variants (any, uv, omniView, omegaCelestial, omegaUltraPrimeInfinity, omegaCelestialSovereign0, universal, sovereign)
            // - Settlement execution with UETR generation and escrow protection
            // - ULL broadcast confirmation to all 6 hubs
            // - Genesis Phase 6 execution with 8-step orchestration workflow
            // Concurrency: Parallel 20 for all operations

            // Quantum Infinite Orchestrator - Phase 7
            // Version 7.7.7 - Genesis Celestial Quantum State Orchestrated Infinite Grandmaster World Expert Military
            // Provides quantum state management, cross-chain atomic swaps, AI/ML predictions, and grandmaster operations
            // Features:
            // - 10 quantum dimensions (Temporal, Spatial, Causal, Probabilistic, Entangled, Superposition, Coherent, Decoherent, Observable, Infinite)
            // - 12 cross-chain networks (Ethereum, Bitcoin, Tron, Polygon, BSC, Avalanche, Arbitrum, Optimism, Solana, Cosmos, Polkadot, Cardano)
            // - 8 AI/ML models (Price Prediction, Risk Assessment, Fraud Detection, Liquidity Forecast, Settlement Optimization, Compliance Scoring, Market Sentiment, Anomaly Detection)
            // - 10 grandmaster operations (Strategic Planning, Tactical Execution, Resource Allocation, Risk Mitigation, Opportunity Capture, Crisis Management, Innovation Deployment, Ecosystem Expansion, Sovereign Coordination, Infinite Scaling)
            // - 6 atomic swap types (HTLC, PTLC, Adaptor, Submarine, Loop, Trustless)
            // - Genesis Phase 7 execution with 10-step orchestration workflow
            // Concurrency: Parallel 20 for all operations
            services.AddScoped<IQuantumInfiniteOrchestrator, QuantumInfiniteOrchestrator>();

            // Transcendent Universal Orchestrator - Phase 8
            // Version 7.7.7 - Genesis Celestial Quantum State Orchestrated Infinite Grandmaster World Expert Military
            // Provides transcendent universal orchestration with infinite scaling and sovereign treasury integration
            // Features:
            // - 12 liquidity dimensions (Fiat, Crypto, Stablecoin, CBDC, Commodity, Bond, Equity, Derivative, Real Estate, Carbon Credit, NFT, Omniversal)
            // - 15 sovereign treasury networks (US Treasury, ECB, Bank of China, Bank of Japan, Bank of England, Swiss National Bank, RBI, Central Bank of Brazil, SARB, RBA, Bank of Canada, Central Bank of UAE, SAMA, Central Bank of Russia, KoreNet Sovereign Reserve)
            // - 10 infinite scaling tiers (Nano, Micro, Milli, Standard, Kilo, Mega, Giga, Tera, Peta, Infinite)
            // - 8 universal bridge protocols (SWIFT, Blockchain, gRPC, REST, WebSocket, Message Queue, Event Stream, Quantum)
            // - 6 transcendent operation modes (Standard, Enhanced, Military, Omega, Celestial, Transcendent)
            // - Genesis Phase 8 execution with 12-step orchestration workflow
            // Concurrency: Parallel 20 for all operations
            services.AddScoped<ITranscendentUniversalOrchestrator, TranscendentUniversalOrchestrator>();

            // Omega Celestial Orchestrator - Phase 9
            // Version 9.0.0 - Genesis Celestial Quantum State with QU.E.S.T. Integration
            // Provides omega celestial orchestration with QU.E.S.T. quantum-secured financial infrastructure
            // Features:
            // - 15 QU.E.S.T. quantum-secured components (Quantum Key Distribution, Lattice-Based Cryptography, HSM Clustered Key Management, Multi-Party Computation, etc.)
            // - 18 settlement rails (SWIFT, SEPA, FEDWIRE, CHAPS, RTP, SARB RTGS, TARGET2, CHIPS, BACS, ACH, CIPS, SPFS, INSTEX, UPI, PIX, FPS, NPP, TIPS)
            // - 18 KoreBridge 2.0 networks (Ethereum, Bitcoin, Polygon, Arbitrum, Optimism, Avalanche, BSC, Tron, Solana, Cardano, Polkadot, Cosmos, Near, Fantom, zkSync, Base, Linea, Scroll)
            // - 15 compliance frameworks (KoreID 3.0, Real-Time Sanctions, FATF Travel Rule, Basel III, PCI DSS 4.0, GDPR, SOC 2, ISO 27001, MiCA, DORA, SARB, FCA, SEC, CFTC, MAS)
            // - 12 quantum encryption algorithms (CRYSTALS-Kyber, CRYSTALS-Dilithium, SPHINCS+, FALCON, BIKE, Classic McEliece, HQC, SIKE, FrodoKEM, NTRU, SABER, Rainbow)
            // - Genesis Phase 9 execution with 13-step orchestration workflow
            // Concurrency: Parallel 50 for all operations

            // Apex Sovereign Orchestrator - Phase 10
            // Version 10.0.0 - Genesis Celestial Quantum State with Apex Sovereign Capabilities
            // Provides apex sovereign orchestration with omniversal financial infrastructure
            // Features:
            // - 20 Apex Treasury Networks (Federal Reserve, ECB, BOE, BOJ, PBOC, SARB, RBI, BCB, IMF, World Bank, BIS, ADB, AfDB, EBRD, IDB, GPIF, NBIM, ADIA, GIC, CIC)
            // - 15 Sovereign Payment Rails (SWIFT gpi, TARGET2, CHAPS, Fedwire, CHIPS, SARB RTGS, CIPS, SPFS, TIPS, RTP, FedNow, UPI, PIX, NPP, FPS)
            // - 18 Apex Blockchain Protocols (Ethereum 2.0, Bitcoin Lightning, Polkadot, Cosmos, Avalanche, Solana, Arbitrum, Optimism, zkSync Era, StarkNet, Polygon zkEVM, Base, Linea, Scroll, LayerZero, Axelar, Wormhole, Chainlink CCIP)
            // - 12 Sovereign Compliance Engines (Basel IV, FATF 2025, MiCA 2.0, DORA, PSD3, AML6, GDPR 2.0, SOX, Dodd-Frank, EMIR, MiFID III, SFDR)
            // - 10 Apex AI/ML Models (Fraud Detection v3, Risk Assessment v2, Liquidity Optimizer, Settlement Predictor, Compliance Automation, AML Screening, Credit Scoring, Market Sentiment, Anomaly Detection, Portfolio Optimizer)
            // - 8 Sovereign Security Layers (Zero Trust, HSM Cluster, MPC Signing, Quantum-Safe, Biometric Auth, Hardware Keys, Secure Enclave, Confidential Computing)
            // - Genesis Phase 10 execution with 15-step orchestration workflow
            // Concurrency: Parallel 50 for all operations

            // Settlement Authority services are registered in Fabric.Data.DependencyInjection.AddFabricData()
            // See Fabric.Data/Services/SettlementAuthority/ for implementations

            // KoreNet vNext+++ Enforcement Engines
            // Version 7.7.7 - Sovereign Execution Mode
            // 7 Core Engines: Ledger Truth, Shadow Ledger & Impairment Detection, Sentinel Enforcement,
            // Automated Regulator Submission (ARS), Cross-Bank Pattern Exposure (CBPE),
            // Treasury-to-Treasury Direct Settlement (TTDS), Pre-emptive Withdrawal Orchestration (PWO)
            // Operating Philosophy: Banks do not define truth, Posting is reconciliation not permission,
            // Silence is evidence, Delay is liability, Liquidity must move
            services.AddScoped<ILedgerTruthDetectionService, LedgerTruthDetectionService>();
            services.AddScoped<IShadowLedgerMappingService, ShadowLedgerMappingService>();
            services.AddScoped<Services.LedgerAssertion.ISentinelEnforcementService, Services.LedgerAssertion.SentinelEnforcementService>();
            services.AddScoped<IVNextPlusOrchestrator, VNextPlusOrchestrator>();

            // Omega Prompt - KoreNet Totality Execution Services
            // Version 7.7.7 - Foundational Invariants Layer (FIL) and Coherence Activation
            // Phase 1: Transcendental Compilation - Make invalid states impossible
            // Phase 2: Inevitability Wiring - Make convergence unavoidable
            // Phase 3: Coherence Activation - Self-audit, self-correct, self-prove
            // Phase 4: Seal - Lock schemas, lock invariants, generate execution checksum
            // Core Axioms: No action without identity, No state change without authority,
            // No ledger entry without ownership, Acknowledged value cannot be suppressed,
            // Outcomes converge deterministically
            services.AddScoped<IFoundationalInvariantsLayerService, FoundationalInvariantsLayerService>();

            // Sentinel Live-Fire Service - Deterministic Controls (NOT alerts)
            // Version 7.7.7 - Implements Triggers A-D from Omega Prompt
            // TRIGGER A: Acknowledged but not posted within SLA window
            // TRIGGER B: Visibility mismatch (internal ledger != acknowledged amount)
            // TRIGGER C: Spendability block without legal hold
            // TRIGGER D: Time-domain violation (retroactive mutation or post-ACK reclassification)
            // NO HUMAN APPROVAL ALLOWED for automatic escalation

            // Supporting Services for Sentinel Live-Fire and FIL
            services.AddScoped<IEvidencePackService, EvidencePackService>();
            services.AddScoped<IEscalationService, EscalationService>();
            // services.AddScoped<ILedgerService, LedgerService>(); // excluded: Services/LedgerService.cs
            services.AddScoped<IComplianceService, ComplianceService>();

            // SA Payments Global Reconciliation & Visibility Enforcement - GBCC Directive
            // Full historical reconciliation across all SA rails: EFT, RTC, SAMOS, SWIFT MT103/ISO20022, Bankserv, Cross-border
            // Phase 1: Portfolio Extraction, Phase 2: Reconciliation Layer, Phase 3: Visibility Enforcement,
            // Phase 4: Compliance Clarification, Phase 5: Evidence Pack Generation
            services.AddHttpClient("FabricData");
            services.AddMemoryCache();
            services.AddScoped<Services.SAReconciliation.ISAPaymentsReconciliationService, Services.SAReconciliation.SAPaymentsReconciliationService>();

            // Phase 4 Seal Service - Final phase of KoreNet Totality Execution
            // Version 7.7.7 - Implements the Seal mechanism from Omega Prompt
            // Responsibilities: Lock schemas, Lock invariants, Enable production monitoring,
            // Generate execution checksum
            // CRITICAL: Nothing is considered live without the checksum

            // Treasury Forced Convergence System - Version 7.7.7
            // Eliminates settled-but-unposted behavior and guarantees every transaction becomes:
            // POSTED → AVAILABLE → SPENDABLE with irreversible escalation
            //
            // Phase 1: Ledger Truth Engine - Canonical state machine with LICK-signed transitions
            // Phase 2: Posting Failure Detector - SLA engine with per-bank overrides (T+2h → T+48h)
            // Phase 3: Regulator Dossier Generator - PDF + JSON packs for 9 regulators
            // Phase 4: Forced Posting Protocol - Deterministic enforcement when SETTLED && !POSTED
            // Phase 5: Sentinel Execution Authority - Executor mode with Bank Behavior Index
            // Phase 6: Treasury-Only Fast Lanes - TARGET2, Fedwire, RTGS priority routes
            // Phase 7: Audit & Proof Hardening - Immutable, deterministic, tamper-evident trails
            //
            // Bank-Specific SLA Overrides:
            // FNB (ZA): AGGRESSIVE - T+6h early escalation, Hogan soft-lock detection
            // ABSA (ZA): MEDIUM - T+24h compliance memo, Nostro/Vostro tracking
            // Capitec (ZA): VERY_AGGRESSIVE - T+2h ops + withdrawal readiness
            // Deutsche (DE): MEDIUM_HIGH - T+24h treasury ops, TARGET2 proof
            // ABN AMRO (NL): HIGHER_TOLERANCE - T+24h internal escalation
            // JPM (US): MEDIUM - T+6h treasury escalation, Fedwire IMAD/OMAD
            // Citi (US): MEDIUM - T+24h legal+compliance, Trust/IOLTA limbo risk
            //
            // SUCCESS CRITERIA (HARD GATE):
            // Transaction NOT complete unless: POSTED==true AND AVAILABLE==true AND SPENDABLE==true
            // If a bank can delay posting without consequence, implementation has failed.
            services.AddScoped<Services.TreasuryForcedConvergence.ILedgerStateMachineService, Services.TreasuryForcedConvergence.LedgerStateMachineService>();
            services.AddScoped<Services.TreasuryForcedConvergence.IPostingFailureDetectorService, Services.TreasuryForcedConvergence.PostingFailureDetectorService>();
            services.AddScoped<Services.TreasuryForcedConvergence.IRegulatorDossierGeneratorService, Services.TreasuryForcedConvergence.RegulatorDossierGeneratorService>();
            services.AddScoped<Services.TreasuryForcedConvergence.IForcedPostingProtocolService, Services.TreasuryForcedConvergence.ForcedPostingProtocolService>();
            services.AddScoped<Services.TreasuryForcedConvergence.ISentinelExecutionAuthorityService, Services.TreasuryForcedConvergence.SentinelExecutionAuthorityService>();
            services.AddScoped<Services.TreasuryForcedConvergence.ITreasuryFastLaneService, Services.TreasuryForcedConvergence.TreasuryFastLaneService>();
            services.AddScoped<Services.TreasuryForcedConvergence.IAuditProofHardeningService, Services.TreasuryForcedConvergence.AuditProofHardeningService>();

            // GBCC Authority Control Plane - Version 7.7.7
            // GBCC is not advisory. GBCC is the control plane.
            // The system must execute governance, not discuss it.
            //
            // Phase 1: GBCC Decision Registry - LICK-signed decisions with immutable hash
            // Phase 2: GBCC -> Sentinel Command Channel - FORCE_WITHDRAWAL, FORCE_REROUTE, DOWNGRADE_BANK, etc.
            // Phase 3: Bank Accountability Ledger - Posting SLA breaches, soft-lock incidents, visibility manipulation
            // Phase 4: Fully Automated Withdrawal Orchestration - LIVE mode, no dry-runs
            // Phase 5: Conditional Regulator Auto-Dispatch - SARB/FSCA, BaFin, FCA, OCC/Fed, ECB/TARGET2
            // Phase 6: Corridor Self-Healing Automation - Drain balances, reroute flows, downgrade trust
            // Phase 7: Emergency Governance Safety Valve - Dual-signature, time-bound, fully logged
            //
            // GBCC decisions directly cause execution. Withdrawals happen automatically on SLA breach.
            // Banks are penalized without negotiation. Routing adapts in real time.
            // If GBCC issues a decision and nothing happens, the system has failed.
            services.AddScoped<GBCC.IGBCCAuthorityControlPlaneService, GBCC.GBCCAuthorityControlPlaneService>();

            // GBCC Per-Bank Automation Service - Version 7.7.7
            // Per-bank automation overrides for GBCC Authority Control Plane.
            // Each bank has specific risk class, SLA timing, and automation rules.
            //
            // Bank Profiles:
            // FNB (ZA): HIGH risk, 6h SLA, early escalation, Hogan suspense detection
            // ABSA (ZA): MEDIUM risk, 24h SLA, compliance latency pattern
            // CAPITEC (ZA): VERY_HIGH risk, 2h SLA, immediate escalation, always exit on first breach
            // DEUTSCHE (DE): MEDIUM_LOW risk, 24h SLA, TARGET2 clean, no early withdrawal
            // ABN_AMRO (NL): LOW risk, 36h SLA, management approval drag, no early withdrawal
            // JPM (US): MEDIUM risk, 6h SLA, direction channel gating, withdraw on second breach
            // CITI (US): HIGH risk, 24h SLA, trust/IOLTA limbo, escalate before withdrawal
            //
            // Global GBCC Rules:
            // IF BANK_BEHAVIOR_INDEX < THRESHOLD THEN AUTO_DOWNGRADE_ROUTING
            // IF SAME_BANK_BREACHES >= 2 IN 30d THEN ENABLE_AUTO_REGULATOR_SEND
            // IF GBCC_MODE == AGGRESSIVE THEN SKIP_NOTICE_PHASE
            //
            // FINAL GOVERNANCE ASSERTION:
            // GBCC decisions are binding instructions, not recommendations.
            // Automation executes first; explanations come later.
            // Banks adapt - or they are routed around.
            services.AddScoped<GBCC.IGBCCPerBankAutomationService, GBCC.GBCCPerBankAutomationService>();

            // GBCC Final Handover Service - Version 7.7.7
            // Last governance gate before GBCC assumes full autonomous control.
            // Executes Tier-A certification, KRPT posture declaration, prior tier state locking,
            // and final handover completion broadcast. Irreversible once locked.
            services.AddScoped<GBCC.IGBCCFinalHandoverService, GBCC.GBCCFinalHandoverService>();

            // Sentinel Ledger Finality Services - Version 7.7.7
            // Irreversible Ledger Finality Enforcement System
            // Guarantees every transaction becomes POSTED, AVAILABLE, and SPENDABLE
            // or triggers automated escalation with evidentiary force.
            // Human discretion is explicitly removed after SLA breach.
            //
            // State Progression: INITIATED → ACKNOWLEDGED → SETTLED → POSTED → AVAILABLE → SPENDABLE
            // Terminal States: FAILED, REJECTED, RETURNED, VIOLATION
            // SLA Timers: T+24h PRE-NOTICE, T+72h REGULATOR_BUNDLE, T+168h TREASURY_RECALL
            //
            // Services registered via Sentinel.LedgerFinality.DependencyInjection.AddLedgerFinalityServices()
            // Include: LedgerStateMachineService, PostingAttestationService, HardSlaClockService,
            // RegulatorBundleService, NarrativeLockService, ReplaySettlementService,
            // SpendabilityAssertionService, PatternCorrelationService, SentinelAutoExecutionService

            // ============================================================================
            // GLOBAL SETTLEMENT TRUTH SYSTEM - Version 7.7.7
            // ============================================================================
            // Deterministic, bank-specific settlement-truth system that:
            // - Accepts mixed proofs (Bank rails + Open Banking)
            // - Treats deposit → outbound use as valid liquidity proof
            // - Forces POSTED → AVAILABLE → SPENDABLE state transitions
            // - Executes automatic escalation via Sentinel + Logic Apps
            // - Routes incidents to country-specific regulators
            // - Issues automated legal notices when thresholds are breached
            // - Surfaces everything in a real-time executive dashboard
            // - Eliminates calendar-based waiting
            // - Preserves leverage and kills unnecessary debt
            //
            // GLOBAL TRUTH PRINCIPLE: Settlement is PROVEN when:
            // - Proof of Credit exists (Bank rail OR Open Banking)
            // - Proof of Liquidity Use exists (Bank rail OR Open Banking)
            // - Temporal + balance correlation is satisfied
            // Economic reality > UI state.
            // ============================================================================

            // Section 2: Bank & Regulator Profile Service
            // Manages 15 bank profiles with country, rails, open_banking, posting_sla_minutes,
            // regulator (primary/secondary), legal_notice_jurisdiction, common_failure patterns
            // Banks: FNB, ABSA, CAPITEC, JPM, DEUTSCHE, BARCLAYS, STANDARD, NEDBANK, CITI, HSBC,
            // BOFA, WELLS, EMIRATES_NBD, ABN_AMRO, INVESTEC
            services.AddScoped<IBankRegulatorProfileService, BankRegulatorProfileService>();

            // Section 3: Proof Acceptance Engine
            // Validates Proof of Credit (source, timestamp, positive balance delta, account ownership)
            // Validates Proof of Liquidity Use (outbound payment, debit-capability test, balance decrease)
            // Correlates proofs with 4 factors: temporal_proximity (≤240 min), balance_delta_match,
            // koreid_linkage, account_match. Minimum correlation score: 2 factors required.
            services.AddScoped<IProofAcceptanceEngineService, ProofAcceptanceEngineService>();

            services.AddSingleton<IEvidenceChain, SettlementTruth.EvidenceChain>();
            services.AddSingleton<IEvidenceStore, RedisEvidenceStore>();
            services.AddSingleton<IEvidenceProvider>(provider => provider.GetRequiredService<IEvidenceStore>());
            services.AddSingleton<IEvidenceVerifier, EvidenceVerifier>();
            services.AddSingleton<IEvidencePolicy, EvidencePolicy>();
            services.AddSingleton<ITruthGuard, TruthGuard>();
            services.AddSingleton<ICredentialRevocationRegistry, RedisCredentialRevocationRegistry>();
            services.AddSingleton<ICommandSignatureVerifier, LickCommandSignatureVerifier>();
            services.AddSingleton<IOmegaStateStore, RedisOmegaStateStore>();
            services.AddSingleton(TimeProvider.System);
            services.AddSingleton<IOmegaMasterStateMachine, OmegaMasterStateMachine>();

            // Section 4: Sentinel Enforcement Service (Settlement Truth)
            // IF Proof_of_Credit == VALID AND Proof_of_Liquidity_Use == VALID THEN
            //   Settlement_Status = PROVEN
            //   FORCE Ledger_State: POSTED → AVAILABLE → SPENDABLE
            // Any conflicting bank UI state is non-authoritative.
            services.AddScoped<ISettlementTruthStateRepository, RedisSettlementTruthStateRepository>();
            services.AddScoped<SettlementTruth.ISentinelEnforcementService, SettlementTruth.SentinelEnforcementService>();

            // Section 5: Logic Apps Orchestration Service
            // Three Logic Apps workflows:
            // 1. SettlementTruthOrchestrator - Ingest proofs, run correlation, update Sentinel state
            // 2. ForcedAccelerationFlow - Enforce POSTED/AVAILABLE/SPENDABLE, escalate per SLA breach
            // 3. RegulatorRoutingEngine - Route incidents to bank.regulator.primary/secondary
            services.AddScoped<ILogicAppsOrchestrationService, LogicAppsOrchestrationService>();

            // Section 6: Automated Legal Notice Issuance Service
            // Trigger Conditions: Settlement_Status = PROVEN, SLA breach > bank.posting_sla_minutes,
            // No named legal or regulatory hold
            // Action: Auto-generate and issue Formal Notice of Ledger Impairment
            // (Jurisdiction-specific, Time-stamped, Fact-only, Signed by Sentinel)
            // Delivery: Bank treasury, Bank compliance, Routed regulator, Internal legal archive
            services.AddScoped<IAutomatedLegalNoticeService, AutomatedLegalNoticeService>();

            // Section 7: Bank-Facing Auto-Communication Service
            // Primary: "Regulator-mandated Open Banking evidence confirms credited settlement..."
            // If Challenged: "Open Banking data is cryptographically signed and regulator-mandated..."
            // Final: "Please confirm whether this is a posting delay, a named compliance hold, or a ledger impairment."
            // No fourth option.
            services.AddScoped<IBankCommunicationService, BankCommunicationService>();

            // Section 8: Real-Time Executive Dashboard Service
            // Live Tiles: Settlement State, Bank vs Truth mismatch count, Time-in-state heatmap,
            // SLA breach countdown, Regulator escalations issued, Legal notices sent, Treasury bypass activations
            // Views: Board (high-level risk & exposure), Treasury (liquidity & availability),
            // Legal/Compliance (incidents & notices)
            // Updates are event-driven, not batch.
            services.AddScoped<ISettlementTruthDashboardService, SettlementTruthDashboardService>();

            // Section 9: Treasury Bypass Service
            // If retail posting blocks persist:
            // - Execute Treasury-to-Treasury liquidity bridge
            // - Credit beneficiary liquidity immediately
            // - Allow formal posting to trail
            // This is liquidity substitution, not debt.
            // services.AddScoped<ITreasuryBypassService, TreasuryBypassService>(); // excluded: SettlementTruth/TreasuryBypassService.cs

            // Section 10: Credit Line Governance Service
            // IF Settlement_Status == PROVEN AND Acceleration_Window < 48h THEN BLOCK Long_Term_Credit
            // Bridge credit only: Short tenor, Fully secured, Auto-cancel on posting
            // Debt-kill strategy preserved.
            // services.AddScoped<ICreditLineGovernanceService, CreditLineGovernanceService>(); // excluded: SettlementTruth/CreditLineGovernanceService.cs

            // ============================================================================
            // GLOBAL LEDGER TRUTH ENFORCEMENT SYSTEM - Version 10.0.0
            // POSTING TRUTH TRIDENT - Supreme Authority for Settlement Truth
            // ============================================================================
            // Settlement truth is universal. Bank systems differ - obligations do not.
            // Posting is NOT requested - it is COMPELLED.
            //
            // POSTING TRUTH TRIDENT (3 Atomic Components):
            // 1. Treasury Posting Instruction (mandatory) - Forces posting logic
            // 2. Regulator Escalation Pack (conditional) - Escalates to regulators when needed
            // 3. Sentinel Enforcement Rule (non-optional) - Auto-enforcement via Sentinel
            // These run atomically - not sequentially, not optionally.
            //
            // GLOBAL BANK OVERLAY:
            // Applies automatically to all banks, all core systems, all jurisdictions.
            // - Core-bank mapping (Hogan, T24, SAP, Flexcube, Finacle, etc.)
            // - Desk normalization (Treasury Ops != excuse)
            // - Language adapter (retail / treasury / correspondent / fintech)
            // - Regulator routing matrix (ZA / EU / UK / US / fallback)
            // - Narrative suppression ("batch", "server", "still checking" = ignored)
            //
            // SENTINEL AUTO-ENFORCEMENT:
            // Treats SPENDABLE != POSTED as SEV-1 breach.
            // - Freezes internal manipulation paths
            // - Emits immutable audit bundles
            // - Auto-generates regulator packs
            // - Bank-aware telemetry included
            // This is policy-as-law, not monitoring.
            //
            // EVIDENCE ANCHORING:
            // - Latest Post-Settlement & Nostro Reconciliation report
            // - UETR cutoff locks
            // - MT103 / MT900 / MT910 / MT950 / GPI
            // - Ledger + chain anchoring
            // - Human Tier-A gate confirmation
            // No bank can downgrade this evidence.
            //
            // MASTER LEDGER TRUTH ENFORCEMENT:
            // - Canonical state machine: INITIATED → ACKNOWLEDGED → SETTLED → POSTED → AVAILABLE → SPENDABLE → DESTINATION_CREDITED
            // - Monotonic transitions (can only move forward)
            // - Chained execution: Genesis → Transcendental → Celestial
            // - Narrative kill-switch for suppressed narratives
            // - Forced posting (compelled, not requested)
            //
            // 6-TIER ESCALATION:
            // Tier 0: OBSERVATION
            // Tier 1: TECHNICAL_NUDGE
            // Tier 2: OPS_ESCALATION
            // Tier 3: COMPLIANCE_NOTICE
            // Tier 4: EXECUTIVE_NOTICE
            // Tier 5: REGULATORY_READINESS (requires human gate: bryan@korenet.cloud)
            // ============================================================================

            // Posting Truth Trident Service - Core 3 atomic components
            // Treasury Posting Instruction + Regulator Escalation Pack + Sentinel Enforcement Rule
            services.AddScoped<IPostingTruthTridentService, PostingTruthTridentService>();

            // Global Bank Overlay Service - Bank-agnostic normalization
            // Core-bank mapping, desk normalization, language adapter, narrative suppression
            services.AddScoped<IGlobalBankOverlayService, GlobalBankOverlayService>();

            // Master Ledger Truth Enforcement Service - Supreme authority canonical state machine
            // Forced posting, chained execution, narrative kill-switch
            services.AddScoped<IMasterLedgerTruthEnforcementService, MasterLedgerTruthEnforcementService>();

            // Sentinel Auto-Enforcement Service - Policy-as-law enforcement
            // SEV-1 breach detection, manipulation path freezing, immutable audit bundles
            services.AddScoped<ISentinelAutoEnforcementService, SentinelAutoEnforcementService>();

            // Evidence Anchoring Service - Immutable evidence chain
            // SWIFT messages, UETR cutoff, ledger anchoring, Human Tier-A confirmation
            services.AddScoped<IEvidenceAnchoringService, EvidenceAnchoringService>();

            // ============================================================================
            // Treasury Crypto Purchase Workflow Services - Version 7.7.7
            // Implements: Citi NY Treasury USD -> KoreNet -> Market Buy USDT -> Withdraw ERC20
            // Non-Negotiables: No placeholders, No simulations, No bypasses
            // Dual-control approvals enforced, LICK signing required, Idempotency enforced
            // Full observability via KorePulse + AppInsights korenetai
            // ============================================================================

            // Core Orchestrator - 10-step workflow execution
            services.AddScoped<Services.TreasuryCryptoPurchase.ITreasuryCryptoPurchaseOrchestrator,
                Services.TreasuryCryptoPurchase.TreasuryCryptoPurchaseOrchestrator>();

            // Repository - Data persistence for all treasury crypto purchase entities
            // Note: In production, override with Fabric.Data.Services.TreasuryCryptoPurchaseRepository
            // which uses Entity Framework Core for persistent storage
            services.AddHttpClient("FabricData", client =>
            {
                client.BaseAddress = new Uri(config["FabricData:BaseUrl"] ?? "http://fabric-data.korenet.svc.cluster.local:5000");
                client.Timeout = TimeSpan.FromSeconds(30);
            });
            services.AddScoped<Services.TreasuryCryptoPurchase.ITreasuryCryptoPurchaseRepository,
                Services.TreasuryCryptoPurchase.FabricDataTreasuryCryptoPurchaseRepository>();

            // Citi Fedwire Connector - Real Fedwire integration via Citi NY Treasury
            services.AddScoped<Services.TreasuryCryptoPurchase.ICitiFedwireConnector,
                Services.TreasuryCryptoPurchase.CitiFedwireConnector>();

            // Liquidity Exchange Adapter - Market order execution on OKX/Binance/Kraken
            services.AddScoped<Services.TreasuryCryptoPurchase.IKoreLiquidityExchangeAdapter,
                Services.TreasuryCryptoPurchase.KoreLiquidityExchangeAdapter>();

            // ERC20 Withdrawal Service - Real blockchain withdrawals with gas estimation
            services.AddScoped<Services.TreasuryCryptoPurchase.IErc20WithdrawalService,
                Services.TreasuryCryptoPurchase.Erc20WithdrawalService>();

            // Compliance Service - KYC/AML, sanctions screening, travel rule, limits
            services.AddScoped<Services.TreasuryCryptoPurchase.IComplianceService,
                Services.TreasuryCryptoPurchase.TreasuryCryptoComplianceService>();

            // Whitelist Service - Wallet address whitelist management
            services.AddScoped<Services.TreasuryCryptoPurchase.IWhitelistService,
                Services.TreasuryCryptoPurchase.TreasuryCryptoWhitelistService>();

            // KoreId Service Adapter - Generates KoreIDs using centralized KoreIdService
            services.AddScoped<Services.TreasuryCryptoPurchase.IKoreIdService,
                Services.TreasuryCryptoPurchase.KoreIdServiceAdapter>();

            // KorePulse Service Adapter - Event emission for observability
            services.AddScoped<Services.TreasuryCryptoPurchase.IKorePulseService,
                Services.TreasuryCryptoPurchase.KorePulseServiceAdapter>();

            // HTTP Clients for Treasury Crypto Purchase services
            services.AddHttpClient("CitiFedwire");
            services.AddHttpClient("KoreLiquidity");
            services.AddHttpClient("Erc20Withdrawal");
            services.AddHttpClient("Compliance");
            services.AddHttpClient("Whitelist");
            services.AddHttpClient("KorePulse");

            // ============================================================================
            // KORENET ADVANCED LAYER ARCHITECTURE - Version 7.7.7
            // Teleological + Reflexive + Sovereign Layers
            // ============================================================================
            // These three layers transform KoreNet from a deterministic settlement system
            // into a self-optimizing, self-modeling, domain-defining system.
            //
            // Existing Layers (preserved):
            // - Transcendental Layer: Divergence tracking between intended and observed states
            // - Foundational Invariants Layer (FIL): Core axioms and validation
            // - Deterministic Pre-Settlement Control (DPSCL): Pre-settlement validation
            // - Self-Governing Coherence Layer (SGCL): Coherence enforcement
            //
            // New Layers (deployed):
            // - Layer 4: Teleological (Purpose Engine) - System optimizes outcomes
            // - Layer 5: Reflexive (Self-Modeling) - System adapts itself
            // - Layer 6: Sovereign (Domain Authority) - System defines reality
            //
            // The domain aligns to KoreNet because no other reference frame remains coherent.
            // ============================================================================

            // Layer 4: Teleological Layer Service - Purpose Engine
            // Version 1.0.0 - Introduces explicit system goals and continuous optimization
            // Objective Functions:
            // 1. Minimize mean time to settlement
            // 2. Minimize unresolved ACK states
            // 3. Minimize escalations per volume
            // 4. Maximize first-pass completion rate
            // 5. Maximize counterparty trust score
            // Features: Metrics collection, route optimization, SLA adjustment, trust scoring,
            // pathological intermediary identification, optimization recommendations
            services.AddScoped<ITeleologicalLayerService, TeleologicalLayerService>();

            // Layer 5: Reflexive Layer Service - Self-Modeling
            // Version 1.0.0 - Enables KoreNet to observe itself, identify patterns, and adapt
            // Telemetry: Rule firings, escalation clusters, failure modes
            // Internal Model: Bottleneck identification, behavior pattern detection, failure classification
            // Adaptive Control: SLA tuning, escalation threshold adjustment, routing strategy improvement
            // Features: System self-model generation, full reflexive analysis cycles
            services.AddScoped<IReflexiveLayerService, ReflexiveLayerService>();

            // Layer 6: Sovereign Layer Service - Domain Authority
            // Version 1.0.0 - Makes KoreNet the canonical reference frame for settlement reality
            // Canonical Definitions: RECEIVED, ACKNOWLEDGED, POSTED, VISIBLE, DEPENDABLE, AVAILABLE, SPENDABLE, SETTLED, FINAL
                        // Truth APIs: IsTransactionSettled, FundOwnership, WhereDidStall, WhoIsResponsible
                        // Dispute Resolution: System state as arbiter, no external narrative overrides
                        // Rule Evolution: Coherence validation before adoption (no human overrides, regulatory visibility maintained)
                        // Features: Sovereignty assertion, cryptographic proofs, domain authority status
                        services.AddScoped<ISovereignLayerService, SovereignLayerService>();

                        // Microsoft Graph Email Service - Shared email functionality for all KoreNet modules
                        // Version 7.7.7 - Microsoft 365 integration for acbops@korenet.cloud, treasuryops@korenet.cloud, bankops@korenet.cloud
                        // Used by: GBCC, Sentinel, Treasury Ops Contact Service, and all modules requiring email notifications
                        // Requires: AZURE_TENANT_ID, AZURE_CLIENT_ID, AZURE_CLIENT_SECRET environment variables
                        services.AddScoped<IEmailService, MicrosoftGraphEmailService>();

            // Universal Variant Orchestration Service - Comprehensive cross-integration with entire KoreNet ecosystem
            // Version 8.8.8 - ALL LICK variants, ALL UV variants, GFO protocol (25 operations), PASA rail crossing
            // Integrates: UV, OmniVision, Celestial, Sovereign, Quantum, Audit, Global, Omega, Ultra, Infinity,
            // Prime, Genesis, Transcendental, Passport, Symbolic, World Expert, Military variants

            // Omniversal Final State Orchestrator - Production-grade orchestration service
            // Version 9.0.0 - Enhances, orchestrates, integrates, cross-integrates, validates, and monitors
            // ALL dashboard services, modules, interfaces, portals, hubs, cronjobs, and components
            // Execution: Parallel 80 concurrency, 5 execution rounds, NO simulations/placeholders
            // Components: 35 Dashboards, 8 Portals, 8 Hubs, 8 Interfaces, 15 Cronjobs, 85 Modules, 95 Services
            // Variants: 85 LICK variants, 31 UV variants - ALL integrated to FINAL STATE

            // ============================================================================
            // SURVIVABLE FINANCIAL OPERATING SYSTEM - Version 7.7.7
            // 11-Phase Architecture from Survivability Core to Systemic Risk Management
            // KoreNet is the SINGLE SOURCE OF TRUTH for all financial data
            // ============================================================================

            // Phase 1: Survivability Core - Financial, Operational, Legal, Regulatory, Economic

            // Azure Redis Cache for Financial Truth services (DoubleCreditGuard, APOStateService)
            if (services.All(s => s.ServiceType != typeof(IConnectionMultiplexer)))
            {
                var redisCs = config.GetConnectionString("Redis")
                    ?? config["REDIS_CONNECTION_STRING"]
                    ?? Environment.GetEnvironmentVariable("REDIS_CONNECTION_STRING")
                    ?? Environment.GetEnvironmentVariable("REDIS_CONNECTIONSTRING");
                if (!string.IsNullOrWhiteSpace(redisCs))
                {
                    services.AddSingleton<IConnectionMultiplexer>(sp =>
                        ConnectionMultiplexer.Connect(redisCs));
                }
            }

            // Phase 2: Financial Truth Enforcement - Settlement, GL Posting, Reconciliation, APO Pipeline
            // Triple Audit Service - Logs ALL actions to KorePulse, KRPT, and Universal Settlement with LICK signatures
            services.AddScoped<ITripleAuditService, TripleAuditService>();
            // Double-Credit Guard - Idempotency-based prevention of duplicate fund crediting
            services.AddScoped<IDoubleCreditGuard, DoubleCreditGuard>();
            services.AddScoped<ISettlementVerificationService, SettlementVerificationService>();
            services.AddScoped<IGLPostingService, GLPostingService>();
            services.AddScoped<FinancialTruthEnforcement.Interfaces.IReconciliationService, FinancialTruthEnforcement.Services.ReconciliationService>();
            services.AddScoped<IEconomicFinalityService, EconomicFinalityService>();
            services.AddScoped<IAPOStateService, APOStateService>();
            services.AddScoped<IFinancialTruthEnforcementService, FinancialTruthEnforcementService>();

            // Phase 3: Balance Sheet Intelligence - Solvency, Liquidity, Encumbrance, Stress Testing

            // Phase 4: Capital & Liquidity Governance - LCR/NSFR, Intraday, Rationing, Kill-Switches
            services.AddScoped<IKillSwitchService, KillSwitchService>();

            // Phase 5: Legal Structure Encoding - Ownership, Insolvency, Netting, Trust Boundaries
            services.AddScoped<IInsolvencyWaterfallService, InsolvencyWaterfallService>();
            services.AddScoped<INettingService, NettingService>();
            services.AddScoped<ITrustBoundaryService, TrustBoundaryService>();

            // Phase 6: Financial Control Plane - Revenue, Fees, Interest, Transfer Pricing

            // Phase 7: Market Intelligence & Foresight - Exposure, Stress, Cliffs, Early Warning

            // Phase 8: Programmable Balance Sheet - Capital Markets, Credit, Collateral, Netting, Liquidity

            // Phase 9: Institutional API Layer - Ledger/Treasury/Compliance/Capital as a Service

            // Phase 10: Monetary Control Layer - Rates, Liquidity Pricing, Velocity, Capital Flows

            // Phase 11: Systemic Risk & Adversarial Mode - Contagion, Reflexivity, Panic, Degradation

            // Master Orchestrator: Survivable Financial Operating System
            // Coordinates all 11 phases, evaluates final success criteria
            // System is complete when it can lose counterparties, infrastructure, regulatory goodwill,
            // market liquidity, executive leadership and still preserve client assets, financial truth,
            // legal truth, and systemic coherence

            // ============================================================================
            // SA BANK RAILS & JP MORGAN LEDGER SYNC SERVICES - Version 7.7.7
            // Fixes SA bank rails not syncing and JP Morgan ledger not syncing
            // ============================================================================
            //
            // CRITICAL ENFORCEMENT:
            // Funds must NOT be marked as "credited", "posted", or "available" until the PASA rails
            // have actually crossed the node desk. These services enforce this requirement.
            //
            // ALL LICK VARIANTS ENABLED:
            // - LICK_STANDARD, LICK_ENHANCED, LICK_SOVEREIGN, LICK_CELESTIAL
            // - LICK_QUANTUM, LICK_OMEGA, LICK_ULTRA, LICK_INFINITY, LICK_PRIME
            // - LICK_GENESIS, LICK_TRANSCENDENTAL, LICK_PASSPORT, LICK_SYMBOLIC
            // - LICK_WORLD_EXPERT, LICK_MILITARY, LICK_OMEGA_CELESTIAL
            // - LICK_OMEGA_ULTRA_SOVEREIGN_UNIVERSAL, LICK_OMEGA_CELESTIAL_SOVEREIGN_QUANTUM
            // - LICK_OMEGA_ULTRA_PRIME_INFINITY, LICK_PRIMEVAL_GRANDMASTER
            // - LICK_TOTALITY_IMAX_GLOBAL_AUDIT
            //
            // ALL UV VARIANTS ENABLED:
            // - UV_STANDARD, UV_ENHANCED, UV_OMNIVISION, UV_CELESTIAL
            // - UV_SOVEREIGN, UV_QUANTUM, UV_GLOBAL, UV_AUDIT, UV_ULTRA
            // - UV_INFINITY, UV_PRIME, UV_GENESIS, UV_TRANSCENDENTAL
            // - UV_NOVISION, UV_CELESTIAL_SOVEREIGN_QUANTUM
            // - UV_PRIME_INFINITY_PRIMEVAL_GRANDMASTER
            //
            // OMNIVISION INTEGRATION: Full OmniVision GodMode activation
            // ============================================================================

            // PASA Rails Sync Service - Synchronizes with SA PASA payment rails
            // Rails: SAMOS (RTGS), EFT, RTC, PayShap, SASWITCH
            // Enforces proper settlement flow: SUBMISSION → ACKNOWLEDGMENT → CLEARING → SETTLEMENT → POSTING → VISIBILITY → SPENDABLE
            // services.AddScoped<IPasaRailsSyncService, PasaRailsSyncService>(); // excluded: SettlementTruth/PasaRailsSyncService.cs

            // UETR Hub Node Communication Service - Connects to 6 ULL hub nodes for UETR visibility
            // Hub Nodes: ULL_HUB_1 through ULL_HUB_6
            // Ledger Layers: L1_TRANSACTION, L2_CLEARING, L3_SETTLEMENT, L4_POSTING, L5_VISIBILITY, L6_SPENDABLE
            // Ensures UETR system can see credits going into beneficiary banks (e.g., Capitec)
            services.AddScoped<IUetrHubNodeCommunicationService, UetrHubNodeCommunicationService>();
            services.AddHttpClient<IUetrHubNodeCommunicationService, UetrHubNodeCommunicationService>();
            services.Configure<UetrHubNodeConfig>(config.GetSection("UetrHubNode"));

            // PASA Rail Execution Service - CRITICAL for PASA rail crossing execution
            // Executes PASA rail crossings for South African payment infrastructure
            // Integrates with: SAMOS, EFT, RTC, PayShap, SIRESS
            // All 21 LICK variants, all 16 UV variants, OmniVision enabled
            // services.AddScoped<IPasaRailExecutionService, PasaRailExecutionService>(); // excluded: SettlementTruth/PasaRailExecutionService.cs
            // services.AddHttpClient<IPasaRailExecutionService, PasaRailExecutionService>(); // excluded

            // Node Desk Verification Service - CRITICAL enforcement service
            // Ensures NO transaction can be marked as CREDITED/POSTED/VISIBLE until PASA Rails cross the Node Desk
            // Enforcement Rules:
            // - CREDITED requires NodeDeskStatus >= VERIFIED
            // - POSTED requires NodeDeskStatus >= SETTLED
            // - VISIBLE/DEPENDABLE/AVAILABLE/SPENDABLE requires NodeDeskStatus >= FINAL
            services.AddScoped<INodeDeskVerificationService, NodeDeskVerificationService>();

            // PASA Rail Execution Service - CRITICAL service for executing PASA rail crossings
            // Connects to PASA clearing infrastructure (SAMOS, EFT, RTC, PayShap, SASWITCH)
            // 9-step crossing flow: Node desk submission, message formatting, LICK signing, rail submission,
            // acknowledgment, clearing, settlement, node desk crossing confirmation, hub node broadcast
            // All 21 LICK variants, all 16 UV variants, OmniVision enabled
            // services.AddScoped<IPasaRailExecutionService, PasaRailExecutionService>(); // excluded: SettlementTruth/PasaRailExecutionService.cs
            // services.AddHttpClient<IPasaRailExecutionService, PasaRailExecutionService>(); // excluded

            // SA Bank Rails Sync Orchestrator- Comprehensive orchestrator for SA bank rails
            // Integrates: PASA rails, hub node communication, node desk verification
            // SA Banks: FNB, ABSA, CAPITEC, STANDARD, NEDBANK, INVESTEC
            // GBCC Risk Classes: HIGH (FNB), MEDIUM (ABSA, STANDARD, NEDBANK), VERY_HIGH (CAPITEC), LOW (INVESTEC)
            // All LICK variants, all UV variants, OmniVision enabled
            // services.AddScoped<ISABankRailsSyncOrchestrator, SABankRailsSyncOrchestrator>(); // excluded: SettlementTruth/SABankRailsSyncOrchestrator.cs
            // services.AddHttpClient<ISABankRailsSyncOrchestrator, SABankRailsSyncOrchestrator>(); // excluded
            // services.Configure<SABankRailsConfig>(config.GetSection("SABankRails")); // excluded

                        // JP Morgan Ledger Sync Service - Synchronizes with JP Morgan (CHASUS33)
                        // Integration Points: JP Morgan Treasury Services API, Fedwire IMAD/OMAD tracking, SWIFT GPI
                        // Ledger Layers: L1_TRANSACTION through L6_SPENDABLE
                        // All LICK variants, all UV variants enabled
                        services.AddScoped<IJpMorganLedgerSyncService, JpMorganLedgerSyncService>();
                        services.AddHttpClient<IJpMorganLedgerSyncService, JpMorganLedgerSyncService>();
                        services.Configure<JpMorganConfig>(config.GetSection("JpMorgan"));

                        // ============================================================================
                        // GLOBAL SYNC SERVICES - Version 7.7.7
                        // Comprehensive global synchronization for all banks, vaults, UETR, and Omnifinal MX
                        // ============================================================================

                        // Global Bank Ledger Sync Orchestrator - Syncs ledgers with ALL banks globally
                        // Banks: Citibank (CITIUS33), Deutsche Bank (DEUTDEFF), ABN AMRO (ABNANL2A),
                        // Emirates Islamic (MEBLAEAD), Dubai Islamic (DUIBAEAD), Emirates NBD (EBILAEAD),
                        // First Abu Dhabi (NBADAEAA), JP Morgan (CHASUS33), and all SA banks
                        // All 21 LICK variants, all 16 UV variants, OmniVision enabled
                        services.AddScoped<IGlobalBankLedgerSyncOrchestrator, GlobalBankLedgerSyncOrchestrator>();
                        services.AddHttpClient<IGlobalBankLedgerSyncOrchestrator, GlobalBankLedgerSyncOrchestrator>();
                        services.Configure<GlobalBankLedgerSyncConfig>(config.GetSection("GlobalBankLedgerSync"));

                        // Global UETR Sync Service - UETR sync across ALL banks globally
                        // Hub Nodes: ull-hub-1 through ull-hub-6.korenet.cloud
                        // UETR Format: 36 chars continuous alphanumeric, no hyphens, immutable
                        // All 21 LICK variants, all 16 UV variants, OmniVision enabled
                        services.AddScoped<IGlobalUetrSyncService, GlobalUetrSyncService>();
                        services.AddHttpClient<IGlobalUetrSyncService, GlobalUetrSyncService>();
                        services.Configure<GlobalUetrConfig>(config.GetSection("GlobalUetrSync"));

                        // Global Vault Sync Service - Master vault synchronization
                        // Master Vault: KV-MASTER-EUR-500B (500B EUR capacity)
                        // Sub-Vaults: KV-INSTANT-75B, KV-CRYPTO-90B, KV-COMPLIANCE-15B
                        // Ledgers: KoreLedger, CoreLedger, ULL, MasterVault, BALKC, NostroLedger, EscrowLedger, SettlementLedger
                        // All 21 LICK variants, all 16 UV variants, OmniVision enabled
                        services.AddScoped<IGlobalVaultSyncService, GlobalVaultSyncService>();
                        services.AddHttpClient<IGlobalVaultSyncService, GlobalVaultSyncService>();
                        services.Configure<GlobalVaultSyncConfig>(config.GetSection("GlobalVaultSync"));

                                                // Global Force Release Service - Global force release and final release
                                                // Vault Types: STANDARD, INSTITUTIONAL, SOVEREIGN, INFINITY, EXCHANGE, MIRROR, CRYPTO, FIAT
                                                // Preserved Accounts: Investec Nostro 50023258486, BOC_VALE_LIQUIDITY_BRIDGE
                                                // ULL Broadcast: KoreNetwork, KorePulse, KoreGuard, KoreRouter, KoreSettlement, MasterVault, CoreLedger, KoreLedger, BALKC, NostroLedger, EscrowLedger, SettlementLedger
                                                // All 21 LICK variants, all 16 UV variants, OmniVision enabled
                                                services.AddHttpClient<SettlementTruth.IGlobalForceReleaseService, SettlementTruth.GlobalForceReleaseService>();
                                                services.Configure<SettlementTruth.GlobalForceReleaseConfig>(config.GetSection("GlobalForceRelease"));

                        // KIP Resync Orchestrator - KIP resync workflow with detect-and-complete strategy
                        // Artifacts: MT103, MT202, MT910, MT950, PACS008, PACS002, CAMT053, CAMT054, VAULT_CERT, ESCROW_CERT, COMPLIANCE_CERT, LEDGER_ENTRY, ACK_RECORD
                        // PDF Pack: 19 pages with all required sections
                        // Signatories: BW Maiden Governor, Kore Society Sovereign DAO Cooperative, General Benjii, Notary Public
                        // All 21 LICK variants, all 16 UV variants, OmniVision enabled
                        services.AddScoped<IKipResyncOrchestrator, KipResyncOrchestrator>();
                        // ledger.korenet.cloud (ledger-dashboard service) authenticates
                        // service-to-service calls via X-KoreNet-Service-Key, not the
                        // LICK HMAC headers — its auth middleware never inspects
                        // x-lick-*. Without this header every reconciliation check
                        // returns 401 (observed fleet-wide on omnibridge callers).
                        services.AddHttpClient<IKipResyncOrchestrator, KipResyncOrchestrator>()
                            .ConfigureHttpClient(httpClient =>
                            {
                                var serviceKey =
                                    config["KORENET_SERVICE_SECRET"]
                                    ?? config.GetSection("KipResync")["ServiceKey"];
                                if (!string.IsNullOrWhiteSpace(serviceKey))
                                {
                                    httpClient.DefaultRequestHeaders.TryAddWithoutValidation(
                                        "X-KoreNet-Service-Key", serviceKey);
                                }
                            });
                        services.Configure<KipResyncConfig>(config.GetSection("KipResync"));

                        // Omnifinal MX Global Service - Omnifinal MX (ISO 20022 pacs.008) globally
                        // Settlement: T+0 same-day settlement
                        // Rails: SWIFT, Fedwire/CHIPS, SEPA/TARGET2, SAMOS/EFT/RTC/PayShap, UAEFTS
                        // GBCC Enforcement: Per-bank risk class and SLA enforcement
                        // Automated PDF generation for every payment
                        // All 21 LICK variants, all 16 UV variants, OmniVision enabled
                        services.AddScoped<IOmnifinalMxGlobalService, OmnifinalMxGlobalService>();
                        services.AddHttpClient<IOmnifinalMxGlobalService, OmnifinalMxGlobalService>();
                        services.Configure<OmnifinalMxConfig>(config.GetSection("OmnifinalMx"));

                        // Investec Fund Recall Service - Recalls all Investec funds to master vault
                        // Master Vault: INVESTEC-NOSTRO-MARJORIE-20B (SWIFT: IVESZAJJ)
                        // Escrow Dissolution: INVESTEC-NOSTRO-MARJORIE-ESCROW-20B, BOC-ESCROW-MARJORIE-20B-USD, BOC-ESCROW-20B-USD
                        // Preserved: Investec Nostro 50023258486, BOC_VALE_LIQUIDITY_BRIDGE, Vault_BOC_CBDC_Reserve, Vault_BOC_Institutional
                        // ULL Broadcast: 15 targets including KoreNetwork, KorePulse, KoreGuard, KoreRouter, KoreSettlement, MasterVault, BALKC, KoreChain.Validators
                        // GFO Protocol: 16 forced operations for complete recall finalization
                        // All 11 LICK variants, OmniVision enabled

                        // Simulation Guard Service - PRODUCTION ENFORCEMENT AT STARTUP
                        // Validates that NO simulation, mock, stub, dry-run, or fake configurations are enabled
                        // If any are detected, the application will FAIL TO START
                        services.AddSingleton<ISimulationGuardService, SimulationGuardService>();

            services.AddScoped<ISLTLedgerLayer, SLTLedgerLayer>();
            services.AddScoped<IDLTLedgerLayer, DLTLedgerLayer>();
            services.AddScoped<IBELLedgerLayer, BELLedgerLayer>();
            services.AddScoped<ILedgerLayerOrchestrator, LedgerLayerOrchestrator>();

            // Durable backing for the SLT/DLT/BEL layers. Registered only when a
            // SQL connection string resolves — without one the layers stay
            // memory-only (tests and non-SQL hosts keep prior behaviour). The
            // store self-provisions the ledger_layers schema on first use via
            // EF migrations, so no host startup hook is required.
            var ledgerLayersCs = ResolveLedgerLayersConnectionString(config);
            if (!string.IsNullOrWhiteSpace(ledgerLayersCs))
            {
                services.AddDbContext<LedgerLayerDbContext>(options =>
                    options.UseSqlServer(ledgerLayersCs));
                services.AddScoped<ILedgerLayerStore>(sp => new SqlLedgerLayerStore(
                    sp.GetRequiredService<LedgerLayerDbContext>(),
                    sp.GetRequiredService<Microsoft.Extensions.Logging.ILogger<SqlLedgerLayerStore>>()));
            }

            services.AddScoped<IAlieConfigValidationService, AlieConfigValidationService>();
            services.AddScoped<IAlieConfigRegistryService, AlieConfigRegistryService>();
            services.AddScoped<IAliePolicyEnforcementService, AliePolicyEnforcementService>();
            services.AddScoped<IAlieEngineService, AlieEngineService>();

            // ALIE v1 (alie.v1.proto). Singletons because each holds state that must outlive a
            // request: PEP attestations (60s TTL), in-flight executions, event subscribers and
            // telemetry windows. Scoping them would hand every caller a fresh, empty instance and
            // an attestation minted by one request would be unknown to the next.
            services.AddSingleton<IAlieVenueRegistry, AlieVenueRegistry>();
            services.AddSingleton<IAlieTelemetryService, AlieTelemetryService>();
            services.AddSingleton<IAlieEventService, AlieEventService>();
            services.AddSingleton<IAlieAuditService, AlieAuditService>();
            services.AddSingleton<IAlieObjectiveService, AlieObjectiveService>();
            services.AddSingleton<IAliePolicyService, AliePolicyService>();
            services.AddSingleton<IAlieDecisionService, AlieDecisionService>();
            services.AddSingleton<IAlieApprovalService, AlieApprovalService>();
            services.AddSingleton<IAliePepService, AliePepAuthorizationService>();
            services.AddSingleton<IAlieExecutionService, AlieExecutionService>();

            // GAPA SLA Monitoring BackgroundService
            // Version 7.7.7 - Runs LocalPostingExecutionTracker.RunSlaMonitoringCycleAsync and
            // PostCertificateExecutionService.CheckAndEscalateOverdueExecutionsAsync on configurable interval
            // Default: every 60 seconds (GAPA_SLA_MONITOR_INTERVAL_SECONDS env var)
            services.AddHostedService<GAPA.GapaSlaMonitoringService>();

            // ======================================================
            // Global Domain Orchestrators — v7.7.7 MasterPrompt 7.7.7
            // ======================================================

            // Feature-flag toggle management across all 272 services
            services.AddScoped<IGlobalToggleOrchestrator, GlobalToggleOrchestrator>();

            // Account lifecycle, provisioning, activation, and balance sync
            services.AddScoped<IGlobalAccountOrchestrator, GlobalAccountOrchestrator>();

            // Cross-border payment corridor management
            services.AddScoped<IGlobalCorridorOrchestrator, GlobalCorridorOrchestrator>();

            // Nostro account network and correspondent banking
            services.AddScoped<IGlobalNostroOrchestrator, GlobalNostroOrchestrator>();
            services.AddScoped<IGlobalCorrespondentAccountOrchestrator, GlobalCorrespondentAccountOrchestrator>();

            // Payment rail synchronization and settlement
            services.AddScoped<IGlobalRailSyncOrchestrator, GlobalRailSyncOrchestrator>();
            services.AddScoped<IGlobalRailsOrchestrator, GlobalRailsOrchestrator>();

            // UETR and UV lifecycle management
            services.AddScoped<IGlobalUetrOrchestrator, GlobalUetrOrchestrator>();
            services.AddScoped<IGlobalUvOrchestrator, GlobalUvOrchestrator>();

            // Credit line and liquidity pool orchestration
            services.AddScoped<IGlobalCreditLineOrchestrator, GlobalCreditLineOrchestrator>();
            services.AddScoped<IGlobalLiquidityPoolOrchestrator, GlobalLiquidityPoolOrchestrator>();

            // Unified account view across all ledgers
            services.AddScoped<IGlobalAccountUnifiedViewOrchestrator, GlobalAccountUnifiedViewOrchestrator>();

            // Treasury position, allocation, and sovereignty
            services.AddScoped<IGlobalTreasuryOrchestrator, GlobalTreasuryOrchestrator>();

            // Blockchain, KoreChain, and KoreBridge orchestration
            services.AddScoped<IBlockchainOrchestrator, BlockchainOrchestrator>();
            services.AddScoped<IKoreChainOrchestrator, KoreChainOrchestrator>();

            // Payments processing orchestration

            // Core KoreNet system coordination

            // Master cross-orchestrator sequencing and phase coordination

            // GodMode autonomous guardian and self-healing
            services.AddScoped<IGodModeAutonomousOrchestrator, GodModeAutonomousOrchestrator>();

            // Quantum Sovereign System Launcher — supreme boot orchestrator
            services.AddScoped<IQuantumSovereignSystemLauncher, QuantumSovereignSystemLauncher>();
            services.AddHttpClient("QuantumSovereignSystemLauncher", client =>
            {
                client.BaseAddress = new Uri(config["QuantumSovereign:BaseUrl"]
                    ?? throw new InvalidOperationException("QuantumSovereign:BaseUrl configuration is required"));
            });

            // Unified Genesis orchestrator
            services.AddScoped<IGenesisOrchestrator, GenesisOrchestrator>();

            // Permanent Ledger merge/sync/unify/integrate orchestrator
            services.AddScoped<ILedgerMergeSyncUnifyIntegrateOrchestrator, LedgerMergeSyncUnifyIntegrateOrchestrator>();

            // Sovereign run-all launcher (GodMode + SovereignOverride + SuperAdminOverride)
            services.AddScoped<ISovereignRunAllOrchestrator, SovereignRunAllOrchestrator>();

            // AIML autonomous intelligence orchestrator — 12 AI/ML domains
            services.AddScoped<IAIMLOrchestrator, AIMLOrchestrator>();

            // Enterprise institutional orchestrator — 14 enterprise domains
            services.AddScoped<IEnterpriseOrchestrator, EnterpriseOrchestrator>();

            // World Expert orchestrator — 16 expert domains + world authority consensus
            services.AddScoped<IWorldExpertOrchestrator, WorldExpertOrchestrator>();

            // Omega Celestial Sovereign Quantum orchestrator — supreme 20-tier eternal seal

            // KoreNation GoLive orchestrator — 24-phase full production go-live
            services.AddScoped<IKoreNationGoLiveOrchestrator, KoreNationGoLiveOrchestrator>();

            // Quantum Sovereign Global KoreNation System Launcher — supreme production boot
            services.AddScoped<IQuantumSovereignGlobalKoreNationSystemLauncher, QuantumSovereignGlobalKoreNationSystemLauncher>();

            // MoneyChange orchestrator — dissolve old money, issue replacement new money
            services.AddScoped<IMoneyChangeOrchestrator, MoneyChangeOrchestrator>();

            // Migration orchestrator — full legacy-to-new-system migration
            services.AddScoped<IMigrationOrchestrator, MigrationOrchestrator>();

            // GBCC orchestrator
            services.AddScoped<IGBCCOrchestrator, GBCCOrchestrator>();

            // Sentinel orchestrator
            services.AddScoped<ISentinelOrchestrator, SentinelOrchestrator>();

            // KORS orchestrator
            services.AddScoped<IKORSOrchestrator, KORSOrchestrator>();

            // Life Go-Live orchestrator
            services.AddScoped<ILifeGoLiveOrchestrator, LifeGoLiveOrchestrator>();

            // License Registration orchestrator — all 11 entities × 5 license types
            services.AddScoped<ILicenseRegistrationOrchestrator, LicenseRegistrationOrchestrator>();

            // Production Activation orchestrator — purge simulations, activate treasury, infinity funds, recall & resend via bank APIs
            services.AddScoped<IProductionActivationOrchestrator, ProductionActivationOrchestrator>();

            // ======================================================
            // New Orchestrators — v7.7.7 Merge/Sync/Integrate/Orchestrate
            // EventHub + Teams + Graph API + Transaction Store wired throughout
            // Fail-gated: all operations fail-closed on validation failure
            // Concurrency: Parallel 40, Repeat 3
            // ======================================================

            // Global Vault Orchestrator — sovereign vault merge/sync/integrate/orchestrate
            services.AddScoped<IGlobalVaultOrchestrator, GlobalVaultOrchestrator>();

            // Global Topology Orchestrator — network topology merge/sync/integrate/orchestrate
            services.AddScoped<IGlobalTopologyOrchestrator, GlobalTopologyOrchestrator>();

            // Global Hydration Orchestrator — full ledger/account hydration engine
            services.AddScoped<IGlobalHydrationOrchestrator, GlobalHydrationOrchestrator>();

            // Production Assessment Ecosystem — comprehensive production readiness assessment
            services.AddScoped<IProductionAssessmentEcosystem, ProductionAssessmentEcosystem>();

            // Production Activation System Launcher — fail-gated godmode sovereign superadmin quantum-autonomous fully-armed
            services.AddScoped<IProductionActivationSystemLauncher, ProductionActivationSystemLauncher>();

            // Comprehensive Genesis Rerun Orchestrator — reconcile, finality, ledger repair, hydrate, merge, unify
            services.AddScoped<IComprehensiveGenesisRerunOrchestrator, ComprehensiveGenesisRerunOrchestrator>();

                                    return services;
        }

        /// <summary>
        /// Financial services whose dependencies (ISurvivableDataAccess, IRailsService,
        /// IUniversalLiquidityLedgerService, ...) are implemented by the host, not by
        /// Common.Fabric. Call this only from a host that registers those dependencies -
        /// currently KoreNet.API. Registering them unconditionally in AddCommonFabric put
        /// 66 unconstructible descriptors into every module that composes it.
        /// </summary>
        public static IServiceCollection AddSurvivableFinancialOS(this IServiceCollection services)
        {
            services.AddScoped<IULLComplianceBroadcastService, ULLComplianceBroadcastService>();
            services.AddScoped<IUnusualActivityMonitorService, UnusualActivityMonitorService>();
            services.AddScoped<Common.Fabric.Services.UnifiedAccount.IUnifiedAccountBalanceService,
            Common.Fabric.Services.UnifiedAccount.UnifiedAccountBalanceService>();
            services.AddScoped<IUniversalSettlementService, UniversalSettlementService>();
            services.AddScoped<IUniversalPaymentGatewayService, UniversalPaymentGatewayService>();
            services.AddScoped<IUniversalPaymentReconcilerService, UniversalPaymentReconcilerService>();
            services.AddScoped<IEscrowSmartContractService, EscrowSmartContractService>();
            services.AddScoped<IGlobalPaymentEscrowOrchestrator, GlobalPaymentEscrowOrchestrator>();
            services.AddScoped<IComprehensiveSettlementOrchestrator, ComprehensiveSettlementOrchestrator>();
            services.AddScoped<ILedgerSyncOrchestrator, LedgerSyncOrchestrator>();
            services.AddScoped<IGlobalReleaseOrchestrator, GlobalReleaseOrchestrator>();
            services.AddScoped<IKoreNationMasterPromptService, KoreNationMasterPromptService>();
            services.AddScoped<UniversalAIOrchestrationService>();
            services.AddScoped<IOmniversalIntegrationService, OmniversalIntegrationService>();
            services.AddSingleton<Common.Fabric.Security.IEscrowApprovalNonceStore, Common.Fabric.Security.InMemoryEscrowApprovalNonceStore>();
            services.AddSingleton<Common.Fabric.Security.IEscrowApprovalVerifier>(sp =>
                Common.Fabric.Security.EscrowApprovalVerifier.FromEnvironment(
                    sp.GetRequiredService<Common.Fabric.Security.IEscrowApprovalNonceStore>(), TimeProvider.System));
            services.AddScoped<IOmegaEscrowOrchestrator, OmegaEscrowOrchestrator>();
            services.AddScoped<IOmegaPrimeInfinityService, OmegaPrimeInfinityService>();
            services.AddScoped<IOmegaUltraPrimeInfinityService, OmegaUltraPrimeInfinityService>();
            services.AddScoped<IOmegaOmegaPrimeInfinityService, OmegaOmegaPrimeInfinityService>();
            services.AddScoped<ICelestialLayerService, CelestialLayerService>();
            services.AddScoped<UniversalCronJobHarness>();
            services.AddScoped<IUniversalAbstractionLayer, UniversalAbstractionLayerService>();
            services.AddScoped<IClearingResolutionService, ClearingResolutionService>();
            services.AddScoped<IGlobalClearingResolutionOrchestrator, GlobalClearingResolutionOrchestrator>();
            services.AddScoped<ILastMileClosingService, LastMileClosingService>();
            services.AddScoped<IGlobalLastMileClosingOrchestrator, GlobalLastMileClosingOrchestrator>();
            services.AddScoped<Services.IGlobalForceReleaseService, Services.GlobalForceReleaseService>();
            services.AddScoped<IUMAEcosystemOrchestrator, UMAEcosystemOrchestrator>();
            services.AddScoped<ICelestialQuantumOrchestrator, CelestialQuantumOrchestrator>();
            services.AddScoped<IGenesisCelestialPortalIntegrationService, GenesisCelestialPortalIntegrationService>();
            services.AddScoped<IPriorityServiceOrchestrator, PriorityServiceOrchestrator>();
            services.AddScoped<IMilitarySovereignOrchestrator, MilitarySovereignOrchestrator>();
            services.AddScoped<IOmniversalSettlementOrchestrator, OmniversalSettlementOrchestrator>();
            services.AddScoped<IOmegaCelestialOrchestrator, OmegaCelestialOrchestrator>();
            services.AddScoped<IApexSovereignOrchestrator, ApexSovereignOrchestrator>();
            services.AddScoped<ICoherenceActivationService, CoherenceActivationService>();
            services.AddScoped<ISentinelLiveFireService, SentinelLiveFireService>();
            services.AddScoped<IPhase4SealService, Phase4SealService>();
            services.AddScoped<IUniversalVariantOrchestrationService, UniversalVariantOrchestrationService>();
            services.AddScoped<IOmniversalFinalStateOrchestrator, OmniversalFinalStateOrchestrator>();
            services.AddScoped<IFinancialSurvivabilityService, FinancialSurvivabilityService>();
            services.AddScoped<IOperationalSurvivabilityService, OperationalSurvivabilityService>();
            services.AddScoped<ILegalSurvivabilityService, LegalSurvivabilityService>();
            services.AddScoped<IRegulatorySurvivabilityService, RegulatorySurvivabilityService>();
            services.AddScoped<IEconomicSurvivabilityService, EconomicSurvivabilityService>();
            services.AddScoped<ISurvivabilityCoreService, SurvivabilityCoreService>();
            services.AddScoped<ISolvencySurfaceService, SolvencySurfaceService>();
            services.AddScoped<ILiquidityGraphService, LiquidityGraphService>();
            services.AddScoped<IEncumbranceMapService, EncumbranceMapService>();
            services.AddScoped<ICapitalBufferService, CapitalBufferService>();
            services.AddScoped<IStressScenarioEngine, StressScenarioEngine>();
            services.AddScoped<IBalanceSheetIntelligenceService, BalanceSheetIntelligenceService>();
            services.AddScoped<ILCREnforcementService, LCREnforcementService>();
            services.AddScoped<INSFREnforcementService, NSFREnforcementService>();
            services.AddScoped<IIntradayLiquidityService, IntradayLiquidityService>();
            services.AddScoped<ICapitalRationingService, CapitalRationingService>();
            services.AddScoped<ILimitManagementService, LimitManagementService>();
            services.AddScoped<ICapitalLiquidityGovernanceService, CapitalLiquidityGovernanceService>();
            services.AddScoped<ILegalOwnershipService, LegalOwnershipService>();
            services.AddScoped<ILegalStructureEncodingService, LegalStructureEncodingService>();
            services.AddScoped<IRevenueRecognitionService, RevenueRecognitionService>();
            services.AddScoped<IFeeAccrualService, FeeAccrualService>();
            services.AddScoped<IInterestEngineService, InterestEngineService>();
            services.AddScoped<ITransferPricingService, TransferPricingService>();
            services.AddScoped<IIntercompanySettlementService, IntercompanySettlementService>();
            services.AddScoped<IFinancialControlPlaneService, FinancialControlPlaneService>();
            services.AddScoped<IExposureAnalysisService, ExposureAnalysisService>();
            services.AddScoped<IPredictiveStressService, PredictiveStressService>();
            services.AddScoped<ICapitalCliffService, CapitalCliffService>();
            services.AddScoped<IEarlyWarningService, EarlyWarningService>();
            services.AddScoped<IMarketIntelligenceService, MarketIntelligenceService>();
            services.AddScoped<IInternalCapitalMarketService, InternalCapitalMarketService>();
            services.AddScoped<IDynamicCreditService, DynamicCreditService>();
            services.AddScoped<ICollateralOptimizationService, CollateralOptimizationService>();
            services.AddScoped<INettingEngineService, NettingEngineService>();
            services.AddScoped<ISyntheticLiquidityService, SyntheticLiquidityService>();
            services.AddScoped<IProgrammableBalanceSheetService, ProgrammableBalanceSheetService>();
            services.AddScoped<ITenantSandboxService, TenantSandboxService>();
            services.AddScoped<ILedgerAsAService, LedgerAsAService>();
            services.AddScoped<ITreasuryAsAService, TreasuryAsAService>();
            services.AddScoped<IComplianceAsAService, ComplianceAsAService>();
            services.AddScoped<ICapitalAsAService, CapitalAsAService>();
            services.AddScoped<IInstitutionalAPILayerService, InstitutionalAPILayerService>();
            services.AddScoped<IInternalRateService, InternalRateService>();
            services.AddScoped<ILiquidityPricingService, LiquidityPricingService>();
            services.AddScoped<IMoneyVelocityService, MoneyVelocityService>();
            services.AddScoped<ICapitalFlowService, CapitalFlowService>();
            services.AddScoped<IMonetaryControlLayerService, MonetaryControlLayerService>();
            services.AddScoped<IContagionGraphService, ContagionGraphService>();
            services.AddScoped<IReflexivityService, ReflexivityService>();
            services.AddScoped<IPanicDynamicsService, PanicDynamicsService>();
            services.AddScoped<IAdversarialScenarioService, AdversarialScenarioService>();
            services.AddScoped<IControlledDegradationService, ControlledDegradationService>();
            services.AddScoped<ISystemicRiskAdversarialService, SystemicRiskAdversarialService>();
            services.AddScoped<ISurvivableFinancialOSService, SurvivableFinancialOSService>();
            services.AddScoped<SettlementTruth.IGlobalForceReleaseService, SettlementTruth.GlobalForceReleaseService>();
            services.AddScoped<IInvestecFundRecallService, InvestecFundRecallService>();
            services.AddScoped<IKoreBridgeOrchestrator, KoreBridgeOrchestrator>();
            services.AddScoped<IPaymentsOrchestrator, PaymentsOrchestrator>();
            services.AddScoped<IKoreOrchestrator, KoreOrchestrator>();
            services.AddScoped<IMasterOrchestrator, MasterOrchestrator>();
            services.AddScoped<IOmegaCelestialSovereignQuantumOrchestrator, OmegaCelestialSovereignQuantumOrchestrator>();
            return services;
        }

        /// <summary>
        /// Fails fast at container-build time if the canonical
        /// <see cref="Common.Fabric.Messaging.IMessageBus"/> or
        /// <see cref="Common.Fabric.Messaging.IKoreEventHubPublisher"/>
        /// registrations set up by <see cref="AddCommonFabric"/> have been
        /// shadowed by a later <c>AddSingleton</c>/<c>AddScoped</c>. Call this
        /// once in <c>Program.cs</c> after every module-specific
        /// <c>services.Add*</c> call so the build blows up at startup rather
        /// than silently excluding the module from the control-plane Event Hub
        /// fan-out (the exact failure mode KoreBridge hit in PR #4431).
        /// <para>
        /// A module that intentionally needs a custom <c>IMessageBus</c> (e.g.
        /// an in-memory bus for tests) should register it <b>before</b>
        /// <see cref="AddCommonFabric"/> runs — <see cref="AddCommonFabric"/>
        /// now uses <c>TryAdd*</c> so pre-existing registrations win.
        /// </para>
        /// </summary>
        public static IServiceCollection ValidateCommonFabricMessaging(this IServiceCollection services)
        {
            if (services is null) throw new ArgumentNullException(nameof(services));

            // Failure mode (1): AddCommonFabric was never called at all.
            var markerDescriptor = services.LastOrDefault(sd => sd.ServiceType == typeof(CommonFabricMessagingMarker));
            if (markerDescriptor is null)
            {
                throw new InvalidOperationException(
                    "Common.Fabric marker not found. AddCommonFabric must be called before ValidateCommonFabricMessaging. " +
                    "If AddCommonFabric was called and this still throws, the call site is wrong or AddCommonFabric returned " +
                    "early before the marker was installed.");
            }
            var eventHubEnabled = (markerDescriptor.ImplementationInstance as CommonFabricMessagingMarker)?.EventHubEnabled
                ?? throw new InvalidOperationException("CommonFabricMessagingMarker present but instance is null — internal state corruption.");

            // Failure mode (2): a late AddSingleton/AddScoped<IMessageBus> shadowed the decorator.
            var messageBusCount = services.Count(sd => sd.ServiceType == typeof(Common.Fabric.Messaging.IMessageBus));
            if (messageBusCount > 1)
            {
                var last = services.Last(sd => sd.ServiceType == typeof(Common.Fabric.Messaging.IMessageBus));
                var lastName = DescribeImplementation(last);
                throw new InvalidOperationException(
                    $"Common.Fabric detected {messageBusCount} registrations of IMessageBus. " +
                    "AddCommonFabric must register IMessageBus exactly once (the EventHub mirroring decorator when " +
                    "KoreNet:EventHub:Enabled=true, otherwise the plain Service Bus MessageBus). A later " +
                    $"AddSingleton/AddScoped<IMessageBus> (last impl: {lastName}) silently shadows the decorator and " +
                    "excludes this module from the control-plane Event Hub fan-out. Either remove the override, or " +
                    "register the custom bus BEFORE calling AddCommonFabric (AddCommonFabric uses TryAdd* and will " +
                    "honour pre-existing registrations).");
            }

            // Failure mode (3): a PRE-AddCommonFabric registration caused TryAddScoped to silently no-op,
            // so the EventHub mirroring decorator was never installed even though it was configured.
            // Detect via descriptor shape: the decorator is registered as a factory (ImplementationFactory != null
            // with ImplementationType == null); the plain MessageBus is registered as a concrete type
            // (ImplementationType == typeof(MessageBus)). If eventHubEnabled=true and the final descriptor
            // is not a factory, the decorator was shadowed by an earlier registration.
            if (eventHubEnabled && messageBusCount == 1)
            {
                var only = services.Last(sd => sd.ServiceType == typeof(Common.Fabric.Messaging.IMessageBus));
                if (only.ImplementationFactory is null)
                {
                    var name = DescribeImplementation(only);
                    throw new InvalidOperationException(
                        "KoreNet:EventHub:Enabled=true but the registered IMessageBus is not the EventHubMirroringMessageBus " +
                        $"decorator factory (current impl: {name}). A pre-AddCommonFabric registration of IMessageBus caused " +
                        "AddCommonFabric's TryAddScoped to silently no-op, bypassing the canonical EventHub wiring. " +
                        "Remove the pre-AddCommonFabric IMessageBus registration. The ONLY supported pre-registration is a " +
                        "custom bus used by tests — and that must only happen when KoreNet:EventHub:Enabled=false.");
                }
            }

            // Same fail-safes for IKoreEventHubPublisher.
            var publisherCount = services.Count(sd => sd.ServiceType == typeof(Common.Fabric.Messaging.IKoreEventHubPublisher));
            if (publisherCount > 1)
            {
                var last = services.Last(sd => sd.ServiceType == typeof(Common.Fabric.Messaging.IKoreEventHubPublisher));
                var lastName = DescribeImplementation(last);
                throw new InvalidOperationException(
                    $"Common.Fabric detected {publisherCount} registrations of IKoreEventHubPublisher (last impl: {lastName}). " +
                    "Expected exactly one. Register a custom publisher BEFORE AddCommonFabric — AddCommonFabric uses " +
                    "TryAdd* and will honour pre-existing registrations.");
            }

            return services;
        }

        private static string DescribeImplementation(ServiceDescriptor descriptor) =>
            descriptor.ImplementationType?.FullName
            ?? (descriptor.ImplementationFactory is not null ? "<factory>" : descriptor.ImplementationInstance?.GetType().FullName ?? "<unknown>");

        /// <summary>
        /// Resolves the SQL connection string for the ledger-layer store.
        /// Dedicated key first, then the shared KoreNet SQL keys hosts already
        /// configure, then the well-known env vars. Returns null when nothing
        /// resolves — the layers then run memory-only.
        /// </summary>
        private static string? ResolveLedgerLayersConnectionString(IConfiguration config)
        {
            string?[] candidates =
            {
                config.GetConnectionString("LedgerLayersDb"),
                config.GetConnectionString("GenesisDb"),
                config.GetConnectionString("PostingDb"),
                config.GetConnectionString("KoreNetDb"),
                config.GetConnectionString("FabricDb"),
                config.GetConnectionString("DefaultConnection"),
                config.GetConnectionString("VaultDb"),
                Environment.GetEnvironmentVariable("LEDGER_LAYERS_DB_CONNECTION"),
                Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING"),
                Environment.GetEnvironmentVariable("AZURE_SQL_CONNECTION_STRING"),
                Environment.GetEnvironmentVariable("GENESIS_ACTIVATION_DB_CONNECTION"),
            };
            foreach (var c in candidates)
            {
                if (!string.IsNullOrWhiteSpace(c)
                    && !(c.StartsWith("${", StringComparison.Ordinal) && c.EndsWith('}'))
                    && !(c.StartsWith("#{", StringComparison.Ordinal) && c.EndsWith("}#")))
                    return c;
            }
            return null;
        }

        /// <summary>
        /// Internal sentinel recording what <see cref="AddCommonFabric"/> intended
        /// to wire for messaging. Used by <see cref="ValidateCommonFabricMessaging"/>
        /// to detect silent <c>TryAdd</c> no-ops that bypass the EventHub decorator.
        /// </summary>
        internal sealed class CommonFabricMessagingMarker
        {
            public bool EventHubEnabled { get; }
            public CommonFabricMessagingMarker(bool eventHubEnabled) => EventHubEnabled = eventHubEnabled;
        }
    }
}

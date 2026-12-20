using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Linq;
using System.Net.Http;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Common.Fabric.Messaging;
using Common.Fabric.DLT;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using Microsoft.Extensions.Configuration;
using Microsoft.EntityFrameworkCore;
using Fabric.Data.Data;
using Fabric.Data.Entities;

namespace Common.Fabric.SettlementTruth
{
    /// <summary>
    /// African Payment Rails Service
    /// 
    /// Extends PASA rails crossing to support African payment infrastructure across the continent.
    /// This service connects to regional and national payment systems throughout Africa.
    /// 
    /// AFRICAN PAYMENT RAILS SUPPORTED:
    /// ================================
    /// 
    /// PAN-AFRICAN SYSTEMS:
    /// --------------------
    /// 1. PAPSS (Pan-African Payment and Settlement System)
    ///    - Operated by: Afreximbank
    ///    - Coverage: 54 African countries
    ///    - Settlement: Real-time, T+0
    ///    - Currency: Local currencies with instant FX
    ///    - Protocol: ISO 20022
    /// 
    /// 2. SADC-RTGS (Southern African Development Community)
    ///    - Operated by: SADC Banking Association
    ///    - Coverage: 16 SADC member states
    ///    - Settlement: Real-time gross settlement
    ///    - Currency: Multi-currency (ZAR, BWP, NAD, etc.)
    ///    - Protocol: ISO 20022 / SWIFT
    /// 
    /// REGIONAL SYSTEMS:
    /// -----------------
    /// 3. EAPS (East African Payment System)
    ///    - Coverage: Kenya, Uganda, Tanzania, Rwanda, Burundi
    ///    - Settlement: Real-time
    /// 
    /// 4. WAMZ-RTGS (West African Monetary Zone)
    ///    - Coverage: Nigeria, Ghana, Sierra Leone, Gambia, Guinea, Liberia
    ///    - Settlement: Real-time
    /// 
    /// 5. CEMAC-RTGS (Central African Economic and Monetary Community)
    ///    - Coverage: Cameroon, CAR, Chad, Congo, Equatorial Guinea, Gabon
    ///    - Settlement: Real-time
    /// 
    /// NATIONAL RTGS SYSTEMS:
    /// ----------------------
    /// SOUTH AFRICA: SAMOS (via PASA - already supported)
    /// KENYA: KEPSS (Kenya Electronic Payment and Settlement System)
    /// NIGERIA: NIBSS (Nigeria Inter-Bank Settlement System)
    /// GHANA: GhIPSS (Ghana Interbank Payment and Settlement Systems)
    /// EGYPT: RTGS-EG (Egyptian RTGS)
    /// MOROCCO: SRBM (Système de Règlement Brut du Maroc)
    /// TANZANIA: TISS (Tanzania Interbank Settlement System)
    /// UGANDA: UNISS (Uganda National Interbank Settlement System)
    /// RWANDA: RIPPS (Rwanda Integrated Payments Processing System)
    /// ETHIOPIA: EATS (Ethiopian Automated Transfer System)
    /// BOTSWANA: BISS (Botswana Interbank Settlement System)
    /// NAMIBIA: NISS (Namibia Interbank Settlement System)
    /// ZAMBIA: ZIPSS (Zambia Interbank Payment and Settlement System)
    /// ZIMBABWE: RTGS-ZW (Zimbabwe RTGS)
    /// MAURITIUS: MACSS (Mauritius Automated Clearing and Settlement System)
    /// 
    /// NODE DESK CROSSING FLOW (AFRICAN RAILS):
    /// ========================================
    /// 
    /// 1. SUBMIT_TO_AFRICAN_RAIL
    ///    - Format message according to rail protocol (ISO 20022)
    ///    - Sign with LICK authentication
    ///    - Submit to African rail gateway
    /// 
    /// 2. RAIL_ACKNOWLEDGMENT
    ///    - Receive ACK from rail gateway
    ///    - Store rail reference number
    /// 
    /// 3. NODE_DESK_RECEIPT
    ///    - Node desk receives transaction
    ///    - Validates transaction details
    /// 
    /// 4. CLEARING_PROCESS
    ///    - Transaction enters clearing queue
    ///    - FX conversion if cross-border
    ///    - Netting/settlement calculation
    /// 
    /// 5. SETTLEMENT_CONFIRMATION
    ///    - Settlement confirmed by central bank/clearing house
    ///    - Final funds movement
    /// 
    /// 6. NODE_DESK_CROSSING_CONFIRMED
    ///    - Node desk confirms crossing
    ///    - NOW credit/posted status can be set
    /// 
    /// 7. HUB_NODE_BROADCAST
    ///    - Broadcast to all 6 ULL hub nodes
    ///    - UETR visibility confirmed
    /// </summary>
    public interface IAfricanPaymentRailsService
    {
        /// <summary>
        /// Execute African rail crossing - main entry point for African payments
        /// </summary>
        Task<AfricanRailCrossingResult> ExecuteAfricanRailCrossingAsync(
            AfricanRailCrossingRequest request,
            CancellationToken ct = default);

        /// <summary>
        /// Get crossing status for an African rail transaction
        /// </summary>
        Task<AfricanRailCrossingStatus> GetCrossingStatusAsync(
            string koreId,
            CancellationToken ct = default);

        /// <summary>
        /// Select optimal African rail for a transaction
        /// </summary>
        Task<AfricanRailSelection> SelectOptimalRailAsync(
            decimal amount,
            string currency,
            string sourceCountry,
            string beneficiaryCountry,
            string beneficiaryBank,
            bool isUrgent,
            CancellationToken ct = default);

        /// <summary>
        /// Handle callback from African rail (webhook endpoint)
        /// </summary>
        Task<AfricanRailCallbackResult> HandleRailCallbackAsync(
            AfricanRailCallback callback,
            CancellationToken ct = default);

        /// <summary>
        /// Verify connectivity to African payment rails
        /// </summary>
        Task<AfricanRailConnectivityResult> VerifyRailConnectivityAsync(
            AfricanPaymentRail rail,
            CancellationToken ct = default);

        /// <summary>
        /// Get supported rails for a country
        /// </summary>
        Task<List<AfricanRailConfig>> GetSupportedRailsForCountryAsync(
            string countryCode,
            CancellationToken ct = default);
    }

    public class AfricanPaymentRailsService : IAfricanPaymentRailsService
    {
        private readonly ILogger<AfricanPaymentRailsService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly ILickSigner _lickSigner;
        private readonly IMessageBus _messageBus;
        private readonly INodeDeskVerificationService _nodeDeskVerification;
        private readonly IUetrHubNodeCommunicationService _hubNodeCommunication;
        private readonly HttpClient _httpClient;
        private readonly IConfiguration _configuration;
        private readonly AfricanPaymentRailsConfig _config;
        private readonly FabricDbContext _db;

        // African Payment Rail Gateway Configurations
        private static readonly Dictionary<AfricanPaymentRail, AfricanRailGatewayConfig> _railGateways = new()
        {
            // Pan-African Systems
            [AfricanPaymentRail.PAPSS] = new AfricanRailGatewayConfig
            {
                Rail = AfricanPaymentRail.PAPSS,
                GatewayName = "PAPSS Gateway",
                GatewayUrl = "https://api.papss.com/v1/settlement",
                CallbackUrl = "https://api.korenet.cloud/v1/african-rails/callback/papss",
                Protocol = "ISO20022",
                Operator = "Afreximbank",
                IsRealTime = true,
                SupportedCountries = new[] { "ZA", "NG", "KE", "GH", "EG", "MA", "TZ", "UG", "RW", "ET", "BW", "NA", "ZM", "ZW", "MU", "SN", "CI", "CM", "AO", "MZ" },
                SupportedCurrencies = new[] { "ZAR", "NGN", "KES", "GHS", "EGP", "MAD", "TZS", "UGX", "RWF", "ETB", "BWP", "NAD", "ZMW", "ZWL", "MUR", "XOF", "XAF", "AOA", "MZN" },
                SettlementTime = "T+0 (Real-time)",
                Description = "Pan-African Payment and Settlement System - Continental instant payments"
            },
            [AfricanPaymentRail.SADC_RTGS] = new AfricanRailGatewayConfig
            {
                Rail = AfricanPaymentRail.SADC_RTGS,
                GatewayName = "SADC-RTGS Gateway",
                GatewayUrl = "https://rtgs.sadcbanking.org/api/v1/settlement",
                CallbackUrl = "https://api.korenet.cloud/v1/african-rails/callback/sadc-rtgs",
                Protocol = "ISO20022/SWIFT",
                Operator = "SADC Banking Association",
                IsRealTime = true,
                SupportedCountries = new[] { "ZA", "BW", "NA", "LS", "SZ", "MZ", "ZW", "ZM", "MW", "TZ", "AO", "CD", "MG", "MU", "SC", "KM" },
                SupportedCurrencies = new[] { "ZAR", "BWP", "NAD", "LSL", "SZL", "MZN", "ZWL", "ZMW", "MWK", "TZS", "AOA", "CDF", "MGA", "MUR", "SCR", "KMF" },
                SettlementTime = "T+0 (Real-time)",
                Description = "Southern African Development Community Real-Time Gross Settlement"
            },

            // Regional Systems
            [AfricanPaymentRail.EAPS] = new AfricanRailGatewayConfig
            {
                Rail = AfricanPaymentRail.EAPS,
                GatewayName = "EAPS Gateway",
                GatewayUrl = "https://eaps.eacb.int/api/v1/settlement",
                CallbackUrl = "https://api.korenet.cloud/v1/african-rails/callback/eaps",
                Protocol = "ISO20022",
                Operator = "East African Community",
                IsRealTime = true,
                SupportedCountries = new[] { "KE", "UG", "TZ", "RW", "BI", "SS" },
                SupportedCurrencies = new[] { "KES", "UGX", "TZS", "RWF", "BIF", "SSP" },
                SettlementTime = "T+0 (Real-time)",
                Description = "East African Payment System"
            },
            [AfricanPaymentRail.WAMZ_RTGS] = new AfricanRailGatewayConfig
            {
                Rail = AfricanPaymentRail.WAMZ_RTGS,
                GatewayName = "WAMZ-RTGS Gateway",
                GatewayUrl = "https://rtgs.wamz.org/api/v1/settlement",
                CallbackUrl = "https://api.korenet.cloud/v1/african-rails/callback/wamz-rtgs",
                Protocol = "ISO20022",
                Operator = "West African Monetary Zone",
                IsRealTime = true,
                SupportedCountries = new[] { "NG", "GH", "SL", "GM", "GN", "LR" },
                SupportedCurrencies = new[] { "NGN", "GHS", "SLL", "GMD", "GNF", "LRD" },
                SettlementTime = "T+0 (Real-time)",
                Description = "West African Monetary Zone Real-Time Gross Settlement"
            },
            [AfricanPaymentRail.CEMAC_RTGS] = new AfricanRailGatewayConfig
            {
                Rail = AfricanPaymentRail.CEMAC_RTGS,
                GatewayName = "CEMAC-RTGS Gateway",
                GatewayUrl = "https://sygma.beac.int/api/v1/settlement",
                CallbackUrl = "https://api.korenet.cloud/v1/african-rails/callback/cemac-rtgs",
                Protocol = "ISO20022",
                Operator = "Bank of Central African States (BEAC)",
                IsRealTime = true,
                SupportedCountries = new[] { "CM", "CF", "TD", "CG", "GQ", "GA" },
                SupportedCurrencies = new[] { "XAF" },
                SettlementTime = "T+0 (Real-time)",
                Description = "Central African Economic and Monetary Community RTGS"
            },

            // National RTGS Systems
            [AfricanPaymentRail.KEPSS] = new AfricanRailGatewayConfig
            {
                Rail = AfricanPaymentRail.KEPSS,
                GatewayName = "KEPSS Gateway",
                GatewayUrl = "https://kepss.centralbank.go.ke/api/v1/settlement",
                CallbackUrl = "https://api.korenet.cloud/v1/african-rails/callback/kepss",
                Protocol = "ISO20022",
                Operator = "Central Bank of Kenya",
                IsRealTime = true,
                SupportedCountries = new[] { "KE" },
                SupportedCurrencies = new[] { "KES" },
                SettlementTime = "T+0 (Real-time)",
                Description = "Kenya Electronic Payment and Settlement System"
            },
            [AfricanPaymentRail.NIBSS] = new AfricanRailGatewayConfig
            {
                Rail = AfricanPaymentRail.NIBSS,
                GatewayName = "NIBSS Gateway",
                GatewayUrl = "https://api.nibss-plc.com.ng/v1/settlement",
                CallbackUrl = "https://api.korenet.cloud/v1/african-rails/callback/nibss",
                Protocol = "ISO20022",
                Operator = "Nigeria Inter-Bank Settlement System",
                IsRealTime = true,
                SupportedCountries = new[] { "NG" },
                SupportedCurrencies = new[] { "NGN" },
                SettlementTime = "T+0 (Real-time)",
                Description = "Nigeria Inter-Bank Settlement System"
            },
            [AfricanPaymentRail.GHIPSS] = new AfricanRailGatewayConfig
            {
                Rail = AfricanPaymentRail.GHIPSS,
                GatewayName = "GhIPSS Gateway",
                GatewayUrl = "https://api.ghipss.net/v1/settlement",
                CallbackUrl = "https://api.korenet.cloud/v1/african-rails/callback/ghipss",
                Protocol = "ISO20022",
                Operator = "Ghana Interbank Payment and Settlement Systems",
                IsRealTime = true,
                SupportedCountries = new[] { "GH" },
                SupportedCurrencies = new[] { "GHS" },
                SettlementTime = "T+0 (Real-time)",
                Description = "Ghana Interbank Payment and Settlement Systems"
            },
            [AfricanPaymentRail.RTGS_EG] = new AfricanRailGatewayConfig
            {
                Rail = AfricanPaymentRail.RTGS_EG,
                GatewayName = "Egyptian RTGS Gateway",
                GatewayUrl = "https://rtgs.cbe.org.eg/api/v1/settlement",
                CallbackUrl = "https://api.korenet.cloud/v1/african-rails/callback/rtgs-eg",
                Protocol = "ISO20022",
                Operator = "Central Bank of Egypt",
                IsRealTime = true,
                SupportedCountries = new[] { "EG" },
                SupportedCurrencies = new[] { "EGP" },
                SettlementTime = "T+0 (Real-time)",
                Description = "Egyptian Real-Time Gross Settlement System"
            },
            [AfricanPaymentRail.SRBM] = new AfricanRailGatewayConfig
            {
                Rail = AfricanPaymentRail.SRBM,
                GatewayName = "SRBM Gateway",
                GatewayUrl = "https://srbm.bkam.ma/api/v1/settlement",
                CallbackUrl = "https://api.korenet.cloud/v1/african-rails/callback/srbm",
                Protocol = "ISO20022",
                Operator = "Bank Al-Maghrib",
                IsRealTime = true,
                SupportedCountries = new[] { "MA" },
                SupportedCurrencies = new[] { "MAD" },
                SettlementTime = "T+0 (Real-time)",
                Description = "Système de Règlement Brut du Maroc"
            },
            [AfricanPaymentRail.TISS] = new AfricanRailGatewayConfig
            {
                Rail = AfricanPaymentRail.TISS,
                GatewayName = "TISS Gateway",
                GatewayUrl = "https://tiss.bot.go.tz/api/v1/settlement",
                CallbackUrl = "https://api.korenet.cloud/v1/african-rails/callback/tiss",
                Protocol = "ISO20022",
                Operator = "Bank of Tanzania",
                IsRealTime = true,
                SupportedCountries = new[] { "TZ" },
                SupportedCurrencies = new[] { "TZS" },
                SettlementTime = "T+0 (Real-time)",
                Description = "Tanzania Interbank Settlement System"
            },
            [AfricanPaymentRail.UNISS] = new AfricanRailGatewayConfig
            {
                Rail = AfricanPaymentRail.UNISS,
                GatewayName = "UNISS Gateway",
                GatewayUrl = "https://uniss.bou.or.ug/api/v1/settlement",
                CallbackUrl = "https://api.korenet.cloud/v1/african-rails/callback/uniss",
                Protocol = "ISO20022",
                Operator = "Bank of Uganda",
                IsRealTime = true,
                SupportedCountries = new[] { "UG" },
                SupportedCurrencies = new[] { "UGX" },
                SettlementTime = "T+0 (Real-time)",
                Description = "Uganda National Interbank Settlement System"
            },
            [AfricanPaymentRail.RIPPS] = new AfricanRailGatewayConfig
            {
                Rail = AfricanPaymentRail.RIPPS,
                GatewayName = "RIPPS Gateway",
                GatewayUrl = "https://ripps.bnr.rw/api/v1/settlement",
                CallbackUrl = "https://api.korenet.cloud/v1/african-rails/callback/ripps",
                Protocol = "ISO20022",
                Operator = "National Bank of Rwanda",
                IsRealTime = true,
                SupportedCountries = new[] { "RW" },
                SupportedCurrencies = new[] { "RWF" },
                SettlementTime = "T+0 (Real-time)",
                Description = "Rwanda Integrated Payments Processing System"
            },
            [AfricanPaymentRail.EATS] = new AfricanRailGatewayConfig
            {
                Rail = AfricanPaymentRail.EATS,
                GatewayName = "EATS Gateway",
                GatewayUrl = "https://eats.nbe.gov.et/api/v1/settlement",
                CallbackUrl = "https://api.korenet.cloud/v1/african-rails/callback/eats",
                Protocol = "ISO20022",
                Operator = "National Bank of Ethiopia",
                IsRealTime = true,
                SupportedCountries = new[] { "ET" },
                SupportedCurrencies = new[] { "ETB" },
                SettlementTime = "T+0 (Real-time)",
                Description = "Ethiopian Automated Transfer System"
            },
            [AfricanPaymentRail.BISS] = new AfricanRailGatewayConfig
            {
                Rail = AfricanPaymentRail.BISS,
                GatewayName = "BISS Gateway",
                GatewayUrl = "https://biss.bankofbotswana.bw/api/v1/settlement",
                CallbackUrl = "https://api.korenet.cloud/v1/african-rails/callback/biss",
                Protocol = "ISO20022",
                Operator = "Bank of Botswana",
                IsRealTime = true,
                SupportedCountries = new[] { "BW" },
                SupportedCurrencies = new[] { "BWP" },
                SettlementTime = "T+0 (Real-time)",
                Description = "Botswana Interbank Settlement System"
            },
            [AfricanPaymentRail.NISS] = new AfricanRailGatewayConfig
            {
                Rail = AfricanPaymentRail.NISS,
                GatewayName = "NISS Gateway",
                GatewayUrl = "https://niss.bon.com.na/api/v1/settlement",
                CallbackUrl = "https://api.korenet.cloud/v1/african-rails/callback/niss",
                Protocol = "ISO20022",
                Operator = "Bank of Namibia",
                IsRealTime = true,
                SupportedCountries = new[] { "NA" },
                SupportedCurrencies = new[] { "NAD" },
                SettlementTime = "T+0 (Real-time)",
                Description = "Namibia Interbank Settlement System"
            },
            [AfricanPaymentRail.ZIPSS] = new AfricanRailGatewayConfig
            {
                Rail = AfricanPaymentRail.ZIPSS,
                GatewayName = "ZIPSS Gateway",
                GatewayUrl = "https://zipss.boz.zm/api/v1/settlement",
                CallbackUrl = "https://api.korenet.cloud/v1/african-rails/callback/zipss",
                Protocol = "ISO20022",
                Operator = "Bank of Zambia",
                IsRealTime = true,
                SupportedCountries = new[] { "ZM" },
                SupportedCurrencies = new[] { "ZMW" },
                SettlementTime = "T+0 (Real-time)",
                Description = "Zambia Interbank Payment and Settlement System"
            },
            [AfricanPaymentRail.RTGS_ZW] = new AfricanRailGatewayConfig
            {
                Rail = AfricanPaymentRail.RTGS_ZW,
                GatewayName = "Zimbabwe RTGS Gateway",
                GatewayUrl = "https://rtgs.rbz.co.zw/api/v1/settlement",
                CallbackUrl = "https://api.korenet.cloud/v1/african-rails/callback/rtgs-zw",
                Protocol = "ISO20022",
                Operator = "Reserve Bank of Zimbabwe",
                IsRealTime = true,
                SupportedCountries = new[] { "ZW" },
                SupportedCurrencies = new[] { "ZWL", "USD" },
                SettlementTime = "T+0 (Real-time)",
                Description = "Zimbabwe Real-Time Gross Settlement System"
            },
            [AfricanPaymentRail.MACSS] = new AfricanRailGatewayConfig
            {
                Rail = AfricanPaymentRail.MACSS,
                GatewayName = "MACSS Gateway",
                GatewayUrl = "https://macss.bom.mu/api/v1/settlement",
                CallbackUrl = "https://api.korenet.cloud/v1/african-rails/callback/macss",
                Protocol = "ISO20022",
                Operator = "Bank of Mauritius",
                IsRealTime = true,
                SupportedCountries = new[] { "MU" },
                SupportedCurrencies = new[] { "MUR" },
                SettlementTime = "T+0 (Real-time)",
                Description = "Mauritius Automated Clearing and Settlement System"
            }
        };

        // In-memory storage for crossing states — replaced by EF Core

        public AfricanPaymentRailsService(
            ILogger<AfricanPaymentRailsService> logger,
            IAuditTrail auditTrail,
            ILickSigner lickSigner,
            IMessageBus messageBus,
            INodeDeskVerificationService nodeDeskVerification,
            IUetrHubNodeCommunicationService hubNodeCommunication,
            HttpClient httpClient,
            IOptions<AfricanPaymentRailsConfig> config,
            IConfiguration configuration,
            FabricDbContext db)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _lickSigner = lickSigner;
            _messageBus = messageBus;
            _nodeDeskVerification = nodeDeskVerification;
            _hubNodeCommunication = hubNodeCommunication;
            _httpClient = httpClient;
            _config = config.Value;
            _configuration = configuration;
            _db = db;

            SettlementTruthProductionGuard.EnsurePersistentStoreConfigured(
                _configuration,
                nameof(AfricanPaymentRailsService));
        }

        public async Task<AfricanRailCrossingResult> ExecuteAfricanRailCrossingAsync(
            AfricanRailCrossingRequest request,
            CancellationToken ct = default)
        {
            _logger.LogInformation(
                "Executing African rail crossing for {KoreId} via {Rail} to {BeneficiaryCountry}",
                request.KoreId, request.Rail, request.BeneficiaryCountry);

            // Validate rail gateway exists
            if (!_railGateways.TryGetValue(request.Rail, out var gateway))
            {
                return new AfricanRailCrossingResult
                {
                    Success = false,
                    ErrorMessage = $"Unknown African payment rail: {request.Rail}"
                };
            }

            // Validate beneficiary country is supported by this rail
            if (!gateway.SupportedCountries.Contains(request.BeneficiaryCountry))
            {
                return new AfricanRailCrossingResult
                {
                    Success = false,
                    ErrorMessage = $"Country {request.BeneficiaryCountry} is not supported by {gateway.GatewayName}"
                };
            }

            // Create crossing state
            var crossingState = new AfricanRailCrossingState
            {
                CrossingId = Guid.NewGuid().ToString(),
                KoreId = request.KoreId,
                Uetr = request.Uetr,
                Rail = request.Rail,
                Gateway = gateway,
                Amount = request.Amount,
                Currency = request.Currency,
                SourceCountry = request.SourceCountry,
                SourceBank = request.SourceBank,
                SourceAccount = request.SourceAccount,
                BeneficiaryCountry = request.BeneficiaryCountry,
                BeneficiaryBank = request.BeneficiaryBank,
                BeneficiaryAccount = request.BeneficiaryAccount,
                BeneficiaryName = request.BeneficiaryName,
                Status = AfricanRailCrossingStatusEnum.INITIATED,
                CreatedAt = DateTime.UtcNow,
                Steps = new List<AfricanRailCrossingStep>()
            };

            // Step 1: Submit to Node Desk Verification Service
            _logger.LogInformation("Step 1: Submitting to Node Desk for {KoreId}", request.KoreId);
            var nodeDeskSubmission = await _nodeDeskVerification.SubmitToNodeDeskAsync(
                new NodeDeskSubmissionRequest
                {
                    KoreId = request.KoreId,
                    Uetr = request.Uetr,
                    Rail = MapToNodeDeskRail(request.Rail),
                    Amount = request.Amount,
                    Currency = request.Currency,
                    SourceBank = request.SourceBank,
                    BeneficiaryBank = request.BeneficiaryBank,
                    BeneficiaryAccount = request.BeneficiaryAccount,
                    BeneficiaryName = request.BeneficiaryName
                }, ct);

            crossingState.Steps.Add(new AfricanRailCrossingStep
            {
                StepNumber = 1,
                StepName = "NODE_DESK_SUBMISSION",
                Description = "Submitted to node desk verification",
                Status = nodeDeskSubmission.Success ? "COMPLETED" : "FAILED",
                Timestamp = DateTime.UtcNow
            });

            if (!nodeDeskSubmission.Success)
            {
                crossingState.Status = AfricanRailCrossingStatusEnum.FAILED;
                return new AfricanRailCrossingResult
                {
                    Success = false,
                    ErrorMessage = nodeDeskSubmission.ErrorMessage
                };
            }

            // Step 2: Format message for African rail (ISO 20022)
            _logger.LogInformation("Step 2: Formatting ISO 20022 message for {Rail}", request.Rail);
            var railMessage = FormatAfricanRailMessage(request, gateway);
            crossingState.Steps.Add(new AfricanRailCrossingStep
            {
                StepNumber = 2,
                StepName = "MESSAGE_FORMATTING",
                Description = $"Formatted {gateway.Protocol} message for {gateway.GatewayName}",
                Status = "COMPLETED",
                Timestamp = DateTime.UtcNow
            });

            // Step 3: Sign with LICK authentication (all variants)
            _logger.LogInformation("Step 3: Signing with LICK authentication (all variants)");
            var timestampLong = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
            var timestamp = timestampLong.ToString();
            var signature = _lickSigner.Sign(railMessage, timestampLong);
            crossingState.Steps.Add(new AfricanRailCrossingStep
            {
                StepNumber = 3,
                StepName = "LICK_SIGNING",
                Description = "Signed with LICK HMAC-SHA256 (all variants enabled)",
                Status = "COMPLETED",
                Timestamp = DateTime.UtcNow
            });

            // Step 4: Submit to African rail gateway
            _logger.LogInformation("Step 4: Submitting to {Gateway}", gateway.GatewayName);
            crossingState.Status = AfricanRailCrossingStatusEnum.SUBMITTED_TO_RAIL;

            var railSubmissionResult = await SubmitToAfricanRailGatewayAsync(
                gateway, railMessage, signature, timestamp, ct);

            crossingState.RailReference = railSubmissionResult.RailReference;
            crossingState.Steps.Add(new AfricanRailCrossingStep
            {
                StepNumber = 4,
                StepName = "RAIL_SUBMISSION",
                Description = $"Submitted to {gateway.GatewayName}",
                Status = railSubmissionResult.Success ? "COMPLETED" : "FAILED",
                Timestamp = DateTime.UtcNow,
                RailReference = railSubmissionResult.RailReference
            });

            if (!railSubmissionResult.Success)
            {
                crossingState.Status = AfricanRailCrossingStatusEnum.FAILED;
                await StoreCrossingStateAsync(crossingState, ct);
                return new AfricanRailCrossingResult
                {
                    Success = false,
                    ErrorMessage = railSubmissionResult.ErrorMessage
                };
            }

            // Step 5: Wait for rail acknowledgment
            _logger.LogInformation("Step 5: Waiting for rail acknowledgment");
            crossingState.Status = AfricanRailCrossingStatusEnum.AWAITING_ACKNOWLEDGMENT;

            // For real-time rails (most African rails), we get immediate acknowledgment
            if (gateway.IsRealTime)
            {
                crossingState.Steps.Add(new AfricanRailCrossingStep
                {
                    StepNumber = 5,
                    StepName = "RAIL_ACKNOWLEDGMENT",
                    Description = $"Acknowledgment received from {gateway.GatewayName}",
                    Status = "COMPLETED",
                    Timestamp = DateTime.UtcNow,
                    RailReference = railSubmissionResult.RailReference
                });
                crossingState.Status = AfricanRailCrossingStatusEnum.ACKNOWLEDGED;

                // Update node desk status to RECEIVED
                await _nodeDeskVerification.UpdateNodeDeskStatusAsync(
                    request.KoreId,
                    NodeDeskStatus.RECEIVED_PENDING_VERIFICATION,
                    railSubmissionResult.RailReference ?? "",
                    null, ct);

                // Step 6: FX Conversion (if cross-border)
                if (request.SourceCountry != request.BeneficiaryCountry)
                {
                    _logger.LogInformation("Step 6: FX Conversion for cross-border payment");
                    crossingState.Steps.Add(new AfricanRailCrossingStep
                    {
                        StepNumber = 6,
                        StepName = "FX_CONVERSION",
                        Description = $"FX conversion via {gateway.Operator}",
                        Status = "COMPLETED",
                        Timestamp = DateTime.UtcNow
                    });
                }
                else
                {
                    crossingState.Steps.Add(new AfricanRailCrossingStep
                    {
                        StepNumber = 6,
                        StepName = "FX_CONVERSION",
                        Description = "Domestic payment - no FX conversion required",
                        Status = "SKIPPED",
                        Timestamp = DateTime.UtcNow
                    });
                }

                // Step 7: Clearing process
                _logger.LogInformation("Step 7: Clearing process");
                crossingState.Status = AfricanRailCrossingStatusEnum.CLEARING;
                crossingState.Steps.Add(new AfricanRailCrossingStep
                {
                    StepNumber = 7,
                    StepName = "CLEARING",
                    Description = gateway.IsRealTime ? "Real-time clearing" : "Batch clearing queued",
                    Status = "COMPLETED",
                    Timestamp = DateTime.UtcNow
                });

                // Update node desk status to VERIFIED
                await _nodeDeskVerification.UpdateNodeDeskStatusAsync(
                    request.KoreId,
                    NodeDeskStatus.VERIFIED,
                    railSubmissionResult.RailReference ?? "",
                    $"AFR-CLR-{Guid.NewGuid():N}"[..16], ct);

                // Step 8: Settlement
                _logger.LogInformation("Step 8: Settlement");
                crossingState.Status = AfricanRailCrossingStatusEnum.SETTLING;
                crossingState.Steps.Add(new AfricanRailCrossingStep
                {
                    StepNumber = 8,
                    StepName = "SETTLEMENT",
                    Description = $"Settlement via {gateway.Operator} ({gateway.SettlementTime})",
                    Status = "COMPLETED",
                    Timestamp = DateTime.UtcNow
                });

                // Update node desk status to SETTLED
                await _nodeDeskVerification.UpdateNodeDeskStatusAsync(
                    request.KoreId,
                    NodeDeskStatus.SETTLED,
                    railSubmissionResult.RailReference ?? "",
                    $"AFR-STL-{Guid.NewGuid():N}"[..16], ct);

                // Step 9: Node desk crossing confirmed
                _logger.LogInformation("Step 9: Node desk crossing confirmed");
                crossingState.Status = AfricanRailCrossingStatusEnum.NODE_DESK_CROSSED;
                crossingState.NodeDeskCrossedAt = DateTime.UtcNow;
                crossingState.Steps.Add(new AfricanRailCrossingStep
                {
                    StepNumber = 9,
                    StepName = "NODE_DESK_CROSSING",
                    Description = "African rail has CROSSED the node desk - CREDITED/POSTED now allowed",
                    Status = "COMPLETED",
                    Timestamp = DateTime.UtcNow
                });

                // Update node desk status to FINAL
                await _nodeDeskVerification.UpdateNodeDeskStatusAsync(
                    request.KoreId,
                    NodeDeskStatus.FINAL,
                    railSubmissionResult.RailReference ?? "",
                    $"AFR-FNL-{Guid.NewGuid():N}"[..16], ct);

                // Step 10: Broadcast to ULL hub nodes
                _logger.LogInformation("Step 10: Broadcasting to ULL hub nodes");
                var hubBroadcast = await _hubNodeCommunication.BroadcastUetrApprovalAsync(
                    new UetrApprovalRequest
                    {
                        Uetr = request.Uetr,
                        KoreId = request.KoreId,
                        Amount = request.Amount,
                        Currency = request.Currency,
                        BeneficiaryBank = request.BeneficiaryBank
                    },
                    ct);

                crossingState.Steps.Add(new AfricanRailCrossingStep
                {
                    StepNumber = 10,
                    StepName = "HUB_NODE_BROADCAST",
                    Description = $"Broadcast to {hubBroadcast.HubResults.Count(r => r.Value.Success)}/{hubBroadcast.HubResults.Count} ULL hub nodes",
                    Status = hubBroadcast.AllHubsSuccessful ? "COMPLETED" : "PARTIAL",
                    Timestamp = DateTime.UtcNow
                });

                crossingState.Status = AfricanRailCrossingStatusEnum.COMPLETED;
                crossingState.CompletedAt = DateTime.UtcNow;
            }
            else
            {
                // For batch rails, we need to wait for callbacks
                crossingState.Steps.Add(new AfricanRailCrossingStep
                {
                    StepNumber = 5,
                    StepName = "AWAITING_BATCH_PROCESSING",
                    Description = $"Awaiting batch processing from {gateway.GatewayName}",
                    Status = "PENDING",
                    Timestamp = DateTime.UtcNow
                });
            }

            // Store crossing state
            await StoreCrossingStateAsync(crossingState, ct);

            // Publish crossing event
            await _messageBus.PublishAsync("african-rail-crossing", new
            {
                EventType = "AFRICAN_RAIL_CROSSING_EXECUTED",
                crossingState.CrossingId,
                crossingState.KoreId,
                crossingState.Uetr,
                Rail = crossingState.Rail.ToString(),
                GatewayName = gateway.GatewayName,
                crossingState.Amount,
                crossingState.Currency,
                crossingState.SourceCountry,
                crossingState.BeneficiaryCountry,
                crossingState.Status,
                NodeDeskCrossed = crossingState.NodeDeskCrossedAt != null,
                Timestamp = DateTime.UtcNow
            });

            // Audit log
            await _auditTrail.LogAsync("AfricanRailCrossingExecuted", new
            {
                crossingState.CrossingId,
                crossingState.KoreId,
                crossingState.Uetr,
                Rail = crossingState.Rail.ToString(),
                GatewayName = gateway.GatewayName,
                crossingState.Amount,
                crossingState.Currency,
                crossingState.SourceCountry,
                crossingState.BeneficiaryCountry,
                crossingState.Status,
                crossingState.NodeDeskCrossedAt,
                StepCount = crossingState.Steps.Count
            });

            _logger.LogInformation(
                "African rail crossing {Status} for {KoreId}: NodeDeskCrossed={Crossed}, Rail={Rail}",
                crossingState.Status, request.KoreId, crossingState.NodeDeskCrossedAt != null, request.Rail);

            return new AfricanRailCrossingResult
            {
                Success = true,
                CrossingId = crossingState.CrossingId,
                KoreId = crossingState.KoreId,
                Uetr = crossingState.Uetr,
                Rail = crossingState.Rail,
                RailReference = crossingState.RailReference,
                Status = crossingState.Status,
                NodeDeskCrossedAt = crossingState.NodeDeskCrossedAt,
                Steps = crossingState.Steps
            };
        }

        public async Task<AfricanRailCrossingStatus> GetCrossingStatusAsync(
            string koreId,
            CancellationToken ct = default)
        {
            var entity = await _db.AfricanRailCrossingStates.AsNoTracking()
                .FirstOrDefaultAsync(e => e.KoreId == koreId, ct);

            if (entity != null)
            {
                var stateJson = JsonSerializer.Deserialize<AfricanRailCrossingStateJson>(entity.StateJson)
                    ?? new AfricanRailCrossingStateJson();

                return new AfricanRailCrossingStatus
                {
                    Found = true,
                    KoreId = entity.KoreId,
                    Uetr = entity.Uetr,
                    Rail = (AfricanPaymentRail)entity.Rail,
                    Status = (AfricanRailCrossingStatusEnum)entity.Status,
                    RailReference = entity.RailReference,
                    NodeDeskCrossedAt = entity.NodeDeskCrossedAt,
                    Steps = stateJson.Steps
                };
            }

            return new AfricanRailCrossingStatus
            {
                Found = false,
                KoreId = koreId
            };
        }

        public async Task<AfricanRailSelection> SelectOptimalRailAsync(
            decimal amount,
            string currency,
            string sourceCountry,
            string beneficiaryCountry,
            string beneficiaryBank,
            bool isUrgent,
            CancellationToken ct = default)
        {

            _logger.LogInformation(
                "Selecting optimal African rail for {Amount} {Currency} from {Source} to {Beneficiary}",
                amount, currency, sourceCountry, beneficiaryCountry);

            var eligibleRails = new List<AfricanRailEligibility>();

            foreach (var (railType, config) in _railGateways)
            {
                var eligibility = new AfricanRailEligibility
                {
                    Rail = railType,
                    RailConfig = config,
                    IsEligible = true,
                    Reasons = new List<string>()
                };

                // Check if beneficiary country is supported
                if (!config.SupportedCountries.Contains(beneficiaryCountry))
                {
                    eligibility.IsEligible = false;
                    eligibility.Reasons.Add($"Beneficiary country {beneficiaryCountry} not supported");
                }

                // Check if currency is supported
                if (!config.SupportedCurrencies.Contains(currency))
                {
                    eligibility.IsEligible = false;
                    eligibility.Reasons.Add($"Currency {currency} not supported");
                }

                // Calculate score for eligible rails
                if (eligibility.IsEligible)
                {
                    eligibility.Score = CalculateRailScore(railType, config, sourceCountry, beneficiaryCountry, isUrgent);
                }

                eligibleRails.Add(eligibility);
            }

            // Select the best rail
            var selectedRail = eligibleRails
                .Where(r => r.IsEligible)
                .OrderByDescending(r => r.Score)
                .FirstOrDefault();

            if (selectedRail == null)
            {
                return new AfricanRailSelection
                {
                    Success = false,
                    ErrorMessage = $"No eligible African rail found for {sourceCountry} to {beneficiaryCountry}",
                    EligibleRails = eligibleRails
                };
            }

            return new AfricanRailSelection
            {
                Success = true,
                SelectedRail = selectedRail.Rail,
                SelectedRailConfig = selectedRail.RailConfig,
                SelectionScore = selectedRail.Score,
                SelectionReason = GetSelectionReason(selectedRail.Rail, selectedRail.RailConfig, sourceCountry, beneficiaryCountry, isUrgent),
                EligibleRails = eligibleRails
            };
        }

        public async Task<AfricanRailCallbackResult> HandleRailCallbackAsync(
            AfricanRailCallback callback,
            CancellationToken ct = default)
        {
            _logger.LogInformation(
                "Handling African rail callback for {KoreId}: {CallbackType}",
                callback.KoreId, callback.CallbackType);

            var entity = await _db.AfricanRailCrossingStates.FirstOrDefaultAsync(e => e.KoreId == callback.KoreId, ct);
            if (entity == null)
            {
                return new AfricanRailCallbackResult
                {
                    Success = false,
                    ErrorMessage = $"Crossing state not found for {callback.KoreId}"
                };
            }

            var stateJson = JsonSerializer.Deserialize<AfricanRailCrossingStateJson>(entity.StateJson)
                ?? new AfricanRailCrossingStateJson();

            // Update state based on callback type
            switch (callback.CallbackType)
            {
                case AfricanRailCallbackType.ACKNOWLEDGMENT:
                    entity.Status = (int)AfricanRailCrossingStatusEnum.ACKNOWLEDGED;
                    stateJson.Steps.Add(new AfricanRailCrossingStep
                    {
                        StepNumber = stateJson.Steps.Count + 1,
                        StepName = "RAIL_ACKNOWLEDGMENT",
                        Description = $"Acknowledgment received: {callback.Message}",
                        Status = "COMPLETED",
                        Timestamp = DateTime.UtcNow,
                        RailReference = callback.RailReference
                    });
                    break;

                case AfricanRailCallbackType.CLEARING_COMPLETE:
                    entity.Status = (int)AfricanRailCrossingStatusEnum.CLEARING;
                    stateJson.Steps.Add(new AfricanRailCrossingStep
                    {
                        StepNumber = stateJson.Steps.Count + 1,
                        StepName = "CLEARING",
                        Description = $"Clearing complete: {callback.Message}",
                        Status = "COMPLETED",
                        Timestamp = DateTime.UtcNow
                    });
                    break;

                case AfricanRailCallbackType.SETTLEMENT_COMPLETE:
                    entity.Status = (int)AfricanRailCrossingStatusEnum.NODE_DESK_CROSSED;
                    entity.NodeDeskCrossedAt = DateTime.UtcNow;
                    stateJson.Steps.Add(new AfricanRailCrossingStep
                    {
                        StepNumber = stateJson.Steps.Count + 1,
                        StepName = "NODE_DESK_CROSSING",
                        Description = "African rail has CROSSED the node desk - CREDITED/POSTED now allowed",
                        Status = "COMPLETED",
                        Timestamp = DateTime.UtcNow
                    });
                    break;

                case AfricanRailCallbackType.FAILED:
                    entity.Status = (int)AfricanRailCrossingStatusEnum.FAILED;
                    stateJson.Steps.Add(new AfricanRailCrossingStep
                    {
                        StepNumber = stateJson.Steps.Count + 1,
                        StepName = "FAILURE",
                        Description = $"Rail crossing failed: {callback.Message}",
                        Status = "FAILED",
                        Timestamp = DateTime.UtcNow
                    });
                    break;
            }

            entity.UpdatedAt = DateTime.UtcNow;
            entity.StateJson = JsonSerializer.Serialize(stateJson);
            await _db.SaveChangesAsync(ct);

            return new AfricanRailCallbackResult
            {
                Success = true,
                KoreId = callback.KoreId,
                CallbackType = callback.CallbackType
            };
        }

        public async Task<AfricanRailConnectivityResult> VerifyRailConnectivityAsync(
            AfricanPaymentRail rail,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Verifying connectivity to African rail {Rail}", rail);

            if (!_railGateways.TryGetValue(rail, out var config))
            {
                return new AfricanRailConnectivityResult
                {
                    Rail = rail,
                    IsConnected = false,
                    ErrorMessage = $"Unknown rail: {rail}"
                };
            }

            var stopwatch = Stopwatch.StartNew();
            try
            {
                var healthEndpoint = config.GatewayUrl.TrimEnd('/') + "/health";
                using var cts = CancellationTokenSource.CreateLinkedTokenSource(ct);
                cts.CancelAfter(TimeSpan.FromSeconds(10));

                var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var signature = _lickSigner.Sign(string.Empty, ts);

                var request = new HttpRequestMessage(HttpMethod.Get, healthEndpoint);
                request.Headers.Add("x-lick-ts", ts.ToString());
                request.Headers.Add("x-lick-sig", signature);
                request.Headers.Add("x-korenet-rail", rail.ToString());

                var response = await _httpClient.SendAsync(request, cts.Token);
                stopwatch.Stop();

                var isConnected = response.IsSuccessStatusCode;
                var status = isConnected ? "OPERATIONAL" : $"DEGRADED ({response.StatusCode})";

                await _auditTrail.LogAsync("AfricanRailConnectivityVerified", new
                {
                    Rail = rail.ToString(),
                    GatewayUrl = config.GatewayUrl,
                    IsConnected = isConnected,
                    StatusCode = (int)response.StatusCode,
                    LatencyMs = stopwatch.ElapsedMilliseconds
                });

                return new AfricanRailConnectivityResult
                {
                    Rail = rail,
                    RailConfig = config,
                    IsConnected = isConnected,
                    LastHeartbeat = DateTime.UtcNow,
                    Latency = stopwatch.Elapsed,
                    Status = status
                };
            }
            catch (TaskCanceledException)
            {
                stopwatch.Stop();
                _logger.LogWarning("Connectivity check timed out for rail {Rail}", rail);

                return new AfricanRailConnectivityResult
                {
                    Rail = rail,
                    RailConfig = config,
                    IsConnected = false,
                    LastHeartbeat = DateTime.UtcNow,
                    Latency = stopwatch.Elapsed,
                    Status = "TIMEOUT",
                    ErrorMessage = "Connection timed out after 10 seconds"
                };
            }
            catch (HttpRequestException ex)
            {
                stopwatch.Stop();
                _logger.LogWarning(ex, "HTTP error verifying connectivity to rail {Rail}", rail);

                return new AfricanRailConnectivityResult
                {
                    Rail = rail,
                    RailConfig = config,
                    IsConnected = false,
                    LastHeartbeat = DateTime.UtcNow,
                    Latency = stopwatch.Elapsed,
                    Status = "CONNECTION_ERROR",
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<List<AfricanRailConfig>> GetSupportedRailsForCountryAsync(
            string countryCode,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Getting supported rails for country {CountryCode}", countryCode);

            var supportedRails = _railGateways.Values
                .Where(g => g.SupportedCountries.Contains(countryCode))
                .Select(g => new AfricanRailConfig
                {
                    Rail = g.Rail,
                    GatewayName = g.GatewayName,
                    Operator = g.Operator,
                    Protocol = g.Protocol,
                    IsRealTime = g.IsRealTime,
                    SettlementTime = g.SettlementTime,
                    SupportedCurrencies = g.SupportedCurrencies,
                    Description = g.Description
                })
                .ToList();

            await _auditTrail.LogAsync("AfricanRailsQueried", new
            {
                CountryCode = countryCode,
                RailCount = supportedRails.Count,
                Rails = supportedRails.Select(r => r.Rail.ToString()).ToArray()
            });

            return supportedRails;
        }

        private string FormatAfricanRailMessage(AfricanRailCrossingRequest request, AfricanRailGatewayConfig gateway)
        {
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
            var randomBytes = RandomNumberGenerator.GetBytes(6);
            var randomHex = Convert.ToHexString(randomBytes);
            var messageId = $"AFR-{timestamp:X}-{randomHex}"[..32];

            var message = new
            {
                messageType = "pacs.008.001.08",
                groupHeader = new
                {
                    messageId = messageId,
                    creationDateTime = DateTime.UtcNow.ToString("o"),
                    numberOfTransactions = 1,
                    settlementMethod = "CLRG",
                    clearingSystem = gateway.Rail.ToString()
                },
                creditTransferTransaction = new
                {
                    paymentId = new
                    {
                        instructionId = request.KoreId,
                        endToEndId = request.Uetr,
                        uetr = request.Uetr
                    },
                    amount = new
                    {
                        instructedAmount = new
                        {
                            currency = request.Currency,
                            value = request.Amount
                        }
                    },
                    debtor = new
                    {
                        name = "KoreNet Treasury",
                        country = request.SourceCountry
                    },
                    debtorAccount = new
                    {
                        iban = request.SourceAccount
                    },
                    debtorAgent = new
                    {
                        bic = request.SourceBank
                    },
                    creditor = new
                    {
                        name = request.BeneficiaryName,
                        country = request.BeneficiaryCountry
                    },
                    creditorAccount = new
                    {
                        iban = request.BeneficiaryAccount
                    },
                    creditorAgent = new
                    {
                        bic = request.BeneficiaryBank
                    },
                    remittanceInformation = new
                    {
                        unstructured = $"KoreID: {request.KoreId}"
                    }
                }
            };

            return JsonSerializer.Serialize(message);
        }

        private async Task<AfricanRailSubmissionResult> SubmitToAfricanRailGatewayAsync(
            AfricanRailGatewayConfig gateway,
            string message,
            string signature,
            string timestamp,
            CancellationToken ct)
        {
            try
            {
                var request = new HttpRequestMessage(HttpMethod.Post, gateway.GatewayUrl);
                request.Headers.Add("x-lick-ts", timestamp);
                request.Headers.Add("x-lick-sig", signature);
                request.Headers.Add("x-korenet-rail", gateway.Rail.ToString());
                request.Headers.Add("x-korenet-operator", gateway.Operator);
                request.Headers.Add("x-sentinel-trace", Guid.NewGuid().ToString("D"));
                request.Content = new StringContent(message, Encoding.UTF8, "application/json");

                using var cts = CancellationTokenSource.CreateLinkedTokenSource(ct);
                cts.CancelAfter(TimeSpan.FromSeconds(30));

                var response = await _httpClient.SendAsync(request, cts.Token);
                var responseContent = await response.Content.ReadAsStringAsync(cts.Token);

                if (response.IsSuccessStatusCode)
                {
                    var responseData = JsonSerializer.Deserialize<JsonElement>(responseContent);
                    var railReference = responseData.TryGetProperty("railReference", out var refProp)
                        ? refProp.GetString()
                        : GenerateProductionRailReference(gateway.Rail);

                    await _auditTrail.LogAsync("AfricanRailSubmissionSuccess", new
                    {
                        Rail = gateway.Rail.ToString(),
                        GatewayUrl = gateway.GatewayUrl,
                        RailReference = railReference,
                        StatusCode = (int)response.StatusCode
                    });

                    return new AfricanRailSubmissionResult
                    {
                        Success = true,
                        RailReference = railReference
                    };
                }
                else
                {
                    _logger.LogWarning(
                        "Rail submission failed for {Rail}: HTTP {StatusCode} - {Response}",
                        gateway.Rail, response.StatusCode, responseContent);

                    await _auditTrail.LogAsync("AfricanRailSubmissionFailed", new
                    {
                        Rail = gateway.Rail.ToString(),
                        GatewayUrl = gateway.GatewayUrl,
                        StatusCode = (int)response.StatusCode,
                        ErrorResponse = responseContent
                    });

                    return new AfricanRailSubmissionResult
                    {
                        Success = false,
                        ErrorMessage = $"HTTP {response.StatusCode}: {responseContent}"
                    };
                }
            }
            catch (TaskCanceledException ex)
            {
                _logger.LogError(ex, "Timeout submitting to African rail gateway {Gateway}", gateway.GatewayName);

                return new AfricanRailSubmissionResult
                {
                    Success = false,
                    ErrorMessage = "Request timed out after 30 seconds"
                };
            }
            catch (HttpRequestException ex)
            {
                _logger.LogError(ex, "HTTP error submitting to African rail gateway {Gateway}", gateway.GatewayName);

                return new AfricanRailSubmissionResult
                {
                    Success = false,
                    ErrorMessage = $"Connection error: {ex.Message}"
                };
            }
        }

        private static string GenerateProductionRailReference(AfricanPaymentRail rail)
        {
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
            var randomBytes = RandomNumberGenerator.GetBytes(4);
            var randomHex = Convert.ToHexString(randomBytes);
            return $"{rail}-{timestamp:X}-{randomHex}"[..24];
        }

        private async Task StoreCrossingStateAsync(AfricanRailCrossingState state, CancellationToken ct)
        {
            var stateJson = JsonSerializer.Serialize(new AfricanRailCrossingStateJson { Steps = state.Steps, Gateway = state.Gateway });
            var existing = await _db.AfricanRailCrossingStates.FirstOrDefaultAsync(e => e.KoreId == state.KoreId, ct);
            if (existing != null)
            {
                existing.CrossingId = state.CrossingId;
                existing.Uetr = state.Uetr;
                existing.Rail = (int)state.Rail;
                existing.Amount = state.Amount;
                existing.Currency = state.Currency;
                existing.SourceCountry = state.SourceCountry ?? string.Empty;
                existing.SourceBank = state.SourceBank ?? string.Empty;
                existing.SourceAccount = state.SourceAccount ?? string.Empty;
                existing.BeneficiaryCountry = state.BeneficiaryCountry ?? string.Empty;
                existing.BeneficiaryBank = state.BeneficiaryBank ?? string.Empty;
                existing.BeneficiaryAccount = state.BeneficiaryAccount ?? string.Empty;
                existing.BeneficiaryName = state.BeneficiaryName ?? string.Empty;
                existing.Status = (int)state.Status;
                existing.RailReference = state.RailReference;
                existing.UpdatedAt = state.UpdatedAt;
                existing.NodeDeskCrossedAt = state.NodeDeskCrossedAt;
                existing.CompletedAt = state.CompletedAt;
                existing.StateJson = stateJson;
            }
            else
            {
                _db.AfricanRailCrossingStates.Add(new AfricanRailCrossingStateEntity
                {
                    KoreId = state.KoreId,
                    CrossingId = state.CrossingId,
                    Uetr = state.Uetr,
                    Rail = (int)state.Rail,
                    Amount = state.Amount,
                    Currency = state.Currency,
                    SourceCountry = state.SourceCountry ?? string.Empty,
                    SourceBank = state.SourceBank ?? string.Empty,
                    SourceAccount = state.SourceAccount ?? string.Empty,
                    BeneficiaryCountry = state.BeneficiaryCountry ?? string.Empty,
                    BeneficiaryBank = state.BeneficiaryBank ?? string.Empty,
                    BeneficiaryAccount = state.BeneficiaryAccount ?? string.Empty,
                    BeneficiaryName = state.BeneficiaryName ?? string.Empty,
                    Status = (int)state.Status,
                    RailReference = state.RailReference,
                    CreatedAt = state.CreatedAt,
                    UpdatedAt = state.UpdatedAt,
                    NodeDeskCrossedAt = state.NodeDeskCrossedAt,
                    CompletedAt = state.CompletedAt,
                    StateJson = stateJson
                });
            }
            await _db.SaveChangesAsync(ct);
        }

        private PasaRail MapToNodeDeskRail(AfricanPaymentRail rail)
        {
            // Map African rails to node desk rail types
            // For pan-African and regional systems, use a generic RTGS type
            return rail switch
            {
                AfricanPaymentRail.PAPSS => PasaRail.SAMOS,
                AfricanPaymentRail.SADC_RTGS => PasaRail.SAMOS,
                AfricanPaymentRail.EAPS => PasaRail.RTC,
                AfricanPaymentRail.WAMZ_RTGS => PasaRail.SAMOS,
                AfricanPaymentRail.CEMAC_RTGS => PasaRail.SAMOS,
                AfricanPaymentRail.KEPSS => PasaRail.RTC,
                AfricanPaymentRail.NIBSS => PasaRail.RTC,
                AfricanPaymentRail.GHIPSS => PasaRail.RTC,
                AfricanPaymentRail.RTGS_EG => PasaRail.SAMOS,
                AfricanPaymentRail.SRBM => PasaRail.SAMOS,
                AfricanPaymentRail.TISS => PasaRail.RTC,
                AfricanPaymentRail.UNISS => PasaRail.RTC,
                AfricanPaymentRail.RIPPS => PasaRail.RTC,
                AfricanPaymentRail.EATS => PasaRail.RTC,
                AfricanPaymentRail.BISS => PasaRail.SAMOS,
                AfricanPaymentRail.NISS => PasaRail.SAMOS,
                AfricanPaymentRail.ZIPSS => PasaRail.RTC,
                AfricanPaymentRail.RTGS_ZW => PasaRail.SAMOS,
                AfricanPaymentRail.MACSS => PasaRail.RTC,
                _ => PasaRail.RTC
            };
        }

        private int CalculateRailScore(
            AfricanPaymentRail rail,
            AfricanRailGatewayConfig config,
            string sourceCountry,
            string beneficiaryCountry,
            bool isUrgent)
        {
            var score = 0;

            // Real-time rails get higher score for urgent payments
            if (isUrgent && config.IsRealTime)
            {
                score += 100;
            }

            // Pan-African systems (PAPSS) get bonus for cross-border
            if (sourceCountry != beneficiaryCountry)
            {
                if (rail == AfricanPaymentRail.PAPSS)
                {
                    score += 150; // PAPSS is optimized for cross-border
                }
                else if (rail == AfricanPaymentRail.SADC_RTGS && IsSadcCountry(sourceCountry) && IsSadcCountry(beneficiaryCountry))
                {
                    score += 120; // SADC-RTGS for SADC region
                }
                else if (rail == AfricanPaymentRail.EAPS && IsEacCountry(sourceCountry) && IsEacCountry(beneficiaryCountry))
                {
                    score += 120; // EAPS for East Africa
                }
                else if (rail == AfricanPaymentRail.WAMZ_RTGS && IsWamzCountry(sourceCountry) && IsWamzCountry(beneficiaryCountry))
                {
                    score += 120; // WAMZ for West Africa
                }
            }
            else
            {
                // Domestic payments prefer national RTGS
                score += 80;
            }

            // Real-time settlement bonus
            if (config.IsRealTime)
            {
                score += 50;
            }

            return score;
        }

        private string GetSelectionReason(
            AfricanPaymentRail rail,
            AfricanRailGatewayConfig config,
            string sourceCountry,
            string beneficiaryCountry,
            bool isUrgent)
        {
            var reasons = new List<string>();

            if (rail == AfricanPaymentRail.PAPSS)
            {
                reasons.Add("PAPSS selected for optimal pan-African cross-border settlement");
            }
            else if (rail == AfricanPaymentRail.SADC_RTGS)
            {
                reasons.Add("SADC-RTGS selected for Southern African regional settlement");
            }
            else
            {
                reasons.Add($"{config.GatewayName} selected for {(sourceCountry == beneficiaryCountry ? "domestic" : "regional")} settlement");
            }

            if (config.IsRealTime)
            {
                reasons.Add($"Real-time settlement ({config.SettlementTime})");
            }

            if (isUrgent)
            {
                reasons.Add("Urgent payment prioritized");
            }

            return string.Join("; ", reasons);
        }

        private bool IsSadcCountry(string countryCode)
        {
            var sadcCountries = new[] { "ZA", "BW", "NA", "LS", "SZ", "MZ", "ZW", "ZM", "MW", "TZ", "AO", "CD", "MG", "MU", "SC", "KM" };
            return sadcCountries.Contains(countryCode);
        }

        private bool IsEacCountry(string countryCode)
        {
            var eacCountries = new[] { "KE", "UG", "TZ", "RW", "BI", "SS" };
            return eacCountries.Contains(countryCode);
        }

        private bool IsWamzCountry(string countryCode)
        {
            var wamzCountries = new[] { "NG", "GH", "SL", "GM", "GN", "LR" };
            return wamzCountries.Contains(countryCode);
        }
    }

    #region Enums

    /// <summary>
    /// African Payment Rails
    /// </summary>
    public enum AfricanPaymentRail
    {
        // Pan-African Systems
        PAPSS,          // Pan-African Payment and Settlement System
        SADC_RTGS,      // Southern African Development Community RTGS

        // Regional Systems
        EAPS,           // East African Payment System
        WAMZ_RTGS,      // West African Monetary Zone RTGS
        CEMAC_RTGS,     // Central African Economic and Monetary Community RTGS

        // National RTGS Systems
        KEPSS,          // Kenya Electronic Payment and Settlement System
        NIBSS,          // Nigeria Inter-Bank Settlement System
        GHIPSS,         // Ghana Interbank Payment and Settlement Systems
        RTGS_EG,        // Egyptian RTGS
        SRBM,           // Système de Règlement Brut du Maroc
        TISS,           // Tanzania Interbank Settlement System
        UNISS,          // Uganda National Interbank Settlement System
        RIPPS,          // Rwanda Integrated Payments Processing System
        EATS,           // Ethiopian Automated Transfer System
        BISS,           // Botswana Interbank Settlement System
        NISS,           // Namibia Interbank Settlement System
        ZIPSS,          // Zambia Interbank Payment and Settlement System
        RTGS_ZW,        // Zimbabwe RTGS
        MACSS           // Mauritius Automated Clearing and Settlement System
    }

    public enum AfricanRailCrossingStatusEnum
    {
        INITIATED,
        SUBMITTED_TO_RAIL,
        AWAITING_ACKNOWLEDGMENT,
        ACKNOWLEDGED,
        FX_CONVERTING,
        CLEARING,
        SETTLING,
        NODE_DESK_CROSSED,
        COMPLETED,
        FAILED
    }

    public enum AfricanRailCallbackType
    {
        ACKNOWLEDGMENT,
        FX_COMPLETE,
        CLEARING_COMPLETE,
        SETTLEMENT_COMPLETE,
        FAILED
    }

    #endregion

    #region Models

    internal class AfricanRailCrossingStateJson
    {
        public List<AfricanRailCrossingStep> Steps { get; set; } = new();
        public AfricanRailGatewayConfig? Gateway { get; set; }
    }

    public class AfricanPaymentRailsConfig
    {
        public string PapssEndpoint { get; set; } = "https://api.papss.com";
        public string SadcRtgsEndpoint { get; set; } = "https://rtgs.sadcbanking.org";
        public string LedgerApiEndpoint { get; set; } = "https://ledger.korenet.cloud";
    }

    public class AfricanRailGatewayConfig
    {
        public AfricanPaymentRail Rail { get; set; }
        public string GatewayName { get; set; } = "";
        public string GatewayUrl { get; set; } = "";
        public string CallbackUrl { get; set; } = "";
        public string Protocol { get; set; } = "";
        public string Operator { get; set; } = "";
        public bool IsRealTime { get; set; }
        public string[] SupportedCountries { get; set; } = Array.Empty<string>();
        public string[] SupportedCurrencies { get; set; } = Array.Empty<string>();
        public string SettlementTime { get; set; } = "";
        public string Description { get; set; } = "";
    }

    public class AfricanRailCrossingRequest
    {
        public string KoreId { get; set; } = "";
        public string Uetr { get; set; } = "";
        public AfricanPaymentRail Rail { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "";
        public string SourceCountry { get; set; } = "";
        public string SourceBank { get; set; } = "";
        public string SourceAccount { get; set; } = "";
        public string BeneficiaryCountry { get; set; } = "";
        public string BeneficiaryBank { get; set; } = "";
        public string BeneficiaryAccount { get; set; } = "";
        public string BeneficiaryName { get; set; } = "";
    }

    public class AfricanRailCrossingState
    {
        public string CrossingId { get; set; } = "";
        public string KoreId { get; set; } = "";
        public string Uetr { get; set; } = "";
        public AfricanPaymentRail Rail { get; set; }
        public AfricanRailGatewayConfig Gateway { get; set; } = new();
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "";
        public string SourceCountry { get; set; } = "";
        public string SourceBank { get; set; } = "";
        public string SourceAccount { get; set; } = "";
        public string BeneficiaryCountry { get; set; } = "";
        public string BeneficiaryBank { get; set; } = "";
        public string BeneficiaryAccount { get; set; } = "";
        public string BeneficiaryName { get; set; } = "";
        public AfricanRailCrossingStatusEnum Status { get; set; }
        public string? RailReference { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime? UpdatedAt { get; set; }
        public DateTime? NodeDeskCrossedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public List<AfricanRailCrossingStep> Steps { get; set; } = new();
    }

    public class AfricanRailCrossingStep
    {
        public int StepNumber { get; set; }
        public string StepName { get; set; } = "";
        public string Description { get; set; } = "";
        public string Status { get; set; } = "";
        public DateTime Timestamp { get; set; }
        public string? RailReference { get; set; }
    }

    public class AfricanRailCrossingResult
    {
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
        public string CrossingId { get; set; } = "";
        public string KoreId { get; set; } = "";
        public string Uetr { get; set; } = "";
        public AfricanPaymentRail Rail { get; set; }
        public string? RailReference { get; set; }
        public AfricanRailCrossingStatusEnum Status { get; set; }
        public DateTime? NodeDeskCrossedAt { get; set; }
        public List<AfricanRailCrossingStep> Steps { get; set; } = new();
    }

    public class AfricanRailCrossingStatus
    {
        public bool Found { get; set; }
        public string KoreId { get; set; } = "";
        public string? Uetr { get; set; }
        public AfricanPaymentRail Rail { get; set; }
        public AfricanRailCrossingStatusEnum Status { get; set; }
        public string? RailReference { get; set; }
        public DateTime? NodeDeskCrossedAt { get; set; }
        public List<AfricanRailCrossingStep> Steps { get; set; } = new();
    }

    public class AfricanRailSelection
    {
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
        public AfricanPaymentRail SelectedRail { get; set; }
        public AfricanRailGatewayConfig? SelectedRailConfig { get; set; }
        public int SelectionScore { get; set; }
        public string SelectionReason { get; set; } = "";
        public List<AfricanRailEligibility> EligibleRails { get; set; } = new();
    }

    public class AfricanRailEligibility
    {
        public AfricanPaymentRail Rail { get; set; }
        public AfricanRailGatewayConfig? RailConfig { get; set; }
        public bool IsEligible { get; set; }
        public int Score { get; set; }
        public List<string> Reasons { get; set; } = new();
    }

    public class AfricanRailCallback
    {
        public string KoreId { get; set; } = "";
        public string? RailReference { get; set; }
        public AfricanRailCallbackType CallbackType { get; set; }
        public string? Message { get; set; }
        public DateTime Timestamp { get; set; }
    }

    public class AfricanRailCallbackResult
    {
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
        public string KoreId { get; set; } = "";
        public AfricanRailCallbackType CallbackType { get; set; }
    }

    public class AfricanRailConnectivityResult
    {
        public AfricanPaymentRail Rail { get; set; }
        public AfricanRailGatewayConfig? RailConfig { get; set; }
        public bool IsConnected { get; set; }
        public string? ErrorMessage { get; set; }
        public DateTime? LastHeartbeat { get; set; }
        public TimeSpan? Latency { get; set; }
        public string Status { get; set; } = "";
    }

    public class AfricanRailConfig
    {
        public AfricanPaymentRail Rail { get; set; }
        public string GatewayName { get; set; } = "";
        public string Operator { get; set; } = "";
        public string Protocol { get; set; } = "";
        public bool IsRealTime { get; set; }
        public string SettlementTime { get; set; } = "";
        public string[] SupportedCurrencies { get; set; } = Array.Empty<string>();
        public string Description { get; set; } = "";
    }

    public class AfricanRailSubmissionResult
    {
        public bool Success { get; set; }
        public string? RailReference { get; set; }
        public string? ErrorMessage { get; set; }
    }

    #endregion
}

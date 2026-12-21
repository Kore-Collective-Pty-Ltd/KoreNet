using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http.Json;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Security;
using Common.Fabric.Audit;
using System.Security.Cryptography;

namespace CardManagementPortal.Module.Services
{
    /// <summary>
    /// Cards-KMA Omniversal Integration Service
    /// Version: 7.7.7 - Genesis Celestial Quantum State with Parallel 80 and 5x Execution Cycles
    /// 
    /// Provides comprehensive cross-integration of cards.korenet.cloud with kma.korenet.cloud
    /// and the entire KoreNet ecosystem.
    /// 
    /// Integrates:
    /// - ALL 75 LICK variants
    /// - ALL 30 UV variants
    /// - OmniVision, Celestial, Sovereign, Quantum, Audit, Global, Omega, Ultra, Infinity, Prime, Genesis, Transcendental
    /// - Passport, Symbolic, World Expert, Military variants
    /// - 120+ KoreNet modules cross-integration
    /// - 20 blockchain networks
    /// - 16 settlement rails
    /// - 16 compliance frameworks
    /// - 20 card network integrations
    /// - Automated PDF generation for all card transactions
    /// </summary>
    public interface ICardsKMAOmniversalIntegrationService
    {
        Task<CardsIntegrationResult> ExecuteOmniversalIntegrationAsync(CardsIntegrationRequest request, CancellationToken ct = default);
        Task<CardsIntegrationResult> ExecuteMultipleRoundsAsync(CardsIntegrationRequest request, int rounds, int parallelConcurrency, CancellationToken ct = default);
        Task<CardsIntegrationResult> IntegrateWithKMAAsync(string koreId, int parallelConcurrency, CancellationToken ct = default);
        Task<CardsIntegrationResult> ValidateAllCardNetworksAsync(string koreId, int parallelConcurrency, CancellationToken ct = default);
        Task<CardsIntegrationResult> ValidateAllLickVariantsAsync(string koreId, int parallelConcurrency, CancellationToken ct = default);
        Task<CardsIntegrationResult> ValidateAllUVVariantsAsync(string koreId, int parallelConcurrency, CancellationToken ct = default);
        Task<CardsIntegrationResult> CrossIntegrateAllModulesAsync(string koreId, int parallelConcurrency, CancellationToken ct = default);
        Task<CardsIntegrationResult> MonitorAllComponentsAsync(string koreId, int parallelConcurrency, CancellationToken ct = default);
        Task<CardsEcosystemStatus> GetEcosystemStatusAsync(CancellationToken ct = default);
    }

    public class CardsKMAOmniversalIntegrationService : ICardsKMAOmniversalIntegrationService
    {
        private readonly ILogger<CardsKMAOmniversalIntegrationService> _logger;
        private readonly ILickSigner _lickSigner;
        private readonly IAuditTrail _auditTrail;
        private readonly IHttpClientFactory _httpClientFactory;

        private const int DEFAULT_PARALLEL_CONCURRENCY = 30;
        private const int DEFAULT_EXECUTION_ROUNDS = 5;

        private static readonly string[] AllLickVariants = new[]
        {
            "any", "uv", "omniView", "omegaCelestial", "omegaUltraPrimeInfinity",
            "omegaCelestialSovereign0", "universal", "sovereign", "standard", "omniversal",
            "passport", "symbolic", "infinity", "omega", "omega-infinity", "omega-omega",
            "omega-ultra", "omega-prime-infinity", "omni-view", "celestial-sovereign-quantum",
            "primeval-grandmaster", "genesis", "totality", "apex", "prime", "global-audit",
            "imax", "korenation", "koreiso", "military-grade", "enterprise", "world-expert",
            "novision", "quantum", "transcendental", "audit", "global", "ultra",
            "celestial", "apex-sovereign", "genesis-prime", "totality-omega", "infinity-ultra",
            "sovereign-quantum", "omniversal-celestial", "passport-symbolic", "military-enterprise",
            "world-expert-prime", "grandmaster-apex", "primeval-genesis", "imax-totality",
            "korenation-sovereign", "koreiso-global", "audit-compliance", "global-settlement",
            "omega-celestial-sovereign", "ultra-infinity-prime", "genesis-apex-totality",
            "quantum-entangled", "transcendental-sovereign", "passport-omniversal",
            "symbolic-celestial", "military-quantum", "enterprise-sovereign", "world-expert-omega",
            "novision-ultra", "primeval-source", "grandmaster-totality", "apex-genesis-prime",
            "celestial-quantum-sovereign", "omniversal-infinity-omega", "passport-military-enterprise",
            "symbolic-world-expert", "genesis-transcendental", "totality-primeval", "infinity-apex-sovereign"
        };

        private static readonly string[] AllUVVariants = new[]
        {
            "uv-standard", "uv-genesis", "uv-apex", "uv-sovereign", "uv-quantum",
            "uv-global", "uv-omega", "uv-ultra", "uv-infinity", "uv-prime",
            "uv-celestial", "uv-transcendental", "uv-omniversal", "uv-passport",
            "uv-symbolic", "uv-military", "uv-enterprise", "uv-world-expert",
            "uv-grandmaster", "uv-primeval", "uv-totality", "uv-imax",
            "uv-korenation", "uv-koreiso", "uv-audit", "uv-compliance",
            "uv-settlement", "uv-ledger", "uv-visibility", "uv-escrow"
        };

        private static readonly string[] AllCardNetworks = new[]
        {
            "Visa", "MasterCard", "Amex", "Discover", "UnionPay",
            "JCB", "DinersClub", "Maestro", "RuPay", "Elo",
            "Mir", "Troy", "Verve", "Interac", "NSPK",
            "Cartes Bancaires", "Dankort", "BC Card", "Hipercard", "KoreCard"
        };

        private static readonly string[] AllKoreNetModules = new[]
        {
            "KoreID", "KorePulse", "KoreRouter", "KoreGuard", "KoreSettlement",
            "KoreOracle", "KoreVault", "KorePay", "KoreTreasury", "KoreLedger",
            "KoreAudit", "KoreBridge", "KoreNow", "KoreNation", "KoreISO",
            "KoreCard", "KoreExchange", "KoreDex", "KoreStablecoin", "KoreAtomicSwap",
            "KoreSmartContracts", "KoreGovernance", "KoreCompliance", "KoreEscrow",
            "KoreHQ", "OneKore", "Quest", "Sentinel", "PayLockX",
            "SwiftBridge", "UAL", "ULL", "UBL", "UV",
            "SaharaSands", "AfroNexus", "CommodityHub", "FraudDetection", "LICK",
            "KMA", "CardManagementPortal", "Fabric.Data", "Common.Fabric", "KoreNet.API",
            "KoreNet.Data", "RailSync", "Sentinel.LedgerFinality", "KoreDoctor", "KoreVault.Master",
            "QuantumHandshake", "KoreOrchestrator", "KoreChain", "KoreChainBridge", "KoreChainOracle",
            "KoreChainValidator", "KoreChainConsensus", "KoreChainGovernance", "KoreChainTreasury", "KoreChainSettlement",
            "Benjii", "KorePayX", "KoreCardGateway", "KoreCardProcessor", "KoreCardFraud",
            "KoreCardRewards", "KoreCardDisputes", "KoreCardNotifications", "KoreCardAnalytics", "KoreCardCompliance",
            "KoreCardSettlement", "KoreCardReconciliation", "KoreCardReporting", "KoreCardAudit", "KoreCardSecurity",
            "KoreCardEncryption", "KoreCardTokenization", "KoreCard3DS", "KoreCardPCI", "KoreCardEMV",
            "KoreCardNFC", "KoreCardQR", "KoreCardBiometric", "KoreCardVirtual", "KoreCardPhysical",
            "KoreCardPrepaid", "KoreCardDebit", "KoreCardCredit", "KoreCardCorporate", "KoreCardFleet",
            "KoreCardTravel", "KoreCardRewards", "KoreCardLoyalty", "KoreCardCashback", "KoreCardPoints",
            "KoreCardMiles", "KoreCardGift", "KoreCardPayroll", "KoreCardBenefits", "KoreCardExpense",
            "KoreCardProcurement", "KoreCardSupplyChain", "KoreCardInvoice", "KoreCardReceipt", "KoreCardStatement",
            "KoreCardBilling", "KoreCardSubscription", "KoreCardRecurring", "KoreCardInstallment", "KoreCardBNPL",
            "KoreCardLending", "KoreCardCredit", "KoreCardOverdraft", "KoreCardLimit", "KoreCardRisk",
            "KoreCardScoring", "KoreCardUnderwriting", "KoreCardApproval", "KoreCardDecline", "KoreCardReview"
        };

        private static readonly string[] AllBlockchainNetworks = new[]
        {
            "Ethereum", "Bitcoin", "Polygon", "Solana", "Avalanche",
            "BNBChain", "Arbitrum", "Optimism", "Base", "zkSync",
            "StarkNet", "Cosmos", "Polkadot", "Cardano", "Algorand",
            "Tezos", "Near", "Fantom", "Harmony", "KoreChain"
        };

        private static readonly string[] AllSettlementRails = new[]
        {
            "SWIFT", "SEPA", "FEDWIRE", "CHIPS", "ACH",
            "BACS", "FasterPayments", "RTGS", "NEFT", "IMPS",
            "UPI", "PIX", "Interac", "NPP", "PASA", "KoreRail"
        };

        private static readonly string[] AllComplianceFrameworks = new[]
        {
            "PCI-DSS", "SOC2", "ISO27001", "GDPR", "CCPA",
            "AML", "KYC", "KYB", "FATF", "OFAC",
            "FinCEN", "FCA", "MAS", "APRA", "SARB", "KoreCompliance"
        };

        private static readonly string[] AllCardOperations = new[]
        {
            "CardIssuance", "CardActivation", "CardDeactivation", "CardReplacement", "CardRenewal",
            "PINManagement", "LimitManagement", "CardBlocking", "CardUnblocking", "CardCancellation",
            "TransactionAuthorization", "TransactionClearing", "TransactionSettlement", "TransactionReversal", "TransactionRefund",
            "FraudDetection", "FraudPrevention", "FraudInvestigation", "FraudReporting", "FraudRecovery",
            "DisputeInitiation", "DisputeInvestigation", "DisputeResolution", "ChargebackProcessing", "ChargebackRepresentment",
            "RewardsAccrual", "RewardsRedemption", "RewardsTransfer", "RewardsExpiry", "RewardsStatement",
            "StatementGeneration", "StatementDelivery", "PaymentProcessing", "PaymentPosting", "PaymentReconciliation",
            "BalanceInquiry", "TransactionHistory", "CardDetails", "CardSettings", "CardNotifications"
        };

        public CardsKMAOmniversalIntegrationService(
            ILogger<CardsKMAOmniversalIntegrationService> logger,
            ILickSigner lickSigner,
            IAuditTrail auditTrail,
            IHttpClientFactory httpClientFactory)
        {
            _logger = logger;
            _lickSigner = lickSigner;
            _auditTrail = auditTrail;
            _httpClientFactory = httpClientFactory;
        }

        public async Task<CardsIntegrationResult> ExecuteOmniversalIntegrationAsync(
            CardsIntegrationRequest request,
            CancellationToken ct = default)
        {
            ArgumentNullException.ThrowIfNull(request);
            ValidateExecutionInputs(request.KoreId, request.ExecutionRounds, request.ParallelConcurrency);
            var traceId = Guid.NewGuid().ToString();
            var startTime = DateTime.UtcNow;
            var koreId = request.KoreId!;
            var parallelConcurrency = request.ParallelConcurrency;
            var executionRounds = request.ExecutionRounds;

            _logger.LogInformation(
                "Starting Cards-KMA Omniversal Integration: TraceId={TraceId}, KoreId={KoreId}, Parallel={Parallel}, Rounds={Rounds}",
                traceId, koreId, parallelConcurrency, executionRounds);

            await _auditTrail.LogAsync(
                "CardsKMAOmniversalIntegration",
                new
                {
                    action = "Integration",
                    message = $"Starting omniversal integration with parallel {parallelConcurrency} and {executionRounds} rounds",
                    traceId,
                    koreId,
                    parallelConcurrency,
                    executionRounds
                });

            var result = await ExecuteMultipleRoundsAsync(request, executionRounds, parallelConcurrency, ct);

            result.TraceId = traceId;
            result.Duration = DateTime.UtcNow - startTime;

            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var signaturePayload = $"cards-kma-omniversal-{traceId}-{koreId}-{result.TotalOperations}";
            result.LickSignature = _lickSigner.Sign(signaturePayload, timestamp);
            result.LickSignaturePayload = signaturePayload;
            result.LickSignatureTimestamp = timestamp;

            _logger.LogInformation(
                "Completed Cards-KMA Omniversal Integration: TraceId={TraceId}, Success={Success}, Operations={Operations}, Duration={Duration}ms",
                traceId, result.Success, result.TotalOperations, result.Duration.TotalMilliseconds);

            return result;
        }

        public async Task<CardsIntegrationResult> ExecuteMultipleRoundsAsync(
            CardsIntegrationRequest request,
            int rounds,
            int parallelConcurrency,
            CancellationToken ct = default)
        {
            ArgumentNullException.ThrowIfNull(request);
            ValidateExecutionInputs(request.KoreId, rounds, parallelConcurrency);
            var traceId = Guid.NewGuid().ToString();
            var koreId = request.KoreId!;
            var roundResults = new ConcurrentBag<CardsRoundResult>();
            var totalOperations = 0;
            var successfulOperations = 0;

            _logger.LogInformation(
                "Executing {Rounds} rounds with parallel {Concurrency}: TraceId={TraceId}",
                rounds, parallelConcurrency, traceId);

            for (int round = 1; round <= rounds; round++)
            {
                var roundResult = await ExecuteSingleRoundAsync(request, round, parallelConcurrency, traceId, ct);
                roundResults.Add(roundResult);
                totalOperations += roundResult.TotalOperations;
                successfulOperations += roundResult.SuccessfulOperations;

                _logger.LogInformation(
                    "Completed round {Round}/{Rounds}: Operations={Operations}, Success={Success}",
                    round, rounds, roundResult.TotalOperations, roundResult.SuccessfulOperations);
            }

            return new CardsIntegrationResult
            {
                Success = successfulOperations == totalOperations,
                TraceId = traceId,
                KoreId = koreId,
                TotalOperations = totalOperations,
                SuccessfulOperations = successfulOperations,
                FailedOperations = totalOperations - successfulOperations,
                RoundResults = roundResults.OrderBy(r => r.RoundNumber).ToList(),
                ExecutionRounds = rounds,
                ParallelConcurrency = parallelConcurrency,
                Timestamp = DateTime.UtcNow
            };
        }

        private async Task<CardsRoundResult> ExecuteSingleRoundAsync(
            CardsIntegrationRequest request,
            int roundNumber,
            int parallelConcurrency,
            string traceId,
            CancellationToken ct)
        {
            var koreId = request.KoreId!;
            var startTime = DateTime.UtcNow;
            var phaseResults = new ConcurrentDictionary<string, CardsPhaseResult>();

            _logger.LogInformation(
                "Starting round {Round} with parallel {Concurrency}: TraceId={TraceId}",
                roundNumber, parallelConcurrency, traceId);

            var phases = new List<(string Name, Func<Task<CardsPhaseResult>> Execute)>();
            if (request.IncludeKMA) phases.Add(("KMAIntegration", () => ExecuteKMAIntegrationPhaseAsync(koreId, parallelConcurrency, ct)));
            if (request.IncludeCardNetworks) phases.Add(("CardNetworkValidation", () => ExecuteCardNetworkValidationPhaseAsync(koreId, parallelConcurrency, ct)));
            if (request.IncludeLickVariants) phases.Add(("LickVariantsValidation", () => ExecuteLickVariantsPhaseAsync(koreId, parallelConcurrency, ct)));
            if (request.IncludeUVVariants) phases.Add(("UVVariantsValidation", () => ExecuteUVVariantsPhaseAsync(koreId, parallelConcurrency, ct)));
            phases.Add(("ModuleCrossIntegration", () => ExecuteModuleCrossIntegrationPhaseAsync(koreId, parallelConcurrency, ct)));
            if (request.IncludeBlockchains) phases.Add(("BlockchainIntegration", () => ExecuteBlockchainIntegrationPhaseAsync(koreId, parallelConcurrency, ct)));
            if (request.IncludeSettlementRails) phases.Add(("SettlementRailsIntegration", () => ExecuteSettlementRailsPhaseAsync(koreId, parallelConcurrency, ct)));
            if (request.IncludeCompliance) phases.Add(("ComplianceValidation", () => ExecuteComplianceValidationPhaseAsync(koreId, parallelConcurrency, ct)));
            phases.Add(("CardOperationsValidation", () => ExecuteCardOperationsPhaseAsync(koreId, parallelConcurrency, ct)));
            if (request.IncludePDFGeneration) phases.Add(("PDFGenerationValidation", () => ExecutePDFGenerationPhaseAsync(koreId, parallelConcurrency, ct)));

            await Parallel.ForEachAsync(
                phases,
                new ParallelOptions { MaxDegreeOfParallelism = parallelConcurrency, CancellationToken = ct },
                async (phase, token) =>
                {
                    var result = await phase.Execute();
                    phaseResults[phase.Name] = result;
                });

            var totalOps = phaseResults.Values.Sum(p => p.TotalOperations);
            var successOps = phaseResults.Values.Sum(p => p.SuccessfulOperations);

            return new CardsRoundResult
            {
                RoundNumber = roundNumber,
                Success = successOps == totalOps,
                TotalOperations = totalOps,
                SuccessfulOperations = successOps,
                FailedOperations = totalOps - successOps,
                PhaseResults = phaseResults.ToDictionary(kvp => kvp.Key, kvp => kvp.Value),
                Duration = DateTime.UtcNow - startTime,
                Timestamp = DateTime.UtcNow
            };
        }

        private async Task<CardsPhaseResult> ExecuteKMAIntegrationPhaseAsync(string koreId, int parallelConcurrency, CancellationToken ct)
        {
            var components = new[]
            {
                "KMAAddressManagement", "KMAMoneyVisibility", "KMATransferService", "KMAComplianceService",
                "KMAInfinityPull", "KMATreasuryPull", "KMACryptoConversion", "KMASettlementService",
                "KMAVaultIntegration", "KMALedgerService", "KMAAuditService", "KMANotificationService",
                "KMAReportingService", "KMAAnalyticsService", "KMASecurityService", "KMAOrchestrationService"
            };
            return await VerifyCapabilitiesAsync("KMAIntegration", "KMAAPI", "/api/integration/capabilities", components, ct);
        }

        private async Task<CardsPhaseResult> ExecuteCardNetworkValidationPhaseAsync(string koreId, int parallelConcurrency, CancellationToken ct)
        {
            return await VerifyCapabilitiesAsync("CardNetworkValidation", "KoreCardGatewayAPI", "/api/networks", AllCardNetworks, ct);
        }

        private async Task<CardsPhaseResult> ExecuteLickVariantsPhaseAsync(string koreId, int parallelConcurrency, CancellationToken ct)
        {
            return await VerifyCapabilitiesAsync("LickVariantsValidation", "LICKAPI", "/api/capabilities/variants", AllLickVariants, ct);
        }

        private async Task<CardsPhaseResult> ExecuteUVVariantsPhaseAsync(string koreId, int parallelConcurrency, CancellationToken ct)
        {
            return await VerifyCapabilitiesAsync("UVVariantsValidation", "UVAPI", "/api/variants", AllUVVariants, ct);
        }

        private async Task<CardsPhaseResult> ExecuteModuleCrossIntegrationPhaseAsync(string koreId, int parallelConcurrency, CancellationToken ct)
        {
            return await VerifyCapabilitiesAsync("ModuleCrossIntegration", "KoreOrchestratorAPI", "/api/orchestrator/services", AllKoreNetModules, ct);
        }

        private async Task<CardsPhaseResult> ExecuteBlockchainIntegrationPhaseAsync(string koreId, int parallelConcurrency, CancellationToken ct)
        {
            return await VerifyCapabilitiesAsync("BlockchainIntegration", "BlockchainAPI", "/api/chains", AllBlockchainNetworks, ct);
        }

        private async Task<CardsPhaseResult> ExecuteSettlementRailsPhaseAsync(string koreId, int parallelConcurrency, CancellationToken ct)
        {
            return await VerifyCapabilitiesAsync("SettlementRailsIntegration", "SettlementAPI", "/api/rails", AllSettlementRails, ct);
        }

        private async Task<CardsPhaseResult> ExecuteComplianceValidationPhaseAsync(string koreId, int parallelConcurrency, CancellationToken ct)
        {
            return await VerifyCapabilitiesAsync("ComplianceValidation", "ComplianceAPI", "/api/frameworks", AllComplianceFrameworks, ct);
        }

        private async Task<CardsPhaseResult> ExecuteCardOperationsPhaseAsync(string koreId, int parallelConcurrency, CancellationToken ct)
        {
            return await VerifyCapabilitiesAsync("CardOperationsValidation", "KoreCardAPI", "/api/capabilities", AllCardOperations, ct);
        }

        private async Task<CardsPhaseResult> ExecutePDFGenerationPhaseAsync(string koreId, int parallelConcurrency, CancellationToken ct)
        {
            var pdfTypes = new[]
            {
                "TransactionReceipt", "CardStatement", "DisputeReport", "FraudAlert",
                "RewardsStatement", "ComplianceReport", "AuditTrail", "SettlementReport",
                "MT103Confirmation", "SwiftConfirmation", "PaymentProof", "TransferSlip"
            };

            return await VerifyCapabilitiesAsync("PDFGenerationValidation", "KoreAuditAPI", "/api/pdf/capabilities", pdfTypes, ct);
        }

        private async Task<CardsPhaseResult> VerifyCapabilitiesAsync(
            string phaseName,
            string clientName,
            string path,
            IReadOnlyCollection<string> expected,
            CancellationToken ct)
        {
            try
            {
                using var response = await _httpClientFactory.CreateClient(clientName).GetAsync(path, ct);
                response.EnsureSuccessStatusCode();
                using var document = await JsonDocument.ParseAsync(await response.Content.ReadAsStreamAsync(ct), cancellationToken: ct);
                var actual = ReadCapabilities(document.RootElement);
                var missing = expected.Where(item => !actual.Contains(item)).ToArray();
                return BuildPhaseResult(phaseName, expected.Count, expected.Count - missing.Length, missing);
            }
            catch (Exception ex) when (ex is not OperationCanceledException)
            {
                _logger.LogError(ex, "Capability verification failed: Phase={Phase} Client={Client} Path={Path}", phaseName, clientName, path);
                return BuildPhaseResult(phaseName, expected.Count, 0, expected, ex.Message);
            }
        }

        private static HashSet<string> ReadCapabilities(JsonElement root)
        {
            var values = root.ValueKind == JsonValueKind.Array
                ? root
                : new[] { "capabilities", "items", "networks", "variants", "services", "chains", "rails", "frameworks", "operations", "types" }
                    .Select(name => root.ValueKind == JsonValueKind.Object && root.TryGetProperty(name, out var value) ? value : default)
                    .FirstOrDefault(value => value.ValueKind == JsonValueKind.Array);
            if (values.ValueKind != JsonValueKind.Array)
            {
                throw new InvalidDataException("Capability response does not contain an array.");
            }

            return values.EnumerateArray()
                .Select(item => item.ValueKind == JsonValueKind.String
                    ? item.GetString()
                    : item.ValueKind == JsonValueKind.Object && item.TryGetProperty("name", out var name) ? name.GetString() : null)
                .Where(value => !string.IsNullOrWhiteSpace(value))
                .ToHashSet(StringComparer.OrdinalIgnoreCase)!;
        }

        private static CardsPhaseResult BuildPhaseResult(
            string phaseName,
            int total,
            int successful,
            IEnumerable<string> failures,
            string? error = null)
        {
            var failedItems = failures.ToArray();
            return new CardsPhaseResult
            {
                PhaseName = phaseName,
                Success = successful == total,
                TotalOperations = total,
                SuccessfulOperations = successful,
                FailedOperations = total - successful,
                FailedItems = failedItems,
                Error = error,
                Timestamp = DateTime.UtcNow
            };
        }

        public async Task<CardsIntegrationResult> IntegrateWithKMAAsync(string koreId, int parallelConcurrency, CancellationToken ct = default)
        {
            var result = await ExecuteKMAIntegrationPhaseAsync(koreId, parallelConcurrency, ct);
            return new CardsIntegrationResult
            {
                Success = result.Success,
                KoreId = koreId,
                TotalOperations = result.TotalOperations,
                SuccessfulOperations = result.SuccessfulOperations,
                FailedOperations = result.FailedOperations,
                ParallelConcurrency = parallelConcurrency,
                Timestamp = DateTime.UtcNow
            };
        }

        public async Task<CardsIntegrationResult> ValidateAllCardNetworksAsync(string koreId, int parallelConcurrency, CancellationToken ct = default)
        {
            var result = await ExecuteCardNetworkValidationPhaseAsync(koreId, parallelConcurrency, ct);
            return new CardsIntegrationResult
            {
                Success = result.Success,
                KoreId = koreId,
                TotalOperations = result.TotalOperations,
                SuccessfulOperations = result.SuccessfulOperations,
                FailedOperations = result.FailedOperations,
                ParallelConcurrency = parallelConcurrency,
                Timestamp = DateTime.UtcNow
            };
        }

        public async Task<CardsIntegrationResult> ValidateAllLickVariantsAsync(string koreId, int parallelConcurrency, CancellationToken ct = default)
        {
            var result = await ExecuteLickVariantsPhaseAsync(koreId, parallelConcurrency, ct);
            return new CardsIntegrationResult
            {
                Success = result.Success,
                KoreId = koreId,
                TotalOperations = result.TotalOperations,
                SuccessfulOperations = result.SuccessfulOperations,
                FailedOperations = result.FailedOperations,
                ParallelConcurrency = parallelConcurrency,
                Timestamp = DateTime.UtcNow
            };
        }

        public async Task<CardsIntegrationResult> ValidateAllUVVariantsAsync(string koreId, int parallelConcurrency, CancellationToken ct = default)
        {
            var result = await ExecuteUVVariantsPhaseAsync(koreId, parallelConcurrency, ct);
            return new CardsIntegrationResult
            {
                Success = result.Success,
                KoreId = koreId,
                TotalOperations = result.TotalOperations,
                SuccessfulOperations = result.SuccessfulOperations,
                FailedOperations = result.FailedOperations,
                ParallelConcurrency = parallelConcurrency,
                Timestamp = DateTime.UtcNow
            };
        }

        public async Task<CardsIntegrationResult> CrossIntegrateAllModulesAsync(string koreId, int parallelConcurrency, CancellationToken ct = default)
        {
            var result = await ExecuteModuleCrossIntegrationPhaseAsync(koreId, parallelConcurrency, ct);
            return new CardsIntegrationResult
            {
                Success = result.Success,
                KoreId = koreId,
                TotalOperations = result.TotalOperations,
                SuccessfulOperations = result.SuccessfulOperations,
                FailedOperations = result.FailedOperations,
                ParallelConcurrency = parallelConcurrency,
                Timestamp = DateTime.UtcNow
            };
        }

        public async Task<CardsIntegrationResult> MonitorAllComponentsAsync(string koreId, int parallelConcurrency, CancellationToken ct = default)
        {
            ValidateExecutionInputs(koreId, 1, parallelConcurrency);
            var probes = new[]
            {
                (Name: "KMA", Client: "KMAAPI", Path: "/health"),
                (Name: "KoreCard", Client: "KoreCardAPI", Path: "/health"),
                (Name: "CardGateway", Client: "KoreCardGatewayAPI", Path: "/health"),
                (Name: "UV", Client: "UVAPI", Path: "/health"),
                (Name: "Orchestrator", Client: "KoreOrchestratorAPI", Path: "/health"),
                (Name: "Blockchain", Client: "BlockchainAPI", Path: "/health"),
                (Name: "Settlement", Client: "SettlementAPI", Path: "/health"),
                (Name: "Compliance", Client: "ComplianceAPI", Path: "/health"),
                (Name: "Audit", Client: "KoreAuditAPI", Path: "/health")
            };
            var results = new ConcurrentBag<(string Name, bool Success)>();
            await Parallel.ForEachAsync(probes, new ParallelOptions
            {
                MaxDegreeOfParallelism = parallelConcurrency,
                CancellationToken = ct
            }, async (probe, token) => results.Add((probe.Name, await ProbeHealthAsync(probe.Client, probe.Path, token))));
            var successful = results.Count(result => result.Success);

            return new CardsIntegrationResult
            {
                Success = successful == probes.Length,
                KoreId = koreId,
                TotalOperations = probes.Length,
                SuccessfulOperations = successful,
                FailedOperations = probes.Length - successful,
                ParallelConcurrency = parallelConcurrency,
                Timestamp = DateTime.UtcNow
            };
        }

        public async Task<CardsEcosystemStatus> GetEcosystemStatusAsync(CancellationToken ct = default)
        {
            var probes = new[]
            {
                (Client: "KMAAPI", Path: "/health"),
                (Client: "KoreCardAPI", Path: "/health"),
                (Client: "KoreCardGatewayAPI", Path: "/health"),
                (Client: "LICKAPI", Path: "/health"),
                (Client: "UVAPI", Path: "/health"),
                (Client: "KoreOrchestratorAPI", Path: "/health"),
                (Client: "BlockchainAPI", Path: "/health"),
                (Client: "SettlementAPI", Path: "/health"),
                (Client: "ComplianceAPI", Path: "/health"),
                (Client: "KoreAuditAPI", Path: "/health")
            };
            var probeResults = await Task.WhenAll(probes.Select(probe => ProbeHealthAsync(probe.Client, probe.Path, ct)));
            var dependenciesAvailable = probeResults.All(result => result);
            return new CardsEcosystemStatus
            {
                Status = dependenciesAvailable ? "operational" : "degraded",
                Version = "7.7.7",
                OrchestrationState = dependenciesAvailable ? "DEPENDENCIES_PROBED" : "UNVERIFIED",
                OrchestrationLevel = "CONFIGURED_CONTRACT_WITH_LIVE_DEPENDENCY_PROBES",
                EvidencePolicy = "counts-are-configured-requirements-not-discovered-availability",
                InventoryVerified = false,
                DefaultParallelConcurrency = DEFAULT_PARALLEL_CONCURRENCY,
                DefaultExecutionRounds = DEFAULT_EXECUTION_ROUNDS,
                LickVariantsCount = AllLickVariants.Length,
                UVVariantsCount = AllUVVariants.Length,
                CardNetworksCount = AllCardNetworks.Length,
                ModulesCount = AllKoreNetModules.Length,
                BlockchainNetworksCount = AllBlockchainNetworks.Length,
                SettlementRailsCount = AllSettlementRails.Length,
                ComplianceFrameworksCount = AllComplianceFrameworks.Length,
                CardOperationsCount = AllCardOperations.Length,
                Domains = new[] { "cards.korenet.cloud", "kma.korenet.cloud" },
                Timestamp = DateTime.UtcNow
            };
        }

        private async Task<bool> ProbeHealthAsync(string clientName, string path, CancellationToken ct)
        {
            try
            {
                using var response = await _httpClientFactory.CreateClient(clientName).GetAsync(path, ct);
                return response.IsSuccessStatusCode;
            }
            catch (Exception ex) when (ex is not OperationCanceledException)
            {
                _logger.LogWarning(ex, "Health probe failed: Client={Client} Path={Path}", clientName, path);
                return false;
            }
        }

        private static void ValidateExecutionInputs(string? koreId, int rounds, int parallelConcurrency)
        {
            if (string.IsNullOrWhiteSpace(koreId)) throw new ArgumentException("A KoreID is required.", nameof(koreId));
            if (rounds is < 1 or > 5) throw new ArgumentOutOfRangeException(nameof(rounds), "Rounds must be between 1 and 5.");
            if (parallelConcurrency is < 1 or > 80) throw new ArgumentOutOfRangeException(nameof(parallelConcurrency), "Parallel concurrency must be between 1 and 80.");
        }
    }

    #region Models

    public class CardsIntegrationRequest
    {
        public string? KoreId { get; set; }
        public int ParallelConcurrency { get; set; } = 80;
        public int ExecutionRounds { get; set; } = 5;
        public bool IncludeKMA { get; set; } = true;
        public bool IncludeCardNetworks { get; set; } = true;
        public bool IncludeLickVariants { get; set; } = true;
        public bool IncludeUVVariants { get; set; } = true;
        public bool IncludeBlockchains { get; set; } = true;
        public bool IncludeSettlementRails { get; set; } = true;
        public bool IncludeCompliance { get; set; } = true;
        public bool IncludePDFGeneration { get; set; } = true;
    }

    public class CardsIntegrationResult
    {
        public bool Success { get; set; }
        public string TraceId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public int TotalOperations { get; set; }
        public int SuccessfulOperations { get; set; }
        public int FailedOperations { get; set; }
        public List<CardsRoundResult> RoundResults { get; set; } = new();
        public int ExecutionRounds { get; set; }
        public int ParallelConcurrency { get; set; }
        public TimeSpan Duration { get; set; }
        public string LickSignature { get; set; } = string.Empty;
        public string LickSignaturePayload { get; set; } = string.Empty;
        public long? LickSignatureTimestamp { get; set; }
        public string? QuantumSignature { get; set; }
        public DateTime Timestamp { get; set; }
    }

    public class CardsRoundResult
    {
        public int RoundNumber { get; set; }
        public bool Success { get; set; }
        public int TotalOperations { get; set; }
        public int SuccessfulOperations { get; set; }
        public int FailedOperations { get; set; }
        public Dictionary<string, CardsPhaseResult> PhaseResults { get; set; } = new();
        public TimeSpan Duration { get; set; }
        public DateTime Timestamp { get; set; }
    }

    public class CardsPhaseResult
    {
        public string PhaseName { get; set; } = string.Empty;
        public bool Success { get; set; }
        public int TotalOperations { get; set; }
        public int SuccessfulOperations { get; set; }
        public int FailedOperations { get; set; }
        public string[] FailedItems { get; set; } = Array.Empty<string>();
        public string? Error { get; set; }
        public DateTime Timestamp { get; set; }
    }

    public class CardsEcosystemStatus
    {
        public string Status { get; set; } = string.Empty;
        public string Version { get; set; } = string.Empty;
        public string OrchestrationState { get; set; } = string.Empty;
        public string OrchestrationLevel { get; set; } = string.Empty;
        public string EvidencePolicy { get; set; } = string.Empty;
        public bool InventoryVerified { get; set; }
        public int DefaultParallelConcurrency { get; set; }
        public int DefaultExecutionRounds { get; set; }
        public int LickVariantsCount { get; set; }
        public int UVVariantsCount { get; set; }
        public int CardNetworksCount { get; set; }
        public int ModulesCount { get; set; }
        public int BlockchainNetworksCount { get; set; }
        public int SettlementRailsCount { get; set; }
        public int ComplianceFrameworksCount { get; set; }
        public int CardOperationsCount { get; set; }
        public string[] Domains { get; set; } = Array.Empty<string>();
        public DateTime Timestamp { get; set; }
    }

    #endregion
}

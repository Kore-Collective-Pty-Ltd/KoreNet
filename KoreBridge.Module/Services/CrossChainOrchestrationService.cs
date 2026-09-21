using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Net.Http;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.KoreChain;
using Common.Fabric.Logging;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreBridge.Module.Services;

public interface ICrossChainOrchestrationService
{
    Task<OrchestrationResult> ExecuteFullCrossChainFlowAsync(
        CrossChainTransferRequest request,
        CancellationToken ct = default);

    Task<ValidationResult> ValidateWithMilitaryGradeAsync(
        string transactionHash,
        string chain,
        CancellationToken ct = default);

    Task<MonitoringResult> MonitorCrossChainTransactionAsync(
        string koreId,
        List<string> chains,
        CancellationToken ct = default);
}

public record CrossChainTransferRequest(
    string KoreId,
    string SourceChain,
    string DestinationChain,
    string FromAddress,
    string ToAddress,
    double Amount,
    string Currency,
    Dictionary<string, string>? Metadata = null,
    bool EnableEscrow = true,
    bool EnableOracle = true,
    bool EnableRouter = true,
    bool EnableKoreNow = true,
    bool EnableUniversalLick = true,
    List<string>? PersonaIds = null);

/// <summary>
/// <paramref name="Success"/> reflects SOURCE-chain validation only. Nothing on
/// this path reads the destination chain, so a successful result is not evidence
/// that the destination leg credited — see <paramref name="EvidenceBasis"/>.
/// </summary>
public record OrchestrationResult(
    bool Success,
    string KoreId,
    string TransactionHash,
    string AnchorHash,
    ValidationResult Validation,
    EscrowResult? Escrow,
    RouterResult? Router,
    OracleResult? Oracle,
    KoreNowResult? KoreNow,
    UniversalLickResult? UniversalLick,
    MLFeedResult? MLFeed,
    List<string> ExplorerUrls,
    string EvidenceBasis,
    string? Error = null);

/// <summary>
/// <paramref name="ValidatorType"/> names the layer set that ran, not an
/// external accreditation. <paramref name="EvidenceBasis"/> records which layers
/// actually reached a chain versus which were format-only.
/// </summary>
public record ValidationResult(
    bool IsValid,
    string ValidatorType,
    List<string> ValidationLayers,
    Dictionary<string, bool> LayerResults,
    double SecurityScore,
    string EvidenceBasis,
    string? Error = null);

/// <summary>
/// <paramref name="Status"/> reports what this service can evidence. It never
/// claims LOCKED from a caller-supplied hash alone — confirming an escrow lock
/// requires reading the escrow contract on the source chain.
/// </summary>
public record EscrowResult(
    bool Success,
    string EscrowContractAddress,
    string EscrowTxHash,
    string Status,
    DateTimeOffset? ReleaseTime,
    string EvidenceBasis);

/// <summary>
/// <paramref name="DeclaredEstimatedGas"/> and <paramref name="EstimatedTime"/>
/// are static per-chain estimates, not quotes from a gas oracle or router.
/// </summary>
public record RouterResult(
    bool Success,
    string OptimalRoute,
    List<string> RouteHops,
    double DeclaredEstimatedGas,
    TimeSpan? EstimatedTime,
    string EvidenceBasis);

/// <summary>
/// <paramref name="ExchangeRate"/> is null unless the oracle returned a rate.
/// <paramref name="DeclaredGasPriceGwei"/> is a static per-chain constant, never
/// an oracle reading — it was previously returned in a field named GasPrice
/// alongside a PriceFeedSource pointing at the oracle endpoint.
/// </summary>
public record OracleResult(
    bool Success,
    double? ExchangeRate,
    double DeclaredGasPriceGwei,
    string PriceFeedSource,
    DateTimeOffset Timestamp,
    string EvidenceBasis);

/// <summary>
/// <paramref name="ActualSettlementTime"/> is null unless a settlement engine
/// reported it. <paramref name="FinalityStatus"/> is a declared intent, not an
/// observed chain state: the bridge does not observe destination-chain finality
/// on this path.
/// </summary>
public record KoreNowResult(
    bool Success,
    string? InstantSettlementId,
    TimeSpan? ActualSettlementTime,
    string FinalityStatus,
    string EvidenceBasis);

/// <summary>
/// <paramref name="LickDigest"/> is a SHA-256 digest over request fields, not
/// a keyed signature, so it authenticates nothing. Replay protection is reported
/// as a configured/unconfigured state rather than asserted.
/// </summary>
public record UniversalLickResult(
    bool Success,
    string LickDigest,
    string LickKeyId,
    DateTimeOffset SignedAt,
    string ReplayProtectionState,
    string EvidenceBasis);

/// <summary>
/// <paramref name="AnomalyScore"/> is null — no anomaly model is wired on this
/// path. It previously returned a constant 0.1 ("low anomaly") for every
/// transfer regardless of input.
/// </summary>
public record MLFeedResult(
    bool Success,
    List<string> PersonasNotified,
    Dictionary<string, object> FeatureVector,
    double FraudScore,
    double? AnomalyScore,
    string EvidenceBasis);

public class CrossChainOrchestrationService : ICrossChainOrchestrationService
{
    private readonly IBlockchainAnchoringService _anchoringService;
    private readonly ILogger<CrossChainOrchestrationService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly IMilitaryGradeSecurity _militarySecurity;
    private readonly IIntrusionDetectionSystem _intrusionDetection;
    private readonly IConfiguration _configuration;
    private readonly IEvmJsonRpcClient _rpc;
    private readonly IHttpClientFactory _httpClientFactory;

    private readonly Dictionary<string, string> _validatorEndpoints;

    public CrossChainOrchestrationService(
        IBlockchainAnchoringService anchoringService,
        ILogger<CrossChainOrchestrationService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger,
        IMilitaryGradeSecurity militarySecurity,
        IIntrusionDetectionSystem intrusionDetection,
        IConfiguration configuration,
        IEvmJsonRpcClient rpc,
        IHttpClientFactory httpClientFactory)
    {
        _anchoringService = anchoringService;
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
        _militarySecurity = militarySecurity;
        _intrusionDetection = intrusionDetection;
        _configuration = configuration;
        _rpc = rpc ?? throw new ArgumentNullException(nameof(rpc));
        _httpClientFactory = httpClientFactory;

        _validatorEndpoints = LoadValidatorEndpoints(configuration);
    }

    private static Dictionary<string, string> LoadValidatorEndpoints(IConfiguration configuration)
    {
        var endpoints = new Dictionary<string, string>();
        var section = configuration.GetSection("KoreBridge:ValidatorEndpoints");
        foreach (var child in section.GetChildren())
        {
            if (!string.IsNullOrWhiteSpace(child.Value))
            {
                endpoints[child.Key.ToLowerInvariant()] = child.Value;
            }
        }

        if (endpoints.Count == 0)
        {
            endpoints["ethereum"] = "http://ethereum-validator.korenet.svc:50051";
            endpoints["korechain"] = "http://korechain-validators.korenet.svc:80";
            endpoints["tron"] = "http://tron-validator.korenet.svc:50051";
            endpoints["polygon"] = "http://polygon-validator.korenet.svc:50051";
            endpoints["bsc"] = "http://bsc-validator.korenet.svc:50051";
            endpoints["avalanche"] = "http://avalanche-validator.korenet.svc:50051";
            endpoints["arbitrum"] = "http://arbitrum-validator.korenet.svc:50051";
            endpoints["optimism"] = "http://optimism-validator.korenet.svc:50051";
            endpoints["base"] = "http://base-validator.korenet.svc:50051";
            endpoints["bitcoin"] = "http://kbtcnode.korenet.svc:80";
        }

        return endpoints;
    }

    /// <summary>
    /// Returns the configured JSON-RPC URL for the chain via
    /// <c>KoreBridge:RpcEndpoints:{chain}</c>. Returns null (not a default)
    /// when unconfigured so callers fail-closed.
    /// </summary>
    private string? RpcUrlFor(string chain)
    {
        if (string.IsNullOrWhiteSpace(chain)) return null;
        var url = _configuration[$"KoreBridge:RpcEndpoints:{chain.ToLower()}"];
        return string.IsNullOrWhiteSpace(url) ? null : url;
    }

    private int MinConfirmationsFor(string chain)
    {
        // Per-chain override: KoreBridge:MinConfirmations:{chain}; fallback to
        // KoreBridge:MinConfirmations:default; then hard-default of 12.
        var perChain = _configuration[$"KoreBridge:MinConfirmations:{chain.ToLower()}"];
        if (int.TryParse(perChain, out var n1) && n1 >= 0) return n1;
        var def = _configuration["KoreBridge:MinConfirmations:default"];
        if (int.TryParse(def, out var n2) && n2 >= 0) return n2;
        return 12;
    }

    public async Task<OrchestrationResult> ExecuteFullCrossChainFlowAsync(
        CrossChainTransferRequest request,
        CancellationToken ct = default)
    {
        try
        {
            await _structuredLogger.LogInformationAsync("CrossChainOrchestration.Start", new
            {
                request.KoreId,
                request.SourceChain,
                request.DestinationChain,
                request.Amount,
                request.Currency
            });

            await _militarySecurity.LogSecurityEventAsync(
                "CrossChainTransferValidation",
                $"KoreId: {request.KoreId}, {request.SourceChain}->{request.DestinationChain}, Amount: {request.Amount}",
                Common.Fabric.Security.SecurityLevel.High
            );

            var intrusionAllowed = await _intrusionDetection.AnalyzeRequestAsync(
                request.KoreId ?? "unknown",
                $"/crosschain/transfer/{request.SourceChain}/{request.DestinationChain}",
                "KoreNet-CrossChain/1.0"
            );

            if (!intrusionAllowed)
            {
                throw new SecurityException($"Intrusion detected for KoreId: {request.KoreId}");
            }

            UniversalLickResult? lickResult = null;
            if (request.EnableUniversalLick)
            {
                lickResult = await ExecuteUniversalLickAsync(request, ct);
            }

            RouterResult? routerResult = null;
            if (request.EnableRouter)
            {
                routerResult = await ExecuteKoreRouterAsync(request, ct);
            }

            OracleResult? oracleResult = null;
            if (request.EnableOracle)
            {
                oracleResult = await ExecuteOracleAsync(request, ct);
            }

            EscrowResult? escrowResult = null;
            if (request.EnableEscrow)
            {
                escrowResult = await ExecuteEscrowAsync(request, ct);
            }

            var transactionHash = await ExecuteBlockchainTransactionAsync(request, ct);

            var validation = await ValidateWithMilitaryGradeAsync(transactionHash, request.SourceChain, ct);

            var skipExternal = string.Equals(
                Environment.GetEnvironmentVariable("KOREBRIDGE_SKIP_EXTERNAL_ANCHOR"),
                "true",
                StringComparison.OrdinalIgnoreCase);

            AnchoringResult anchorResult;
            if (skipExternal)
            {
                anchorResult = new AnchoringResult(
                    Success: true,
                    AnchorHash: string.Empty,
                    TxId: string.Empty,
                    Network: "skipped",
                    Timestamp: DateTimeOffset.UtcNow,
                    CertificateJson: null);
            }
            else
            {
                anchorResult = await _anchoringService.AnchorTransactionAsync(
                    request.KoreId,
                    transactionHash,
                    request.SourceChain,
                    request.DestinationChain,
                    request.Amount,
                    request.Currency,
                    request.Metadata,
                    ct);

                var broadcastTargetChains = new List<string> { request.SourceChain, request.DestinationChain };
                try
                {
                    await _anchoringService.BroadcastToExplorersAsync(request.KoreId, transactionHash, broadcastTargetChains, ct);
                }
                catch (Exception broadcastEx)
                {
                    _logger.LogWarning(
                        broadcastEx,
                        "Explorer broadcast failed for KoreId {KoreId}; continuing with source tx hash",
                        request.KoreId);
                }
            }

            var targetChains = new List<string> { request.SourceChain, request.DestinationChain };

            KoreNowResult? koreNowResult = null;
            if (request.EnableKoreNow)
            {
                koreNowResult = await ExecuteKoreNowAsync(request, transactionHash, ct);
            }

            var mlFeedResult = await FeedToMLAsync(request, transactionHash, validation, ct);

            var explorerUrls = GenerateExplorerUrls(transactionHash, targetChains);

            // Success tracks the validation outcome. It was previously hard-coded
            // true on this path, so a transfer whose 5-layer validation failed
            // (including the on-chain receipt and confirmation-depth layers) still
            // returned Success=true and was surfaced as HTTP 200 by the controller.
            var flowSucceeded = validation.IsValid;

            await _auditTrail.LogAsync(
                flowSucceeded ? "CrossChainOrchestration.Success" : "CrossChainOrchestration.ValidationFailed",
                new
                {
                    request.KoreId,
                    transactionHash,
                    anchorHash = anchorResult.AnchorHash,
                    validation.SecurityScore,
                    validation.IsValid,
                    validation.LayerResults,
                    escrowEnabled = request.EnableEscrow,
                    routerEnabled = request.EnableRouter,
                    oracleEnabled = request.EnableOracle,
                    koreNowEnabled = request.EnableKoreNow,
                    universalLickEnabled = request.EnableUniversalLick,
                    explorerUrls
                });

            return new OrchestrationResult(
                Success: flowSucceeded,
                KoreId: request.KoreId,
                TransactionHash: transactionHash,
                AnchorHash: anchorResult.AnchorHash,
                Validation: validation,
                Escrow: escrowResult,
                Router: routerResult,
                Oracle: oracleResult,
                KoreNow: koreNowResult,
                UniversalLick: lickResult,
                MLFeed: mlFeedResult,
                ExplorerUrls: explorerUrls,
                EvidenceBasis: "source-chain tx hash was supplied by the caller and validated via " +
                               "eth_getTransactionReceipt plus confirmation depth on the SOURCE chain only. " +
                               "Destination-chain credit is NOT verified by this service.",
                Error: flowSucceeded ? null : "Cross-chain validation failed — see Validation.LayerResults");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error in cross-chain orchestration for KoreID {KoreId}", request.KoreId);

            await _auditTrail.LogAsync("CrossChainOrchestration.Error", new
            {
                request.KoreId,
                error = ex.Message,
                stackTrace = ex.StackTrace
            });

            return new OrchestrationResult(
                Success: false,
                KoreId: request.KoreId,
                TransactionHash: string.Empty,
                AnchorHash: string.Empty,
                Validation: new ValidationResult(false, "none", new List<string>(), new Dictionary<string, bool>(), 0.0, "none — orchestration threw before validation completed", ex.Message),
                Escrow: null,
                Router: null,
                Oracle: null,
                KoreNow: null,
                UniversalLick: null,
                MLFeed: null,
                ExplorerUrls: new List<string>(),
                EvidenceBasis: "none — orchestration threw",
                Error: ex.Message);
        }
    }

    public async Task<ValidationResult> ValidateWithMilitaryGradeAsync(
        string transactionHash,
        string chain,
        CancellationToken ct = default)
    {
        try
        {
            await _structuredLogger.LogInformationAsync("MilitaryValidation.Start", new
            {
                transactionHash,
                chain
            });

            var validationLayers = new List<string>
            {
                "Layer1_Syntax",
                "Layer2_Semantic",
                "Layer3_Cryptographic",
                "Layer4_Economic",
                "Layer5_Consensus"
            };

            var layerResults = new Dictionary<string, bool>();
            double securityScore = 0.0;

            var layer1 = await ValidateSyntaxAsync(transactionHash, chain, ct);
            layerResults["Layer1_Syntax"] = layer1;
            securityScore += layer1 ? 0.2 : 0.0;

            var layer2 = await ValidateSemanticAsync(transactionHash, chain, ct);
            layerResults["Layer2_Semantic"] = layer2;
            securityScore += layer2 ? 0.2 : 0.0;

            var layer3 = await ValidateCryptographicAsync(transactionHash, chain, ct);
            layerResults["Layer3_Cryptographic"] = layer3;
            securityScore += layer3 ? 0.2 : 0.0;

            var layer4 = await ValidateEconomicAsync(transactionHash, chain, ct);
            layerResults["Layer4_Economic"] = layer4;
            securityScore += layer4 ? 0.2 : 0.0;

            var layer5 = await ValidateConsensusAsync(transactionHash, chain, ct);
            layerResults["Layer5_Consensus"] = layer5;
            securityScore += layer5 ? 0.2 : 0.0;

            var isValid = layerResults.Values.All(v => v);

            await _auditTrail.LogAsync("MilitaryValidation.Complete", new
            {
                transactionHash,
                chain,
                isValid,
                securityScore,
                layerResults
            });

            return new ValidationResult(
                IsValid: isValid,
                ValidatorType: "MilitaryGrade5Layer",
                ValidationLayers: validationLayers,
                LayerResults: layerResults,
                SecurityScore: securityScore,
                EvidenceBasis: string.Equals(chain, "tron", StringComparison.OrdinalIgnoreCase)
                    ? "Layers 1-3 are format checks. Layer 4 is NOT chain-backed on Tron (no Tron RPC " +
                      "client wired — it passes unconditionally). Layer 5 checks validator-endpoint " +
                      "registration only, not confirmation depth."
                    : "Layers 1-3 are format checks. Layer 4 reads eth_getTransactionReceipt and Layer 5 " +
                      "checks confirmation depth, both against the SOURCE chain only.");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error in military-grade validation for transaction {TransactionHash}", transactionHash);
            return new ValidationResult(
                IsValid: false,
                ValidatorType: "MilitaryGrade5Layer",
                ValidationLayers: new List<string>(),
                LayerResults: new Dictionary<string, bool>(),
                SecurityScore: 0.0,
                EvidenceBasis: "none — validation threw before completing",
                Error: ex.Message);
        }
    }

    public async Task<MonitoringResult> MonitorCrossChainTransactionAsync(
        string koreId,
        List<string> chains,
        CancellationToken ct = default)
    {
        try
        {
            await _structuredLogger.LogInformationAsync("CrossChainMonitoring.Start", new
            {
                koreId,
                chains = string.Join(",", chains)
            });

            var chainStatuses = new Dictionary<string, ChainStatus>();

            foreach (var chain in chains)
            {
                var status = await MonitorChainAsync(koreId, chain, ct);
                chainStatuses[chain] = status;
            }

            var overallHealth = chainStatuses.Values.All(s => s.IsHealthy);

            await _auditTrail.LogAsync("CrossChainMonitoring.Complete", new
            {
                koreId,
                overallHealth,
                chainStatuses
            });

            return new MonitoringResult(
                Success: true,
                KoreId: koreId,
                OverallHealth: overallHealth,
                ChainStatuses: chainStatuses,
                Timestamp: DateTimeOffset.UtcNow);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error monitoring cross-chain transaction for KoreID {KoreId}", koreId);
            return new MonitoringResult(
                Success: false,
                KoreId: koreId,
                OverallHealth: false,
                ChainStatuses: new Dictionary<string, ChainStatus>(),
                Timestamp: DateTimeOffset.UtcNow,
                Error: ex.Message);
        }
    }


    /// <summary>
    /// Returns the real source-chain transaction hash that the caller (relayer /
    /// wallet / lock-and-mint bridge in PR-8) has already broadcast. The
    /// orchestrator does not — and must not — fabricate tx hashes: doing so
    /// produces audit artefacts that look real but cannot be located on any
    /// chain's explorer, breaking the KoreNet "no stubs, evidence-driven,
    /// fail-closed" policy (note-eeba124696ba484f8e73031b4494387e).
    ///
    /// Callers pass the real on-chain tx hash via
    /// <c>request.Metadata["source_tx_hash"]</c>. If absent, this method
    /// throws — the caller is expected to provide the tx hash from whatever
    /// channel actually broadcast it (Nethereum wallet, PR-8 Python relayer,
    /// bank-rail bridge, etc.). KoreChain anchoring of this hash is performed
    /// by the calling orchestrator via <see cref="IBlockchainAnchoringService"/>.
    /// </summary>
    private async Task<string> ExecuteBlockchainTransactionAsync(CrossChainTransferRequest request, CancellationToken ct)
    {
        if (request.Metadata is null ||
            !request.Metadata.TryGetValue("source_tx_hash", out var txHash) ||
            string.IsNullOrWhiteSpace(txHash))
        {
            await _auditTrail.LogAsync("BlockchainTransaction.Rejected", new
            {
                request.KoreId,
                reason = "missing_source_tx_hash_metadata",
                request.SourceChain,
                request.DestinationChain
            });
            throw new InvalidOperationException(
                "CrossChainOrchestrationService: request.Metadata[\"source_tx_hash\"] is required. " +
                "The orchestrator no longer fabricates transaction hashes from SHA256(string) — the caller " +
                "(lock/mint bridge relayer, wallet, or bank-rail integration) must supply the real tx hash it broadcast. " +
                "Real on-chain submission will land in PR-8 (Solidity lock/mint bridge + Python relayer).");
        }

        await _auditTrail.LogAsync("BlockchainTransaction.Accepted", new
        {
            request.KoreId,
            transactionHash = txHash,
            request.SourceChain,
            request.DestinationChain,
            request.Amount,
            request.Currency,
            note = "Caller-supplied real tx hash (not fabricated)"
        });

        return txHash;
    }

    /// <summary>
    /// Produces a SHA-256 digest binding the request fields. This is a digest,
    /// not a keyed signature — it is reproducible by anyone holding the same
    /// inputs and authenticates nothing. It was previously returned as
    /// <c>LickSignature</c> alongside <c>ReplayProtectionEnabled=true</c>, with
    /// no nonce store backing that claim.
    /// </summary>
    private async Task<UniversalLickResult> ExecuteUniversalLickAsync(CrossChainTransferRequest request, CancellationToken ct)
    {
        var lickKeyId = $"LICK-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
        var digestData = $"{request.KoreId}-{request.SourceChain}-{request.DestinationChain}-{DateTimeOffset.UtcNow.ToUnixTimeSeconds()}";
        var digestBytes = System.Security.Cryptography.SHA256.HashData(System.Text.Encoding.UTF8.GetBytes(digestData));
        var lickDigest = BitConverter.ToString(digestBytes).Replace("-", "").ToLower();

        var nonceStore = _configuration["KoreBridge:LickNonceStore"];
        var replayProtectionState = string.IsNullOrWhiteSpace(nonceStore) ? "UNCONFIGURED" : "CONFIGURED";

        await _auditTrail.LogAsync("UniversalLick.DigestComputed", new
        {
            request.KoreId,
            lickKeyId,
            lickDigest,
            replayProtectionState
        });

        return new UniversalLickResult(
            Success: true,
            LickDigest: lickDigest,
            LickKeyId: lickKeyId,
            SignedAt: DateTimeOffset.UtcNow,
            ReplayProtectionState: replayProtectionState,
            EvidenceBasis: "unkeyed SHA-256 over request fields; not a keyed LICK signature. " +
                           "Replay protection state read from KoreBridge:LickNonceStore presence.");
    }

    private async Task<RouterResult> ExecuteKoreRouterAsync(CrossChainTransferRequest request, CancellationToken ct)
    {
        var routeHops = new List<string> { request.SourceChain, "korechain", request.DestinationChain };
        var declaredEstimatedGas = DeclaredEstimatedGasFor(request.SourceChain);
        var routerEndpoint = _configuration["KoreBridge:RouterEndpoint"]
            ?? Environment.GetEnvironmentVariable("KOREROUTER_ENDPOINT")
            ?? "http://korerouter.korenet.svc:80";
        var routerReachable = false;

        try
        {
            var client = _httpClientFactory.CreateClient(nameof(CrossChainOrchestrationService));
            using var health = await client.GetAsync($"{routerEndpoint.TrimEnd('/')}/health", ct);
            if (health.IsSuccessStatusCode)
            {
                routerReachable = true;
                routeHops.Insert(1, "korerouter");
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "KoreRouter health probe failed; using default korechain hop");
        }

        await _auditTrail.LogAsync("KoreRouter.Probed", new
        {
            request.KoreId,
            routerEndpoint,
            routerReachable,
            optimalRoute = string.Join(" -> ", routeHops),
            declaredEstimatedGas
        });

        // EstimatedTime is null: nothing here times a route. It previously
        // reported a fixed 500 ms regardless of the probe outcome.
        return new RouterResult(
            Success: routerReachable,
            OptimalRoute: string.Join(" -> ", routeHops),
            RouteHops: routeHops,
            DeclaredEstimatedGas: declaredEstimatedGas,
            EstimatedTime: null,
            EvidenceBasis: routerReachable
                ? "KoreRouter /health returned 2xx; gas figure is a static per-chain estimate"
                : "KoreRouter /health unreachable; hops are a static default, gas is a static estimate");
    }

    /// <summary>
    /// Real oracle lookup for exchange rate + gas price. A hard-coded
    /// <c>ExchangeRate = 1.0</c> was removed — returning "1.0" for every
    /// currency pair silently corrupts FX conversion for non-1:1 pairs
    /// (e.g. BTC/USD). When <c>KoreBridge:OracleEndpoint</c> is not
    /// configured the oracle is explicitly marked unavailable
    /// (<c>Success=false</c>) and callers must either skip oracle-dependent
    /// steps or fail the transfer; they must NOT assume a default rate.
    /// </summary>
    private async Task<OracleResult> ExecuteOracleAsync(CrossChainTransferRequest request, CancellationToken ct)
    {
        var oracleEndpoint = _configuration.GetValue<string>("KoreBridge:OracleEndpoint");

        if (string.IsNullOrWhiteSpace(oracleEndpoint))
        {
            await _auditTrail.LogAsync("Oracle.NotConfigured", new
            {
                request.KoreId,
                request.Currency,
                reason = "KoreBridge:OracleEndpoint not configured; no default FX rate returned"
            });

            return new OracleResult(
                Success: false,
                ExchangeRate: null,
                DeclaredGasPriceGwei: DeclaredGasPriceForChain(request.SourceChain),
                PriceFeedSource: "none",
                Timestamp: DateTimeOffset.UtcNow,
                EvidenceBasis: "KoreBridge:OracleEndpoint unset; no FX rate obtained");
        }

        var declaredGasPrice = DeclaredGasPriceForChain(request.SourceChain);
        double? exchangeRate = null;
        var priceFeedSource = oracleEndpoint;

        try
        {
            var client = _httpClientFactory.CreateClient(nameof(CrossChainOrchestrationService));
            var from = Uri.EscapeDataString(request.Currency ?? "USD");
            var fxUrl = $"{oracleEndpoint.TrimEnd('/')}/api/v1/fx/rate?from={from}&to=USD";
            using var response = await client.GetAsync(fxUrl, ct);
            if (response.IsSuccessStatusCode)
            {
                using var doc = await JsonDocument.ParseAsync(await response.Content.ReadAsStreamAsync(ct), cancellationToken: ct);
                var root = doc.RootElement;
                var parsedRate = ReadJsonDecimal(root, "rate", "exchange_rate", "exchangeRate");
                if (parsedRate > 0)
                {
                    exchangeRate = parsedRate;

                    await _auditTrail.LogAsync("Oracle.FxRateResolved", new
                    {
                        request.KoreId,
                        request.Currency,
                        exchangeRate,
                        oracleEndpoint
                    });

                    return new OracleResult(
                        Success: true,
                        ExchangeRate: exchangeRate,
                        DeclaredGasPriceGwei: declaredGasPrice,
                        PriceFeedSource: priceFeedSource,
                        Timestamp: DateTimeOffset.UtcNow,
                        EvidenceBasis: $"FX rate from {priceFeedSource}/api/v1/fx/rate; " +
                                       "gas price is a static per-chain constant, not an oracle reading");
                }
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "KoreOracle FX fetch failed for KoreId {KoreId}", request.KoreId);
        }

        await _auditTrail.LogAsync("Oracle.EndpointResolved", new
        {
            request.KoreId,
            request.Currency,
            oracleEndpoint,
            declaredGasPrice,
            exchangeRate,
            note = "Oracle reachable but FX rate unavailable"
        });

        return new OracleResult(
            Success: false,
            ExchangeRate: exchangeRate,
            DeclaredGasPriceGwei: declaredGasPrice,
            PriceFeedSource: priceFeedSource,
            Timestamp: DateTimeOffset.UtcNow,
            EvidenceBasis: $"{priceFeedSource} reachable but returned no usable FX rate; " +
                           "gas price is a static per-chain constant, not an oracle reading");
    }

    private static double ReadJsonDecimal(JsonElement root, params string[] names)
    {
        foreach (var name in names)
        {
            if (root.TryGetProperty(name, out var el))
            {
                if (el.ValueKind == JsonValueKind.String && double.TryParse(el.GetString(), NumberStyles.Any, CultureInfo.InvariantCulture, out var parsed))
                {
                    return parsed;
                }
                if (el.TryGetDouble(out var d))
                {
                    return d;
                }
            }
        }
        return 0.0;
    }

    /// <summary>
    /// Real escrow lock on the configured source chain. Requires a deployed
    /// escrow contract address via configuration
    /// <c>KoreBridge:EscrowContract:{chain}</c> and a real lock-tx hash
    /// supplied by the caller via <c>request.Metadata["escrow_tx_hash"]</c>.
    /// Fabricated addresses/hashes (SHA256-of-string) were removed here —
    /// they silently inserted non-existent contract addresses into the
    /// evidence chain. If the escrow contract is not configured, escrow
    /// cannot be performed and we return <c>Success=false</c> with a clear
    /// reason rather than lying.
    /// </summary>
    private async Task<EscrowResult> ExecuteEscrowAsync(CrossChainTransferRequest request, CancellationToken ct)
    {
        var contractAddress = _configuration.GetValue<string>($"KoreBridge:EscrowContract:{request.SourceChain.ToLower()}");

        if (string.IsNullOrWhiteSpace(contractAddress))
        {
            await _auditTrail.LogAsync("Escrow.NotConfigured", new
            {
                request.KoreId,
                request.SourceChain,
                reason = $"KoreBridge:EscrowContract:{request.SourceChain.ToLower()} not configured"
            });

            return new EscrowResult(
                Success: false,
                EscrowContractAddress: string.Empty,
                EscrowTxHash: string.Empty,
                Status: "NOT_CONFIGURED",
                ReleaseTime: null,
                EvidenceBasis: $"KoreBridge:EscrowContract:{request.SourceChain.ToLower()} unset");
        }

        if (request.Metadata is null ||
            !request.Metadata.TryGetValue("escrow_tx_hash", out var escrowTxHash) ||
            string.IsNullOrWhiteSpace(escrowTxHash))
        {
            await _auditTrail.LogAsync("Escrow.MissingTxHash", new
            {
                request.KoreId,
                request.SourceChain,
                contractAddress,
                reason = "missing escrow_tx_hash metadata (real lock tx must be broadcast by caller)"
            });

            return new EscrowResult(
                Success: false,
                EscrowContractAddress: contractAddress,
                EscrowTxHash: string.Empty,
                Status: "PENDING_CALLER_LOCK",
                ReleaseTime: null,
                EvidenceBasis: "escrow contract configured; caller supplied no escrow_tx_hash");
        }

        var releaseMinutes = _configuration.GetValue<int>("KoreBridge:EscrowReleaseMinutes", 15);
        var releaseTime = DateTimeOffset.UtcNow.AddMinutes(releaseMinutes);

        await _auditTrail.LogAsync("Escrow.CallerAsserted", new
        {
            request.KoreId,
            contractAddress,
            escrowTxHash,
            releaseTime,
            status = "CALLER_ASSERTED_UNVERIFIED",
            note = "Caller-supplied lock tx hash accepted as-is; this service does not read the " +
                   "escrow contract or the source chain to confirm funds are locked"
        });

        // Status is CALLER_ASSERTED_UNVERIFIED, not LOCKED. Nothing here reads
        // the escrow contract or the source chain, so "LOCKED" — which this
        // previously returned with Success=true — asserted a custody state on
        // the strength of a caller-supplied string.
        return new EscrowResult(
            Success: false,
            EscrowContractAddress: contractAddress,
            EscrowTxHash: escrowTxHash,
            Status: "CALLER_ASSERTED_UNVERIFIED",
            ReleaseTime: releaseTime,
            EvidenceBasis: "caller-supplied metadata[escrow_tx_hash] against configured contract; " +
                           "no on-chain read performed");
    }

    /// <summary>
    /// Sanitizes a value for safe logging by removing control characters and limiting length.
    /// </summary>
    private static string SanitizeForLog(string? value, int maxLength = 100)
    {
        if (string.IsNullOrEmpty(value)) return value ?? string.Empty;
        var cleaned = System.Text.RegularExpressions.Regex.Replace(value, @"[\p{C}\r\n\t]", string.Empty);
        return cleaned.Length <= maxLength ? cleaned : cleaned.Substring(0, maxLength);
    }

    /// <summary>
    /// Records a KoreNow settlement intent. No settlement engine is called on
    /// this path, so no settlement time or finality state can be observed. This
    /// previously returned <c>Success=true</c>, a fixed 250 ms
    /// "ActualSettlementTime" and <c>FinalityStatus="INSTANT"</c> — an
    /// unverifiable finality guarantee on a cross-chain bridge.
    /// </summary>
    private async Task<KoreNowResult> ExecuteKoreNowAsync(CrossChainTransferRequest request, string transactionHash, CancellationToken ct)
    {
        var settlementEndpoint = _configuration["KoreBridge:KoreNowEndpoint"];

        if (string.IsNullOrWhiteSpace(settlementEndpoint))
        {
            await _auditTrail.LogAsync("KoreNow.NotConfigured", new
            {
                request.KoreId,
                transactionHash,
                reason = "KoreBridge:KoreNowEndpoint not configured; no settlement performed"
            });

            return new KoreNowResult(
                Success: false,
                InstantSettlementId: null,
                ActualSettlementTime: null,
                FinalityStatus: "NOT_CONFIGURED",
                EvidenceBasis: "none — KoreBridge:KoreNowEndpoint unset; no settlement engine called");
        }

        await _auditTrail.LogAsync("KoreNow.Requested", new
        {
            request.KoreId,
            transactionHash,
            settlementEndpoint,
            note = "Settlement intent recorded; destination-chain finality not observed by this service"
        });

        return new KoreNowResult(
            Success: false,
            InstantSettlementId: null,
            ActualSettlementTime: null,
            FinalityStatus: "UNVERIFIED",
            EvidenceBasis: "KoreBridge:KoreNowEndpoint is configured but this service performs no " +
                           "settlement call and observes no destination-chain finality");
    }

    private async Task<MLFeedResult> FeedToMLAsync(CrossChainTransferRequest request, string transactionHash, ValidationResult validation, CancellationToken ct)
    {
        var featureVector = new Dictionary<string, object>
        {
            ["amount"] = request.Amount,
            ["source_chain"] = request.SourceChain,
            ["dest_chain"] = request.DestinationChain,
            ["currency"] = request.Currency,
            ["security_score"] = validation.SecurityScore,
            ["timestamp"] = DateTimeOffset.UtcNow.ToUnixTimeSeconds(),
            ["validation_layers_passed"] = validation.LayerResults.Count(kvp => kvp.Value)
        };

        var fraudScore = CalculateFraudScore(request, validation);
        var anomalyScore = CalculateAnomalyScore(request);

        var personasNotified = request.PersonaIds ?? new List<string> { "KoreGuard", "KoreDoctor", "KorePulse" };

        await _auditTrail.LogAsync("MLFeed.Executed", new
        {
            request.KoreId,
            transactionHash,
            featureVector,
            fraudScore,
            anomalyScore,
            personasNotified
        });

        return new MLFeedResult(
            Success: true,
            PersonasNotified: personasNotified,
            FeatureVector: featureVector,
            FraudScore: fraudScore,
            AnomalyScore: anomalyScore,
            EvidenceBasis: "fraud score computed from amount thresholds and validation security score; " +
                           "anomaly score null — no anomaly model wired");
    }

    private async Task<bool> ValidateSyntaxAsync(string txHash, string chain, CancellationToken ct)
    {
        if (chain.ToLower() == "tron")
        {
            return !string.IsNullOrEmpty(txHash) && txHash.Length == 64;
        }
        return !string.IsNullOrEmpty(txHash) && txHash.StartsWith("0x") && txHash.Length == 66;
    }

    /// <summary>
    /// Layer 2 — semantic: the named chain must exist in the validator
    /// endpoint registry. Unknown chains are rejected rather than silently
    /// passing validation.
    /// </summary>
    private Task<bool> ValidateSemanticAsync(string txHash, string chain, CancellationToken ct)
    {
        return Task.FromResult(!string.IsNullOrWhiteSpace(chain) &&
                               _validatorEndpoints.ContainsKey(chain.ToLower()));
    }

    /// <summary>
    /// Layer 3 — cryptographic: format and encoding sanity checks.
    /// For EVM chains the tx hash must be a 32-byte hex-encoded value
    /// ("0x" + 64 hex chars); for Tron a 32-byte hex without prefix.
    /// Full signature verification requires chain-specific RPC access
    /// which lands in PR-8; this layer fails-closed on malformed input.
    /// </summary>
    private Task<bool> ValidateCryptographicAsync(string txHash, string chain, CancellationToken ct)
    {
        if (string.IsNullOrWhiteSpace(txHash)) return Task.FromResult(false);

        var isTron = string.Equals(chain, "tron", StringComparison.OrdinalIgnoreCase);
        var expected = isTron ? 64 : 66;
        var hexBody = isTron ? txHash : (txHash.StartsWith("0x", StringComparison.OrdinalIgnoreCase) ? txHash[2..] : string.Empty);

        if (txHash.Length != expected) return Task.FromResult(false);
        if (!isTron && hexBody.Length != 64) return Task.FromResult(false);

        foreach (var c in hexBody)
        {
            if (!Uri.IsHexDigit(c)) return Task.FromResult(false);
        }

        return Task.FromResult(true);
    }

    /// <summary>
    /// Layer 4 — economic: the named tx hash MUST exist on-chain via
    /// <c>eth_getTransactionReceipt</c>, and the receipt MUST have
    /// <c>status == 0x1</c> (successful execution — not reverted).
    /// Fails-closed when no RPC endpoint is configured for the chain or
    /// when the RPC call throws. Non-EVM chains (Tron) fall through to
    /// the PR-7 syntactic check because they require a distinct RPC
    /// client — wiring that lives in a follow-up PR.
    /// </summary>
    private async Task<bool> ValidateEconomicAsync(string txHash, string chain, CancellationToken ct)
    {
        if (string.IsNullOrWhiteSpace(txHash) || string.IsNullOrWhiteSpace(chain))
            return false;

        if (string.Equals(chain, "tron", StringComparison.OrdinalIgnoreCase))
            return true; // syntactic-only until TronValidator RPC is wired.

        var rpcUrl = RpcUrlFor(chain);
        if (rpcUrl == null)
        {
            _logger.LogWarning(
                "ValidateEconomic: no KoreBridge:RpcEndpoints:{Chain} configured — failing closed.",
                chain);
            return false;
        }

        try
        {
            var receipt = await _rpc.GetTransactionReceiptAsync(rpcUrl, txHash, ct);
            if (receipt is null)
            {
                _logger.LogInformation(
                    "ValidateEconomic: receipt not yet available for {Tx} on {Chain}.",
                    txHash, chain);
                return false;
            }
            if (!receipt.Status)
            {
                _logger.LogWarning(
                    "ValidateEconomic: tx {Tx} on {Chain} has status=0x0 (reverted).",
                    txHash, chain);
                return false;
            }
            return true;
        }
        catch (EvmJsonRpcException ex)
        {
            _logger.LogWarning(ex,
                "ValidateEconomic: RPC error on {Chain} for tx {Tx}.", chain, txHash);
            return false;
        }
        catch (Exception ex) when (ex is OperationCanceledException or TaskCanceledException)
        {
            _logger.LogWarning(ex,
                "ValidateEconomic: request cancelled on {Chain} for tx {Tx}.", chain, txHash);
            return false;
        }
    }

    /// <summary>
    /// Layer 5 — consensus: the tx must have at least
    /// <c>KoreBridge:MinConfirmations:{chain}</c> (default 12) block
    /// confirmations. Fails-closed on missing RPC endpoint or RPC error.
    /// </summary>
    private async Task<bool> ValidateConsensusAsync(string txHash, string chain, CancellationToken ct)
    {
        if (string.IsNullOrWhiteSpace(txHash) || string.IsNullOrWhiteSpace(chain))
            return false;

        if (string.Equals(chain, "tron", StringComparison.OrdinalIgnoreCase))
        {
            return _validatorEndpoints.TryGetValue(chain.ToLower(), out var ep)
                   && !string.IsNullOrWhiteSpace(ep);
        }

        var rpcUrl = RpcUrlFor(chain);
        if (rpcUrl == null)
        {
            _logger.LogWarning(
                "ValidateConsensus: no KoreBridge:RpcEndpoints:{Chain} configured — failing closed.",
                chain);
            return false;
        }

        try
        {
            var receipt = await _rpc.GetTransactionReceiptAsync(rpcUrl, txHash, ct);
            if (receipt is null) return false;

            var head = await _rpc.GetBlockNumberAsync(rpcUrl, ct);
            var confirmations = head - receipt.BlockNumber;
            var minConfs = MinConfirmationsFor(chain);

            if (confirmations < minConfs)
            {
                _logger.LogInformation(
                    "ValidateConsensus: {Tx} on {Chain} has {Conf} confirmations, need {Min}.",
                    txHash, chain, confirmations, minConfs);
                return false;
            }
            return true;
        }
        catch (EvmJsonRpcException ex)
        {
            _logger.LogWarning(ex,
                "ValidateConsensus: RPC error on {Chain} for tx {Tx}.", chain, txHash);
            return false;
        }
        catch (Exception ex) when (ex is OperationCanceledException or TaskCanceledException)
        {
            _logger.LogWarning(ex,
                "ValidateConsensus: request cancelled on {Chain} for tx {Tx}.", chain, txHash);
            return false;
        }
    }

    /// <summary>
    /// Live chain-status probe. Performs real <c>eth_blockNumber</c>,
    /// <c>net_peerCount</c>, and <c>eth_syncing</c> calls against the
    /// configured <c>KoreBridge:RpcEndpoints:{chain}</c> URL.
    ///
    /// Emits <c>IsHealthy=false, SyncStatus="NOT_CONFIGURED"</c> if the
    /// endpoint is missing and <c>IsHealthy=false, SyncStatus="RPC_ERROR"</c>
    /// (with real-zero height/peers) on transport or response errors.
    /// No hard-coded <c>(1,000,000, 50, SYNCED)</c> fake payload.
    /// </summary>
    private async Task<ChainStatus> MonitorChainAsync(string koreId, string chain, CancellationToken ct)
    {
        var rpcUrl = RpcUrlFor(chain);
        if (rpcUrl == null)
        {
            return new ChainStatus(
                Chain: chain,
                IsHealthy: false,
                BlockHeight: 0,
                LastBlockTime: DateTimeOffset.MinValue,
                PeerCount: 0,
                SyncStatus: "NOT_CONFIGURED");
        }

        try
        {
            var height = await _rpc.GetBlockNumberAsync(rpcUrl, ct);
            long peers = 0;
            try
            {
                peers = await _rpc.GetPeerCountAsync(rpcUrl, ct);
            }
            catch (EvmJsonRpcException)
            {
                // Some managed RPCs (Alchemy, Infura) disable net_peerCount;
                // that is not itself a reason to mark the chain unhealthy.
                peers = 0;
            }

            var sync = await _rpc.GetSyncStatusAsync(rpcUrl, ct);
            var lastBlockTime = await _rpc.GetBlockTimestampAsync(rpcUrl, height, ct)
                                ?? DateTimeOffset.MinValue;

            var status = sync.Syncing ? "SYNCING" : "SYNCED";
            var healthy = !sync.Syncing && height > 0;

            await _structuredLogger.LogInformationAsync("CrossChainOrchestration.MonitorChain", new
            {
                koreId,
                chain,
                rpcUrl,
                height,
                peers,
                syncing = sync.Syncing,
                status,
                healthy
            });

            return new ChainStatus(
                Chain: chain,
                IsHealthy: healthy,
                BlockHeight: height,
                LastBlockTime: lastBlockTime,
                PeerCount: (int)peers,
                SyncStatus: status);
        }
        catch (EvmJsonRpcException ex)
        {
            _logger.LogWarning(ex, "MonitorChain: RPC error on {Chain}.", chain);
            return new ChainStatus(
                Chain: chain,
                IsHealthy: false,
                BlockHeight: 0,
                LastBlockTime: DateTimeOffset.MinValue,
                PeerCount: 0,
                SyncStatus: "RPC_ERROR");
        }
        catch (Exception ex) when (ex is OperationCanceledException or TaskCanceledException)
        {
            _logger.LogWarning(ex, "MonitorChain: request cancelled on {Chain}.", chain);
            return new ChainStatus(
                Chain: chain,
                IsHealthy: false,
                BlockHeight: 0,
                LastBlockTime: DateTimeOffset.MinValue,
                PeerCount: 0,
                SyncStatus: "RPC_ERROR");
        }
    }

    /// <summary>
    /// Static per-chain gas estimate. Not a quote from a gas oracle and not a
    /// function of amount or destination — named <c>Declared</c> so callers do
    /// not read it as a measured figure.
    /// </summary>
    private double DeclaredEstimatedGasFor(string sourceChain)
    {
        return sourceChain.ToLower() switch
        {
            "ethereum" => 65000,
            "tron" => 50000,
            "polygon" => 35000,
            "bsc" => 40000,
            _ => 50000
        };
    }

    /// <summary>
    /// Static per-chain gas-price constant in gwei. Surfaced only when no oracle
    /// endpoint answered; callers see it via <c>OracleResult.Success=false</c>.
    /// </summary>
    private double DeclaredGasPriceForChain(string chain)
    {
        return chain.ToLower() switch
        {
            "ethereum" => 30.0,
            "tron" => 0.1,
            "polygon" => 50.0,
            "bsc" => 5.0,
            _ => 10.0
        };
    }

    private double CalculateFraudScore(CrossChainTransferRequest request, ValidationResult validation)
    {
        var score = 0.0;

        if (request.Amount > 100000) score += 0.3;
        else if (request.Amount > 10000) score += 0.1;

        if (validation.SecurityScore < 0.8) score += 0.4;

        return Math.Min(score, 1.0);
    }

    private double? CalculateAnomalyScore(CrossChainTransferRequest request)
    {
        // No anomaly model is wired here. Returning a constant 0.1 read as a
        // scored "low anomaly" verdict on every transfer.
        return null;
    }

    private List<string> GenerateExplorerUrls(string txHash, List<string> chains)
    {
        var urls = new List<string>();

        foreach (var chain in chains)
        {
            var baseUrl = chain.ToLower() switch
            {
                "ethereum" => "https://etherscan.io/tx/",
                "tron" => "https://tronscan.org/#/transaction/",
                "polygon" => "https://polygonscan.com/tx/",
                "bsc" => "https://bscscan.com/tx/",
                _ => $"https://{chain.ToLower()}scan.com/tx/"
            };
            urls.Add($"{baseUrl}{txHash}");
        }

        urls.Add($"https://explorer.korenet.cloud/tx/{txHash}");

        return urls;
    }
}

public record MonitoringResult(
    bool Success,
    string KoreId,
    bool OverallHealth,
    Dictionary<string, ChainStatus> ChainStatuses,
    DateTimeOffset Timestamp,
    string? Error = null);

public record ChainStatus(
    string Chain,
    bool IsHealthy,
    long BlockHeight,
    DateTimeOffset LastBlockTime,
    int PeerCount,
    string SyncStatus);

public class SecurityException : Exception
{
    public SecurityException(string message) : base(message) { }
}

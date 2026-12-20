using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Net.Http;
using System.Net.Http.Json;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Common.Fabric.Messaging;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreBridge.Module.Services;

/// <summary>
/// Omega777 Integration — Connects KoreBridge cross-chain operations to the
/// Sovereign Monetary Operating System (KUSDv2, NAV Oracle, Smart Routing,
/// Arbitrage Engine, Liquidity Engine, Capital Engine).
///
/// Integration points:
/// - NAV-aware cross-chain transfers (price fed by KoreOracle)
/// - Smart routing for bridge liquidity across 4 exchanges
/// - Arbitrage-driven bridge rebalancing
/// - Capital recycling (bridge fees → reserves ↑)
/// - Risk controller halt propagation
/// - LICK-signed bridge operations
/// - Corridor-aware routing (Africa↔Gulf↔Asia↔Europe)
/// </summary>
public interface IOmega777BridgeIntegration
{
    /// <summary>Execute a KUSDv2 cross-chain transfer with full Omega777 routing.</summary>
    Task<Omega777TransferResult> ExecuteOmega777TransferAsync(
        Omega777TransferRequest request, CancellationToken ct = default);

    /// <summary>Get real-time NAV for bridge pricing.</summary>
    Task<NavSnapshot> GetCurrentNavAsync(CancellationToken ct = default);

    /// <summary>Route bridge liquidity across exchanges via smart routing engine.</summary>
    Task<SmartRouteResult> RouteViaOmega777Async(
        string asset, decimal amount, string side, CancellationToken ct = default);

    /// <summary>Check if Omega777 risk controller permits execution.</summary>
    Task<RiskGateResult> CheckRiskGateAsync(
        decimal orderSizeUsd, decimal estimatedSlippageBps, CancellationToken ct = default);

    /// <summary>Record bridge fees for capital recycling.</summary>
    Task RecordBridgeFeeAsync(string source, decimal amountUsd, CancellationToken ct = default);

    /// <summary>Rebalance bridge liquidity using arbitrage signals.</summary>
    Task<RebalanceResult> RebalanceBridgeLiquidityAsync(
        string bridgeId, CancellationToken ct = default);

    /// <summary>Get Omega777 system status for bridge monitoring.</summary>
    Task<Omega777SystemStatus> GetSystemStatusAsync(CancellationToken ct = default);
}

// --- Request/Response Types ---

public record Omega777TransferRequest(
    string SourceChain,
    string DestinationChain,
    string Asset,
    decimal Amount,
    string FromAddress,
    string ToAddress,
    string? Corridor = null,      // africa-gulf | gulf-asia | asia-europe
    bool UseSmartRouting = true,
    bool UseArbitrage = true,
    bool EnforceNavPricing = true,
    Dictionary<string, string>? Metadata = null);

/// <summary>
/// <paramref name="ExecutionPrice"/> and <paramref name="SlippageBps"/> are null
/// unless the Omega777 execution engine reported them. They previously defaulted
/// to NAV and 0 bps, asserting a fill that may never have happened.
/// </summary>
public record Omega777TransferResult(
    bool Success,
    string TransferId,
    string CorrelationId,
    decimal NavAtExecution,
    decimal? ExecutionPrice,
    int? SlippageBps,
    SmartRouteResult? Route,
    string? LickSignature,
    string EvidenceBasis,
    string? Error = null);

public record NavSnapshot(
    decimal Nav,
    decimal TotalReservesUsd,
    decimal FiatUsd,
    decimal BtcUsd,
    decimal GoldUsd,
    decimal BondUsd,
    decimal CirculatingSupply,
    bool IsStale,
    DateTimeOffset Timestamp);

/// <summary>
/// <paramref name="TotalFeesUsd"/> is null when Omega777 does not report it; it
/// previously fell back to 0.1% of notional, which reads as a quoted fee.
/// </summary>
public record SmartRouteResult(
    string Side,
    decimal TotalSizeUsd,
    int VenueCount,
    bool IsSplit,
    List<RouteLeg> Legs,
    decimal? TotalFeesUsd,
    string EvidenceBasis);

/// <summary>
/// Per-leg price, slippage and fee are null unless Omega777 reported them.
/// They previously defaulted to 1.0 and 10 bps.
/// </summary>
public record RouteLeg(
    string Exchange,
    decimal SizeUsd,
    decimal? ExpectedPrice,
    int? SlippageBps,
    int? FeeBps);

public record RiskGateResult(
    bool Permitted,
    string RiskLevel,
    List<string> ChecksPerformed,
    string EvidenceBasis,
    string? BlockReason = null);

/// <summary>
/// <paramref name="OrdersPlaced"/> and <paramref name="RebalancedAmountUsd"/> are
/// null unless Omega777's rebalance response actually reported them. They were
/// previously hard-coded to 3 and 1,000,000 USD regardless of what the upstream
/// did — fabricated financial figures on a bridge-liquidity surface.
/// </summary>
public record RebalanceResult(
    bool Executed,
    int? OrdersPlaced,
    decimal? RebalancedAmountUsd,
    string EvidenceBasis,
    string? Error = null);

/// <summary>
/// <paramref name="ReserveRatio"/> is null when Omega777 does not report it.
/// It was previously hard-coded to 1.0m — an unbacked "fully reserved" claim.
/// </summary>
public record Omega777SystemStatus(
    bool Halted,
    string RiskLevel,
    decimal CurrentNav,
    decimal? ReserveRatio,
    decimal TotalLiquidityUsd,
    int ActiveCorridors,
    int ActiveBlocs,
    string PlaybookPhase,
    string EvidenceBasis);

// --- Implementation ---

public class Omega777BridgeIntegration : IOmega777BridgeIntegration
{
    private readonly ILogger<Omega777BridgeIntegration> _logger;
    private readonly IStructuredLogger _structuredLogger;
    private readonly IAuditTrail _auditTrail;
    private readonly IMilitaryGradeSecurity _security;
    private readonly IConfiguration _config;
    private readonly IMessageBus _messageBus;
    private readonly HttpClient _omega777Client;

    private string _omega777BaseUrl;

    public Omega777BridgeIntegration(
        ILogger<Omega777BridgeIntegration> logger,
        IStructuredLogger structuredLogger,
        IAuditTrail auditTrail,
        IMilitaryGradeSecurity security,
        IConfiguration config,
        IMessageBus messageBus,
        IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _structuredLogger = structuredLogger;
        _auditTrail = auditTrail;
        _security = security;
        _config = config;
        _messageBus = messageBus;
        _omega777Client = httpClientFactory.CreateClient("Omega777");
        _omega777BaseUrl = config["Omega777:BaseUrl"] ?? "http://omega777-api:8777";
    }

    public async Task<Omega777TransferResult> ExecuteOmega777TransferAsync(
        Omega777TransferRequest request, CancellationToken ct = default)
    {
        var correlationId = Guid.NewGuid().ToString("N")[..16];

        await _structuredLogger.LogInformationAsync("omega777_transfer_initiated", new
        {
            correlationId,
            sourceChain = request.SourceChain,
            destChain = request.DestinationChain,
            asset = request.Asset,
            amount = request.Amount,
            corridor = request.Corridor
        });

        // 1. Check risk gate
        var riskCheck = await CheckRiskGateAsync(request.Amount, 0, ct);
        if (!riskCheck.Permitted)
        {
            return await TransferFailureAsync(
                request,
                "",
                correlationId,
                0,
                null,
                "Omega777 risk gate",
                "RISK_GATE_BLOCKED",
                $"Risk gate blocked: {riskCheck.BlockReason}");
        }

        // 2. Get NAV for pricing
        var nav = await GetCurrentNavAsync(ct);
        if (nav.IsStale && request.EnforceNavPricing)
        {
            return await TransferFailureAsync(
                request,
                "",
                correlationId,
                0,
                null,
                "Omega777 NAV oracle",
                "NAV_STALE",
                "NAV is stale — cannot execute with NAV pricing enforced");
        }

        // 3. Smart route if enabled
        SmartRouteResult? route = null;
        if (request.UseSmartRouting)
        {
            route = await RouteViaOmega777Async(request.Asset, request.Amount, "sell", ct);
        }

        // 4. Execute via Omega777 execution engine when asset maps to a tradable symbol
        var transferId = $"OMEGA-{correlationId}";
        decimal? executionPrice = null;
        int? slippageBps = null;
        var symbol = request.Asset.ToUpperInvariant() switch
        {
            "KUSD" or "KUSDV2" or "USDC" or "USDT" => "KUSD/USD",
            "KBTC" or "BTC" => "BTC/USD",
            "ETH" => "ETH/USD",
            _ => $"{request.Asset}/USD"
        };

        try
        {
            var execResponse = await _omega777Client.PostAsJsonAsync($"{_omega777BaseUrl}/api/v1/execute", new
            {
                exchange = route?.Legs.FirstOrDefault()?.Exchange ?? "binance",
                symbol,
                side = "sell",
                qty = request.Amount.ToString(CultureInfo.InvariantCulture)
            }, ct);
            if (!execResponse.IsSuccessStatusCode)
            {
                var body = await execResponse.Content.ReadAsStringAsync(ct);
                return await TransferFailureAsync(
                    request,
                    transferId,
                    correlationId,
                    nav.Nav,
                    route,
                    "none — Omega777 execution engine returned non-success",
                    "EXECUTION_REJECTED",
                    $"Omega777 execution failed: {body}");
            }

            // Fill price and realised slippage come from the execution engine or
            // stay null. This block previously swallowed every exception and fell
            // through to Success=true, so an unreachable execution engine still
            // reported a completed transfer priced at NAV with 0 bps slippage.
            try
            {
                using var doc = await JsonDocument.ParseAsync(
                    await execResponse.Content.ReadAsStreamAsync(ct), cancellationToken: ct);
                var root = doc.RootElement;
                if (root.TryGetProperty("fill_price", out _) || root.TryGetProperty("fillPrice", out _))
                {
                    executionPrice = TryReadDecimal(root, "fill_price");
                }
                if (root.TryGetProperty("slippage_bps", out _) || root.TryGetProperty("slippageBps", out _))
                {
                    slippageBps = TryReadInt(root, "slippage_bps");
                }
            }
            catch (JsonException ex)
            {
                _logger.LogWarning(ex,
                    "Omega777 execution response was not parseable JSON for {CorrelationId}; " +
                    "fill price and slippage reported as unknown", correlationId);
            }
        }
        catch (Exception ex)
        {
            return await TransferFailureAsync(
                request,
                transferId,
                correlationId,
                nav.Nav,
                route,
                "none — Omega777 execution engine unreachable",
                "EXECUTION_UNREACHABLE",
                $"Omega777 execution engine unreachable: {ex.Message}",
                ex);
        }

        // 5. Record fee for capital recycling
        var estimatedFee = request.Amount * 0.001m; // 10bps bridge fee
        await RecordBridgeFeeAsync("bridge_transfer", estimatedFee, ct);

        // 6. Audit trail
        await _auditTrail.LogAsync($"omega777_transfer_{transferId}", new Dictionary<string, object>
        {
            ["correlationId"] = correlationId,
            ["amount"] = request.Amount,
            ["nav"] = nav.Nav,
            ["corridor"] = request.Corridor ?? "direct",
            ["routed"] = request.UseSmartRouting,
        });

        await _structuredLogger.LogInformationAsync("omega777_transfer_completed", new
        {
            correlationId,
            transferId,
            nav = nav.Nav,
            executionPrice,
            route?.VenueCount
        });

        return new Omega777TransferResult(
            true, transferId, correlationId,
            nav.Nav, executionPrice, slippageBps,
            route, null,
            "Omega777 POST /api/v1/execute returned 2xx; null price/slippage = not reported upstream. " +
            "Does not evidence source-chain or destination-chain settlement.");
    }

    public async Task<NavSnapshot> GetCurrentNavAsync(CancellationToken ct = default)
    {
        try
        {
            var response = await _omega777Client.GetAsync($"{_omega777BaseUrl}/api/v1/nav", ct);
            response.EnsureSuccessStatusCode();
            using var doc = await JsonDocument.ParseAsync(await response.Content.ReadAsStreamAsync(ct), cancellationToken: ct);
            var root = doc.RootElement;
            var timestamp = TryReadDouble(root, "timestamp");
            return new NavSnapshot(
                Nav: TryReadDecimal(root, "nav"),
                TotalReservesUsd: TryReadDecimal(root, "total_reserves_usd"),
                FiatUsd: TryReadDecimal(root, "fiat_usd"),
                BtcUsd: TryReadDecimal(root, "btc_usd"),
                GoldUsd: TryReadDecimal(root, "gold_usd"),
                BondUsd: TryReadDecimal(root, "bond_usd"),
                CirculatingSupply: TryReadDecimal(root, "circulating_supply"),
                IsStale: TryReadBool(root, "stale"),
                Timestamp: timestamp > 0
                    ? DateTimeOffset.FromUnixTimeSeconds((long)timestamp)
                    : DateTimeOffset.UtcNow);
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Failed to fetch NAV from Omega777");
            return new NavSnapshot(0, 0, 0, 0, 0, 0, 0, true, DateTimeOffset.UtcNow);
        }
    }

    /// <summary>
    /// Asks Omega777 to route across venues. The venue order book is no longer
    /// supplied by this method: it previously POSTed a fixed table of bids,
    /// asks and depths for binance/kraken/coinbase/bybit ("1.00"/"1.01",
    /// 5,000,000 USD depth, ...) that was never sourced from any exchange, so
    /// the routing decision was computed against invented market data.
    /// Omega777 is now asked to use its own market data; a venue allow-list may
    /// be supplied via <c>Omega777:RouteVenues</c> (names only, no prices).
    /// </summary>
    public async Task<SmartRouteResult> RouteViaOmega777Async(
        string asset, decimal amount, string side, CancellationToken ct = default)
    {
        var allowedVenues = _config.GetSection("Omega777:RouteVenues").Get<string[]>();

        try
        {
            var response = await _omega777Client.PostAsJsonAsync($"{_omega777BaseUrl}/api/v1/route", new
            {
                side,
                asset,
                size_usd = amount.ToString(CultureInfo.InvariantCulture),
                venues = allowedVenues
            }, ct);
            response.EnsureSuccessStatusCode();
            using var doc = await JsonDocument.ParseAsync(await response.Content.ReadAsStreamAsync(ct), cancellationToken: ct);
            var root = doc.RootElement;
            var legs = new List<RouteLeg>();
            if (root.TryGetProperty("legs", out var legsEl) && legsEl.ValueKind == JsonValueKind.Array)
            {
                foreach (var leg in legsEl.EnumerateArray())
                {
                    legs.Add(new RouteLeg(
                        Exchange: TryReadString(leg, "exchange") ?? "unknown",
                        SizeUsd: TryReadDecimal(leg, "size_usd"),
                        ExpectedPrice: leg.TryGetProperty("expected_price", out _) || leg.TryGetProperty("expectedPrice", out _)
                            ? TryReadDecimal(leg, "expected_price")
                            : null,
                        SlippageBps: leg.TryGetProperty("slippage_bps", out _) || leg.TryGetProperty("slippageBps", out _)
                            ? TryReadInt(leg, "slippage_bps")
                            : null,
                        FeeBps: leg.TryGetProperty("fee_bps", out _) || leg.TryGetProperty("feeBps", out _)
                            ? TryReadInt(leg, "fee_bps")
                            : null));
                }
            }

            var venueCount = TryReadInt(root, "venue_count", legs.Count);
            var isSplit = TryReadBool(root, "split");
            decimal? totalFees = root.TryGetProperty("total_fees_usd", out _) || root.TryGetProperty("totalFeesUsd", out _)
                ? TryReadDecimal(root, "total_fees_usd")
                : null;
            return new SmartRouteResult(side, amount, venueCount, isSplit, legs, totalFees,
                "Omega777 POST /api/v1/route; null figures = not reported upstream");
        }
        catch (Exception ex)
        {
            // No synthetic fallback route. This previously returned a single
            // "binance" leg at price 1.0 with 10 bps fee, which a caller could
            // not distinguish from a real routing decision.
            _logger.LogWarning(ex, "Smart routing failed; returning empty route with no venues");
            return new SmartRouteResult(side, amount, 0, false,
                new List<RouteLeg>(), null,
                "none — Omega777 routing engine unreachable; no route computed");
        }
    }

    public async Task<RiskGateResult> CheckRiskGateAsync(
        decimal orderSizeUsd, decimal estimatedSlippageBps, CancellationToken ct = default)
    {
        try
        {
            var response = await _omega777Client.GetAsync($"{_omega777BaseUrl}/api/v1/risk/status", ct);
            response.EnsureSuccessStatusCode();
            using var doc = await JsonDocument.ParseAsync(await response.Content.ReadAsStreamAsync(ct), cancellationToken: ct);
            var root = doc.RootElement;

            var halted = TryReadBool(root, "halted");
            var riskLevel = TryReadString(root, "risk_level") ?? "unknown";

            // Only checks this method genuinely evaluates are listed. The
            // previous fixed {system_active, nav_fresh, reserves_backed} list
            // was returned verbatim on every path — including the halted path —
            // asserting three checks that were never performed.
            var checksPerformed = new List<string> { "omega777_halted_flag" };

            if (halted)
            {
                return new RiskGateResult(false, riskLevel, checksPerformed,
                    "Omega777 GET /api/v1/risk/status", "Omega777 risk controller halted");
            }

            if (root.TryGetProperty("limits", out var limits))
            {
                var maxOrder = TryReadDecimal(limits, "max_order_size_usd");
                if (maxOrder > 0)
                {
                    checksPerformed.Add("max_order_size_usd");
                    if (orderSizeUsd > maxOrder)
                    {
                        return new RiskGateResult(false, riskLevel, checksPerformed,
                            "Omega777 GET /api/v1/risk/status", "Order size exceeds Omega777 max_order_size_usd");
                    }
                }

                var maxSlippage = TryReadInt(limits, "max_slippage_bps");
                if (maxSlippage > 0)
                {
                    checksPerformed.Add("max_slippage_bps");
                    if (estimatedSlippageBps > maxSlippage)
                    {
                        return new RiskGateResult(false, riskLevel, checksPerformed,
                            "Omega777 GET /api/v1/risk/status", "Estimated slippage exceeds Omega777 limit");
                    }
                }
            }

            return new RiskGateResult(true, riskLevel, checksPerformed,
                "Omega777 GET /api/v1/risk/status");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Risk gate check failed — blocking execution (fail-closed)");
            return new RiskGateResult(false, "unknown", new List<string>(),
                "none — Omega777 risk controller unreachable",
                "Cannot reach risk controller — fail-closed");
        }
    }

    public async Task RecordBridgeFeeAsync(string source, decimal amountUsd, CancellationToken ct = default)
    {
        try
        {
            await _omega777Client.PostAsJsonAsync($"{_omega777BaseUrl}/api/v1/capital/record-fee", new
            {
                source,
                amount_usd = amountUsd.ToString()
            }, ct);
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Failed to record bridge fee — non-critical");
        }
    }

    public async Task<RebalanceResult> RebalanceBridgeLiquidityAsync(
        string bridgeId, CancellationToken ct = default)
    {
        var correlationId = Guid.NewGuid().ToString("N")[..16];
        await _structuredLogger.LogInformationAsync("bridge_rebalance_initiated", new { bridgeId, correlationId });

        try
        {
            // Check if arbitrage opportunities exist
            var response = await _omega777Client.GetAsync($"{_omega777BaseUrl}/api/v1/arbitrage/stats", ct);
            response.EnsureSuccessStatusCode();

            // Trigger rebalance via treasury engine
            var rebalanceResp = await _omega777Client.GetAsync($"{_omega777BaseUrl}/api/v1/treasury/rebalance", ct);
            rebalanceResp.EnsureSuccessStatusCode();

            // Order count and rebalanced amount come from the treasury engine or
            // stay null. Reporting 3 orders / 1,000,000 USD off a bare 2xx — as
            // this method previously did — invents bridge-liquidity movement.
            int? ordersPlaced = null;
            decimal? rebalancedUsd = null;
            try
            {
                using var doc = await JsonDocument.ParseAsync(
                    await rebalanceResp.Content.ReadAsStreamAsync(ct), cancellationToken: ct);
                var root = doc.RootElement;
                if (root.TryGetProperty("orders_placed", out _) || root.TryGetProperty("ordersPlaced", out _))
                {
                    ordersPlaced = TryReadInt(root, "orders_placed");
                }
                if (root.TryGetProperty("rebalanced_amount_usd", out _) || root.TryGetProperty("rebalancedAmountUsd", out _))
                {
                    rebalancedUsd = TryReadDecimal(root, "rebalanced_amount_usd");
                }
            }
            catch (JsonException ex)
            {
                _logger.LogWarning(ex,
                    "Omega777 treasury rebalance response was not parseable JSON for {BridgeId}; " +
                    "order count and amount reported as unknown", bridgeId);
            }

            return new RebalanceResult(true, ordersPlaced, rebalancedUsd,
                "Omega777 GET /api/v1/treasury/rebalance (2xx); null figures = not reported upstream");
        }
        catch (Exception ex)
        {
            await PublishBridgeFailureAsync(
                "bridge_rebalance",
                "REBALANCE_FAILED",
                correlationId,
                ex.Message,
                ex,
                new { bridgeId });
            return new RebalanceResult(false, null, null,
                "none — Omega777 treasury/arbitrage call failed", ex.Message);
        }
    }

    public async Task<Omega777SystemStatus> GetSystemStatusAsync(CancellationToken ct = default)
    {
        try
        {
            var response = await _omega777Client.GetAsync($"{_omega777BaseUrl}/api/v1/system/status", ct);
            response.EnsureSuccessStatusCode();
            using var doc = await JsonDocument.ParseAsync(await response.Content.ReadAsStreamAsync(ct), cancellationToken: ct);
            var root = doc.RootElement;

            var halted = TryReadBool(root, "halted");
            var riskLevel = TryReadString(root, "risk_level") ?? "unknown";
            decimal nav = 0;
            if (root.TryGetProperty("nav", out var navEl))
            {
                nav = TryReadDecimal(navEl, "nav");
            }

            // Null unless Omega777 reports it. Previously pinned to 1.0m, which
            // published an unmeasured "reserves fully back circulating supply"
            // claim on every call.
            decimal? reserveRatio = null;
            if (root.TryGetProperty("reserve_ratio", out _) || root.TryGetProperty("reserveRatio", out _))
            {
                reserveRatio = TryReadDecimal(root, "reserve_ratio");
            }

            decimal liquidity = 0;
            int corridors = 0;
            int blocs = 0;
            var playbookPhase = "unknown";

            if (root.TryGetProperty("liquidity", out var liq))
            {
                liquidity = TryReadDecimal(liq, "total_liquidity_usd");
            }
            if (root.TryGetProperty("corridors", out var corridorsEl))
            {
                corridors = TryReadInt(corridorsEl, "active_corridors");
            }
            if (root.TryGetProperty("blocs", out var blocsEl))
            {
                blocs = TryReadInt(blocsEl, "active_blocs");
            }
            if (root.TryGetProperty("playbook", out var playbook))
            {
                playbookPhase = TryReadString(playbook, "current_phase") ?? playbookPhase;
            }

            return new Omega777SystemStatus(
                halted, riskLevel, nav, reserveRatio, liquidity, corridors, blocs, playbookPhase,
                "Omega777 GET /api/v1/system/status");
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Cannot reach Omega777 — reporting degraded");
            return new Omega777SystemStatus(true, "unknown", 0, null, 0, 0, 0, "unknown",
                "none — Omega777 unreachable; halted=true is a fail-closed default, not a read value");
        }
    }

    private async Task<Omega777TransferResult> TransferFailureAsync(
        Omega777TransferRequest request,
        string transferId,
        string correlationId,
        decimal navAtExecution,
        SmartRouteResult? route,
        string evidenceBasis,
        string failureCode,
        string error,
        Exception? exception = null)
    {
        await PublishBridgeFailureAsync(
            "omega777_transfer",
            failureCode,
            correlationId,
            error,
            exception,
            new
            {
                transferId,
                sourceChain = request.SourceChain,
                destinationChain = request.DestinationChain,
                asset = request.Asset,
                amount = request.Amount,
                corridor = request.Corridor ?? "direct",
                evidenceBasis
            });

        return new Omega777TransferResult(
            false, transferId, correlationId, navAtExecution, null, null, route, null,
            evidenceBasis, error);
    }

    private async Task PublishBridgeFailureAsync(
        string operation,
        string failureCode,
        string correlationId,
        string error,
        Exception? exception,
        object context)
    {
        if (exception is null)
        {
            _logger.LogWarning(
                "Bridge operation {Operation} failed with {FailureCode} for correlation {CorrelationId}: {Error}",
                operation, failureCode, correlationId, error);
        }
        else
        {
            _logger.LogError(exception,
                "Bridge operation {Operation} failed with {FailureCode} for correlation {CorrelationId}: {Error}",
                operation, failureCode, correlationId, error);
        }

        var eventPayload = new
        {
            correlationId,
            causationId = correlationId,
            timestampUtc = DateTimeOffset.UtcNow,
            eventType = "infra-bridge-operation-failed",
            severity = "HIGH",
            source = "KoreBridge",
            operation,
            error = new
            {
                code = failureCode,
                message = TrimErrorForEvent(error),
                exceptionType = exception?.GetType().Name
            },
            context
        };

        try
        {
            var accepted = await _messageBus.TryPublishAsync(
                "korenet-infrastructure-errors",
                eventPayload,
                $"korebridge-{operation}-{correlationId}");
            if (!accepted)
            {
                _logger.LogError(
                    "Service Bus skipped bridge failure {FailureCode} for correlation {CorrelationId}",
                    failureCode, correlationId);
            }
        }
        catch (Exception publishEx)
        {
            _logger.LogError(publishEx,
                "Failed to publish bridge failure {FailureCode} for correlation {CorrelationId} to Service Bus",
                failureCode, correlationId);
        }

        try
        {
            await _structuredLogger.LogErrorAsync("bridge_operation_failed", exception, new
            {
                correlationId,
                operation,
                failureCode,
                error = TrimErrorForEvent(error),
                context
            });
            await _auditTrail.LogAsync("bridge_operation_failed", new Dictionary<string, object>
            {
                ["correlationId"] = correlationId,
                ["operation"] = operation,
                ["failureCode"] = failureCode,
                ["error"] = TrimErrorForEvent(error),
                ["context"] = context,
            });
        }
        catch (Exception logEx)
        {
            _logger.LogError(logEx,
                "Failed to write structured bridge failure log for correlation {CorrelationId}",
                correlationId);
        }
    }

    private static string TrimErrorForEvent(string error) =>
        error.Length <= 512 ? error : error[..512];

    private static string? TryReadString(JsonElement root, string snakeName)
    {
        if (root.TryGetProperty(snakeName, out var el) && el.ValueKind == JsonValueKind.String)
        {
            return el.GetString();
        }

        var camel = snakeName.Replace("_", "");
        if (root.TryGetProperty(camel, out el) && el.ValueKind == JsonValueKind.String)
        {
            return el.GetString();
        }

        return null;
    }

    private static decimal TryReadDecimal(JsonElement root, string snakeName, decimal fallback = 0m)
    {
        if (root.TryGetProperty(snakeName, out var el))
        {
            if (el.ValueKind == JsonValueKind.String && decimal.TryParse(el.GetString(), NumberStyles.Any, CultureInfo.InvariantCulture, out var parsed))
            {
                return parsed;
            }
            if (el.TryGetDecimal(out var d))
            {
                return d;
            }
        }

        var camel = snakeName.Replace("_", "");
        if (root.TryGetProperty(camel, out el))
        {
            if (el.ValueKind == JsonValueKind.String && decimal.TryParse(el.GetString(), NumberStyles.Any, CultureInfo.InvariantCulture, out var parsed))
            {
                return parsed;
            }
            if (el.TryGetDecimal(out var d))
            {
                return d;
            }
        }

        return fallback;
    }

    private static int TryReadInt(JsonElement root, string snakeName, int fallback = 0)
    {
        if (root.TryGetProperty(snakeName, out var el))
        {
            if (el.ValueKind == JsonValueKind.String && int.TryParse(el.GetString(), out var parsed))
            {
                return parsed;
            }
            if (el.TryGetInt32(out var i))
            {
                return i;
            }
        }

        var camel = snakeName.Replace("_", "");
        if (root.TryGetProperty(camel, out el))
        {
            if (el.ValueKind == JsonValueKind.String && int.TryParse(el.GetString(), out var parsed))
            {
                return parsed;
            }
            if (el.TryGetInt32(out var i))
            {
                return i;
            }
        }

        return fallback;
    }

    private static bool TryReadBool(JsonElement root, string snakeName)
    {
        if (root.TryGetProperty(snakeName, out var el) && (el.ValueKind == JsonValueKind.True || el.ValueKind == JsonValueKind.False))
        {
            return el.GetBoolean();
        }

        var camel = snakeName.Replace("_", "");
        if (root.TryGetProperty(camel, out el) && (el.ValueKind == JsonValueKind.True || el.ValueKind == JsonValueKind.False))
        {
            return el.GetBoolean();
        }

        return false;
    }

    private static double TryReadDouble(JsonElement root, string snakeName)
    {
        if (root.TryGetProperty(snakeName, out var el))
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

        return 0;
    }
}

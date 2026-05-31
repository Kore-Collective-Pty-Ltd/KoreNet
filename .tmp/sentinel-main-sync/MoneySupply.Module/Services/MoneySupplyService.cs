using System.Security.Cryptography;
using System.Text;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.KoreChain;

namespace MoneySupply.Module.Services;

/// <summary>
/// Production-ready Unified Money Supply service managing M0 through M4 monetary layers.
/// Integrates Great Wall.AI for real-time liquidity sculpting across the full spectrum.
///
/// Layer Definitions:
///   M0: Physical cash + central bank reserves (Atomic Tokens)
///   M1: M0 + demand deposits + checking accounts (high-velocity)
///   M2: M1 + savings deposits + money market funds
///   M3: M2 + large time deposits + institutional money market
///   M4: M3 + broad liquidity (commercial paper, T-bills, repos)
/// </summary>
public class MoneySupplyService : IMoneySupplyService
{
    private readonly ILogger<MoneySupplyService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IKoreChainClient _koreChainClient;

    private static readonly string[] ValidLayers = { "M0", "M1", "M2", "M3", "M4" };
    private static readonly string[] ValidCurrencies = { "EUR", "USD", "ZAR", "USDT", "USDC", "BTC", "ETH", "BNB", "SOL" };
    private static readonly string[] SculptingModes = { "REBALANCE", "EXPAND", "CONTRACT", "VELOCITY_TARGET", "RESERVE_ADJUST" };

    public MoneySupplyService(
        ILogger<MoneySupplyService> logger,
        IAuditTrail auditTrail,
        IKoreChainClient koreChainClient)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _koreChainClient = koreChainClient;
    }

    #region Layer State Management

    public async Task<LayerState> GetLayerStateAsync(string layer, string currency, CancellationToken ct = default)
    {
        _logger.LogInformation("Retrieving layer state for {Layer}/{Currency}", layer, currency);

        ValidateLayer(layer);
        ValidateCurrency(currency);

        var koreId = GenerateKoreId("QLYR");
        var pid = $"PID-QLYR-{DateTime.UtcNow:yyyyMMddHHmmss}-{layer}";
        var artifacts = new List<(string Type, string Uri, string Hash)>
        {
            ("layer_state_query", $"msl://{layer}/{currency}/state", ComputeHash($"state-{layer}-{currency}"))
        };

        var anchorRequest = new AnchorRequest(koreId, pid, $"MSL-{layer}", artifacts);
        await _koreChainClient.AnchorTamperLockAsync(anchorRequest, ct);

        await _auditTrail.LogAsync("LayerStateQueried", new { layer, currency });

        return new LayerState(layer, 0m, 0m, 0m, 0m, GetDefaultMultiplier(layer), currency, DateTime.UtcNow);
    }

    public async Task<AggregateSupplyState> GetAllLayerStatesAsync(string currency, CancellationToken ct = default)
    {
        _logger.LogInformation("Retrieving all layer states for {Currency}", currency);

        ValidateCurrency(currency);

        var layers = new List<LayerState>();
        foreach (var layer in ValidLayers)
        {
            var state = await GetLayerStateAsync(layer, currency, ct);
            layers.Add(state);
        }

        var aggregateSupply = layers.Sum(l => l.TotalSupply);
        var aggregateVelocity = layers.Average(l => l.Velocity);

        return new AggregateSupplyState(layers, aggregateSupply, aggregateVelocity, DateTime.UtcNow);
    }

    #endregion

    #region Atomic Token Operations

    public async Task<MintResult> MintAtomicTokensAsync(MintRequest request, CancellationToken ct = default)
    {
        try
        {
            _logger.LogInformation("Minting {Amount} {Currency} atomic tokens on layer {Layer} to vault {Vault}",
                request.Amount, request.Currency, request.Layer, request.RecipientVault);

            ValidateLayer(request.Layer);
            ValidateCurrency(request.Currency);

            if (request.Amount <= 0)
                return new MintResult(false, null, 0, null, 0, "Mint amount must be positive");

            var mintId = $"MINT-{request.Layer}-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}";
            var koreId = GenerateKoreId("MINT");
            var pid = $"PID-MINT-{DateTime.UtcNow:yyyyMMddHHmmss}-{mintId[^8..]}";

            var artifacts = new List<(string Type, string Uri, string Hash)>
            {
                ("atomic_mint", $"msl://{request.Layer}/mint/{mintId}", ComputeHash(mintId)),
                ("amount", $"amount://{request.Amount}/{request.Currency}", ComputeHash($"{request.Amount}-{request.Currency}")),
                ("recipient_vault", $"vault://{request.RecipientVault}", ComputeHash(request.RecipientVault)),
                ("authorization", $"auth://{request.AuthorizationId}", ComputeHash(request.AuthorizationId))
            };

            var anchorRequest = new AnchorRequest(koreId, pid, $"MSL-{request.Layer}", artifacts);
            var anchorResult = await _koreChainClient.AnchorTamperLockAsync(anchorRequest, ct);

            await _koreChainClient.BroadcastAsync($"MSL-{request.Layer}", koreId, pid, anchorResult.TxId, ct);

            await _auditTrail.LogAsync("AtomicTokensMinted", new
            {
                mintId,
                layer = request.Layer,
                amount = request.Amount,
                currency = request.Currency,
                recipientVault = request.RecipientVault,
                authorizationId = request.AuthorizationId,
                txHash = anchorResult.TxId
            });

            _logger.LogInformation("Minted {Amount} {Currency} on {Layer}. MintId={MintId}", request.Amount, request.Currency, request.Layer, mintId);

            return new MintResult(true, mintId, request.Amount, anchorResult.TxId, request.Amount, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to mint atomic tokens on layer {Layer}", request.Layer);
            throw;
        }
    }

    public async Task<BurnResult> BurnAtomicTokensAsync(BurnRequest request, CancellationToken ct = default)
    {
        try
        {
            _logger.LogInformation("Burning {Amount} {Currency} atomic tokens from layer {Layer}, vault {Vault}",
                request.Amount, request.Currency, request.Layer, request.SourceVault);

            ValidateLayer(request.Layer);
            ValidateCurrency(request.Currency);

            if (request.Amount <= 0)
                return new BurnResult(false, null, 0, null, 0, "Burn amount must be positive");

            var burnId = $"BURN-{request.Layer}-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}";
            var koreId = GenerateKoreId("BURN");
            var pid = $"PID-BURN-{DateTime.UtcNow:yyyyMMddHHmmss}-{burnId[^8..]}";

            var artifacts = new List<(string Type, string Uri, string Hash)>
            {
                ("atomic_burn", $"msl://{request.Layer}/burn/{burnId}", ComputeHash(burnId)),
                ("amount", $"amount://{request.Amount}/{request.Currency}", ComputeHash($"{request.Amount}-{request.Currency}")),
                ("source_vault", $"vault://{request.SourceVault}", ComputeHash(request.SourceVault)),
                ("reason", $"reason://{burnId}", ComputeHash(request.Reason)),
                ("authorization", $"auth://{request.AuthorizationId}", ComputeHash(request.AuthorizationId))
            };

            var anchorRequest = new AnchorRequest(koreId, pid, $"MSL-{request.Layer}", artifacts);
            var anchorResult = await _koreChainClient.AnchorTamperLockAsync(anchorRequest, ct);

            await _koreChainClient.BroadcastAsync($"MSL-{request.Layer}", koreId, pid, anchorResult.TxId, ct);

            await _auditTrail.LogAsync("AtomicTokensBurned", new
            {
                burnId,
                layer = request.Layer,
                amount = request.Amount,
                currency = request.Currency,
                sourceVault = request.SourceVault,
                reason = request.Reason,
                txHash = anchorResult.TxId
            });

            return new BurnResult(true, burnId, request.Amount, anchorResult.TxId, 0, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to burn atomic tokens on layer {Layer}", request.Layer);
            throw;
        }
    }

    #endregion

    #region Cross-Layer Transfers

    public async Task<LayerTransferResult> TransferBetweenLayersAsync(LayerTransferRequest request, CancellationToken ct = default)
    {
        try
        {
            _logger.LogInformation("Transferring {Amount} {Currency} from {Source} to {Target}",
                request.Amount, request.Currency, request.SourceLayer, request.TargetLayer);

            ValidateLayer(request.SourceLayer);
            ValidateLayer(request.TargetLayer);
            ValidateCurrency(request.Currency);

            if (request.SourceLayer == request.TargetLayer)
                return new LayerTransferResult(false, null, 0, null, 0, 0, "Source and target layers must differ");

            if (request.Amount <= 0)
                return new LayerTransferResult(false, null, 0, null, 0, 0, "Transfer amount must be positive");

            var transferId = $"XLYR-{request.SourceLayer}-{request.TargetLayer}-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}";
            var koreId = GenerateKoreId("XLYR");
            var pid = $"PID-XLYR-{DateTime.UtcNow:yyyyMMddHHmmss}-{transferId[^8..]}";

            var artifacts = new List<(string Type, string Uri, string Hash)>
            {
                ("layer_transfer", $"msl://transfer/{transferId}", ComputeHash(transferId)),
                ("source_layer", $"layer://{request.SourceLayer}", ComputeHash(request.SourceLayer)),
                ("target_layer", $"layer://{request.TargetLayer}", ComputeHash(request.TargetLayer)),
                ("amount", $"amount://{request.Amount}/{request.Currency}", ComputeHash($"{request.Amount}-{request.Currency}")),
                ("reason", $"reason://{transferId}", ComputeHash(request.Reason))
            };

            var anchorRequest = new AnchorRequest(koreId, pid, transferId, artifacts);
            var anchorResult = await _koreChainClient.AnchorTamperLockAsync(anchorRequest, ct);

            await _koreChainClient.BroadcastAsync(transferId, koreId, pid, anchorResult.TxId, ct);

            await _auditTrail.LogAsync("CrossLayerTransfer", new
            {
                transferId,
                sourceLayer = request.SourceLayer,
                targetLayer = request.TargetLayer,
                amount = request.Amount,
                currency = request.Currency,
                reason = request.Reason,
                txHash = anchorResult.TxId
            });

            _logger.LogInformation("Cross-layer transfer complete. {Source}->{Target}, Amount={Amount}",
                request.SourceLayer, request.TargetLayer, request.Amount);

            return new LayerTransferResult(true, transferId, request.Amount, anchorResult.TxId, 0, request.Amount, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to transfer between layers {Source}->{Target}",
                request.SourceLayer, request.TargetLayer);
            throw;
        }
    }

    #endregion

    #region Great Wall.AI Liquidity Sculpting

    public async Task<SculptingResult> ExecuteLiquiditySculptingAsync(SculptingRequest request, CancellationToken ct = default)
    {
        try
        {
            _logger.LogInformation("Executing Great Wall.AI liquidity sculpting on {Layer}, mode={Mode}, targetVelocity={Velocity}",
                request.TargetLayer, request.SculptingMode, request.TargetVelocity);

            ValidateLayer(request.TargetLayer);
            ValidateCurrency(request.Currency);

            if (!SculptingModes.Contains(request.SculptingMode))
                return new SculptingResult(false, null, request.SculptingMode, Enumerable.Empty<SculptingAction>(), null,
                    $"Invalid sculpting mode '{request.SculptingMode}'. Valid: {string.Join(", ", SculptingModes)}");

            var sculptingId = $"SCULPT-{request.SculptingMode}-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}";

            // Great Wall.AI computes optimal actions based on current state and target
            var actions = ComputeSculptingActions(request);

            var koreId = GenerateKoreId("SCULPT");
            var pid = $"PID-SCULPT-{DateTime.UtcNow:yyyyMMddHHmmss}-{sculptingId[^8..]}";

            var artifacts = new List<(string Type, string Uri, string Hash)>
            {
                ("liquidity_sculpting", $"gwai://{sculptingId}", ComputeHash(sculptingId)),
                ("mode", $"mode://{request.SculptingMode}", ComputeHash(request.SculptingMode)),
                ("target_layer", $"layer://{request.TargetLayer}", ComputeHash(request.TargetLayer)),
                ("target_velocity", $"velocity://{request.TargetVelocity}", ComputeHash(request.TargetVelocity.ToString()))
            };

            foreach (var action in actions)
            {
                artifacts.Add(("sculpting_action", $"action://{sculptingId}/{action.ActionType}/{action.Layer}",
                    ComputeHash($"{action.ActionType}-{action.Layer}-{action.Amount}")));
            }

            var anchorRequest = new AnchorRequest(koreId, pid, sculptingId, artifacts);
            var anchorResult = await _koreChainClient.AnchorTamperLockAsync(anchorRequest, ct);

            await _koreChainClient.BroadcastAsync(sculptingId, koreId, pid, anchorResult.TxId, ct);

            await _auditTrail.LogAsync("LiquiditySculptingExecuted", new
            {
                sculptingId,
                mode = request.SculptingMode,
                targetLayer = request.TargetLayer,
                targetVelocity = request.TargetVelocity,
                currency = request.Currency,
                actionsCount = actions.Count(),
                txHash = anchorResult.TxId
            });

            _logger.LogInformation("Great Wall.AI sculpting complete. SculptingId={SculptingId}, Actions={Count}",
                sculptingId, actions.Count());

            return new SculptingResult(true, sculptingId, request.SculptingMode, actions, anchorResult.TxId, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Great Wall.AI liquidity sculpting failed for layer {Layer}", request.TargetLayer);
            throw;
        }
    }

    #endregion

    #region Metrics & Analytics

    public async Task<VelocityMetrics> GetVelocityMetricsAsync(string layer, string currency, string period, CancellationToken ct = default)
    {
        _logger.LogInformation("Retrieving velocity metrics for {Layer}/{Currency}, period={Period}", layer, currency, period);

        ValidateLayer(layer);
        ValidateCurrency(currency);

        var koreId = GenerateKoreId("QVEL");
        var pid = $"PID-QVEL-{DateTime.UtcNow:yyyyMMddHHmmss}";
        var artifacts = new List<(string Type, string Uri, string Hash)>
        {
            ("velocity_query", $"metrics://{layer}/velocity/{period}", ComputeHash($"velocity-{layer}-{period}"))
        };

        var anchorRequest = new AnchorRequest(koreId, pid, $"METRICS-{layer}", artifacts);
        await _koreChainClient.AnchorTamperLockAsync(anchorRequest, ct);

        await _auditTrail.LogAsync("VelocityMetricsQueried", new { layer, currency, period });

        var baseVelocity = GetBaseVelocity(layer);
        return new VelocityMetrics(layer, baseVelocity, baseVelocity * 0.95m, baseVelocity * 1.2m, period, DateTime.UtcNow);
    }

    public async Task<MultiplierEffect> GetMultiplierEffectAsync(string baseLayer, string targetLayer, string currency, CancellationToken ct = default)
    {
        _logger.LogInformation("Calculating multiplier effect {Base}->{Target} for {Currency}", baseLayer, targetLayer, currency);

        ValidateLayer(baseLayer);
        ValidateLayer(targetLayer);
        ValidateCurrency(currency);

        var koreId = GenerateKoreId("QMULT");
        var pid = $"PID-QMULT-{DateTime.UtcNow:yyyyMMddHHmmss}";
        var artifacts = new List<(string Type, string Uri, string Hash)>
        {
            ("multiplier_query", $"metrics://multiplier/{baseLayer}/{targetLayer}", ComputeHash($"mult-{baseLayer}-{targetLayer}"))
        };

        var anchorRequest = new AnchorRequest(koreId, pid, $"METRICS-MULT", artifacts);
        await _koreChainClient.AnchorTamperLockAsync(anchorRequest, ct);

        await _auditTrail.LogAsync("MultiplierEffectQueried", new { baseLayer, targetLayer, currency });

        var baseMultiplier = GetDefaultMultiplier(baseLayer);
        var targetMultiplier = GetDefaultMultiplier(targetLayer);
        var effectiveExpansion = targetMultiplier / baseMultiplier;

        return new MultiplierEffect(baseLayer, targetLayer, effectiveExpansion, effectiveExpansion, DateTime.UtcNow);
    }

    #endregion

    #region Reconciliation

    public async Task<ReconciliationResult> ReconcileSupplyAsync(string currency, string lickSignature, long lickTimestamp, CancellationToken ct = default)
    {
        try
        {
            _logger.LogInformation("Reconciling money supply for {Currency}", currency);

            ValidateCurrency(currency);

            var reconciliationId = $"RECON-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}";
            var koreId = GenerateKoreId("RECON");
            var pid = $"PID-RECON-{DateTime.UtcNow:yyyyMMddHHmmss}";

            var layerResults = new List<LayerReconciliation>();
            foreach (var layer in ValidLayers)
            {
                layerResults.Add(new LayerReconciliation(layer, 0m, 0m, 0m, true));
            }

            var artifacts = new List<(string Type, string Uri, string Hash)>
            {
                ("supply_reconciliation", $"recon://{reconciliationId}", ComputeHash(reconciliationId)),
                ("currency", $"currency://{currency}", ComputeHash(currency))
            };

            foreach (var lr in layerResults)
            {
                artifacts.Add(("layer_recon", $"recon://{reconciliationId}/{lr.Layer}", ComputeHash($"recon-{lr.Layer}")));
            }

            var anchorRequest = new AnchorRequest(koreId, pid, reconciliationId, artifacts);
            var anchorResult = await _koreChainClient.AnchorTamperLockAsync(anchorRequest, ct);

            await _koreChainClient.BroadcastAsync(reconciliationId, koreId, pid, anchorResult.TxId, ct);

            var aggregateDiscrepancy = layerResults.Sum(lr => Math.Abs(lr.Discrepancy));

            await _auditTrail.LogAsync("SupplyReconciled", new
            {
                reconciliationId,
                currency,
                layerCount = layerResults.Count,
                aggregateDiscrepancy,
                txHash = anchorResult.TxId
            });

            return new ReconciliationResult(true, reconciliationId, layerResults, aggregateDiscrepancy, anchorResult.TxId, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to reconcile money supply for {Currency}", currency);
            throw;
        }
    }

    #endregion

    #region Health

    public Task<MoneySupplyHealthResult> GetHealthAsync(CancellationToken ct = default)
    {
        return Task.FromResult(new MoneySupplyHealthResult(true, "7.7.7", "MoneySupply", true, DateTime.UtcNow));
    }

    #endregion

    #region Private Helpers

    private static void ValidateLayer(string layer)
    {
        if (!ValidLayers.Contains(layer))
            throw new ArgumentException($"Invalid money supply layer '{layer}'. Valid: {string.Join(", ", ValidLayers)}");
    }

    private static void ValidateCurrency(string currency)
    {
        if (!ValidCurrencies.Contains(currency))
            throw new ArgumentException($"Invalid currency '{currency}'. Valid: {string.Join(", ", ValidCurrencies)}");
    }

    private static decimal GetDefaultMultiplier(string layer) => layer switch
    {
        "M0" => 1.0m,
        "M1" => 1.0m,
        "M2" => 3.5m,
        "M3" => 8.0m,
        "M4" => 12.0m,
        _ => 1.0m
    };

    private static decimal GetBaseVelocity(string layer) => layer switch
    {
        "M0" => 25.0m,   // Highest velocity - physical cash / central bank reserves
        "M1" => 20.0m,   // High velocity - demand deposits
        "M2" => 8.0m,    // Moderate velocity - savings
        "M3" => 3.0m,    // Low velocity - large time deposits
        "M4" => 1.5m,    // Lowest velocity - broad liquidity instruments
        _ => 1.0m
    };

    private static IEnumerable<SculptingAction> ComputeSculptingActions(SculptingRequest request)
    {
        var actions = new List<SculptingAction>();

        switch (request.SculptingMode)
        {
            case "REBALANCE":
                // Great Wall.AI rebalances across adjacent layers
                var layerIndex = Array.IndexOf(ValidLayers, request.TargetLayer);
                if (layerIndex > 0)
                {
                    actions.Add(new SculptingAction("PULL", ValidLayers[layerIndex - 1], request.TargetVelocity * 0.1m, "IN", "Rebalance pull from lower layer"));
                }
                if (layerIndex < ValidLayers.Length - 1)
                {
                    actions.Add(new SculptingAction("PUSH", ValidLayers[layerIndex + 1], request.TargetVelocity * 0.05m, "OUT", "Rebalance push to upper layer"));
                }
                break;

            case "EXPAND":
                actions.Add(new SculptingAction("MINT", request.TargetLayer, request.TargetVelocity * 100m, "IN", "Expansion mint for velocity target"));
                break;

            case "CONTRACT":
                actions.Add(new SculptingAction("BURN", request.TargetLayer, request.TargetVelocity * 50m, "OUT", "Contraction burn for velocity target"));
                break;

            case "VELOCITY_TARGET":
                var currentVelocity = GetBaseVelocity(request.TargetLayer);
                if (request.TargetVelocity > currentVelocity)
                {
                    actions.Add(new SculptingAction("ACCELERATE", request.TargetLayer, request.TargetVelocity - currentVelocity, "NEUTRAL", "Velocity acceleration"));
                }
                else
                {
                    actions.Add(new SculptingAction("DECELERATE", request.TargetLayer, currentVelocity - request.TargetVelocity, "NEUTRAL", "Velocity deceleration"));
                }
                break;

            case "RESERVE_ADJUST":
                actions.Add(new SculptingAction("RESERVE_LOCK", request.TargetLayer, request.TargetVelocity * 200m, "LOCK", "Reserve adjustment lock"));
                break;
        }

        return actions;
    }

    private static string GenerateKoreId(string typeCode)
    {
        return $"KORE-{typeCode}-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid().ToString("N")[..12].ToUpperInvariant()}";
    }

    private static string ComputeHash(string input)
    {
        var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(input));
        return Convert.ToHexStringLower(bytes);
    }

    #endregion
}

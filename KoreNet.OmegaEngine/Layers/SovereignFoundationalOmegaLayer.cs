using KoreNet.Governance.Contracts;
using KoreNet.Governance.Enums;
using KoreNet.Governance.Models;
using KoreNet.Governance.Providers;
using Microsoft.Extensions.Logging;

namespace KoreNet.OmegaEngine.Layers;

/// <summary>
/// Omega Layer 3: SovereignFoundational — Enforces non-negotiable sovereign and constitutional
/// rules including reserve backing integrity, survivability thresholds, vault collateral integrity,
/// and protected corridor restrictions. Can hard reject or escalate to KillSwitch.
/// </summary>
public sealed class SovereignFoundationalOmegaLayer : IOmegaLayer
{
    public string Name => "SovereignFoundational";
    public int Order => 3;

    private readonly IReserveProvider _reserveProvider;
    private readonly ICorridorPolicyProvider _corridorProvider;
    private readonly ILiquidityProvider _liquidityProvider;
    private readonly ILogger<SovereignFoundationalOmegaLayer> _logger;

    /// <summary>Minimum survivability ratio — below this the system cannot guarantee operational continuity.</summary>
    private const decimal SurvivabilityThreshold = 0.05m; // 5% of total reserves

    public SovereignFoundationalOmegaLayer(
        IReserveProvider reserveProvider,
        ICorridorPolicyProvider corridorProvider,
        ILiquidityProvider liquidityProvider,
        ILogger<SovereignFoundationalOmegaLayer> logger)
    {
        _reserveProvider = reserveProvider;
        _corridorProvider = corridorProvider;
        _liquidityProvider = liquidityProvider;
        _logger = logger;
    }

    public async Task<LayerEvaluation> EvaluateAsync(TransactionContext context, CancellationToken cancellationToken = default)
    {
        var eval = new LayerEvaluation { LayerName = Name, Order = Order };

        try
        {
            // Reserve backing integrity — non-negotiable
            var vaultId = context.SourceVaultId ?? "default";
            var isBackingIntact = await _reserveProvider.IsReserveBackingIntactAsync(
                vaultId, context.Currency, cancellationToken);
            eval.DataPoints["ReserveBackingIntact"] = isBackingIntact.ToString();

            if (!isBackingIntact)
            {
                eval.Status = LayerEvaluationStatus.HardReject;
                eval.ReasonCode = "SOVEREIGN_RESERVE_BROKEN";
                eval.ReasonDescription = $"Sovereign invariant: Reserve backing for vault {vaultId} is broken — HARD REJECT";
                eval.Severity = GovernanceSeverity.Sovereign;
                eval.IsBlocking = true;
                return eval;
            }

            // Vault collateral integrity
            if (!string.IsNullOrEmpty(context.CollateralVaultId))
            {
                var collateralValue = await _reserveProvider.GetCollateralValueAsync(
                    context.CollateralVaultId, context.Currency, cancellationToken);
                var requiredCollateral = context.CollateralAmount ?? context.Amount;

                eval.DataPoints["CollateralValue"] = collateralValue.ToString("F2");
                eval.DataPoints["RequiredCollateral"] = requiredCollateral.ToString("F2");

                if (collateralValue < requiredCollateral * 0.95m) // 5% tolerance
                {
                    eval.Status = LayerEvaluationStatus.HardReject;
                    eval.ReasonCode = "SOVEREIGN_UNDERCOLLATERALIZED";
                    eval.ReasonDescription = $"Sovereign invariant: Vault {context.CollateralVaultId} under-collateralized ({collateralValue:F2} vs required {requiredCollateral:F2})";
                    eval.Severity = GovernanceSeverity.Sovereign;
                    eval.IsBlocking = true;
                    return eval;
                }
            }

            // Survivability threshold — ensure enough reserves remain after transaction
            var reserveBalance = await _reserveProvider.GetReserveBalanceAsync(
                context.ReservePoolId ?? "default", context.Currency, cancellationToken);
            var postTransactionReserve = reserveBalance - context.Amount;
            var reserveRatio = reserveBalance > 0 ? postTransactionReserve / reserveBalance : 0m;

            eval.DataPoints["ReserveBalance"] = reserveBalance.ToString("F2");
            eval.DataPoints["PostTransactionReserve"] = postTransactionReserve.ToString("F2");
            eval.DataPoints["SurvivabilityRatio"] = reserveRatio.ToString("F4");

            if (reserveRatio < SurvivabilityThreshold && context.Amount > 0)
            {
                eval.Status = LayerEvaluationStatus.HardReject;
                eval.ReasonCode = "SOVEREIGN_SURVIVABILITY_BREACH";
                eval.ReasonDescription = $"Sovereign invariant: Post-transaction reserves {postTransactionReserve:F2} {context.Currency} breach survivability threshold ({SurvivabilityThreshold:P0})";
                eval.Severity = GovernanceSeverity.Sovereign;
                eval.IsBlocking = true;
                return eval;
            }

            // Protected corridor restrictions
            if (!string.IsNullOrEmpty(context.CorridorCode))
            {
                var isProtected = await _corridorProvider.IsCorridorProtectedAsync(
                    context.CorridorCode, cancellationToken);

                if (isProtected)
                {
                    eval.Status = LayerEvaluationStatus.HardReject;
                    eval.ReasonCode = "SOVEREIGN_PROTECTED_CORRIDOR";
                    eval.ReasonDescription = $"Sovereign invariant: Corridor {context.CorridorCode} is constitutionally protected — no transactions permitted";
                    eval.Severity = GovernanceSeverity.Sovereign;
                    eval.IsBlocking = true;
                    return eval;
                }
            }

            // Non-negotiable minimum liquidity
            var availableLiquidity = await _liquidityProvider.GetAvailableLiquidityAsync(
                vaultId, context.Currency, cancellationToken);
            eval.DataPoints["AvailableLiquidity"] = availableLiquidity.ToString("F2");

            if (availableLiquidity <= 0 && context.Amount > 0)
            {
                eval.Status = LayerEvaluationStatus.HardReject;
                eval.ReasonCode = "SOVEREIGN_ZERO_LIQUIDITY";
                eval.ReasonDescription = "Sovereign invariant: Zero liquidity available — system cannot process transactions";
                eval.Severity = GovernanceSeverity.Sovereign;
                eval.IsBlocking = true;
                return eval;
            }

            eval.Status = LayerEvaluationStatus.Pass;
            eval.ReasonCode = "SOVEREIGN_OK";
            eval.ReasonDescription = "All sovereign foundational invariants satisfied";
            eval.Severity = GovernanceSeverity.Info;
        }
        catch (Exception ex)
        {
            // Sovereign layer failures MUST fail closed — this is non-negotiable
            _logger.LogError(ex, "SovereignFoundational omega layer FAILED for {TransactionId} — failing closed", context.TransactionId);
            eval.Status = LayerEvaluationStatus.HardReject;
            eval.ReasonCode = "SOVEREIGN_CHECK_FAILED";
            eval.ReasonDescription = $"Sovereign foundational check unavailable — failing closed: {ex.Message}";
            eval.Severity = GovernanceSeverity.Sovereign;
            eval.IsBlocking = true;
        }

        return eval;
    }
}

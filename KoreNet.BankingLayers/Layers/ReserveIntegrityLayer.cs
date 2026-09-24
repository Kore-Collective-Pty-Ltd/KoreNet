using KoreNet.Governance.Contracts;
using KoreNet.Governance.Enums;
using KoreNet.Governance.Models;
using KoreNet.Governance.Providers;
using Microsoft.Extensions.Logging;

namespace KoreNet.BankingLayers.Layers;

/// <summary>
/// Banking Layer 10: Reserve Integrity — Verifies reserve backing and collateral integrity.
/// </summary>
public sealed class ReserveIntegrityLayer : IBankingLayer
{
    public string Name => "ReserveIntegrity";
    public int Order => 10;

    private readonly IReserveProvider _reserveProvider;
    private readonly ILogger<ReserveIntegrityLayer> _logger;
    private const decimal MinimumReserveRatio = 1.0m; // 100% backing

    public ReserveIntegrityLayer(IReserveProvider reserveProvider, ILogger<ReserveIntegrityLayer> logger)
    {
        _reserveProvider = reserveProvider;
        _logger = logger;
    }

    public async Task<LayerEvaluation> EvaluateAsync(TransactionContext context, CancellationToken cancellationToken = default)
    {
        var eval = new LayerEvaluation { LayerName = Name, Order = Order };

        try
        {
            // Check vault collateral if applicable
            if (!string.IsNullOrEmpty(context.CollateralVaultId))
            {
                var collateralValue = await _reserveProvider.GetCollateralValueAsync(
                    context.CollateralVaultId, context.Currency, cancellationToken);
                eval.DataPoints["CollateralValue"] = collateralValue.ToString("F2");

                var requiredCollateral = context.CollateralAmount ?? context.Amount;
                if (collateralValue < requiredCollateral)
                {
                    eval.Status = LayerEvaluationStatus.HardReject;
                    eval.ReasonCode = "INSUFFICIENT_COLLATERAL";
                    eval.ReasonDescription = $"Collateral value {collateralValue:F2} {context.Currency} is below required {requiredCollateral:F2}";
                    eval.Severity = GovernanceSeverity.Critical;
                    eval.IsBlocking = true;
                    return eval;
                }
            }

            // Check reserve backing integrity
            var vaultId = context.SourceVaultId ?? "default";
            var isBackingIntact = await _reserveProvider.IsReserveBackingIntactAsync(vaultId, context.Currency, cancellationToken);

            if (!isBackingIntact)
            {
                eval.Status = LayerEvaluationStatus.HardReject;
                eval.ReasonCode = "RESERVE_BACKING_BROKEN";
                eval.ReasonDescription = $"Reserve backing integrity check failed for vault {vaultId}";
                eval.Severity = GovernanceSeverity.Critical;
                eval.IsBlocking = true;
                return eval;
            }

            // Check reserve ratio
            var reserveRatio = await _reserveProvider.GetReserveRatioAsync(context.Currency, cancellationToken);
            eval.DataPoints["ReserveRatio"] = reserveRatio.ToString("F4");

            if (reserveRatio < MinimumReserveRatio)
            {
                eval.Status = LayerEvaluationStatus.Fail;
                eval.ReasonCode = "RESERVE_RATIO_BREACH";
                eval.ReasonDescription = $"Reserve ratio {reserveRatio:P2} below minimum {MinimumReserveRatio:P2}";
                eval.Severity = GovernanceSeverity.Critical;
                eval.IsBlocking = true;
                return eval;
            }

            eval.Status = LayerEvaluationStatus.Pass;
            eval.ReasonCode = "RESERVE_INTEGRITY_OK";
            eval.ReasonDescription = $"Reserve backing intact, ratio {reserveRatio:P2}";
            eval.Severity = GovernanceSeverity.Info;
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Reserve integrity check degraded for {TransactionId}", context.TransactionId);
            eval.Status = LayerEvaluationStatus.Degraded;
            eval.ReasonCode = "RESERVE_CHECK_DEGRADED";
            eval.ReasonDescription = $"Reserve provider unavailable: {ex.Message}";
            eval.Severity = GovernanceSeverity.Medium;
        }

        return eval;
    }
}

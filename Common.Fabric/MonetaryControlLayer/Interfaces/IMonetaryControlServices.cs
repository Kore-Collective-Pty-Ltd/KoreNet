// IMonetaryControlServices.cs
// Version 77777.7.7 - Survivable Financial Operating System
// Phase 10: Monetary Control Layer Interfaces

using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.MonetaryControlLayer.Models;

namespace Common.Fabric.MonetaryControlLayer.Interfaces;

public interface IInternalRateService
{
    Task<InternalRateState> GetRateStateAsync(CancellationToken ct = default);
    Task<decimal> GetRateAsync(RateType type, CancellationToken ct = default);
    Task<bool> SetRateAsync(RateType type, decimal rate, string reason, CancellationToken ct = default);
    Task<decimal> GetSpreadAsync(CancellationToken ct = default);
}

public interface ILiquidityPricingService
{
    Task<LiquidityPricingState> GetPricingStateAsync(CancellationToken ct = default);
    Task<decimal> GetLiquidityPriceAsync(decimal amount, string tenor, CancellationToken ct = default);
    Task<decimal> GetLiquidityPremiumAsync(CancellationToken ct = default);
    Task<bool> SetLiquidityPriceAsync(decimal price, string reason, CancellationToken ct = default);
}

public interface IMoneyVelocityService
{
    Task<MoneyVelocityState> GetVelocityStateAsync(CancellationToken ct = default);
    Task<decimal> GetCurrentVelocityAsync(CancellationToken ct = default);
    Task<bool> SetTargetVelocityAsync(decimal target, CancellationToken ct = default);
    Task<bool> ApplyVelocityControlAsync(VelocityControlType type, decimal value, CancellationToken ct = default);
}

public interface ICapitalFlowService
{
    Task<CapitalFlowState> GetFlowStateAsync(CancellationToken ct = default);
    Task<decimal> GetNetFlowAsync(CancellationToken ct = default);
    Task<bool> InfluenceFlowAsync(CapitalFlowDirection direction, string mechanism, decimal strength, CancellationToken ct = default);
    Task<Dictionary<CapitalFlowDirection, decimal>> GetFlowsByDirectionAsync(CancellationToken ct = default);
}

public interface IMonetaryControlLayerService
{
    Task<MonetaryControlLayerState> AssessMonetaryControlAsync(CancellationToken ct = default);
    Task<bool> IsInternalEquilibriumPreservedAsync(CancellationToken ct = default);
    Task<decimal> GetEquilibriumScoreAsync(CancellationToken ct = default);
    Task<List<MonetaryControlAlert>> GetActiveAlertsAsync(CancellationToken ct = default);
}

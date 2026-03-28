// IProgrammableBalanceSheetServices.cs
// Version 77777.7.7 - Survivable Financial Operating System
// Phase 8: Programmable Balance Sheet Interfaces

using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.ProgrammableBalanceSheet.Models;

namespace Common.Fabric.ProgrammableBalanceSheet.Interfaces;

public interface IInternalCapitalMarketService
{
    Task<InternalCapitalMarketState> GetCapitalMarketStateAsync(CancellationToken ct = default);
    Task<decimal> GetAvailableCapitalAsync(string entityId, CancellationToken ct = default);
    Task<bool> TransferCapitalAsync(string fromEntityId, string toEntityId, decimal amount, CancellationToken ct = default);
    Task<bool> WouldTransferPreserveSolvencyAsync(string fromEntityId, decimal amount, CancellationToken ct = default);
}

public interface IDynamicCreditService
{
    Task<DynamicCreditState> GetCreditStateAsync(CancellationToken ct = default);
    Task<decimal> GetAvailableCreditAsync(string facilityId, CancellationToken ct = default);
    Task<bool> DrawdownCreditAsync(string facilityId, decimal amount, string purpose, CancellationToken ct = default);
    Task<bool> RepayCreditAsync(string drawdownId, decimal amount, CancellationToken ct = default);
}

public interface ICollateralOptimizationService
{
    Task<CollateralOptimizationState> GetCollateralStateAsync(CancellationToken ct = default);
    Task<decimal> GetAvailableCollateralAsync(CollateralType type, CancellationToken ct = default);
    Task<bool> PledgeCollateralAsync(string assetId, string counterpartyId, decimal amount, CancellationToken ct = default);
    Task<bool> ReleaseCollateralAsync(string pledgeId, CancellationToken ct = default);
    Task<decimal> OptimizeCollateralAsync(CancellationToken ct = default);
}

public interface INettingEngineService
{
    Task<NettingEngineState> GetNettingStateAsync(CancellationToken ct = default);
    Task<decimal> ComputeNetExposureAsync(string setId, CancellationToken ct = default);
    Task<NettingResult> ExecuteNettingAsync(string setId, CancellationToken ct = default);
    Task<decimal> GetNettingBenefitAsync(CancellationToken ct = default);
}

public interface ISyntheticLiquidityService
{
    Task<SyntheticLiquidityState> GetLiquidityStateAsync(CancellationToken ct = default);
    Task<decimal> GetAvailableSyntheticLiquidityAsync(CancellationToken ct = default);
    Task<bool> CreateSyntheticLiquidityAsync(decimal amount, string sourceId, CancellationToken ct = default);
    Task<bool> UtilizeSyntheticLiquidityAsync(decimal amount, CancellationToken ct = default);
}

public interface IProgrammableBalanceSheetService
{
    Task<ProgrammableBalanceSheetState> AssessBalanceSheetAsync(CancellationToken ct = default);
    Task<bool> IsSystemicSolvencyPreservedAsync(CancellationToken ct = default);
    Task<decimal> GetTotalCapacityAsync(CancellationToken ct = default);
    Task<List<BalanceSheetAlert>> GetActiveAlertsAsync(CancellationToken ct = default);
}

// IFinancialControlServices.cs
// Version 777777.7.7 - Survivable Financial Operating System
// Phase 6: Financial Control Plane Interfaces

using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.FinancialControlPlane.Models;

namespace Common.Fabric.FinancialControlPlane.Interfaces;

public interface IRevenueRecognitionService
{
    Task<RevenueRecognitionState> GetRevenueStateAsync(CancellationToken ct = default);
    Task<bool> RecognizeRevenueAsync(string streamId, decimal amount, CancellationToken ct = default);
    Task<bool> DeferRevenueAsync(string streamId, decimal amount, string reason, CancellationToken ct = default);
    Task<bool> WouldRecognitionReduceSurvivabilityAsync(decimal amount, CancellationToken ct = default);
}

public interface IFeeAccrualService
{
    Task<FeeAccrualState> GetFeeStateAsync(CancellationToken ct = default);
    Task<decimal> CalculateFeeAsync(FeeType feeType, decimal basis, CancellationToken ct = default);
    Task<bool> AccrueFeeAsync(string clientId, FeeType feeType, decimal amount, CancellationToken ct = default);
    Task<bool> CollectFeeAsync(string accrualId, CancellationToken ct = default);
}

public interface IInterestEngineService
{
    Task<InterestEngineState> GetInterestStateAsync(CancellationToken ct = default);
    Task<decimal> CalculateInterestAsync(decimal principal, decimal rate, int days, InterestCalculationMethod method, CancellationToken ct = default);
    Task<bool> AccrueInterestAsync(string accountId, CancellationToken ct = default);
    Task<decimal> GetNetInterestMarginAsync(CancellationToken ct = default);
}

public interface ITransferPricingService
{
    Task<TransferPricingState> GetTransferPricingStateAsync(CancellationToken ct = default);
    Task<decimal> CalculateTransferPriceAsync(string fromEntityId, string toEntityId, string productType, decimal cost, CancellationToken ct = default);
    Task<bool> IsTransactionArmLengthAsync(string transactionId, CancellationToken ct = default);
}

public interface IIntercompanySettlementService
{
    Task<IntercompanySettlementState> GetSettlementStateAsync(CancellationToken ct = default);
    Task<decimal> GetNetPositionAsync(string entityId, CancellationToken ct = default);
    Task<bool> SettleIntercompanyBalanceAsync(string fromEntityId, string toEntityId, CancellationToken ct = default);
    Task<bool> ReconcileBalancesAsync(CancellationToken ct = default);
}

public interface IFinancialControlPlaneService
{
    Task<FinancialControlPlaneState> AssessControlPlaneAsync(CancellationToken ct = default);
    Task<bool> IsProfitRecognitionSafeAsync(CancellationToken ct = default);
    Task<decimal> GetDistributableProfitAsync(CancellationToken ct = default);
    Task<List<FinancialControlAlert>> GetActiveAlertsAsync(CancellationToken ct = default);
}
